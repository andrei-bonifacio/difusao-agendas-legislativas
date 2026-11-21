"""Coleta histórica oficial por meses (ALMG) e por ano (CMSP), 2019–2025."""
from __future__ import annotations

import argparse
import hashlib
import os
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.corpus_multinivel import (
    almg_pronunciamentos, camara_proposicoes, cmsp_encerrados, cmsp_projetos,
    mes_limites, salvar_jsonl
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fonte", choices=("almg","cmsp_projetos","cmsp_encerrados","camara_proposicoes"), required=True)
    p.add_argument("--inicio", type=int, default=2019)
    p.add_argument("--fim", type=int, default=2025)
    p.add_argument("--destino", type=Path, default=ROOT / "data/multinivel")
    p.add_argument("--max-paginas-proposicoes", type=int, default=5000)
    args = p.parse_args()
    if not (2019 <= args.inicio <= args.fim <= 2025):
        p.error("Intervalo permitido: 2019–2025")
    cliente = ClienteHTTP(intervalo=1.5, tentativas=5)
    total = 0
    falhas = 0
    for ano in range(args.inicio, args.fim + 1):
        meses = range(1,13) if args.fonte in ("almg","camara_proposicoes") else [1]
        for mes in meses:
            inicio, fim = mes_limites(ano, mes)
            pasta = args.destino / str(ano) / f"{mes:02d}"
            pasta.mkdir(parents=True, exist_ok=True)
            dados_path = pasta / f"{args.fonte}.jsonl"
            manifesto_path = pasta / f"manifesto_{args.fonte}.json"
            if args.fonte == "camara_proposicoes" and manifesto_path.exists() and dados_path.exists():
                anterior = json.loads(manifesto_path.read_text(encoding="utf-8"))
                info = anterior.get("fontes", {}).get(args.fonte, {})
                soma_atual = hashlib.sha256(dados_path.read_bytes()).hexdigest()
                if info.get("status") == "ok" and info.get("sha256") == soma_atual:
                    print("SKIP_VALIDADO", args.fonte, ano, mes, info.get("registros"), flush=True)
                    continue
            manifest = {
                "periodo": [inicio.isoformat(), fim.isoformat()],
                "data_extracao": datetime.now(timezone.utc).isoformat(),
                "cobertura_camara": "nao_coletada",
                "texto_senado": False,
                "fontes": {},
            }
            try:
                if args.fonte == "almg":
                    dados = almg_pronunciamentos(cliente, inicio, fim)
                elif args.fonte == "camara_proposicoes":
                    dados = camara_proposicoes(cliente, inicio, fim,
                                              limite_paginas=args.max_paginas_proposicoes)
                elif args.fonte == "cmsp_projetos":
                    dados = cmsp_projetos(cliente, ano)
                else:
                    brutos = cmsp_encerrados(cliente, ano)
                    dados = [{"id_registro": "cmsp:encerrado:"+str(r.get("chave", i)),
                              "original": r, "casa":"cmsp", "ano":ano,
                              "tipo_registro":"encerrado_nao_equivale_aprovado"}
                             for i, r in enumerate(brutos)]
                if args.fonte == "camara_proposicoes":
                    temporario = dados_path.with_suffix(".jsonl.tmp")
                    salvar_jsonl(temporario, dados)
                    os.replace(temporario, dados_path)
                else:
                    salvar_jsonl(dados_path, dados)
                total += len(dados)
                manifest["fontes"][args.fonte] = {
                    "status": "ok",
                    "registros": len(dados),
                    "com_texto_integral": sum(bool(r.get("texto")) for r in dados),
                    "com_resumo": sum(bool(r.get("resumo")) for r in dados),
                    "arquivo": f"{ano}/{mes:02d}/{args.fonte}.jsonl",
                    "escopo": "mensal" if args.fonte in ("almg", "camara_proposicoes") else "anual",
                    **({"sha256": hashlib.sha256(dados_path.read_bytes()).hexdigest()}
                       if args.fonte == "camara_proposicoes" else {}),
                }
            except Exception as e:
                falhas += 1
                manifest["fontes"][args.fonte] = {
                    "status": "erro", "motivo": type(e).__name__, "descricao": str(e)
                }
            manifesto_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            print("PERIODO", args.fonte, ano, mes,
                  json.dumps(manifest["fontes"][args.fonte], ensure_ascii=False), flush=True)
    print("EXTRACAO_HISTORICA",json.dumps({"fonte": args.fonte,
           "total": total, "periodos_com_erro": falhas},ensure_ascii=False),flush=True)
    if falhas:
        # Não apagar dados parciais: workflow deve arquivar antes de sinalizar falhas.
        (args.destino / f"pendencias_{args.fonte}.json").write_text(
            json.dumps({"fonte":args.fonte, "periodos_com_erro": falhas},indent=2),encoding="utf-8"
        )


if __name__ == "__main__":
    main()
