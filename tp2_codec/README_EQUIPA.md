# TP2 CODEC — fase de implementação (prazo: 19 dez, 23h59)

## Como entra no vosso repositório

Copiar a pasta `tp2_codec/` para a raiz do repositório (ao lado de `Dataset/`,
`desenvolvimento.txt` e `teste.txt`). Caminhos configuráveis em `config.py`.

    python -m pytest tests -v                       # ida e volta (sem perdas)
    python encode.py Dataset/100.dat /tmp/a.cmp --pipeline 1
    python decode.py /tmp/a.cmp /tmp/a.dat
    python avaliacao.py --conjunto desenvolvimento --pipelines 1 2 3 4
    python estatistica.py resultados_desenvolvimento.csv

## Estrutura

    common.py         bits, varints, zigzag, formato 212, contentor   (não mexer)
    predictors.py     ETAPA 1: PreditorFixo e PreditorAdaptativoBloco (feitos)
    coders/           ETAPA 2: golomb_rice, lz77_huffman, aritmetico (feitos)
    pipelines.py      junta preditor + codificador; define P1..P4
    api.py            Encode / Decode (+ modo de recurso zlib)
    encode.py, decode.py   programas de linha de comandos
    avaliacao.py      CR (com overhead) e custo -> CSV
    estatistica.py    normalidade + teste emparelhado / Wilcoxon / Friedman
    tests/            testes de ida e volta das 4 pipelines (36 testes)

## As 4 pipelines

| # | Modelação | Codificação |
| --- | --- | --- |
| P1 | Fixa, ordem 2 | Golomb-Rice, k adaptativo (referência) |
| P2 | Fixa, ordem 2 | LZ77 + Huffman |
| P3 | Adaptativa por bloco | Golomb-Rice, k adaptativo |
| P4 | Adaptativa por bloco | Aritmético adaptativo com contexto |

Cada par muda uma só etapa: P1↔P3 (predição), P1↔P2 e P3↔P4 (codificador).

## Estado

As 4 pipelines estão implementadas e passam os testes de ida e volta (sinais
sintéticos: ECG simulado, ruído de gama total, constantes, extremos, n=1..3).
**Ainda não foram ajustadas nem avaliadas nos dados reais**: os números que vierem
de sinais sintéticos não valem para nada. Falta correr no `Dataset/` verdadeiro.

## Quem faz o quê agora

Cada um **revê e percebe a sua parte** (têm de a saber explicar na defesa) e afina-a
**só** na metade de desenvolvimento.

| | Revê e afina | Parâmetros a ajustar | Depois |
| --- | --- | --- | --- |
| **Pessoa 1** | `coders/lz77_huffman.py` (P2) | janela, comprimento mínimo, cadeia, bytes por resíduo | Ablação da vencedora; Q-Q/boxplots em `estatistica.py` |
| **Pessoa 2** | `predictors.py` (P3, P4) e `coders/golomb_rice.py` | `tamanho_bloco`, `ordens`, `RESET`, k inicial | Secção Metodologias (predição) |
| **Pessoa 3** | `coders/aritmetico.py` (P4) | `n_contextos`, `incremento`, definição do contexto | Corrida final no teste; secção Resultados |

Código escrito com ajuda de um modelo de linguagem tem de ser assinalado no código
e no relatório, e todos têm de o perceber (enunciado, secção 1).

## Regras

1. Qualquer ajuste de parâmetros (tamanho do bloco, janela de k, contextos...)
   usa **só** a metade de desenvolvimento. A de teste só se toca no fim.
2. Escolhe-se **uma** pipeline vencedora (critério definido antes de ver o teste)
   e só essa corre na metade de teste, sem reajustar.
3. O CR conta todo o overhead (cabeçalho, informação lateral, tabelas).
4. Cada módulo respeita a interface descrita no topo de `predictors.py` e de
   `coders/__init__.py`. Se precisarem de a mudar, avisem os outros.
5. Antes de entregar, pôr o número da vencedora em `PIPELINE_FINAL` (`config.py`).

## Calendário sugerido

| Dia | O quê |
| --- | --- |
| 13–15 dez | Cada um implementa o seu módulo; testes de ida e volta a passar |
| 16 dez | Avaliação das 4 em desenvolvimento (CR, custo), estatística, escolha da vencedora |
| 17 dez | Teste da vencedora; ablação (ganho de cada etapa, com overhead, + significância) |
| 18 dez | Relatório IEEE (máx. 6 páginas): Introdução, Metodologias, Resultados e Discussão, Conclusões |
| 19 dez | Revisão, `encode`/`decode` de ponta a ponta, entrega até às 23h59 |

## Ablação (ponto 9), ideias

Variantes da vencedora, construídas em `pipelines.py` com `Pipeline(id, preditor, codificador)`:
sem predição (ordem 0), ordem 1, ordem fixa 2 em vez de adaptativa, k fixo em vez de
adaptativo, sem contexto no aritmético... Cada variante medida nos mesmos registos e
comparada com o teste emparelhado de `estatistica.py`.
