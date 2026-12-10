"""Descobrir candidatos oficiais de pronunciamentos ALMG por mês/intervalo.

Exemplo de teste: python scripts/descobrir_pronunciamentos_almg.py \
    --inicio 2024-02-20 --fim 2024-02-20 --max-paginas 2 \
    --saida data/descoberta_almg

Não confunde resultados encontrados com acervo histórico completo.
"""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.indices_escritos import descobrir_periodo_almg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inicio", required=True, type=date.fromisoformat)
    p.add_argument("--fim", required=True, type=date.fromisoformat)
    p.add_argument("--max-paginas", type=int, default=5)
    p.add_argument("--saida", type=Path, default=ROOT / "data/descoberta_almg")
    args = p.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    rel = descobrir_periodo_almg(
        ClienteHTTP(intervalo=1.5, tentativas=3),
        args.inicio, args.fim, max_paginas=args.max_paginas,
    )
    (args.saida / "manifesto_descoberta.json").write_text(
        json.dumps(rel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (args.saida / "documentos_candidatos.jsonl").open("w", encoding="utf-8") as arq:
        for r in rel["entrada_extracao"]:
            arq.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("DESCOBERTA", rel["documentos_candidatos"], rel["status"])
    if rel["status"] in ("paginacao_repetida", "pagina_sem_novos_ids",
                         "sem_links_verificaveis_na_consulta"):
        # Interromper sem marcar mês como concluído.
        sys.exit(2)


if __name__ == "__main__":
    main()
