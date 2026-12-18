'''Golomb-Rice com parâmetro k adaptativo. JÁ IMPLEMENTADO (vem do codec.py
anterior). A Pessoa 2 pode afinar: janela RESET, valor inicial, k por bloco, etc.

O parâmetro k é estimado pelo mesmo algoritmo nos dois lados (estilo LOCO-I),
por isso não é transmitido.
'''
from common import BitReader, BitWriter, unzigzag, zigzag
from coders import Codificador

LIMITE_UNARIO = 24     # q >= LIMITE -> escape (valor em bruto)
BITS_ESCAPE = 20       # bits do valor em escape (cobre resíduos até ±2^19)
RESET = 32             # janela da estimativa adaptativa de k


# Estima o parâmetro k a partir da média dos valores recentes (contadores A e N, como no LOCO-I).
class _EstimadorK:
    # Valores iniciais dos contadores: soma A = 8 e contagem N = 1.
    def __init__(self):
        self.A, self.N = 8, 1

    # Menor k tal que N * 2^k >= A, isto é, 2^k aproxima a média dos valores.
    def k(self):
        k = 0
        while (self.N << k) < self.A:
            k += 1
        return k

    # Soma o valor m a A, incrementa N e, ao chegar a RESET, divide ambos por 2 (esquece o passado distante).
    def atualizar(self, m):
        self.A += m
        self.N += 1
        if self.N == RESET:
            self.A >>= 1
            self.N >>= 1


# Escreve m em Golomb-Rice com parâmetro k: quociente em unário e resto em k bits; escape se o quociente for grande.
def _escrever(bw, m, k):
    q = m >> k
    if q >= LIMITE_UNARIO:
        assert m < (1 << BITS_ESCAPE)
        bw.write((1 << LIMITE_UNARIO) - 1, LIMITE_UNARIO)
        bw.write(m, BITS_ESCAPE)
    else:
        bw.write(((1 << q) - 1) << 1, q + 1)       # q uns e um zero
        if k:
            bw.write(m & ((1 << k) - 1), k)


# Lê um valor escrito por _escrever.
def _ler(br, k):
    q = 0
    while q < LIMITE_UNARIO and br.read(1) == 1:
        q += 1
    if q == LIMITE_UNARIO:
        return br.read(BITS_ESCAPE)
    return (q << k) | (br.read(k) if k else 0)


# Codificador Golomb-Rice com k adaptativo (P1 e P3).
class GolombRice(Codificador):
    nome = 'Golomb-Rice(k adaptativo)'

    # Mapeia cada resíduo com zigzag, codifica-o com o k atual e atualiza o estimador.
    def codificar(self, res):
        bw, est = BitWriter(), _EstimadorK()
        for e in res:
            m = zigzag(e)
            _escrever(bw, m, est.k())
            est.atualizar(m)
        return bw.bytes()

    # Lê n valores com o mesmo k adaptativo e inverte o zigzag.
    def descodificar(self, dados, n):
        br, est, res = BitReader(dados), _EstimadorK(), []
        for _ in range(n):
            m = _ler(br, est.k())
            est.atualizar(m)
            res.append(unzigzag(m))
        return res
