'''Utilitários comuns: bits, varints, mapeamento zigzag, formato 212 e contentor.

NÃO precisam de mexer aqui, a não ser para corrigir um bug.

Contentor do ficheiro comprimido (igual para todas as pipelines):

    byte 0        : id da pipeline (1..4), ou 0 = modo de recurso (zlib)
    varint        : nº de amostras por derivação (n)
    para cada derivação (0 e 1):
        varint    : tamanho da informação lateral
        bytes     : informação lateral do preditor (ex.: ordem de cada bloco)
        varint    : tamanho do corpo codificado (omitido na ÚLTIMA derivação)
        bytes     : corpo codificado (saída do codificador entrópico)

Todo o overhead (id, n, tamanhos, informação lateral) conta para o CR,
porque o CR é medido sobre o tamanho do ficheiro comprimido.
'''
import numpy as np

# --------------------------------------------------------------- varints
# Acrescenta um inteiro não negativo a `buf` em varint (7 bits por byte; o bit alto indica que há mais bytes).
def escrever_varint(buf, v):
    '''Acrescenta o inteiro v >= 0 a buf (bytearray), 7 bits por byte.'''
    assert v >= 0
    while True:
        b = v & 0x7F
        v >>= 7
        if v:
            buf.append(b | 0x80)
        else:
            buf.append(b)
            return

# Lê um varint de `dados` a partir de `pos` e devolve (valor, nova posição).
def ler_varint(dados, pos):
    '''Devolve (valor, nova_posição).'''
    v, deslocamento = 0, 0
    while True:
        b = dados[pos]
        pos += 1
        v |= (b & 0x7F) << deslocamento
        if not b & 0x80:
            return v, pos
        deslocamento += 7

# ------------------------------------------------------------------ bits
# Escreve bits um a um para uma sequência de bytes (bits mais significativos primeiro).
class BitWriter:
    # Começa com o buffer de bytes e o acumulador de bits vazios.
    def __init__(self):
        self.buf = bytearray()
        self.acc = 0
        self.n = 0

    # Escreve os `nbits` bits menos significativos de `valor`.
    def write(self, valor, nbits):
        '''Escreve os nbits menos significativos de valor (MSB primeiro).'''
        self.acc = (self.acc << nbits) | (valor & ((1 << nbits) - 1))
        self.n += nbits
        while self.n >= 8:
            self.n -= 8
            self.buf.append((self.acc >> self.n) & 0xFF)
        self.acc &= (1 << self.n) - 1

    # Fecha o último byte com zeros e devolve todos os bytes escritos.
    def bytes(self):
        '''Fecha o fluxo, preenchendo o último byte com zeros.'''
        if self.n:
            self.buf.append((self.acc << (8 - self.n)) & 0xFF)
            self.acc, self.n = 0, 0
        return bytes(self.buf)


# Lê bits de uma sequência de bytes, pela mesma ordem do BitWriter.
class BitReader:
    # Guarda os bytes a ler e põe a posição no início.
    def __init__(self, dados):
        self.dados = dados
        self.pos = 0          # posição em bits

    # Lê `nbits` bits e devolve-os como inteiro (zeros depois do fim dos dados).
    def read(self, nbits):
        '''Lê nbits (MSB primeiro). Depois do fim devolve zeros.'''
        v = 0
        while nbits > 0:
            i = self.pos >> 3
            byte = self.dados[i] if i < len(self.dados) else 0
            off = self.pos & 7
            tomar = min(8 - off, nbits)
            v = (v << tomar) | ((byte >> (8 - off - tomar)) & ((1 << tomar) - 1))
            self.pos += tomar
            nbits -= tomar
        return v

# ---------------------------------------------------------------- zigzag
# Mapeia um inteiro com sinal para um não negativo: 0, -1, 1, -2, 2... -> 0, 1, 2, 3, 4...
def zigzag(e):
    '''Inteiro com sinal -> inteiro >= 0:  0,-1,1,-2,2 -> 0,1,2,3,4.'''
    return 2 * e if e >= 0 else -2 * e - 1

