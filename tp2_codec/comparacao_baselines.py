'''Comparação do vosso codec com compressores de uso geral (e FLAC, se existir).

Para cada registo mede o tamanho comprimido de:
  gzip (zlib -9), bzip2 (-9), LZMA (preset 9), sobre dois tipos de entrada:
    ".dat"  : o ficheiro tal como está (formato 212, 12 bits empacotados);
    "int16" : as amostras desempacotadas em 16 bits (alinhadas a bytes, que é
              mais favorável a estes compressores);
  FLAC (opcional, precisa de `pip install soundfile`): 2 canais de 16 bits.
e do codec escolhido (PIPELINE_FINAL em config.py).
O CR é sempre (tamanho do .dat original) / (tamanho comprimido), por isso é
comparável. Compara cada baseline com o codec com o teste emparelhado
(t ou Wilcoxon, conforme a normalidade) e correção de Bonferroni.

Uso:
    python comparacao_baselines.py                        # conjunto de teste
    python comparacao_baselines.py --conjunto desenvolvimento
    python comparacao_baselines.py --sem-flac
Escreve baselines_<conjunto>.csv (CR por registo).
'''
import argparse
import bz2
import csv
import os
import tempfile
import lzma
import zlib
from pathlib import Path

import numpy as np

from common import dat_para_derivacoes, tamanho_via_ficheiro
from config import LISTA_DESENVOLVIMENTO, LISTA_TESTE, PASTA_DATASET, PIPELINE_FINAL, resultado
from estatistica import comparar_par
from pipelines import PIPELINES


# Tamanho do ficheiro FLAC (2 canais de 16 bits) escrito em disco.
def comprimir_flac(sf, d0, d1):
    '''Tamanho (bytes) do FLAC de 2 canais de 16 bits (a taxa nominal não afeta a compressão).
    Inclui os cabeçalhos do ficheiro FLAC, tal como o nosso codec inclui os seus.'''
    amostras = np.column_stack([d0, d1]).astype('int16')
    fd, caminho = tempfile.mkstemp(suffix='.flac')
    os.close(fd)
    try:
        sf.write(caminho, amostras, 8000, format='FLAC', subtype='PCM_16')
        return os.path.getsize(caminho)           # tamanho do ficheiro .flac em disco
    finally:
        os.remove(caminho)


# Compara o codec com gzip, bzip2, LZMA e FLAC, com testes emparelhados e correção de Bonferroni.
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--conjunto', choices=['desenvolvimento', 'teste'], default='teste')
    ap.add_argument('--dataset', default=PASTA_DATASET)
    ap.add_argument('--registos', type=int, default=None)
    ap.add_argument('--sem-flac', action='store_true')
    a = ap.parse_args()

    lista = LISTA_DESENVOLVIMENTO if a.conjunto == 'desenvolvimento' else LISTA_TESTE
    nomes = Path(lista).read_text().split()[:a.registos]
    sf = None
    if not a.sem_flac:
        try:
            import soundfile as sf
        except ImportError:
            print('(sem o módulo soundfile o FLAC fica de fora: pip install soundfile; '
                  'ou usem --sem-flac para não ver este aviso)')

    metodos = {'gzip (.dat)': lambda b, i: zlib.compress(b, 9),
               'bzip2 (.dat)': lambda b, i: bz2.compress(b, 9),
               'LZMA (.dat)': lambda b, i: lzma.compress(b, preset=9),
               'gzip (int16)': lambda b, i: zlib.compress(i, 9),
               'bzip2 (int16)': lambda b, i: bz2.compress(i, 9),
               'LZMA (int16)': lambda b, i: lzma.compress(i, preset=9)}
    codec = PIPELINES[PIPELINE_FINAL]
    nome_codec = f'P{PIPELINE_FINAL} (o vosso codec)'
    cr = {m: [] for m in [nome_codec, *metodos]}
    if sf:
        cr['FLAC'] = []

    for n in nomes:
        dados = (Path(a.dataset) / (n + '.dat')).read_bytes()
        d0, d1 = dat_para_derivacoes(dados)
        pcm = np.column_stack([d0, d1]).astype('<i2').tobytes()
        orig = os.path.getsize(Path(a.dataset) / (n + '.dat'))      # tamanho do ficheiro original
        cr[nome_codec].append(orig / tamanho_via_ficheiro(codec.codificar(d0, d1)))
        for m, f in metodos.items():
            cr[m].append(orig / tamanho_via_ficheiro(f(dados, pcm)))
        if sf:
            cr['FLAC'].append(orig / comprimir_flac(sf, d0, d1))

    print(f'\n{len(nomes)} registos ({a.conjunto}). CR = bytes do .dat / bytes comprimidos.')
    print(f'{"método":<26}{"CR média":>9}{"dp":>7}{"Δ vs codec":>12}{"p (Bonf.)":>11}'
          f'{"teste":>11}{"efeito":>9}')
    base = np.array(cr[nome_codec])
    outros = [m for m in cr if m != nome_codec]
    for m in cr:
        v = np.array(cr[m])
        if m == nome_codec:
            print(f'{m:<26}{v.mean():>9.3f}{v.std(ddof=1):>7.3f}{"-":>12}{"-":>11}{"-":>11}{"-":>9}')
            continue
        t = comparar_par(base, v)
        p = min(1.0, t['p'] * len(outros))
        print(f'{m:<26}{v.mean():>9.3f}{v.std(ddof=1):>7.3f}{v.mean() - base.mean():>+12.3f}'
              f'{p:>11.2g}{t["teste"][:10]:>11}{t["efeito"]:>+9.2f}')
    print('\nΔ vs codec = CR do método - CR do codec (negativo: o método comprime menos).'
          '\nEfeito: d de Cohen (t) ou r bisserial (Wilcoxon), calculado como codec - método.')

    saida = resultado(f'baselines_{a.conjunto}.csv')
    with open(saida, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['registo', *cr])
        for i, n in enumerate(nomes):
            w.writerow([n, *[f'{cr[m][i]:.6f}' for m in cr]])
    print(f'CSV escrito em {saida}')


if __name__ == '__main__':
    main()
