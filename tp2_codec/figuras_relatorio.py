'''Figuras do relatório (IEEE, 2 colunas). Lê os CSV já gerados e escreve PNG.

Uso (na pasta tp2_codec, depois de correrem avaliacao.py, ablacao.py, ...):
    python figuras_relatorio.py
Entradas (as que não existirem são saltadas):
    resultados/resultados_desenvolvimento.csv   (avaliacao.py)   -> fig_cr_boxplot, fig_cr_custo, fig_qq
    resultados_teste.csv             (avaliacao.py)   -> ponto "P4 teste" em fig_cr_custo
    ablacao_desenvolvimento.csv      (ablacao.py)     -> fig_ablacao
    afinacao_p4.csv                  (afinacao.py)    -> fig_afinacao_tb
Saída: pasta resultados/figuras/  (coluna simples ~8,6 cm; largura total ~17,8 cm)

Escolhas de design: 1 cor por pipeline (paleta validada para daltonismo), sempre
com marcador/padrão próprio e nome escrito junto da marca, para se perceber
também em impressão a preto e branco. Sem eixo duplo; grelha discreta.
'''
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
from scipy import stats

from config import PASTA_RESULTADOS

CM = 1 / 2.54
COL, LARG = 8.6 * CM, 17.8 * CM             # coluna simples / largura total IEEE
COR = {1: '#257de0', 2: '#f47230', 3: '#00b894', 4: '#f2a600'}      # slots 1-4
COR_TEXTO, COR_GRELHA = '#222222', '#dddddd'
MARC = {1: 'o', 2: 's', 3: '^', 4: 'D'}
PADRAO = {1: '', 2: '///', 3: '\\\\\\', 4: '...'}

plt.rcParams.update({
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif'],
    'font.size': 7, 'axes.labelsize': 7, 'axes.titlesize': 7.5,
    'xtick.labelsize': 6.5, 'ytick.labelsize': 6.5, 'legend.fontsize': 6.5,
    'axes.edgecolor': '#555555', 'axes.linewidth': 0.6, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.grid': True, 'grid.color': COR_GRELHA,
    'grid.linewidth': 0.5, 'axes.axisbelow': True, 'text.color': COR_TEXTO,
    'axes.labelcolor': COR_TEXTO, 'xtick.color': COR_TEXTO, 'ytick.color': COR_TEXTO,
    'figure.dpi': 150, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.02,
})

virgula = FuncFormatter(lambda v, _: f'{v:g}'.replace('.', ','))


# Formata um número com vírgula decimal.
def num(v, casas=1):
    return f'{v:.{casas}f}'.replace('.', ',')


# Lê um CSV como lista de dicionários.
def ler(caminho):
    with open(caminho) as f:
        return list(csv.DictReader(f))


# Guarda a figura em PNG na pasta e fecha-a.
def guardar(fig, pasta, nome):
    for ext in ('png',):
        fig.savefig(Path(pasta) / f'{nome}.{ext}')
    plt.close(fig)
    print(f'  {nome}.png')


# Agrupa os CR e os tempos de codificação por pipeline.
def dados_pipelines(linhas):
    cr, enc = defaultdict(dict), defaultdict(list)
    for l in linhas:
        p = int(l['pipeline'])
        cr[p][l['registo']] = float(l['cr'])
        enc[p].append(float(l['t_enc_us_amostra']))
    return cr, enc


# ------------------------------------------------------------------ figuras
# Figura: distribuição do CR por pipeline (caixas).
def fig_cr_boxplot(cr, pasta):
    ids = sorted(cr)
    fig, ax = plt.subplots(figsize=(COL, 2.1))
    caixas = ax.boxplot([list(cr[p].values()) for p in ids], positions=range(len(ids)),
                        widths=0.55, patch_artist=True, showmeans=True, showfliers=True,
                        medianprops={'color': COR_TEXTO, 'linewidth': 0.9},
                        whiskerprops={'linewidth': 0.6}, capprops={'linewidth': 0.6},
                        flierprops={'markersize': 2, 'markeredgewidth': 0.4},
                        meanprops={'marker': 'x', 'markeredgecolor': COR_TEXTO,
                                   'markersize': 3.5, 'markeredgewidth': 0.7})
    for p, caixa in zip(ids, caixas['boxes']):
        caixa.set(facecolor=COR[p], alpha=0.85, edgecolor='#444444', linewidth=0.6,
                  hatch=PADRAO[p])
    ax.set_xticks(range(len(ids)), [f'P{p}' for p in ids])
    ax.set_ylabel('Taxa de compressão (CR)')
    ax.yaxis.set_major_formatter(virgula)
    ax.grid(axis='x', visible=False)
    ax.text(0.99, 0.02, '× média   — mediana', transform=ax.transAxes, ha='right',
            va='bottom', fontsize=6, color='#555555')
    guardar(fig, pasta, 'fig_cr_boxplot')


