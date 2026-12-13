'''Caminhos e constantes partilhadas. Ajustem aqui se a vossa pasta for diferente.

Estrutura de vocês (a procura também aceita as listas e o Dataset/ na pasta
que contém o tp2_codec/ ou na pasta acima):
    <repo>/Dataset/*.dat, *.hea                      (os 168 registos)
    <repo>/tp2_codec/divisao.py, desenvolvimento.txt, teste.txt, config.py ...
'''
from pathlib import Path

AQUI = Path(__file__).resolve().parent             # esta pasta (tp2_codec/)
RAIZ = AQUI.parent                                 # pasta que contém tp2_codec/


def _procurar(nome):
    '''Procura `nome` em tp2_codec/, na pasta que o contém e na pasta acima.'''
    for pasta in (AQUI, RAIZ, RAIZ.parent):
        if (pasta / nome).exists():
            return pasta / nome
    return AQUI / nome          # não existe: o erro aparece quando for usado


PASTA_DATASET = _procurar('Dataset')
LISTA_DESENVOLVIMENTO = _procurar('desenvolvimento.txt')
LISTA_TESTE = _procurar('teste.txt')

# Pipeline usada por omissão no encode/decode (a API). Mudem para o número da
# pipeline vencedora DEPOIS de a escolherem na metade de desenvolvimento.
PIPELINE_FINAL = 4

BITS_AMOSTRA = 12   # resolução das amostras (formato 212)
