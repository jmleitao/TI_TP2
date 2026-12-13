'''Codificador aritmético adaptativo com contexto (P4). Implementação própria
(codificador aritmético inteiro de 32 bits, estilo Witten-Neal-Cleary).

Modelo de cada resíduo e:
  m      = zigzag(e)
  classe = bit_length(m)            (0 -> m=0; 1 -> m=1; 2 -> m=2..3; ...)
  1. a CLASSE é codificada com um modelo adaptativo de frequências escolhido
     pelo CONTEXTO (magnitude das classes dos dois resíduos anteriores);
  2. se classe >= 2, o 1.º bit abaixo do bit mais significativo é codificado
     com um modelo binário adaptativo (por classe) — a distribuição dentro da
     classe não é uniforme (valores pequenos são mais prováveis);
  3. os restantes bits vão em bruto (equiprováveis).

Os modelos começam com frequências 1 e adaptam-se com incremento `incremento`;
quando o total passa LIMITE_TOTAL, todas as frequências são divididas por 2.
Codificador e descodificador atualizam os modelos exatamente da mesma forma,
por isso nada disto é transmitido (overhead: zero).

Parâmetros a ajustar SÓ nos dados de desenvolvimento:
    n_contextos, incremento (e a definição do contexto em _contexto).
'''
from common import BitReader, BitWriter, unzigzag, zigzag
from coders import Codificador

CODE_BITS = 32
TOPO = (1 << CODE_BITS) - 1
METADE = 1 << (CODE_BITS - 1)
QUARTO = 1 << (CODE_BITS - 2)
LIMITE_TOTAL = 1 << 15
N_CLASSES = 19            # bit_length(m) de 0 a 18 (m < 2^18)


class _Modelo:
    '''Frequências adaptativas de um alfabeto pequeno.'''
    def __init__(self, n, incremento):
        self.f = [1] * n
        self.total = n
        self.inc = incremento

    def intervalo(self, s):
        return sum(self.f[:s]), sum(self.f[:s + 1])

    def procurar(self, alvo):
        acc = 0
        for s, fr in enumerate(self.f):
            if acc + fr > alvo:
                return s, acc, acc + fr
            acc += fr
        raise AssertionError('alvo fora do intervalo')

    def atualizar(self, s):
        self.f[s] += self.inc
        self.total += self.inc
        if self.total > LIMITE_TOTAL:
            self.f = [(x + 1) >> 1 for x in self.f]
            self.total = sum(self.f)


class _Codificador:
    def __init__(self):
        self.bw = BitWriter()
        self.baixo, self.alto, self.pendentes = 0, TOPO, 0

    def _bit(self, b):
        self.bw.write(b, 1)
        while self.pendentes:
            self.bw.write(1 - b, 1)
            self.pendentes -= 1

    def codificar(self, c_baixo, c_alto, total):
        r = self.alto - self.baixo + 1
        self.alto = self.baixo + (r * c_alto) // total - 1
        self.baixo = self.baixo + (r * c_baixo) // total
        while True:
            if self.alto < METADE:
                self._bit(0)
            elif self.baixo >= METADE:
                self._bit(1)
                self.baixo -= METADE
                self.alto -= METADE
            elif self.baixo >= QUARTO and self.alto < 3 * QUARTO:
                self.pendentes += 1
                self.baixo -= QUARTO
                self.alto -= QUARTO
            else:
                break
            self.baixo <<= 1
            self.alto = (self.alto << 1) | 1

    def bruto(self, valor, nbits):
        while nbits > 0:
            t = min(16, nbits)
            nbits -= t
            self.codificar((valor >> nbits) & ((1 << t) - 1),
                           ((valor >> nbits) & ((1 << t) - 1)) + 1, 1 << t)

    def fechar(self):
        self.pendentes += 1
        self._bit(0 if self.baixo < QUARTO else 1)
        return self.bw.bytes()


class _Descodificador:
    def __init__(self, dados):
        self.br = BitReader(dados)
        self.baixo, self.alto = 0, TOPO
        self.valor = self.br.read(CODE_BITS)

    def _alvo(self, total):
        r = self.alto - self.baixo + 1
        return ((self.valor - self.baixo + 1) * total - 1) // r

    def _consumir(self, c_baixo, c_alto, total):
        r = self.alto - self.baixo + 1
        self.alto = self.baixo + (r * c_alto) // total - 1
        self.baixo = self.baixo + (r * c_baixo) // total
        while True:
            if self.alto < METADE:
                pass
            elif self.baixo >= METADE:
                self.valor -= METADE
                self.baixo -= METADE
                self.alto -= METADE
            elif self.baixo >= QUARTO and self.alto < 3 * QUARTO:
                self.valor -= QUARTO
                self.baixo -= QUARTO
                self.alto -= QUARTO
            else:
                break
            self.baixo <<= 1
            self.alto = (self.alto << 1) | 1
            self.valor = (self.valor << 1) | self.br.read(1)

    def simbolo(self, modelo):
        s, c_baixo, c_alto = modelo.procurar(self._alvo(modelo.total))
        self._consumir(c_baixo, c_alto, modelo.total)
        return s

    def bruto(self, nbits):
        v = 0
        while nbits > 0:
            t = min(16, nbits)
            nbits -= t
            x = self._alvo(1 << t)
            self._consumir(x, x + 1, 1 << t)
            v = (v << t) | x
        return v


class AritmeticoAdaptativo(Codificador):
    nome = 'Aritmético adaptativo com contexto'

    def __init__(self, n_contextos=8, incremento=24):
        self.n_contextos = n_contextos
        self.incremento = incremento

    def _contexto(self, c1, c2):
        '''Contexto a partir das classes dos 2 resíduos anteriores.'''
        return min((2 * c1 + c2) // 3, self.n_contextos - 1)

    def _modelos(self):
        classes = [_Modelo(N_CLASSES, self.incremento) for _ in range(self.n_contextos)]
        bit1 = [_Modelo(2, self.incremento) for _ in range(N_CLASSES)]
        return classes, bit1

    def codificar(self, res):
        cod, (classes, bit1) = _Codificador(), self._modelos()
        c1 = c2 = 0
        for e in res:
            m = zigzag(e)
            c = m.bit_length()
            assert c < N_CLASSES, 'resíduo demasiado grande'
            mod = classes[self._contexto(c1, c2)]
            cod.codificar(*mod.intervalo(c), mod.total)
            mod.atualizar(c)
            if c >= 2:
                resto = m - (1 << (c - 1))              # c-1 bits
                b = (resto >> (c - 2)) & 1
                cod.codificar(*bit1[c].intervalo(b), bit1[c].total)
                bit1[c].atualizar(b)
                cod.bruto(resto & ((1 << (c - 2)) - 1), c - 2)
            c1, c2 = c, c1
        return cod.fechar()

    def descodificar(self, dados, n):
        dec, (classes, bit1) = _Descodificador(dados), self._modelos()
        c1 = c2 = 0
        res = []
        for _ in range(n):
            mod = classes[self._contexto(c1, c2)]
            c = dec.simbolo(mod)
            mod.atualizar(c)
            if c == 0:
                m = 0
            elif c == 1:
                m = 1
            else:
                b = dec.simbolo(bit1[c])
                bit1[c].atualizar(b)
                resto = (b << (c - 2)) | dec.bruto(c - 2)
                m = (1 << (c - 1)) + resto
            res.append(unzigzag(m))
            c1, c2 = c, c1
        return res