# Figura: CR em função do tempo de codificação, com o ponto da P4 no teste.
def fig_cr_custo(cr, enc, pasta, cr_teste=None, enc_teste=None):
    fig, ax = plt.subplots(figsize=(COL, 2.2))
    # (deslocamento em pontos, alinhamento) do rótulo de cada pipeline
    pos = {1: ((-6, -1), 'right'), 2: ((6, 1), 'left'), 3: ((6, -1), 'left'),
           4: ((0, 8), 'center')}
    for p in sorted(cr):
        x, y = np.mean(enc[p]), np.mean(list(cr[p].values()))
        ax.scatter(x, y, s=22, marker=MARC[p], color=COR[p], edgecolor='#333333',
                   linewidth=0.5, zorder=3)
        (dx, dy), ha = pos.get(p, ((6, 1), 'left'))
        ax.annotate(f'P{p}', (x, y), xytext=(dx, dy), textcoords='offset points',
                    ha=ha, va='center', fontsize=7)
    if cr_teste and 4 in cr_teste:
        x, y = np.mean(enc_teste[4]), np.mean(list(cr_teste[4].values()))
        ax.scatter(x, y, s=26, marker='D', facecolor='white', edgecolor=COR[4],
                   linewidth=1.1, zorder=4)
        ax.annotate('P4 (teste)', (x, y), xytext=(0, -10), textcoords='offset points',
                    ha='center', va='center', fontsize=6.5)
    todos = [np.mean(v) for v in enc.values()]
    ax.set_xscale('log')
    marcas = [t for t in (0.5, 1, 2, 3, 5, 10, 20, 30, 50, 100)
              if min(todos) / 2 <= t <= max(todos) * 2]
    ax.set_xticks(marcas, [str(t).replace('.', ',') for t in marcas])
    ax.minorticks_off()
    ax.set_xlabel('Tempo de codificação (µs por amostra, escala logarítmica)')
    ax.set_ylabel('Taxa de compressão (CR)')
    ax.yaxis.set_major_formatter(virgula)
    ax.margins(x=0.18, y=0.12)
    guardar(fig, pasta, 'fig_cr_custo')


# Figura: perda de CR de cada variante da ablação face à P4 completa.
def fig_ablacao(linhas, pasta, corte=12.0):
    cr = defaultdict(list)
    desc = {}
    for l in linhas:
        cr[l['variante']].append(float(l['cr']))
        desc[l['variante']] = l['descricao']
    base = np.mean(cr['V0'])
    vars_ = [(v, 100 * (np.mean(c) - base) / base) for v, c in cr.items() if v != 'V0']
    vars_.sort(key=lambda t: t[1])                 # mais negativo primeiro
    vars_ = vars_[::-1]                            # maior perda em baixo
    fig, ax = plt.subplots(figsize=(COL, 2.35))
    menor = min(0.0, min(-d for _, d in vars_))          # variante melhor que a completa
    for i, (v, d) in enumerate(vars_):
        perda = -d                                 # positivo = a variante é pior
        larg = max(min(perda, corte), menor)
        ax.barh(i, larg, height=0.55, color=COR[1], edgecolor='#1757ac', linewidth=0.5)
        txt = f'−{num(abs(perda))} %' if perda > 0 else f'+{num(abs(perda))} %'
        if perda > corte:
            ax.text(larg - 0.2, i, txt + ' »', va='center', ha='right', fontsize=6.5,
                    color='white', fontweight='bold')
        elif larg >= 0:
            ax.text(larg + 0.2, i, txt, va='center', ha='left', fontsize=6.5)
        else:
            ax.text(larg - 0.2, i, txt, va='center', ha='right', fontsize=6.5)
    ax.set_yticks(range(len(vars_)), [desc[v] for v, _ in vars_])
    ax.set_xlim(menor - (4 if menor < 0 else 0), corte + 1)
    ax.axvline(0, color='#555555', linewidth=0.7)
    ax.set_xlabel('Perda de CR face à P4 completa (%)')
    ax.xaxis.set_major_formatter(virgula)
    ax.grid(axis='y', visible=False)
    guardar(fig, pasta, 'fig_ablacao')


