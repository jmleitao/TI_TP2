"""
Correlação de Pearson entre as derivações 0 e 1 (conjunto de desenvolvimento):
agrupada (todos os registos juntos) vs. por registo, e ganho de entropia por registo.
Uso (a partir da pasta Code/):  python correlacao_por_registo.py
"""
from pathlib import Path
import numpy as np
from Old.Code.main import ler_registo

def H(x):
    _, c = np.unique(x, return_counts=True)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())

base = Path(__file__).resolve().parent
nomes = (base / "desenvolvimento.txt").read_text().split()
regs = [tuple(d.astype(np.int64) for d in ler_registo(base.parent / "Dataset" / f"{n}.dat")) for n in nomes]

for ordem in (1, 2):
    e0s = [np.diff(r[0], n=ordem) for r in regs]
    e1s = [np.diff(r[1], n=ordem) for r in regs]
    agrup = np.corrcoef(np.concatenate(e0s), np.concatenate(e1s))[0, 1]
    rs = np.array([np.corrcoef(a, b)[0, 1] for a, b in zip(e0s, e1s)])
    ganhos = []
    for a, b in zip(e0s, e1s):
        k = (a * b).sum() / max((a * a).sum(), 1)
        ganhos.append(H(b) - H(b - np.round(k * a).astype(np.int64)))
    ganhos = np.array(ganhos)
    print(f"Ordem {ordem}: r agrupado={agrup:.3f} | por registo: mediana={np.median(rs):.3f}, "
          f"min={rs.min():.2f}, max={rs.max():.2f}, |r|>0,3 em {(np.abs(rs) > 0.3).sum()}/{len(rs)} registos | "
          f"ganho de entropia por registo: média={ganhos.mean():.4f}, máx={ganhos.max():.3f} bits")
