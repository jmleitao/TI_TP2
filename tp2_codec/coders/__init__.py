'''ETAPA 2 DA PIPELINE: CODIFICAÇÃO ENTRÓPICA.

Interface (têm de a respeitar):

    class Codificador:
        def codificar(self, res: list[int]) -> bytes
            # res = resíduos (inteiros com sinal) de UMA derivação
        def descodificar(self, dados: bytes, n: int) -> list[int]
            # n = nº de resíduos a recuperar; inverso exato

O descodificador sabe n (vem no contentor). Tudo o resto que precise (tabelas
de Huffman, k inicial, etc.) tem de ir dentro de `dados`, porque conta para o CR.
'''

class Codificador:
    nome = '?'

    def codificar(self, res):
        raise NotImplementedError

    def descodificar(self, dados, n):
        raise NotImplementedError
