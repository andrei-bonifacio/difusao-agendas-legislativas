"""Audita universo nacional e reconcilia arquivos textuais/audiovisuais locais.

Uso:
  python scripts/auditar_dupla_validacao.py --saida resultados/auditoria_nacional
  python scripts/auditar_dupla_validacao.py --fontes fontes.jsonl \
      --intervencoes intervencoes.jsonl --saida resultados/auditoria_nacional

A execução sem JSONL gera inventário, NÃO coleta material remoto.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.validacao_dupla import (
    carregar_inventario, conciliar_intervencoes, parear_sessoes,
)


def ler_jsonl(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as arq:
        return [json.loads(linha) for linha in arq if linha.strip()]


def gravar_jsonl(caminho: Path, itens: list[dict]) -> None:
    with caminho.open("w", encoding="utf-8") as arq:
        for item in itens:
            arq.write(json.dumps(item, ensure_ascii=False) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fontes", type=Path, help="JSONL de documentos/vídeos com metadados de sessão")
    p.add_argument("--intervencoes", type=Path, help="JSONL de intervenções extraídas das fontes")
    p.add_argument("--saida", type=Path, default=ROOT / "resultados/auditoria_nacional")
    args = p.parse_args()
    casas = carregar_inventario()
    args.saida.mkdir(parents=True, exist_ok=True)

    with (args.saida / "inventario_53_casas.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as arq:
        nomes = ["id", "nome", "esfera", "uf", "capital", "municipio",
                 "fonte_escrita_url", "fonte_audiovisual_url", "situacao_cobertura"]
        writer = csv.DictWriter(arq, fieldnames=nomes)
        writer.writeheader()
        for casa in casas:
            writer.writerow({k: casa.get(k) for k in nomes})

    fontes = ler_jsonl(args.fontes) if args.fontes else []
    intervencoes = ler_jsonl(args.intervencoes) if args.intervencoes else []
    ids = {r["id"] for r in casas}
    for r in fontes + intervencoes:
        casa_id = r.get("casa_id")
        if casa_id not in ids:
            raise ValueError(f"Instituição fora do inventário: {casa_id}")

    pares = parear_sessoes(fontes)
    falas = conciliar_intervencoes(intervencoes)
    gravar_jsonl(args.saida / "sessoes_candidatas.jsonl", pares)
    gravar_jsonl(args.saida / "intervencoes_conciliadas.jsonl", falas)

    resumo = {
        "periodo_alvo": "2019-2025",
        "instituicoes_no_universo": len(casas),
        "casas_estaduais": sum(r["esfera"] == "estadual" for r in casas),
        "casa_distrital": sum(r["esfera"] == "distrital" for r in casas),
        "camaras_capitais": sum(r["esfera"] == "municipal_capital" for r in casas),
        "fontes_recebidas": len(fontes),
        "candidatos_de_pareamento_de_sessoes": len(pares),
        "intervencoes_recebidas": len(intervencoes),
        "intervencoes_analiticas_conciliadas": sum(r["incluida_analise"] for r in falas),
        "intervencoes_pendentes": sum(not r["incluida_analise"] for r in falas),
        "observacao": (
            "Instituição inventariada não indica coleta concluída; pareamento "
            "de sessões é candidato, não prova de identidade das falas. "
            "Nenhuma gravação foi baixada ou transcrita por este script."
        ),
    }
    (args.saida / "resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(resumo, ensure_ascii=False))


if __name__ == "__main__":
    main()
