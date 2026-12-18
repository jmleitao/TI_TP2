'''LZ77 + Huffman sobre os resíduos (P2). Implementação própria, pequena e legível.

Fluxo:
  1. Serialização: m = zigzag(resíduo). Se m < 255 -> 1 byte; senão 255 + m em
     3 bytes. (Os resíduos são quase sempre pequenos, por isso quase tudo é
     1 byte e o LZ77 trabalha sobre bytes.)
  2. LZ77 (guloso, janela de 4096, comprimento 3..34, cadeia de hash curta).
  3. Huffman canónico sobre dois alfabetos:
       literais/comprimentos: 0-255 literais, 256 = fim, 257+ = comprimento 3..34
       distâncias: classe = bit_length(d)-1 (0..11); os bits seguintes vão em bruto
  4. Tabelas: só se guardam os comprimentos dos códigos (4 bits cada, com
     contagem de zeros consecutivos) — esse overhead conta para o CR.

Hipótese: os resíduos são quase aleatórios, logo haverá poucas repetições e o
LZ77 deve ganhar pouco face a Huffman/Golomb-Rice sozinhos.
Código escrito de raiz (inspirado na estrutura do deflate).
'''
import heapq
from collections import defaultdict

from common import BitReader, BitWriter, unzigzag, zigzag
from coders import Codificador

JANELA = 4096
COMP_MIN, COMP_MAX = 3, 34
CADEIA = 32                 # nº máximo de candidatos testados por posição
FIM = 256
BASE_COMP = 257
N_LITCOMP = BASE_COMP + (COMP_MAX - COMP_MIN + 1)    # 289
N_DIST = 13                   # classes 0..12 (distância até 4096)
MAX_LEN_CODIGO = 15


# ---------------------------------------------------------- serialização
# Converte os resíduos em bytes (zigzag; 1 byte, ou 4 bytes se o valor for >= 255).
def _serializar(res):
    out = bytearray()
    for e in res:
        m = zigzag(e)
        if m < 255:
            out.append(m)
        else:
            assert m < (1 << 24)
            out += bytes([255, (m >> 16) & 0xFF, (m >> 8) & 0xFF, m & 0xFF])
    return bytes(out)


# Inverso de _serializar: recupera n resíduos dos bytes.
def _desserializar(dados, n):
    res, i = [], 0
    for _ in range(n):
        m = dados[i]
        if m == 255:
            m = (dados[i + 1] << 16) | (dados[i + 2] << 8) | dados[i + 3]
            i += 4
        else:
            i += 1
        res.append(unzigzag(m))
    return res


# ------------------------------------------------------------------ LZ77
# LZ77 com janela e cadeia de hash limitadas: devolve a lista de tokens literal (L) ou correspondência (M, comprimento, distância).
def _lz77(dados):
    '''Lista de tokens: ('L', byte) ou ('M', comprimento, distância).'''
    tokens, tabela, i, n = [], defaultdict(list), 0, len(dados)

    # Regista a posição p na tabela de hash dos 3 bytes que aí começam.
    def inserir(p):
        if p + 3 <= n:
            tabela[dados[p:p + 3]].append(p)

    while i < n:
        melhor_c, melhor_d = 0, 0
        if i + 3 <= n:
            for p in reversed(tabela[dados[i:i + 3]][-CADEIA:]):
                d = i - p
                if d > JANELA:
                    break
                c = 3
                limite = min(COMP_MAX, n - i)
                while c < limite and dados[p + c] == dados[i + c]:
                    c += 1
                if c > melhor_c:
                    melhor_c, melhor_d = c, d
                    if c == limite:
                        break
        if melhor_c >= COMP_MIN:
            tokens.append(('M', melhor_c, melhor_d))
            for p in range(i, i + melhor_c):
                inserir(p)
            i += melhor_c
        else:
            tokens.append(('L', dados[i]))
            inserir(i)
            i += 1
    return tokens


