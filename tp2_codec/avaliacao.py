'''Avaliação das pipelines: CR (com todo o overhead) e custo computacional.

Escreve um CSV com uma linha por (pipeline, registo):
    pipeline, registo, bytes_orig, bytes_comp, cr,
    t_enc_us_amostra, t_dec_us_amostra, mem_pico_kb

Uso (primeiro SÓ desenvolvimento!):
    python avaliacao.py --conjunto desenvolvimento --pipelines 1 2 3 4
    python avaliacao.py --conjunto teste --pipelines 3      # só a vencedora
'''
import argparse
import csv
import os
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

from common import dat_para_derivacoes, derivacoes_para_dat
from config import LISTA_DESENVOLVIMENTO, LISTA_TESTE, PASTA_DATASET, resultado
from api import Decode, Encode
from pipelines import PIPELINES

CAMPOS = ['pipeline', 'registo', 'bytes_orig', 'bytes_comp', 'cr',
          't_enc_us_amostra', 't_dec_us_amostra', 'mem_pico_kb']


# Para um registo: mede tempos e memória, e o CR a partir dos ficheiros reais criados por Encode/Decode (com verificação sem perdas).
def medir_registo(pipeline, caminho, repeticoes=3):
    dados = Path(caminho).read_bytes()
    d0, d1 = dat_para_derivacoes(dados)
    n_amostras = 2 * len(d0)                     # as duas derivações

    t_enc, t_dec = [], []
    for _ in range(repeticoes):                  # tempos: mediana de várias execuções
        t = time.perf_counter()
        comprimido = pipeline.codificar(d0, d1)
        t_enc.append(time.perf_counter() - t)
        t = time.perf_counter()
        r0, r1 = pipeline.descodificar(comprimido)
        t_dec.append(time.perf_counter() - t)

    # VERIFICAÇÃO SEM PERDAS: se falhar, há um bug
    assert derivacoes_para_dat(r0, r1) == dados, f'{pipeline.nome}: {caminho}'

    tracemalloc.start()                          # memória: uma execução à parte
    pipeline.descodificar(pipeline.codificar(d0, d1))
    pico = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    # CR sobre FICHEIROS REAIS: Encode -> ficheiro .cmp, Decode -> ficheiro .dat, e só depois
    # se medem os tamanhos em disco (original e comprimido), como pede o enunciado.
    with tempfile.TemporaryDirectory() as tmp:
        f_cmp, f_rec = Path(tmp) / 'a.cmp', Path(tmp) / 'a.dat'
        Encode(caminho, f_cmp, pipeline.id)
        assert f_cmp.read_bytes()[0] == pipeline.id, 'caiu no modo de recurso (zlib)'
        Decode(f_cmp, f_rec)
        assert f_rec.read_bytes() == Path(caminho).read_bytes(), f'{pipeline.nome}: {caminho}'
        bytes_orig = os.path.getsize(caminho)
        bytes_comp = os.path.getsize(f_cmp)

    return {'bytes_orig': bytes_orig, 'bytes_comp': bytes_comp,
            'cr': bytes_orig / bytes_comp,
            't_enc_us_amostra': statistics.median(t_enc) * 1e6 / n_amostras,
            't_dec_us_amostra': statistics.median(t_dec) * 1e6 / n_amostras,
            'mem_pico_kb': pico / 1024}


# Corre as pipelines pedidas em todos os registos e escreve o CSV de resultados.
def avaliar(ids, nomes, pasta_dataset, saida, repeticoes=3):
    linhas = []
    for i in ids:
        pipeline = PIPELINES[i]
        for nome in nomes:
            r = medir_registo(pipeline, Path(pasta_dataset) / (nome + '.dat'), repeticoes)
            linhas.append({'pipeline': i, 'registo': nome, **r})
        cr = [l['cr'] for l in linhas if l['pipeline'] == i]
        print(f'{pipeline.nome:<70} CR média = {statistics.mean(cr):.3f}')
    with open(saida, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(linhas)
    print(f'CSV escrito em {saida}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--conjunto', choices=['desenvolvimento', 'teste'], default='desenvolvimento')
    ap.add_argument('--pipelines', type=int, nargs='+', default=[1, 2, 3, 4])
    ap.add_argument('--dataset', default=PASTA_DATASET)
    ap.add_argument('--saida', default=None)
    ap.add_argument('--repeticoes', type=int, default=3)
    a = ap.parse_args()
    lista = LISTA_DESENVOLVIMENTO if a.conjunto == 'desenvolvimento' else LISTA_TESTE
    nomes = Path(lista).read_text().split()
    avaliar(a.pipelines, nomes, a.dataset, a.saida or resultado(f'resultados_{a.conjunto}.csv'),
            a.repeticoes)
