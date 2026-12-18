'''Afinação de parâmetros — SÓ com os registos de DESENVOLVIMENTO.

Procura por etapas (em vez de uma grelha completa, que demoraria muito):
  P4:  etapa A = codificador aritmético (n_contextos x incremento)
       etapa B = preditor adaptativo (tamanho_bloco x ordens), com o melhor da A
  P3:  etapa A = janela RESET do Golomb-Rice
       etapa B = preditor adaptativo, com o melhor da A

Mede só o tamanho comprimido (sem tempos, sem descodificar), por isso é rápido;
no fim verifica a ida e volta com a melhor configuração.

Para cada combinação mostra o CR médio em todo o desenvolvimento e em cada uma
das duas metades (aleatórias, fixas). Se a melhor combinação for a mesma nas
duas metades, a escolha é estável (não é sobreajuste a uns poucos registos).

Uso:
    python afinacao.py --alvo p4                 # P4 (a vencedora)
    # 2.ª ronda, à volta dos melhores valores da 1.ª:
    python afinacao.py --alvo p4 --nc 8 --inc 8 --tb 64 --ord 0,1,2 \\
        --lista-tb 16,32,48,64 --lista-inc 2,4,6,8 --lista-nc 6,8,10
    python afinacao.py --alvo p3
    python afinacao.py --alvo p4 --rapido        # grelha pequena, para testar
Escreve afinacao_p4.csv / afinacao_p3.csv.
Depois ponham os melhores valores por omissão nos construtores
(AritmeticoAdaptativo, PreditorAdaptativoBloco, RESET em golomb_rice.py).
'''
import argparse
import csv
import os
import random
import statistics as st
from multiprocessing import Pool
from pathlib import Path

import coders.golomb_rice as golomb
from coders.aritmetico import AritmeticoAdaptativo
from coders.golomb_rice import GolombRice
from common import dat_para_derivacoes, derivacoes_para_dat, tamanho_via_ficheiro
from config import LISTA_DESENVOLVIMENTO, PASTA_DATASET, resultado
from pipelines import Pipeline
from predictors import PreditorAdaptativoBloco


# Constrói a pipeline P3 ou P4 com os parâmetros da configuração.
def _construir(cfg):
    golomb.RESET = cfg['reset']
    pred = PreditorAdaptativoBloco(cfg['tb'], cfg['ordens'])
    if cfg['alvo'] == 'p4':
        return Pipeline(4, pred, AritmeticoAdaptativo(cfg['nc'], cfg['inc']))
    return Pipeline(3, pred, GolombRice())


# Tamanhos (original, comprimido) de um registo, em ficheiros, com a configuração dada.
def _tamanho(args):
    caminho, cfg = args
    dados = Path(caminho).read_bytes()
    d0, d1 = dat_para_derivacoes(dados)
    return os.path.getsize(caminho), tamanho_via_ficheiro(_construir(cfg).codificar(d0, d1))


# Confirma que a ida e volta é exata para um registo com a configuração dada.
def _verificar(args):
    caminho, cfg = args
    dados = Path(caminho).read_bytes()
    d0, d1 = dat_para_derivacoes(dados)
    p = _construir(cfg)
    r0, r1 = p.descodificar(p.codificar(d0, d1))
    return derivacoes_para_dat(r0, r1) == dados


# CR médio de uma configuração em todos os registos e em cada metade aleatória.
def avaliar_cfg(pool, caminhos, cfg, metades):
    t = pool.map(_tamanho, [(c, cfg) for c in caminhos])
    cr = [o / c for o, c in t]
    return {'cr': st.mean(cr),
            'cr_A': st.mean(cr[i] for i in metades[0]),
            'cr_B': st.mean(cr[i] for i in metades[1])}


# Testa uma grelha de configurações, imprime a tabela e regista as linhas para o CSV.
def varrer(pool, caminhos, metades, base, grelha, nomes, linhas, titulo):
    '''grelha: lista de dicts com as chaves a alterar sobre `base`.'''
    print(f'\n--- {titulo} ---')
    print(f'{"  ".join(f"{n:>10}" for n in nomes)}  {"CR":>8}{"CR meia A":>11}{"CR meia B":>11}')
    resultados = []
    for alt in grelha:
        cfg = {**base, **alt}
        r = avaliar_cfg(pool, caminhos, cfg, metades)
        resultados.append((cfg, r))
        linhas.append({**{k: str(v) for k, v in cfg.items()}, **r, 'etapa': titulo})
        vals = '  '.join(f'{str(alt[n]):>10}' for n in nomes)
        print(f'{vals}  {r["cr"]:>8.4f}{r["cr_A"]:>11.4f}{r["cr_B"]:>11.4f}', flush=True)
    melhor = max(resultados, key=lambda x: x[1]['cr'])
    melhor_A = max(resultados, key=lambda x: x[1]['cr_A'])
    melhor_B = max(resultados, key=lambda x: x[1]['cr_B'])
    estavel = melhor[0] == melhor_A[0] == melhor_B[0]
    print(f'Melhor: {" ".join(f"{n}={melhor[0][n]}" for n in nomes)}  (CR {melhor[1]["cr"]:.4f})'
          f' | estável nas duas metades: {"sim" if estavel else "NÃO (diferenças pequenas?)"}')
    return melhor[0]