# Figura: gráficos Q-Q das diferenças de CR entre pipelines, com o p do Shapiro-Wilk.
def fig_qq(cr, pasta):
    ids = sorted(cr)
    pares = [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:]]
    regs = sorted(set.intersection(*[set(cr[p]) for p in ids]))
    cols = 3
    fig, eixos = plt.subplots((len(pares) + cols - 1) // cols, cols,
                              figsize=(LARG, 1.9 * ((len(pares) + cols - 1) // cols)))
    for ax, (a, b) in zip(eixos.flat, pares):
        d = np.array([cr[a][r] - cr[b][r] for r in regs])
        (tq, tv), (m, c, _) = stats.probplot(d, dist='norm')
        ax.scatter(tq, tv, s=5, color=COR[1], edgecolor='none')
        ax.plot(tq, m * tq + c, color='#555555', linewidth=0.7)
        p = stats.shapiro(d).pvalue
        ax.set_title(f'P{a} − P{b}   (Shapiro-Wilk p = {p:.2g})'.replace('.', ','))
        ax.set_xlabel('Quantis teóricos (normal)')
        ax.set_ylabel('Diferença de CR')
        ax.xaxis.set_major_formatter(virgula)
        ax.yaxis.set_major_formatter(virgula)
    for ax in list(eixos.flat)[len(pares):]:
        ax.axis('off')
    fig.tight_layout(w_pad=1.2, h_pad=1.0)
    guardar(fig, pasta, 'fig_qq')


# Figura: CR em função do tamanho do bloco do preditor.
def fig_afinacao_tb(linhas, pasta):
    series = defaultdict(dict)
    for l in linhas:
        if l['etapa'].startswith('B'):
            series[l['ordens']][int(l['tb'])] = float(l['cr'])
    if not series:
        return
    fig, ax = plt.subplots(figsize=(COL, 2.1))
    estilo = {'(0, 1, 2)': (1, 'ordens 0–2'), '(0, 1, 2, 3, 4)': (2, 'ordens 0–4')}
    for chave, pts in series.items():
        slot, nome = estilo.get(chave, (3, chave))
        xs = sorted(pts)
        ys = [pts[x] for x in xs]
        ax.plot(xs, ys, marker=MARC[slot], color=COR[slot], linewidth=1.2, markersize=3.5,
                markeredgecolor='#333333', markeredgewidth=0.4)
        ax.annotate(nome, (xs[-1], ys[-1]), xytext=(4, 0), textcoords='offset points',
                    va='center', fontsize=6.5)
    ax.set_xscale('log', base=2)
    ax.set_xticks(sorted({x for pts in series.values() for x in pts}),
                  [str(x) for x in sorted({x for pts in series.values() for x in pts})])
    ax.set_xlabel('Tamanho do bloco do preditor (amostras)')
    ax.set_ylabel('CR médio (desenvolvimento)')
    ax.yaxis.set_major_formatter(virgula)
    ax.margins(x=0.25)
    guardar(fig, pasta, 'fig_afinacao_tb')


# Lê os CSV e gera as figuras do relatório.
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--dev', default=str(PASTA_RESULTADOS / 'resultados_desenvolvimento.csv'))
    ap.add_argument('--teste', default=str(PASTA_RESULTADOS / 'resultados_teste.csv'))
    ap.add_argument('--ablacao', default=str(PASTA_RESULTADOS / 'ablacao_desenvolvimento.csv'))
    ap.add_argument('--afinacao', default=str(PASTA_RESULTADOS / 'afinacao_p4.csv'))
    ap.add_argument('--saida', default=str(PASTA_RESULTADOS / 'figuras'))
    a = ap.parse_args()
    Path(a.saida).mkdir(parents=True, exist_ok=True)
    print('Figuras:')
    if Path(a.dev).exists():
        cr, enc = dados_pipelines(ler(a.dev))
        cr_t = enc_t = None
        if Path(a.teste).exists():
            cr_t, enc_t = dados_pipelines(ler(a.teste))
        fig_cr_boxplot(cr, a.saida)
        fig_cr_custo(cr, enc, a.saida, cr_t, enc_t)
        if len(cr) > 1:
            fig_qq(cr, a.saida)
    else:
        print(f'  (falta {a.dev})')
    if Path(a.ablacao).exists():
        fig_ablacao(ler(a.ablacao), a.saida)
    else:
        print(f'  (falta {a.ablacao})')
    if Path(a.afinacao).exists():
        fig_afinacao_tb(ler(a.afinacao), a.saida)


if __name__ == '__main__':
    main()
