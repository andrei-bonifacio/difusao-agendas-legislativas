"""Uso: python scripts/coletar_camara.py --deputado-id 204532 --max-paginas 1"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from legis.coleta.camara import coletar_discursos
from legis.nlp.temas import carregar_taxonomia, classificar_eixos


def main() -> None:
    parser = argparse.ArgumentParser(description="Piloto de discursos da Câmara dos Deputados")
    parser.add_argument("--deputado-id", type=int, required=True)
    parser.add_argument("--data-inicio", help="AAAA-MM-DD")
    parser.add_argument("--data-fim", help="AAAA-MM-DD")
    parser.add_argument("--max-paginas", type=int, default=1)
    parser.add_argument("--saida", type=Path, default=RAIZ / "data/processed/discursos_camara.jsonl")
    args = parser.parse_args()
    taxonomia = carregar_taxonomia(RAIZ / "config/eixos.json")
    registros = coletar_discursos(
        deputado_id=args.deputado_id,
        data_inicio=args.data_inicio,
        data_fim=args.data_fim,
        max_paginas=args.max_paginas,
    )
    for registro in registros:
        registro["eixos_preliminares"] = classificar_eixos(registro.get("sumario") or "", taxonomia)
        registro["campo_classificado"] = "sumario"
        registro["classificacao_validada"] = False

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("w", encoding="utf-8") as arquivo:
        for registro in registros:
            arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print("Registros salvos:", len(registros))
    print("Arquivo:", args.saida)
    print("Atenção: esta classificação exploratória usa apenas o sumário dos discursos.")


if __name__ == "__main__":
    main()
