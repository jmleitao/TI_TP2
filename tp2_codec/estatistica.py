'''Significância estatística (ponto 8 do enunciado) seguindo du Prel et al. 2010.

Dados EMPARELHADOS: cada registo é medido com todas as pipelines. Fluxo:
  1. diferenças de CR registo a registo entre duas pipelines;
  2. teste de normalidade das diferenças (Shapiro-Wilk + Q-Q plot);
  3. se normais -> teste t emparelhado; senão -> Wilcoxon (sinais e postos);
  4. mais de duas pipelines: Friedman global + comparações par a par com
     correção de Bonferroni;
  5. reportar também o tamanho do efeito, não só o p-valor.

Uso:  python estatistica.py resultados_desenvolvimento.csv
O que falta (Pessoa 1): gráficos Q-Q/boxplots, e o mesmo para a ablação.
'''
import csv
import itertools
import sys
from collections import defaultdict

import numpy as np
from scipy import stats


# Lê o CSV de avaliação e devolve {pipeline: {registo: CR}}.
def ler_cr(caminho_csv):
    '''-> {pipeline: {registo: cr}}'''
    cr = defaultdict(dict)
    from config import localizar
    with open(localizar(caminho_csv)) as f:
        for l in csv.DictReader(f):
            cr[int(l['pipeline'])][l['registo']] = float(l['cr'])
    return cr


# Compara dois conjuntos de CR emparelhados: Shapiro-Wilk nas diferenças e depois t emparelhado ou Wilcoxon, com tamanho do efeito.
def comparar_par(a, b, alfa=0.05):
    '''a, b: CR das duas pipelines nos MESMOS registos (mesma ordem).'''
    d = np.asarray(a) - np.asarray(b)
    # Shapiro-Wilk perde sentido com n muito grande; aqui n = nº de registos
    p_norm = stats.shapiro(d).pvalue if len(d) >= 3 and np.ptp(d) > 0 else 0.0
    normal = p_norm > alfa
    if normal:
        teste = 't emparelhado'
        p = stats.ttest_rel(a, b).pvalue
        efeito = d.mean() / d.std(ddof=1)                       # d de Cohen (dz)
        tipo_efeito = "d de Cohen"
    else:
        teste = 'Wilcoxon'
        p = stats.wilcoxon(a, b).pvalue if np.any(d != 0) else 1.0
        # correlação bisserial por postos
        postos = stats.rankdata(np.abs(d[d != 0]))
        w_pos, w_neg = postos[d[d != 0] > 0].sum(), postos[d[d != 0] < 0].sum()
        efeito = (w_pos - w_neg) / (w_pos + w_neg) if (w_pos + w_neg) else 0.0
        tipo_efeito = 'r bisserial'
    return {'dif_media': d.mean(), 'p_normalidade': p_norm, 'normal': normal,
            'teste': teste, 'p': p, 'efeito': efeito, 'tipo_efeito': tipo_efeito}


# Teste de Friedman global e comparações par a par com correção de Bonferroni.
def comparar_todas(cr, alfa=0.05):
    ids = sorted(cr)
    registos = sorted(set.intersection(*[set(cr[i]) for i in ids]))
    mat = np.array([[cr[i][r] for r in registos] for i in ids])   # pipelines x registos
    print(f'{len(registos)} registos, pipelines {ids}')
    for i, linha in zip(ids, mat):
        print(f'  P{i}: CR média = {linha.mean():.3f}  (dp {linha.std(ddof=1):.3f})')
    if len(ids) > 2:
        f = stats.friedmanchisquare(*mat)
        print(f'Friedman: chi2 = {f.statistic:.2f}, p = {f.pvalue:.3g}')
    pares = list(itertools.combinations(range(len(ids)), 2))
    for a, b in pares:
        r = comparar_par(mat[a], mat[b], alfa)
        p_corr = min(1.0, r['p'] * len(pares))                    # Bonferroni
        print(f'  P{ids[a]} vs P{ids[b]}: dif = {r["dif_media"]:+.4f} | '
              f'normalidade p = {r["p_normalidade"]:.3g} -> {r["teste"]} | '
              f'p = {r["p"]:.3g} (Bonferroni {p_corr:.3g}) | '
              f'{r["tipo_efeito"]} = {r["efeito"]:+.2f}')


if __name__ == '__main__':
    comparar_todas(ler_cr(sys.argv[1]))