# Corre a afinação por etapas (codificador e depois preditor) e escreve o CSV.
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--alvo', choices=['p3', 'p4'], default='p4')
    ap.add_argument('--dataset', default=PASTA_DATASET)
    ap.add_argument('--rapido', action='store_true', help='grelha pequena (teste)')
    ap.add_argument('--registos', type=int, default=None, help='usar só os N primeiros')
    ap.add_argument('--processos', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    # segunda ronda: ponto de partida e listas de valores a varrer
    ap.add_argument('--nc', type=int, default=8)
    ap.add_argument('--inc', type=int, default=24)
    ap.add_argument('--tb', type=int, default=256)
    ap.add_argument('--ord', default='0,1,2,3,4', help='ordens base, ex.: 0,1,2')
    ap.add_argument('--reset', type=int, default=32)
    ap.add_argument('--lista-nc', default=None, help='ex.: 6,8,10')
    ap.add_argument('--lista-inc', default=None, help='ex.: 2,4,8')
    ap.add_argument('--lista-tb', default=None, help='ex.: 16,32,64')
    ap.add_argument('--lista-reset', default=None, help='ex.: 8,16,32')
    a = ap.parse_args()
    lista = lambda txt, omissao: [int(v) for v in txt.split(',')] if txt else omissao

    nomes = Path(LISTA_DESENVOLVIMENTO).read_text().split()[:a.registos]
    caminhos = [str(Path(a.dataset) / (n + '.dat')) for n in nomes]
    idx = list(range(len(caminhos)))
    random.Random(0).shuffle(idx)
    metades = (idx[:len(idx) // 2], idx[len(idx) // 2:])
    print(f'{len(caminhos)} registos de desenvolvimento | {a.processos} processos | alvo {a.alvo}')

    base = {'alvo': a.alvo, 'tb': a.tb, 'ordens': tuple(int(v) for v in a.ord.split(',')),
            'nc': a.nc, 'inc': a.inc, 'reset': a.reset}
    linhas = []
    with Pool(a.processos) as pool:
        if a.alvo == 'p4':
            ncs = lista(a.lista_nc, [1, 8] if a.rapido else [1, 4, 8, 12, 16])
            incs = lista(a.lista_inc, [16, 32] if a.rapido else [8, 16, 24, 32, 64])
            base.update(varrer(pool, caminhos, metades, base,
                               [{'nc': n, 'inc': i} for n in ncs for i in incs],
                               ['nc', 'inc'], linhas, 'A: aritmético'))
        else:
            resets = lista(a.lista_reset, [16, 64] if a.rapido else [16, 32, 64, 128, 256])
            base.update(varrer(pool, caminhos, metades, base,
                               [{'reset': r} for r in resets], ['reset'], linhas,
                               'A: Golomb-Rice (RESET)'))
        tbs = lista(a.lista_tb, [128, 256] if a.rapido else [64, 128, 256, 512, 1024])
        ords = [(0, 1, 2), (0, 1, 2, 3, 4)]
        base.update(varrer(pool, caminhos, metades, base,
                           [{'tb': t, 'ordens': o} for t in tbs for o in ords],
                           ['tb', 'ordens'], linhas, 'B: preditor adaptativo'))
        ok = all(pool.map(_verificar, [(c, base) for c in caminhos]))

    print('\n=== Configuração final (ida e volta verificada em todos os registos:',
          'OK)' if ok else 'FALHOU!) ===')
    chaves = ['nc', 'inc', 'tb', 'ordens'] if a.alvo == 'p4' else ['reset', 'tb', 'ordens']
    print('  ' + ', '.join(f'{k}={base[k]}' for k in chaves))
    saida = resultado(f'afinacao_{a.alvo}.csv')
    campos = ['etapa', 'alvo', 'tb', 'ordens', 'nc', 'inc', 'reset', 'cr', 'cr_A', 'cr_B']
    with open(saida, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    print(f'CSV escrito em {saida}')


if __name__ == '__main__':
    main()
