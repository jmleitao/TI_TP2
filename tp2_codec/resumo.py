'''Resumo do CSV de avaliacao.py: CR, tempos (µs/amostra) e memória por pipeline.

Uso:  python resumo.py resultados_desenvolvimento.csv
'''
import csv
import statistics as st
import sys
from collections import defaultdict

linhas = defaultdict(list)
from config import localizar
with open(localizar(sys.argv[1])) as f:
    for l in csv.DictReader(f):
        linhas[int(l['pipeline'])].append(l)

print(f'{"pipe":<5}{"CR média":>10}{"CR global":>11}{"B/registo":>11}'
      f'{"enc µs/am":>11}{"dec µs/am":>11}{"mem KB":>9}')
for p in sorted(linhas):
    l = linhas[p]
    orig = sum(float(x['bytes_orig']) for x in l)
    comp = sum(float(x['bytes_comp']) for x in l)
    print(f'P{p:<4}{st.mean(float(x["cr"]) for x in l):>10.3f}{orig / comp:>11.3f}'
          f'{comp / len(l):>11.0f}'
          f'{st.mean(float(x["t_enc_us_amostra"]) for x in l):>11.2f}'
          f'{st.mean(float(x["t_dec_us_amostra"]) for x in l):>11.2f}'
          f'{st.mean(float(x["mem_pico_kb"]) for x in l):>9.0f}')
print(f'\n{len(linhas[min(linhas)])} registos. CR média = média dos CR por registo; '
      'CR global = bytes totais originais / bytes totais comprimidos.')
