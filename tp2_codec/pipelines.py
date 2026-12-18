'''Junta um preditor e um codificador numa pipeline completa e define as 4.

Para o estudo de ablação basta construir variantes, por exemplo:
    Pipeline(5, PreditorFixo(1), GolombRice())      # sem a ordem 2
'''
import zlib

from common import desempacotar, empacotar
from coders.aritmetico import AritmeticoAdaptativo
from coders.golomb_rice import GolombRice
from coders.lz77_huffman import LZ77Huffman
from predictors import PreditorAdaptativoBloco, PreditorFixo


# Junta um preditor e um codificador entrópico numa pipeline completa (P1 a P4).
class Pipeline:
    # Guarda o número, o preditor e o codificador, e compõe o nome.
    def __init__(self, id_pipeline, preditor, codificador):
        self.id = id_pipeline
        self.preditor = preditor
        self.codificador = codificador
        self.nome = f'P{id_pipeline}: {preditor.nome} + {codificador.nome}'

    # Duas derivações -> bytes comprimidos: prediz, codifica os resíduos de cada derivação e empacota tudo.
    def codificar(self, d0, d1):
        '''(derivação 0, derivação 1) como listas de int -> bytes comprimidos.'''
        laterais, corpos = [], []
        for x in (d0, d1):
            res, lateral = self.preditor.codificar(x)
            laterais.append(lateral)
            corpos.append(self.codificador.codificar(res))
        return empacotar(self.id, len(d0), laterais, corpos)

    # Bytes comprimidos -> duas derivações, invertendo exatamente a codificação.
    def descodificar(self, dados):
        '''bytes comprimidos -> (derivação 0, derivação 1) como listas de int.'''
        _, n, laterais, corpos = desempacotar(dados)
        saida = []
        for d in range(2):
            res = self.codificador.descodificar(corpos[d], n)
            saida.append(self.preditor.descodificar(res, laterais[d]))
        return saida[0], saida[1]


PIPELINES = {
    1: Pipeline(1, PreditorFixo(2), GolombRice()),
    2: Pipeline(2, PreditorFixo(2), LZ77Huffman()),
    3: Pipeline(3, PreditorAdaptativoBloco(), GolombRice()),
    4: Pipeline(4, PreditorAdaptativoBloco(), AritmeticoAdaptativo()),
}

ID_RECURSO = 0   # modo de recurso: ficheiro que não é .dat 212 -> zlib
