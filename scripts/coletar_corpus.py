"""CLI de coleta reproduzível. Mantém dados volumosos fora do repositório."""
from __future__ import annotations

import argparse
import csv
from datetime import date
import json
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from legis.armazenamento import auditar, ler_jsonl, salvar_incremental
from legis.coleta.camara import auditar_deputado
from legis.coleta.rede import ClienteHTTP
from legis.coleta.senado import coletar as coletar_senado
from legis.normalizacao import normalizar_importado

DESTINO = RAIZ / "data/processed/corpus.jsonl"
BASE_CAMARA = "https://dadosabertos.camara.leg.br/api/v2"


def deputados_legislaturas(cliente: ClienteHTTP, legislaturas: list[int], limite: int) -> list[int]:
    resultado = []
    vistos: set[int] = set()
    for legislatura in legislaturas:
        pagina = 1
        while len(resultado) < limite:
            resposta = cliente.json(BASE_CAMARA + "/deputados", {
                "idLegislatura": legislatura, "pagina": pagina, "itens": 100, "ordem": "ASC", "ordenarPor": "id"
            })
            itens = resposta.get("dados")
            if not isinstance(itens, list):
                raise ValueError("Formato inesperado ao listar deputados")
            for item in itens:
                codigo = int(item["id"])
                if codigo not in vistos:
                    vistos.add(codigo)
                    resultado.append(codigo)
                    if len(resultado) >= limite:
                        return resultado
            if len(itens) < 100:
                break
            pagina += 1
    return resultado


def camara(args) -> list[dict]:
    cliente = ClienteHTTP(intervalo=args.intervalo)
    ids = args.ids or deputados_legislaturas(cliente, args.legislaturas, args.limite_deputados)
    inicio, fim = date.fromisoformat(args.inicio), date.fromisoformat(args.fim)
    retorno = []
    for deputado_id in ids:
        registros, auditoria = auditar_deputado(
            {"id": deputado_id}, inicio, fim,
            requisitar=lambda caminho, parametros: cliente.json(BASE_CAMARA + caminho, parametros),
            max_paginas=args.max_paginas,
        )
        retorno.extend(registros)
        print(f"Deputado {deputado_id}: {auditoria['discursos']} registros", flush=True)
        if auditoria["erro"] is not None:
            print(f"Deputado {deputado_id}: ERRO {auditoria['erro']}", flush=True)
    return retorno


def importar_csv(args) -> list[dict]:
    with Path(args.entrada).open(encoding="utf-8-sig", newline="") as fp:
        leitor = csv.DictReader(fp)
        if not leitor.fieldnames or not {"data_hora", "url_fonte"}.issubset(leitor.fieldnames):
            raise ValueError("CSV precisa de data_hora e url_fonte; forneça também texto ou resumo")
        retorno = []
        for numero, dado in enumerate(leitor, 2):
            try:
                if not dado.get("url_fonte"):
                    raise ValueError("URL da fonte obrigatória para auditoria")
                retorno.append(normalizar_importado(dado, fonte=args.fonte, esfera=args.esfera, casa=args.casa))
            except ValueError as exc:
                raise ValueError(f"Linha {numero}: {exc}") from exc
        return retorno


def comandos() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Construção incremental de corpus legislativo")
    subs = parser.add_subparsers(dest="comando", required=True)
    p = subs.add_parser("camara", help="Coleta deputados federais (piloto)")
    p.add_argument("--inicio", default="2019-01-01")
    p.add_argument("--fim", default="2025-12-31")
    p.add_argument("--ids", nargs="+", type=int, help="IDs específicos para teste")
    p.add_argument("--legislaturas", nargs="+", type=int, default=[56, 57])
    p.add_argument("--limite-deputados", type=int, default=5)
    p.add_argument("--max-paginas", type=int, default=2)
    p.add_argument("--intervalo", type=float, default=1.2)
    p = subs.add_parser("senado", help="Coleta por período sem autenticação")
    p.add_argument("--inicio", default="2025-01-01")
    p.add_argument("--fim", default="2025-01-14")
    p.add_argument("--limite", type=int, default=100)
    p.add_argument("--texto-integral", action="store_true")
    p.add_argument("--intervalo", type=float, default=1.2)
    p = subs.add_parser("importar-csv", help="Integra exportações oficiais revisadas de outras casas")
    p.add_argument("--entrada", required=True, type=Path)
    p.add_argument("--fonte", required=True)
    p.add_argument("--casa", required=True)
    p.add_argument("--esfera", required=True, choices=["estadual", "municipal"])
    subs.add_parser("auditar", help="Relatório de qualidade do corpus local")
    parser.add_argument("--saida", type=Path, default=DESTINO)
    return parser


def main() -> None:
    parser = comandos()
    args = parser.parse_args()
    if args.comando == "auditar":
        print(json.dumps(auditar(ler_jsonl(args.saida)), ensure_ascii=False, indent=2))
        return
    if args.comando == "camara":
        if args.limite_deputados < 1 or args.max_paginas < 1:
            parser.error("Limites de coleta precisam ser positivos")
        registros = camara(args)
    elif args.comando == "senado":
        registros = coletar_senado(
            date.fromisoformat(args.inicio), date.fromisoformat(args.fim),
            incluir_texto=args.texto_integral, max_registros=args.limite,
            cliente=ClienteHTTP(intervalo=args.intervalo),
        )
    else:
        registros = importar_csv(args)
    resultado = salvar_incremental(args.saida, registros)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    print(json.dumps(auditar(ler_jsonl(args.saida)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
