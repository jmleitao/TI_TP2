'''ETAPA 1 DA PIPELINE: MODELAÇÃO (predição).

Interface (têm de a respeitar para os módulos encaixarem):

    class Preditor:
        def codificar(self, x: list[int]) -> tuple[list[int], bytes]
            # x = amostras de UMA derivação (inteiros de 12 bits com sinal)
            # devolve (resíduos, informação_lateral)
            #   - resíduos: lista com o MESMO comprimento que x
            #   - informação_lateral: bytes que o descodificador precisa
            #     (ex.: ordem escolhida em cada bloco). Vazia se não houver.
        def descodificar(self, res: list[int], lateral: bytes) -> list[int]
            # inverso exato: tem de devolver x

A informação lateral é contada no CR. Pensem em quanto custa guardá-la.

PreditorFixo e PreditorAdaptativoBloco estão implementados (usados em P1-P4).
'''

# Coeficientes do preditor fixo de cada ordem (triângulo de Pascal, sinais
# alternados): x̂[n] = sum(COEF[k][i] * x[n-1-i])
COEF = {0: [], 1: [1], 2: [2, -1], 3: [3, -3, 1], 4: [4, -6, 4, -1]}


# Previsão da amostra x[n] com um preditor fixo de ordem `ordem` (coeficientes de Pascal alternados; 0 = sem predição).
def prever(x, n, ordem):
    '''Previsão de x[n] com um preditor fixo. Se ainda não há amostras
    suficientes (n < ordem), usa a maior ordem possível (no arranque
    prevê 0 e depois x[0], etc.).'''
    o = min(ordem, n)
    return sum(c * x[n - 1 - i] for i, c in enumerate(COEF[o]))


# Interface de um preditor: transforma amostras em resíduos (mais informação lateral) e inverte exatamente.
class Preditor:
    nome = '?'

    # x -> (resíduos, informação lateral). Implementado nas subclasses.
    def codificar(self, x):
        raise NotImplementedError

    # (resíduos, informação lateral) -> x. Implementado nas subclasses.
    def descodificar(self, res, lateral):
        raise NotImplementedError


# Preditor polinomial fixo da mesma ordem em todo o sinal; não precisa de informação lateral.
class PreditorFixo(Preditor):
    '''Preditor fixo de ordem 0 a 4. Sem informação lateral. JÁ IMPLEMENTADO.'''

    # Guarda a ordem do preditor (0 a 4).
    def __init__(self, ordem=2):
        assert ordem in COEF
        self.ordem = ordem
        self.nome = f'Fixo(ordem {ordem})'

    # Calcula os resíduos e[n] = x[n] - previsão; a informação lateral é vazia.
    def codificar(self, x):
        res = [x[n] - prever(x, n, self.ordem) for n in range(len(x))]
        return res, b''

    # Reconstrói x[n] = e[n] + previsão, amostra a amostra.
    def descodificar(self, res, lateral):
        x = []
        for n in range(len(res)):
            x.append(res[n] + prever(x, n, self.ordem))
        return x


# Escolhe, em cada bloco, a ordem do preditor com menor soma de |resíduo|; as escolhas vão na informação lateral.
class PreditorAdaptativoBloco(Preditor):
    '''Preditor adaptativo por bloco (estilo FLAC).

    x é dividido em blocos de `tamanho_bloco` amostras. Em cada bloco escolhe-se
    a ordem fixa (entre `ordens`) com menor custo; o custo é a soma de |resíduo|
    (proxy simples do nº de bits de Golomb-Rice). A ordem de cada bloco vai na
    informação lateral, empacotada com `bits_ordem` bits por bloco.

    O preditor usa as amostras do bloco anterior (já conhecidas do
    descodificador), por isso não há "arranque a frio" em cada bloco.

    Parâmetros a ajustar SÓ nos dados de desenvolvimento:
        tamanho_bloco, ordens (ex.: (0,1,2) ou (0,1,2,3,4)).
    '''

    # Define o tamanho do bloco e as ordens candidatas (por omissão, blocos de 32 e ordens 0 a 2).
    def __init__(self, tamanho_bloco=32, ordens=(0, 1, 2)):
        assert all(o in COEF for o in ordens) and len(ordens) <= 8
        self.tamanho_bloco = tamanho_bloco
        self.ordens = tuple(ordens)
        self.bits_ordem = max(1, (len(self.ordens) - 1).bit_length())
        self.nome = f'AdaptativoBloco({tamanho_bloco})'

    # Intervalos (início, fim) dos blocos de um sinal com `n` amostras.
    def _blocos(self, n):
        B = self.tamanho_bloco
        return [(i, min(i + B, n)) for i in range(0, n, B)]

    # Para cada bloco testa as ordens, guarda a melhor e devolve os resíduos e as escolhas empacotadas.
    def codificar(self, x):
        res = [0] * len(x)
        escolhas = []
        for ini, fim in self._blocos(len(x)):
            melhor = None
            for idx, ordem in enumerate(self.ordens):
                r = [x[n] - prever(x, n, ordem) for n in range(ini, fim)]
                custo = sum(abs(e) for e in r)
                if melhor is None or custo < melhor[0]:
                    melhor = (custo, idx, r)
            res[ini:fim] = melhor[2]
            escolhas.append(melhor[1])
        return res, self._empacotar(escolhas)

    # Lê a ordem de cada bloco da informação lateral e reconstrói as amostras.
    def descodificar(self, res, lateral):
        escolhas = self._desempacotar(lateral, len(self._blocos(len(res))))
        x = []
        for (ini, fim), idx in zip(self._blocos(len(res)), escolhas):
            ordem = self.ordens[idx]
            for n in range(ini, fim):
                x.append(res[n] + prever(x, n, ordem))
        return x

    # Guarda o índice da ordem escolhida de cada bloco em poucos bits (2 bits por bloco com 3 ordens).
    def _empacotar(self, escolhas):
        acc = nbits = 0
        out = bytearray()
        for e in escolhas:
            acc = (acc << self.bits_ordem) | e
            nbits += self.bits_ordem
            while nbits >= 8:
                nbits -= 8
                out.append((acc >> nbits) & 0xFF)
                acc &= (1 << nbits) - 1
        if nbits:
            out.append((acc << (8 - nbits)) & 0xFF)
        return bytes(out)

    # Inverso de _empacotar: recupera a ordem de cada bloco.
    def _desempacotar(self, lateral, n_blocos):
        acc = nbits = pos = 0
        escolhas = []
        for _ in range(n_blocos):
            while nbits < self.bits_ordem:
                acc = (acc << 8) | lateral[pos]
                pos += 1
                nbits += 8
            nbits -= self.bits_ordem
            escolhas.append((acc >> nbits) & ((1 << self.bits_ordem) - 1))
            acc &= (1 << nbits) - 1
        return escolhas
