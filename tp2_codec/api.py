'''API pedida no enunciado (ponto 10):

    Encode(filename_input, filename_output)
    Decode(filename_input, filename_output)

O ficheiro de entrada é um .dat (formato 212). Se não for um .dat válido
(tamanho não múltiplo de 3, vazio, ou se a reconstrução não for idêntica),
cai no modo de recurso (zlib), para o programa NUNCA falhar nem perder dados.
O Decode reproduz o ficheiro original byte a byte.
'''
import zlib
from pathlib import Path

from common import dat_para_derivacoes, derivacoes_para_dat
from config import PIPELINE_FINAL
from pipelines import ID_RECURSO, PIPELINES


# Comprime os bytes de um .dat; verifica a ida e volta e, se algo falhar, recorre ao zlib (modo de recurso).
def comprimir_bytes(dados, id_pipeline=None, verificar=True, recurso=True):
    '''bytes de um .dat -> bytes comprimidos.
    recurso=False (usado na avaliação) deixa os erros aparecerem em vez de
    cair silenciosamente no zlib.'''
    id_pipeline = id_pipeline or PIPELINE_FINAL
    try:
        d0, d1 = dat_para_derivacoes(dados)
        if derivacoes_para_dat(d0, d1) != dados:
            raise ValueError('reconstrução 212 não idêntica')
        comprimido = PIPELINES[id_pipeline].codificar(d0, d1)
        if verificar and descomprimir_bytes(comprimido) != dados:
            raise ValueError('ida e volta falhou')
        return comprimido
    except (ValueError, NotImplementedError):
        if not recurso:
            raise
        return bytes([ID_RECURSO]) + zlib.compress(dados, 9)


# Descomprime bytes produzidos por comprimir_bytes (pipeline lida do primeiro byte; 0 = zlib).
def descomprimir_bytes(comprimido):
    '''bytes comprimidos -> bytes do .dat original.'''
    if comprimido[0] == ID_RECURSO:
        return zlib.decompress(comprimido[1:])
    d0, d1 = PIPELINES[comprimido[0]].descodificar(comprimido)
    return derivacoes_para_dat(d0, d1)


# API do enunciado: comprime o ficheiro `filename_input` e escreve `filename_output`.
def Encode(filename_input, filename_output, id_pipeline=None):
    dados = Path(filename_input).read_bytes()
    Path(filename_output).write_bytes(comprimir_bytes(dados, id_pipeline))


# API do enunciado: descomprime `filename_input` e escreve o .dat original em `filename_output`.
def Decode(filename_input, filename_output):
    comprimido = Path(filename_input).read_bytes()
    Path(filename_output).write_bytes(descomprimir_bytes(comprimido))
