'''Uso:  python decode.py NomeFicheiroEntrada NomeFicheiroSaída'''
import argparse

from api import Decode

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Descomprime um ficheiro criado por encode.py.')
    ap.add_argument('entrada')
    ap.add_argument('saida')
    args = ap.parse_args()
    Decode(args.entrada, args.saida)
