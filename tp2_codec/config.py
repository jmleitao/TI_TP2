'''Caminhos e constantes partilhadas. Ajustem aqui se a vossa pasta for diferente.

Estrutura de vocês (a procura também aceita as listas e o Dataset/ na pasta
que contém o tp2_codec/ ou na pasta acima):
    <repo>/Dataset/*.dat, *.hea                      (os 168 registos)
    <repo>/tp2_codec/divisao.py, desenvolvimento.txt, teste.txt, config.py ...
'''
from pathlib import Path

AQUI = Path(__file__).resolve().parent             # esta pasta (tp2_codec/)
RAIZ = AQUI.parent                                 # pasta que contém tp2_codec/


# Procura um ficheiro ou pasta em tp2_codec/, na pasta que a contém e na pasta acima.
def _procurar(nome):
    '''Procura `nome` em tp2_codec/, na pasta que o contém e na pasta acima.'''
    for pasta in (AQUI, RAIZ, RAIZ.parent):
        if (pasta / nome).exists():
            return pasta / nome
    return AQUI / nome          # não existe: o erro aparece quando for usado


# Pasta onde os scripts escrevem os CSV (e as figuras) e de onde os voltam a ler.
# Fica separada do código para o zip de entrega ficar limpo.
PASTA_RESULTADOS = AQUI / 'resultados'


# Caminho de um ficheiro em resultados/ (cria a pasta se for preciso), para escrever CSV e figuras.
def resultado(nome):
    '''Caminho de um ficheiro de resultados; cria a pasta se ainda não existir.'''
    PASTA_RESULTADOS.mkdir(exist_ok=True)
    return PASTA_RESULTADOS / nome


# Para ler: devolve o caminho se existir, senão procura o mesmo nome em resultados/.
def localizar(caminho):
    '''Para ler: aceita um caminho que exista, senão procura o nome em resultados/.'''
    c = Path(caminho)
    if c.exists():
        return c
    return PASTA_RESULTADOS / c.name


PASTA_DATASET = _procurar('Dataset')
LISTA_DESENVOLVIMENTO = _procurar('desenvolvimento.txt')
LISTA_TESTE = _procurar('teste.txt')

# Pipeline usada por omissão no encode/decode (a API). Mudem para o número da
# pipeline vencedora DEPOIS de a escolherem na metade de desenvolvimento.
PIPELINE_FINAL = 4

BITS_AMOSTRA = 12   # resolução das amostras (formato 212)
