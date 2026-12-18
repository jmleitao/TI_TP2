# TP2 – CODEC de ECG sem perdas (Teoria da Informação 2026/27)

Compressão sem perdas da *MIT-BIH ECG Compression Test Database* (168 registos, 2 derivações, 250 Hz, 12 bits, formato 212).
Este README explica como reproduzir, passo a passo, todos os resultados do relatório.

## 1. Instalação e organização

Requisitos: Python 3.10+ e os pacotes abaixo.

    pip install numpy scipy matplotlib pytest soundfile

(`soundfile` só é preciso para a comparação com o FLAC; `numpy`/`scipy` para a estatística e `matplotlib` para as figuras.)

Esta pasta (`tp2_codec/`) fica ao lado da pasta com os dados:

    <repo>/
      Dataset/                 os 168 ficheiros .dat (e .hea)
      tp2_codec/               esta pasta (corre-se tudo a partir daqui)
        divisao.py             divisão aleatória dev/teste (semente 42)
        desenvolvimento.txt    84 registos
        teste.txt              84 registos

`config.py` procura `Dataset/`, `desenvolvimento.txt` e `teste.txt` nesta pasta, na pasta-mãe e na avó. Se estiverem noutro sítio, altera aí os caminhos.
Todos os comandos abaixo correm-se **dentro de `tp2_codec/`**.

## 2. Código: estrutura

| Ficheiro | Função |
| --- | --- |
| `api.py` | `Encode(entrada, saida)` e `Decode(entrada, saida)` |
| `encode.py`, `decode.py` | programas de linha de comandos |
| `pipelines.py` | define as 4 pipelines (preditor + codificador) |
| `predictors.py` | predição fixa (ordem 0 a 4) e adaptativa por blocos |
| `coders/` | Golomb-Rice, LZ77 + Huffman, aritmético adaptativo com contexto |
| `common.py` | formato 212, varints, bits, zigzag, contentor do ficheiro |
| `config.py` | caminhos e `PIPELINE_FINAL = 4` |
| `avaliacao.py`, `resumo.py`, `estatistica.py` | CR, custo e testes estatísticos |
| `afinacao.py`, `ablacao.py` | afinação de parâmetros e estudo de ablação |
| `comparacao_baselines.py` | comparação com gzip, bzip2, LZMA e FLAC |
| `figuras_relatorio.py` | figuras do relatório |
| `tests/` | testes de ida e volta (37 testes) |

### As 4 pipelines

| # | Modelação | Codificação entrópica |
| --- | --- | --- |
| P1 | Fixa, ordem 2 | Golomb-Rice, k adaptativo |
| P2 | Fixa, ordem 2 | LZ77 + Huffman |
| P3 | Adaptativa por blocos (32 amostras, ordens 0–2) | Golomb-Rice, k adaptativo |
| P4 | Adaptativa por blocos (32 amostras, ordens 0–2) | Aritmético adaptativo (8 contextos, incremento 8) |

A P4 é a vencedora (`PIPELINE_FINAL = 4`). Ficheiro comprimido: byte 0 = id da pipeline (0 = recurso zlib), número de amostras, e por derivação a informação lateral e o corpo codificado.

## 3. Uso básico (API e linha de comandos)

    python encode.py entrada.dat saida.cmp            # usa PIPELINE_FINAL (P4)
    python encode.py entrada.dat saida.cmp --pipeline 1
    python decode.py saida.cmp reconstruido.dat

Em Python:

    from api import Encode, Decode
    Encode('Dataset/100.dat', '/tmp/a.cmp')
    Decode('/tmp/a.cmp', '/tmp/a.dat')

O `Encode` verifica sempre a ida e volta e, se alguma coisa falhar, usa o modo de recurso (zlib), por isso a descodificação é sempre exata.

## 4. Reproduzir os resultados (por esta ordem)

### 4.1 Divisão dev/teste

    python divisao.py            # gera desenvolvimento.txt e teste.txt (semente 42, por registo, 84/84)
    python divisao.py --copiar   # opcional: copia os ficheiros para Dataset_split/

### 4.2 Testes de correção

    python -m pytest tests -v    # 37 testes de ida e volta; devem passar todos

### 4.3 Avaliação das 4 pipelines (só desenvolvimento)

    python avaliacao.py --conjunto desenvolvimento --pipelines 1 2 3 4
    python resumo.py resultados_desenvolvimento.csv   # lê de resultados/
    python estatistica.py resultados_desenvolvimento.csv

