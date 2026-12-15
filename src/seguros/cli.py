"""CLI do ARA 511 Seguros."""
import argparse
import json
import sys
from datetime import date

from . import core, server


def _imprimir(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="ara511",
        description="ARA 511 Seguros — apólices, coberturas, sinistros e "
                    "renovações, 100% local. Organização de papéis: não "
                    "recomenda seguro nem interpreta cobertura.")
    p.add_argument("--version", action="version",
                   version=f"ara511 {core.VERSAO}")
    sub = p.add_subparsers(dest="comando")

    sub.add_parser("demo", help="demonstração determinística offline")
    g = sub.add_parser("grafico", help="gera o SVG da cobertura por tipo")
    g.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
    s = sub.add_parser("serve", help="sobe a interface web local")
    s.add_argument("--porta", type=int, default=server.PORTA)

    a = sub.add_parser("analisar", help="relatório completo de uma carteira")
    a.add_argument("arquivo", help="JSON {apolices, sinistros}")
    a.add_argument("--referencia", default=None,
                   help="AAAA-MM-DD (padrão: hoje)")
    a.add_argument("--janela", type=int, default=core.JANELA_DEMO,
                   help="janela de renovação em dias (padrão: 60)")

    r = sub.add_parser("renovacoes",
                       help="só as apólices renovando dentro da janela")
    r.add_argument("arquivo", help="JSON {apolices, sinistros}")
    r.add_argument("--referencia", default=None)
    r.add_argument("--janela", type=int, default=core.JANELA_DEMO)

    args = p.parse_args(argv)
    referencia = (getattr(args, "referencia", None)
                  or date.today().isoformat())
    try:
        if args.comando in (None, "demo"):
            _imprimir(core.demo())
        elif args.comando == "grafico":
            with open(args.arquivo, "w", encoding="utf-8") as arq:
                arq.write(core.grafico_svg())
            print(f"gráfico gravado em {args.arquivo}")
        elif args.comando == "serve":
            server.servir(args.porta)
        elif args.comando == "analisar":
            _imprimir(core.analisar(core.carregar_json(args.arquivo),
                                    referencia, args.janela))
        elif args.comando == "renovacoes":
            carteira = core.carregar_json(args.arquivo)
            _imprimir({
                "referencia": referencia,
                "janela_renovacao_dias": args.janela,
                "renovacoes_proximas": core.renovacoes_proximas(
                    carteira["apolices"], referencia, args.janela),
            })
    except (core.ErroSeguros, OSError, KeyError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