# --------------------------------------------------------------- Huffman
# Comprimentos dos códigos de Huffman a partir das frequências (limitados a MAX_LEN_CODIGO).
def _comprimentos(freq, n_simbolos):
    '''Comprimentos dos códigos de Huffman (0 = símbolo não usado), limitados
    a MAX_LEN_CODIGO (se passar, suaviza as frequências e repete).'''
    usados = {s: f for s, f in freq.items() if f > 0}
    if not usados:
        return [0] * n_simbolos
    if len(usados) == 1:
        c = [0] * n_simbolos
        c[next(iter(usados))] = 1
        return c
    while True:
        heap = [(f, s, None, None) for s, f in usados.items()]
        heapq.heapify(heap)
        cont = n_simbolos
        while len(heap) > 1:
            a, b = heapq.heappop(heap), heapq.heappop(heap)
            heapq.heappush(heap, (a[0] + b[0], cont, a, b))
            cont += 1
        comp = [0] * n_simbolos
        pilha = [(heap[0], 0)]
        while pilha:
            no, prof = pilha.pop()
            if no[2] is None:
                comp[no[1]] = prof
            else:
                pilha.append((no[2], prof + 1))
                pilha.append((no[3], prof + 1))
        if max(comp) <= MAX_LEN_CODIGO:
            return comp
        usados = {s: (f + 1) // 2 for s, f in usados.items()}


# Códigos de Huffman canónicos a partir dos comprimentos; só os comprimentos têm de ser guardados.
def _codigos(comp):
    '''Códigos canónicos: {símbolo: (código, comprimento)}.'''
    codigos, codigo, ant = {}, 0, 0
    for l, s in sorted((l, s) for s, l in enumerate(comp) if l):
        codigo <<= (l - ant)
        codigos[s] = (codigo, l)
        codigo += 1
        ant = l
    return codigos


# Escreve a tabela de comprimentos (4 bits por símbolo, com contagem de zeros seguidos) no ficheiro: é parte do overhead.
def _escrever_tabela(bw, comp):
    i = 0
    while i < len(comp):
        if comp[i] == 0:
            j = i
            while j < len(comp) and comp[j] == 0 and j - i < 32:
                j += 1
            bw.write(0, 4)
            bw.write(j - i - 1, 5)
            i = j
        else:
            bw.write(comp[i], 4)
            i += 1


# Inverso de _escrever_tabela.
def _ler_tabela(br, n_simbolos):
    comp = []
    while len(comp) < n_simbolos:
        l = br.read(4)
        if l == 0:
            comp += [0] * (br.read(5) + 1)
        else:
            comp.append(l)
    return comp[:n_simbolos]


# Descodifica símbolos de Huffman canónico lendo bit a bit.
class _Descodificador:
    # Constrói o mapa (comprimento, código) -> símbolo.
    def __init__(self, comp):
        self.mapa = {(l, c): s for s, (c, l) in _codigos(comp).items()}

    # Lê bits até encontrar um código válido e devolve o símbolo.
    def ler(self, br):
        codigo = l = 0
        while True:
            codigo = (codigo << 1) | br.read(1)
            l += 1
            if (l, codigo) in self.mapa:
                return self.mapa[(l, codigo)]
            assert l <= MAX_LEN_CODIGO, 'fluxo corrompido'


# ------------------------------------------------------------- codificador
# LZ77 seguido de Huffman canónico (P2).
class LZ77Huffman(Codificador):
    nome = 'LZ77+Huffman'

    # Serializa, aplica LZ77, calcula os Huffman de literais/comprimentos e de distâncias e escreve tabelas e tokens.
    def codificar(self, res):
        tokens = _lz77(_serializar(res))

        freq_lc, freq_d = defaultdict(int), defaultdict(int)
        for t in tokens:
            if t[0] == 'L':
                freq_lc[t[1]] += 1
            else:
                freq_lc[BASE_COMP + t[1] - COMP_MIN] += 1
                freq_d[t[2].bit_length() - 1] += 1
        freq_lc[FIM] += 1
        comp_lc = _comprimentos(freq_lc, N_LITCOMP)
        comp_d = _comprimentos(freq_d, N_DIST)
        cod_lc, cod_d = _codigos(comp_lc), _codigos(comp_d)

        bw = BitWriter()
        _escrever_tabela(bw, comp_lc)
        _escrever_tabela(bw, comp_d)
        for t in tokens:
            if t[0] == 'L':
                c, l = cod_lc[t[1]]
                bw.write(c, l)
            else:
                c, l = cod_lc[BASE_COMP + t[1] - COMP_MIN]
                bw.write(c, l)
                classe = t[2].bit_length() - 1
                c, l = cod_d[classe]
                bw.write(c, l)
                if classe:
                    bw.write(t[2] - (1 << classe), classe)
        c, l = cod_lc[FIM]
        bw.write(c, l)
        return bw.bytes()

    # Lê as tabelas, descodifica os tokens, repõe as correspondências e desserializa.
    def descodificar(self, dados, n):
        br = BitReader(dados)
        d_lc = _Descodificador(_ler_tabela(br, N_LITCOMP))
        comp_d = _ler_tabela(br, N_DIST)
        d_d = _Descodificador(comp_d) if any(comp_d) else None

        saida = bytearray()
        while True:
            s = d_lc.ler(br)
            if s == FIM:
                break
            if s < 256:
                saida.append(s)
            else:
                comp = s - BASE_COMP + COMP_MIN
                classe = d_d.ler(br)
                dist = (1 << classe) + (br.read(classe) if classe else 0)
                for _ in range(comp):
                    saida.append(saida[-dist])
        return _desserializar(bytes(saida), n)
