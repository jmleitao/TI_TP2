'''Uso:  python encode.py NomeFicheiroEntrada NomeFicheiroSaída [--pipeline N]'''
import argparse

from api import Encode

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Comprime um .dat (ECG, formato 212).')
    ap.add_argument('entrada')
    ap.add_argument('saida')
    ap.add_argument('--pipeline', type=int, default=None,
                    help='1-4 (por omissão, PIPELINE_FINAL em config.py)')
    args = ap.parse_args()
    Encode(args.entrada, args.saida, args.pipeline)
