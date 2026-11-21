"""Coleta histórica auditável da Câmara dos Deputados, mês a mês.

Uso: python scripts/coletar_camara_historica.py --inicio 2019-01 --fim 2025-12
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.corpus_multinivel import coletar_mes_camara

COLUNAS = (
    "ano", "mes", "esperados", "com_discursos", "sem_discursos", "erros",
    "discursos", "textos_integrais", "completo", "status",
)


def _periodo(texto: str) -> tuple[int, int]:
    try:
        data = datetime.strptime(texto, "%Y-%m")
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use o formato AAAA-MM") from exc
    return data.year, data.month


def listar_meses(inicio: tuple[int, int], fim: tuple[int, int]) -> list[tuple[int, int]]:
    meses = []
    ano, mes = inicio
    while (ano, mes) <= fim:
        meses.append((ano, mes))
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


def _ler_json(caminho: Path):
    if not caminho.exists():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def linha_mes(saida: Path, ano: int, mes: int, falhou: bool) -> dict:
    """Monta a linha da tabela a partir dos arquivos do mês, não da memória."""
    pasta = Path(saida) / str(ano) / f"{mes:02d}"
    auditoria = _ler_json(pasta / "camara_auditoria.json")
    manifesto = _ler_json(pasta / "manifesto.json") or {}
    fonte = manifesto.get("fontes", {}).get("camara", {})
    if isinstance(auditoria, list):
        esperados = len(auditoria)
        com_discursos = sum(r.get("status") == "ok_com_discursos" for r in auditoria)
        sem_discursos = sum(r.get("status") == "ok_sem_discursos" for r in auditoria)
        erros = sum(r.get("status") == "erro" for r in auditoria)
    else:
        esperados = com_discursos = sem_discursos = erros = ""
    return {
        "ano": ano,
        "mes": mes,
        "esperados": esperados,
        "com_discursos": com_discursos,
        "sem_discursos": sem_discursos,
        "erros": erros,
        "discursos": fonte.get("registros", ""),
        "textos_integrais": fonte.get("com_texto_integral", ""),
        "completo": manifesto.get("cobertura_camara") == "completa",
        "status": fonte.get("status") or ("erro" if falhou else ""),
    }


def escrever_tabela(saida: Path, periodos: list[tuple[int, int]],
                    falhas: set[tuple[int, int]]) -> list[dict]:
    linhas = [linha_mes(saida, ano, mes, (ano, mes) in falhas) for ano, mes in periodos]
    destino = Path(saida) / "cobertura_camara.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent,
                                     suffix=".tmp", delete=False, newline="") as fp:
        temporario = Path(fp.name)
        escritor = csv.DictWriter(fp, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)
    os.replace(temporario, destino)
    return linhas


def main() -> None:
    parser = argparse.ArgumentParser(description="Coleta histórica da Câmara, 2019-2025")
    parser.add_argument("--inicio", type=_periodo, default=(2019, 1))
    parser.add_argument("--fim", type=_periodo, default=(2025, 12))
    parser.add_argument("--limite-deputados", type=int, default=0,
                        help="0 = todos os deputados da legislatura")
    parser.add_argument("--max-paginas", type=int, default=25)
    parser.add_argument("--intervalo", type=float, default=1.2)
    parser.add_argument("--saida", type=Path, default=ROOT / "data/multinivel")
    parser.add_argument("--refazer", action="store_true")
    parser.add_argument("--tabela-somente", action="store_true",
                        help="Reconstrói cobertura_camara.csv a partir dos meses já gravados")
    parser.add_argument("--falhar-se-incompleto", action="store_true")
    args = parser.parse_args()

    if not (2019 <= args.inicio[0] and args.fim[0] <= 2025):
        parser.error("Intervalo permitido: 2019-01 a 2025-12")
    if args.inicio > args.fim:
        parser.error("--inicio deve ser anterior ou igual a --fim")
    if args.limite_deputados < 0 or args.max_paginas < 1:
        parser.error("Limites de coleta precisam ser não negativos e max_paginas >= 1")

    periodos = listar_meses(args.inicio, args.fim)
    if args.tabela_somente:
        linhas = escrever_tabela(args.saida, periodos, set())
        completos = sum(1 for linha in linhas if linha["completo"] is True)
        print("TABELA_CAMARA", json.dumps({
            "meses": len(linhas), "completos": completos,
            "incompletos": len(linhas) - completos,
        }, ensure_ascii=False), flush=True)
        return
    cliente = ClienteHTTP(intervalo=args.intervalo, tentativas=4)
    falhas: set[tuple[int, int]] = set()
    linhas: list[dict] = []
    for ano, mes in periodos:
        try:
            resumo = coletar_mes_camara(
                cliente, ano, mes, args.saida,
                max_paginas=args.max_paginas,
                limite_deputados=args.limite_deputados,
                refazer=args.refazer,
            )
            print("MES", json.dumps(
                {"ano": ano, "mes": mes, "camara": resumo["fonte"]},
                ensure_ascii=False,
            ), flush=True)
        except Exception as exc:
            falhas.add((ano, mes))
            print("MES_ERRO", json.dumps(
                {"ano": ano, "mes": mes, "tipo": type(exc).__name__, "mensagem": str(exc)},
                ensure_ascii=False,
            ), flush=True)
        # A tabela é reescrita a cada mês para que uma queda deixe dados usáveis.
        linhas = escrever_tabela(args.saida, periodos, falhas)

    completos = sum(1 for linha in linhas if linha["completo"] is True)
    discursos = sum(linha["discursos"] for linha in linhas
                    if isinstance(linha["discursos"], int))
    print("EXTRACAO_CAMARA", json.dumps({
        "meses": len(linhas),
        "completos": completos,
        "incompletos": len(linhas) - completos,
        "discursos": discursos,
    }, ensure_ascii=False), flush=True)
    if args.falhar_se_incompleto and completos != len(linhas):
        # Dados parciais já foram preservados e tabelados antes da saída.
        sys.exit(2)


if __name__ == "__main__":
    main()