# Inverso do zigzag: de inteiro não negativo para inteiro com sinal.
def unzigzag(m):
    return m >> 1 if m % 2 == 0 else -((m + 1) >> 1)

# ------------------------------------------------------------ formato 212
# Converte os bytes de um .dat (formato 212, 12 bits) nas duas derivações, como listas de inteiros com sinal.
def dat_para_derivacoes(dados):
    '''bytes de um .dat (formato 212) -> (derivação 0, derivação 1) como listas
    de int. Levanta ValueError se o tamanho não for múltiplo de 3 ou for 0.'''
    if len(dados) == 0 or len(dados) % 3:
        raise ValueError('tamanho inválido para o formato 212')
    b = np.frombuffer(dados, dtype=np.uint8).astype(np.int32).reshape(-1, 3)
    u0 = b[:, 0] | ((b[:, 1] & 0x0F) << 8)
    u1 = b[:, 2] | ((b[:, 1] & 0xF0) << 4)
    s0 = np.where(u0 >= 2048, u0 - 4096, u0)
    s1 = np.where(u1 >= 2048, u1 - 4096, u1)
    return s0.tolist(), s1.tolist()

# Inverso de dat_para_derivacoes: reconstrói os bytes do .dat (formato 212) a partir das duas derivações.
def derivacoes_para_dat(d0, d1):
    '''Inverso de dat_para_derivacoes.'''
    u0 = np.asarray(d0, dtype=np.int32) & 0xFFF
    u1 = np.asarray(d1, dtype=np.int32) & 0xFFF
    out = np.empty((len(u0), 3), dtype=np.uint8)
    out[:, 0] = u0 & 0xFF
    out[:, 1] = ((u1 >> 4) & 0xF0) | ((u0 >> 8) & 0x0F)
    out[:, 2] = u1 & 0xFF
    return out.tobytes()

# -------------------------------------------------------------- contentor
# Monta o ficheiro comprimido: id da pipeline, nº de amostras e, por derivação, a informação lateral e o corpo codificado.
def empacotar(id_pipeline, n, laterais, corpos):
    '''laterais, corpos: listas com 2 elementos (uma por derivação).'''
    buf = bytearray([id_pipeline])
    escrever_varint(buf, n)
    for d in range(2):
        escrever_varint(buf, len(laterais[d]))
        buf += laterais[d]
        if d == 0:                       # o último corpo vai até ao fim
            escrever_varint(buf, len(corpos[0]))
        buf += corpos[d]
    return bytes(buf)

# Inverso de empacotar: devolve (id da pipeline, nº de amostras, laterais, corpos).
def desempacotar(dados):
    '''Inverso de empacotar. Devolve (id_pipeline, n, laterais, corpos).'''
    id_pipeline = dados[0]
    n, pos = ler_varint(dados, 1)
    laterais, corpos = [], []
    for d in range(2):
        tam, pos = ler_varint(dados, pos)
        laterais.append(bytes(dados[pos:pos + tam]))
        pos += tam
        if d == 0:
            tam, pos = ler_varint(dados, pos)
            corpos.append(bytes(dados[pos:pos + tam]))
            pos += tam
        else:
            corpos.append(bytes(dados[pos:]))
    return id_pipeline, n, laterais, corpos


# Escreve os bytes comprimidos num ficheiro temporário e devolve o tamanho desse ficheiro em disco (o CR usa ficheiros, não arrays).
def tamanho_via_ficheiro(dados):
    '''Escreve `dados` (bytes comprimidos) num ficheiro temporário e devolve o tamanho
    DESSE FICHEIRO em disco. É a forma de medir o CR que o enunciado pede: sobre ficheiros
    reais (original e comprimido), nunca sobre arrays em memória.'''
    import os
    import tempfile
    fd, caminho = tempfile.mkstemp(suffix='.cmp')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(dados)
        return os.path.getsize(caminho)
    finally:
        os.remove(caminho)
