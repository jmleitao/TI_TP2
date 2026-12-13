'''Testes de ida e volta (sem perdas). Correr:  python -m pytest tests -v

Uma pipeline ainda por implementar aparece como SKIPPED, não como erro.
Quando implementarem a vossa, o teste passa a correr sozinho.
'''
import numpy as np
import pytest

from api import Decode, Encode, comprimir_bytes, descomprimir_bytes
from common import derivacoes_para_dat
from pipelines import PIPELINES


def ecg_sintetico(n=5120, semente=0):
    rng = np.random.default_rng(semente)
    t = np.arange(n)
    x = np.zeros(n)
    for c in range(40, n, 200 + int(rng.integers(-10, 10))):   # "batimentos"
        x += 900 * np.exp(-0.5 * ((t - c) / 3) ** 2) - 150 * np.exp(-0.5 * ((t - c - 40) / 12) ** 2)
    x += 40 * np.sin(2 * np.pi * t / 700) + rng.normal(0, 6, n)
    return np.clip(np.round(x), -2048, 2047).astype(int).tolist()


def sinais():
    rng = np.random.default_rng(1)
    return {
        'ecg': (ecg_sintetico(semente=1), ecg_sintetico(semente=2)),
        'ruido_gama_total': (rng.integers(-2048, 2048, 3000).tolist(),
                             rng.integers(-2048, 2048, 3000).tolist()),
        'constante': ([100] * 500, [-7] * 500),
        'extremos': ([-2048, 2047] * 300, [2047, -2048] * 300),
        'n=1': ([5], [-5]),
        'n=2': ([2047, -2048], [-2048, 2047]),
        'n=3': ([1, 2, 3], [3, 2, 1]),
    }


@pytest.mark.parametrize('id_pipeline', sorted(PIPELINES))
@pytest.mark.parametrize('nome', list(sinais()))
def test_ida_e_volta(id_pipeline, nome):
    d0, d1 = sinais()[nome]
    p = PIPELINES[id_pipeline]
    try:
        comprimido = p.codificar(d0, d1)
    except NotImplementedError:
        pytest.skip(f'{p.nome} ainda não implementada')
    r0, r1 = p.descodificar(comprimido)
    assert r0 == d0 and r1 == d1


@pytest.mark.parametrize('id_pipeline', sorted(PIPELINES))
def test_api_ficheiros(tmp_path, id_pipeline):
    d0, d1 = sinais()['ecg']
    original = derivacoes_para_dat(d0, d1)
    entrada, comp, saida = tmp_path / 'r.dat', tmp_path / 'r.cmp', tmp_path / 'r_out.dat'
    entrada.write_bytes(original)
    try:
        PIPELINES[id_pipeline].codificar(d0, d1)
    except NotImplementedError:
        pytest.skip('pipeline ainda não implementada')
    Encode(entrada, comp, id_pipeline)
    Decode(comp, saida)
    assert saida.read_bytes() == original
    assert comp.read_bytes()[0] == id_pipeline          # não caiu no recurso
    assert comp.stat().st_size < len(original)          # comprimiu mesmo


@pytest.mark.parametrize('dados', [b'', b'ab', b'abcd', bytes(range(256)) * 7])
def test_recurso_nao_perde_dados(dados):
    assert descomprimir_bytes(comprimir_bytes(dados, 1)) == dados


def test_lz77_distancia_maxima():
    '''Repetição exatamente à distância da janela (4096): apanhou um bug real.'''
    import random
    from coders.lz77_huffman import JANELA, LZ77Huffman
    rng = random.Random(0)
    bloco = [rng.randint(-5, 5) for _ in range(JANELA)]
    for res in (bloco + bloco, bloco + bloco + bloco[:100],
                [rng.randint(-3, 3) for _ in range(20000)]):
        c = LZ77Huffman()
        assert c.descodificar(c.codificar(res), len(res)) == res
