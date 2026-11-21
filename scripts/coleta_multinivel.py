"""Execução por ano/mês, manifestos explícitos de sucesso/erro e arquivos por fonte."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.corpus_multinivel import (
    almg_pronunciamentos, camara_proposicoes, cmsp_encerrados, cmsp_projetos,
    coletar_mes_camara, mes_limites, salvar_jsonl, senado_pronunciamentos,
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ano", required=True, type=int)
    p.add_argument("--mes", required=True, type=int)
    p.add_argument("--fontes", nargs="+", default=["senado", "almg", "cmsp_projetos", "camara"])
    p.add_argument("--max-deputados", type=int, default=12,
                   help="0 = todos (coleta completa por mês; requer tempo)")
    p.add_argument("--max-paginas", type=int, default=25)
    p.add_argument("--max-paginas-proposicoes", type=int, default=5000)
    p.add_argument("--com-textos-senado", action="store_true")
    p.add_argument("--intervalo", type=float, default=1.2)
    p.add_argument("--saida", type=Path, default=ROOT / "data/multinivel")
    p.add_argument("--falhar-se-incompleto", action="store_true")
    args = p.parse_args()
    if args.ano < 2019 or args.ano > 2025 or not 1 <= args.mes <= 12:
        p.error("Coleta histórica limitada a 2019-2025")
    inicio, fim = mes_limites(args.ano, args.mes)
    pasta = args.saida / str(args.ano) / f"{args.mes:02d}"
    pasta.mkdir(parents=True, exist_ok=True)
    cliente = ClienteHTTP(intervalo=args.intervalo, tentativas=4)
    arquivo_manifesto = pasta / "manifesto.json"
    anterior = json.loads(arquivo_manifesto.read_text(encoding="utf-8")) if arquivo_manifesto.exists() else {}
    manifesto = {
        "periodo": [inicio.isoformat(), fim.isoformat()],
        "data_extracao": datetime.now(timezone.utc).isoformat(),
        "fontes": dict(anterior.get("fontes", {})),
        "observacao": "Coleta por fonte; discurso integral e resumo não são intercambiáveis",
        "texto_senado": bool(args.com_textos_senado),
        "cobertura_territorial": "ALMG e CMSP não formam cadeia territorial estadual-municipal alinhada",
    }
    # Preserva a cobertura já auditada; só a coleta da Câmara pode alterá-la.
    if "cobertura_camara" in anterior:
        manifesto["cobertura_camara"] = anterior["cobertura_camara"]
    for fonte in args.fontes:
        if fonte == "camara":
            try:
                resumo = coletar_mes_camara(
                    cliente, args.ano, args.mes, args.saida,
                    max_paginas=args.max_paginas,
                    limite_deputados=args.max_deputados,
                )
                manifesto["fontes"]["camara"] = resumo["fonte"]
                manifesto["cobertura_camara"] = resumo["cobertura_camara"]
                print("FONTE_OK", fonte, resumo["fonte"]["registros"], flush=True)
            except Exception as exc:
                manifesto["fontes"][fonte] = {"status": "erro", "tipo": type(exc).__name__,
                                              "mensagem": str(exc)}
                print("FONTE_ERRO", fonte, type(exc).__name__, str(exc), flush=True)
            continue
        try:
            if fonte == "almg":
                registros = almg_pronunciamentos(cliente, inicio, fim)
            elif fonte == "cmsp_projetos":
                registros = cmsp_projetos(cliente, args.ano)
            elif fonte == "cmsp_encerrados":
                brutos = cmsp_encerrados(cliente, args.ano)
                registros = [{"id_registro": f"cmsp_encerrado:{i}", "casa": "cmsp",
                             "tipo_registro": "encerrado_nao_equivale_aprovado",
                             "ano": args.ano, "original": r}
                            for i, r in enumerate(brutos)]
            elif fonte == "senado":
                registros = senado_pronunciamentos(cliente, inicio, fim,
                                                   incluir_texto=args.com_textos_senado)
            elif fonte == "camara_proposicoes":
                registros = camara_proposicoes(cliente, inicio, fim,
                                               limite_paginas=args.max_paginas_proposicoes)
            else:
                raise ValueError("Fonte desconhecida: " + fonte)
            caminho = pasta / f"{fonte}.jsonl"
            salvar_jsonl(caminho, registros)
            manifesto["fontes"][fonte] = {
                "status": "ok", "registros": len(registros),
                "com_texto_integral": sum(bool(r.get("texto")) for r in registros),
                "com_resumo": sum(bool(r.get("resumo")) for r in registros),
                "arquivo": str(caminho.relative_to(args.saida)),
                "escopo": "mensal" if fonte not in ("cmsp_projetos", "cmsp_encerrados") else "anual",
            }
            print("FONTE_OK", fonte, len(registros), flush=True)
        except Exception as exc:
            manifesto["fontes"][fonte] = {"status": "erro", "tipo": type(exc).__name__,
                                          "mensagem": str(exc)}
            print("FONTE_ERRO", fonte, type(exc).__name__, str(exc), flush=True)
    with arquivo_manifesto.open("w", encoding="utf-8") as f:
        json.dump(manifesto, f, ensure_ascii=False, indent=2)
    print("MANIFESTO", json.dumps(manifesto["fontes"], ensure_ascii=False), flush=True)
    if args.falhar_se_incompleto and any(v["status"] != "ok" for v in manifesto["fontes"].values()):
        sys.exit(2)


if __name__ == "__main__":
    main()