Gera `resultados/resultados_desenvolvimento.csv` (CR, bytes, tempos de codificação/descodificação e memória por registo). `resumo.py` imprime a tabela de CR e custo (Tabela II do relatório) e `estatistica.py` o teste de Friedman e os testes emparelhados (Shapiro-Wilk, t ou Wilcoxon, Bonferroni, tamanho do efeito). Valores esperados: CR médio P1 2,230, P2 2,214, P3 2,306, P4 2,499.

### 4.4 Afinação de parâmetros (só desenvolvimento)

    python afinacao.py --alvo p4
    # 2.ª ronda, à volta dos melhores valores:
    python afinacao.py --alvo p4 --nc 8 --inc 8 --tb 64 --ord 0,1,2 --lista-tb 16,32,48,64 --lista-inc 2,4,6,8 --lista-nc 6,8,10

Escreve `resultados/afinacao_p4.csv`. Procura por etapas: primeiro o codificador aritmético (contextos e incremento) e depois o preditor (tamanho do bloco e ordens), e verifica a estabilidade em duas metades aleatórias. Valores finais já definidos por omissão no código: blocos de 32, ordens 0–2, 8 contextos, incremento 8, `RESET = 32`. Para testar rapidamente: `--rapido`.

### 4.5 Ablação da P4 (desenvolvimento)

    python ablacao.py --conjunto desenvolvimento

Gera `resultados/ablacao_desenvolvimento.csv` e imprime as 7 variantes (V0 completa, V1 sem adaptação, V2 sem predição, V3 ordem 1, V4 sem contexto, V5 Golomb-Rice, V6 com ordens 3 e 4), a decomposição do overhead (cabeçalho, informação lateral, corpo) e os testes emparelhados contra a completa.

### 4.6 Conjunto de teste (só a vencedora, uma única vez)

    python avaliacao.py --conjunto teste --pipelines 4
    python resumo.py resultados_teste.csv

Valores esperados: CR médio 2,494, 6173 bytes por registo.

### 4.7 Comparação com outros compressores

    python comparacao_baselines.py                    # conjunto de teste, com FLAC
    python comparacao_baselines.py --sem-flac         # se não tiverem o soundfile

Escreve `resultados/baselines_teste.csv` (gzip, bzip2 e LZMA sobre o `.dat` e sobre int16; FLAC com 2 canais de 16 bits) e compara cada um com a P4 pelo teste emparelhado (Tabela V).

### 4.8 Figuras

    python figuras_relatorio.py

Lê os CSV anteriores e escreve em `resultados/figuras/` as figuras `fig_afinacao_tb`, `fig_cr_custo`, `fig_cr_boxplot`, `fig_qq` e `fig_ablacao` (PNG). As que não tiverem CSV de entrada são saltadas.

## 5. Notas

- Todos os CSV e figuras vão para a pasta `resultados/` (criada automaticamente; caminho em `config.py`, `PASTA_RESULTADOS`). `resumo.py` e `estatistica.py` procuram aí o ficheiro pelo nome. Uma nova corrida do mesmo script **sobrescreve** o CSV correspondente.

- Todos os parâmetros foram escolhidos só com os registos de desenvolvimento. O teste só se usa no passo 4.6, com a pipeline e os parâmetros já fixos.
- O CR é `tamanho em disco do .dat original / tamanho em disco do ficheiro comprimido`, com todo o overhead incluído. Todos os scripts (avaliação, afinação, ablação e comparação com outros compressores) medem ficheiros reais: `avaliacao.py` corre `Encode` e `Decode` sobre ficheiros e só depois mede os tamanhos; os restantes escrevem o resultado num ficheiro temporário e medem-no. Nunca se usam arrays em memória.
- Os tempos são de Python (mediana de 3 execuções, µs por amostra) e só valem em termos relativos entre pipelines; dependem da máquina, por isso os vossos números podem diferir dos do relatório. Os CR são deterministas e devem coincidir.
- `avaliacao.py` demora vários minutos (corre em série para medir tempos com fiabilidade). `afinacao.py` e `ablacao.py` também, mas usam vários processos (`--processos N` ajusta).
- Código escrito com ajuda de um modelo de linguagem (Claude): [**preencher**: indicar aqui, e no relatório, que partes e que todos os autores as compreendem, como pede o enunciado].
