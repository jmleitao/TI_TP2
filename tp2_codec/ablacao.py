'''Estudo de ablação da pipeline vencedora (ponto 9 do enunciado).

Parte da P4 completa e tira/troca UMA etapa de cada vez, medindo nos MESMOS
registos, com o overhead incluído (o CR é calculado sobre o ficheiro comprimido
inteiro). Cada variante é comparada com a P4 completa por um teste emparelhado
(t se as diferenças forem normais, Wilcoxon senão), com correção de Bonferroni.

Variantes (cada uma muda só uma coisa em relação à completa):
  V0  completa            adaptativo por bloco (tb=32, ordens 0-2) + aritmético (8 ctx)
  V1  sem adaptação       predição fixa de ordem 2
  V2  sem predição        ordem 0 (codifica as próprias amostras)
  V3  predição de ordem 1
  V4  sem contexto        aritmético com 1 só contexto
  V5  sem aritmético      Golomb-Rice no lugar do aritmético
  V6  com ordens 3 e 4    adaptativo com ordens 0 a 4

Para cada variante mostra também o OVERHEAD: bytes de cabeçalho (id, n, tamanhos),
de informação lateral (ordens por bloco) e de corpo (dados codificados), e o CR
que teria se esse overhead fosse zero.

Uso:
    python ablacao.py                       # desenvolvimento (recomendado)
    python ablacao.py --conjunto teste      # só no fim, se quiserem repetir no teste
Escreve ablacao_<conjunto>.csv (uma linha por variante e registo).
'''
import argparse
import csv
import os
import statistics as st
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from coders.aritmetico import AritmeticoAdaptativo
from coders.golomb_rice import GolombRice
from common import dat_para_derivacoes, derivacoes_para_dat, desempacotar, tamanho_via_ficheiro
from config import LISTA_DESENVOLVIMENTO, LISTA_TESTE, PASTA_DATASET, resultado
from estatistica import comparar_par
from pipelines import Pipeline
from predictors import PreditorAdaptativoBloco, PreditorFixo

VARIANTES = {
    'V0': ('completa (P4)', lambda: Pipeline(4, PreditorAdaptativoBloco(32, (0, 1, 2)), AritmeticoAdaptativo(8, 8))),
    'V1': ('sem adaptação (ordem 2 fixa)', lambda: Pipeline(4, PreditorFixo(2), AritmeticoAdaptativo(8, 8))),
    'V2': ('sem predição (ordem 0)', lambda: Pipeline(4, PreditorFixo(0), AritmeticoAdaptativo(8, 8))),
    'V3': ('predição de ordem 1', lambda: Pipeline(4, PreditorFixo(1), AritmeticoAdaptativo(8, 8))),
    'V4': ('sem contexto (1 contexto)', lambda: Pipeline(4, PreditorAdaptativoBloco(32, (0, 1, 2)), AritmeticoAdaptativo(1, 8))),
    'V5': ('sem aritmético (Golomb-Rice)', lambda: Pipeline(4, PreditorAdaptativoBloco(32, (0, 1, 2)), GolombRice())),
    'V6': ('com ordens 3 e 4', lambda: Pipeline(4, PreditorAdaptativoBloco(32, (0, 1, 2, 3, 4)), AritmeticoAdaptativo(8, 8))),
}


# Todas as variantes da ablação para um registo: tamanho do ficheiro e decomposição em cabeçalho, informação lateral e corpo.
def _medir(args):
    '''Todas as variantes para um registo.'''
    caminho, verificar = args
    dados = Path(caminho).read_bytes()
    d0, d1 = dat_para_derivacoes(dados)
    out = {}
    for chave, (_, construir) in VARIANTES.items():
        p = construir()
        comprimido = p.codificar(d0, d1)
        if verificar:
            r0, r1 = p.descodificar(comprimido)
            assert derivacoes_para_dat(r0, r1) == dados, chave
        _, _, laterais, corpos = desempacotar(comprimido)
        lateral, corpo = sum(map(len, laterais)), sum(map(len, corpos))
        n_comp = tamanho_via_ficheiro(comprimido)      # tamanho do ficheiro .cmp em disco
        out[chave] = (os.path.getsize(caminho), n_comp, n_comp - lateral - corpo,
                      lateral, corpo)
    return out


# Corre a ablação, imprime a tabela com o overhead e os testes estatísticos, e escreve o CSV.
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--conjunto', choices=['desenvolvimento', 'teste'], default='desenvolvimento')
    ap.add_argument('--dataset', default=PASTA_DATASET)
    ap.add_argument('--registos', type=int, default=None)
    ap.add_argument('--processos', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()

    lista = LISTA_DESENVOLVIMENTO if a.conjunto == 'desenvolvimento' else LISTA_TESTE
    nomes = Path(lista).read_text().split()[:a.registos]
    caminhos = [(str(Path(a.dataset) / (n + '.dat')), i < 5) for i, n in enumerate(nomes)]
    print(f'{len(nomes)} registos ({a.conjunto}) | {a.processos} processos | '
          f'{len(VARIANTES)} variantes (ida e volta verificada nos 5 primeiros)')
    with Pool(a.processos) as pool:
        por_registo = pool.map(_medir, caminhos)

    cr = {v: np.array([r[v][0] / r[v][1] for r in por_registo]) for v in VARIANTES}
    n_comp = len(VARIANTES) - 1
    print(f'\n{"":<4}{"variante":<32}{"CR":>7}{"ΔCR":>8}{"Δ%":>7}{"p (Bonf.)":>11}{"teste":>10}'
          f'{"efeito":>9}{"cabeç.":>8}{"lateral":>8}{"corpo":>8}{"CR s/ovh":>10}')
    linhas = []
    for v, (desc, _) in VARIANTES.items():
        m = lambda i: st.mean(r[v][i] for r in por_registo)
        cr_sem_ovh = st.mean(r[v][0] / r[v][4] for r in por_registo)
        if v == 'V0':
            extra = f'{"-":>11}{"-":>10}{"-":>9}'
            d = 0.0
        else:
            t = comparar_par(cr['V0'], cr[v])        # dif = completa - variante
            d = -t['dif_media']
            p = min(1.0, t['p'] * n_comp)
            extra = f'{p:>11.2g}{t["teste"][:9]:>10}{t["efeito"]:>+9.2f}'
        print(f'{v:<4}{desc:<32}{cr[v].mean():>7.3f}{d:>+8.3f}{100 * d / cr["V0"].mean():>+7.1f}'
              f'{extra}{m(2):>8.1f}{m(3):>8.1f}{m(4):>8.0f}{cr_sem_ovh:>10.3f}')
        for nome, r in zip(nomes, por_registo):
            linhas.append({'variante': v, 'descricao': desc, 'registo': nome,
                           'bytes_orig': r[v][0], 'bytes_comp': r[v][1], 'cabecalho': r[v][2],
                           'lateral': r[v][3], 'corpo': r[v][4], 'cr': r[v][0] / r[v][1]})
    print('\nΔCR = CR(variante) - CR(completa): negativo = a variante é pior, logo a etapa '
          'retirada/trocada ajudava.\nEfeito (d de Cohen no teste t, r bisserial no Wilcoxon), '
          'calculado como completa - variante: positivo = a completa é melhor.\n'
          'cabeç./lateral/corpo = bytes por registo (média); CR s/ovh = CR sem cabeçalho nem '
          'informação lateral.')
    saida = resultado(f'ablacao_{a.conjunto}.csv')
    with open(saida, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f'CSV escrito em {saida}')


if __name__ == '__main__':
    main()
