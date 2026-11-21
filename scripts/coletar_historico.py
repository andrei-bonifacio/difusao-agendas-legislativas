"""Coleta incremental verificável de proposições da Câmara e pronunciamentos do Senado.

Sem truncamento silencioso: checkpoint mensal e limites explícitos; ao faltar
fonte, registra falha e não produz coeficientes. O corpus é material para a
pesquisa multinível, NÃO a pesquisa completa.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from legis.coleta.rede import ClienteHTTP
from legis.coleta.senado import coletar as coletar_senado

BASE = "https://dadosabertos.camara.leg.br/api/v2"
COLUNAS = ("id", "siglaTipo", "numero", "ano", "dataApresentacao",
           "ementa", "uri", "statusProposicao", "fonte", "coletado_em")


def meses(inicio: date, fim: date):
    atual = inicio.replace(day=1)
    while atual <= fim:
        proximo = (atual.replace(day=28) + timedelta(days=4)).replace(day=1)
        a, b = max(inicio, atual), min(fim, proximo - timedelta(days=1))
        yield a, b
        atual = proximo


def paginas_camara(cliente, inicio, fim, itens=100):
    pagina = 1
    vistos = set()
    while True:
        url = BASE + "/proposicoes"
        resposta = cliente.json(url, {
            "dataInicio": inicio.isoformat(), "dataFim": fim.isoformat(),
            "pagina": pagina, "itens": itens, "ordem": "ASC", "ordenarPor": "id",
        })
        dados = resposta.get("dados")
        if not isinstance(dados, list):
            raise ValueError(f"Resposta inválida: {url} {inicio} {fim} página {pagina}")
        novos_na_pagina = 0
        for item in dados:
            ident = item.get("id")
            if ident is None:
                raise ValueError("Proposição sem ID")
            if ident not in vistos:
                vistos.add(ident)
                novos_na_pagina += 1
                yield item
        if len(dados) == itens and novos_na_pagina == 0:
            raise ValueError("Câmara: página cheia sem novos IDs; paginação repetida/inconsistente")
        if len(dados) < itens:
            break
        pagina += 1
        if pagina > 5000:
            raise RuntimeError("Mais de 5000 páginas no mês; interrompido sem marcar completo")


def gravar_jsonl(caminho, registros):
    with caminho.open("w", encoding="utf-8") as fp:
        for item in registros:
            fp.write(json.dumps(item, ensure_ascii=False, default=str) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inicio", default="2019-01-01")
    p.add_argument("--fim", default="2025-12-31")
    p.add_argument("--saida", type=Path, default=ROOT / "data/historico")
    p.add_argument("--fonte", choices=["camara-proposicoes", "senado-discursos"], required=True)
    p.add_argument("--texto-integral", action="store_true")
    p.add_argument("--intervalo", type=float, default=1.2)
    p.add_argument("--max-meses", type=int, default=0,
                   help="0 = todos; limite positivo = execução de teste, registrada como parcial")
    args = p.parse_args()
    inicio, fim = date.fromisoformat(args.inicio), date.fromisoformat(args.fim)
    if fim < inicio:
        p.error("fim anterior a inicio")
    if args.max_meses < 0:
        p.error("max-meses deve ser não negativo")
    pasta = args.saida / args.fonte
    pasta.mkdir(parents=True, exist_ok=True)
    cliente = ClienteHTTP(intervalo=args.intervalo, tentativas=5)
    agenda = list(meses(inicio, fim))
    agenda = agenda[:args.max_meses] if args.max_meses else agenda
    falhas = []
    total = 0
    for a, b in agenda:
        destino = pasta / f"{a:%Y%m%d}_{b:%Y%m%d}.jsonl"
        marcador = destino.with_suffix(".complete.json")
        if marcador.exists() and destino.exists():
            info = json.loads(marcador.read_text(encoding="utf-8"))
            if info.get("inicio") == a.isoformat() and info.get("fim") == b.isoformat():
                print("SKIP", a, b, info.get("n"), flush=True)
                continue
        try:
            if args.fonte == "camara-proposicoes":
                registros = list(paginas_camara(cliente, a, b))
            else:
                registros = coletar_senado(a, b, incluir_texto=args.texto_integral, cliente=cliente)
            # Gravamos primeiro em arquivo temporário, marcando sucesso só após conclusão.
            tmp = destino.with_suffix(".tmp")
            gravar_jsonl(tmp, registros)
            tmp.replace(destino)
            info = {"inicio": a.isoformat(), "fim": b.isoformat(),
                    "n": len(registros), "fonte": args.fonte,
                    "texto_integral_solicitado": args.texto_integral}
            marcador.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
            total += len(registros)
            print("OK", a, b, len(registros), flush=True)
        except Exception as exc:
            falhas.append({"inicio": a.isoformat(), "fim": b.isoformat(),
                           "erro": repr(exc)})
            print("FALHA", a, b, repr(exc), flush=True)
    resumo = {"fonte": args.fonte, "inicio": args.inicio, "fim": args.fim,
              "meses_solicitados": len(list(meses(inicio, fim))),
              "meses_processados_nesta_execucao": len(agenda),
              "novos_registros": total, "falhas": falhas,
              "cobertura_completa": not falhas and len(agenda) == len(list(meses(inicio, fim)))}
    (pasta / "manifesto_execucao.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print("MANIFESTO", json.dumps(resumo, ensure_ascii=False), flush=True)
    if falhas:
        sys.exit(2)


if __name__ == "__main__":
    main()
