"""Exportação oficial anual das proposições da ALMG (2019–2025)."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.corpus_multinivel import salvar_jsonl


def data_iso_br(data: str | None) -> str | None:
    if not data:
        return None
    data = str(data).strip()
    for f in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(data[:10], f).date().isoformat()
        except ValueError:
            continue
    return None


def interpretar_situacao(texto: str | None) -> str:
    """Situação do snapshot, não data de aprovação."""
    s = (texto or "").upper()
    if "TNJUR" in s or "TNJVP" in s or "TRANSFORMADO EM NORMA" in s:
        return "convertido_em_norma"
    if "RJTDO" in s or "REJEITAD" in s:
        return "rejeitado"
    if "RETRA" in s or "RETIRAD" in s:
        return "retirado"
    return "outro_ou_pendente"


def ler_csv(bruto: bytes) -> list[dict]:
    texto = bruto.decode("utf-8-sig")
    try:
        delimitador = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t").delimiter
    except csv.Error:
        delimitador = ","
    dados = list(csv.DictReader(io.StringIO(texto), delimiter=delimitador))
    if not dados:
        raise ValueError("Exportação ALMG sem registros")
    if "Codigo" not in dados[0] or "Ementa" not in dados[0]:
        raise ValueError("Colunas do CSV ALMG inesperadas: " + repr(list(dados[0])[:12]))
    return dados


def coletar_ano(cliente: ClienteHTTP, ano: int) -> tuple[list[dict], str]:
    url = f"https://dadosabertos.almg.gov.br/arquivo/proposicoes/download?ano={ano}&tipo=CSV"
    bruto = cliente.obter(url, accept="text/csv")
    if not bruto:
        raise ValueError("resposta_sem_conteudo_204_ou_zero_bytes")
    dados = ler_csv(bruto)
    saida = []
    for item in dados:
        codigo = item.get("Codigo")
        if not codigo:
            continue
        dt = data_iso_br(item.get("DataPublicacao"))
        situacao = str(item.get("Situacao") or "")
        saida.append({
            "id_registro": "almg_proposicao:" + str(codigo).replace(" ", "_"),
            "casa": "almg", "esfera": "estadual", "uf": "MG",
            "data_hora": dt,
            "ano": ano,
            "tipo_registro": "proposicao",
            "tipo_projeto": item.get("SiglaTipoProposicao"),
            "resumo": item.get("Ementa"),
            "texto": None,
            "qualidade_texto": "ementa_oficial",
            "situacao_snapshot": situacao,
            "desfecho_snapshot": interpretar_situacao(situacao),
            "data_ultima_acao": data_iso_br(item.get("DataUltimaAcao")),
            "url_fonte": url,
            "link_textos": item.get("LinkTextos"),
            "id_externo": codigo,
            "original": item,
        })
    return saida, url


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inicio", type=int, default=2019)
    p.add_argument("--fim", type=int, default=2025)
    p.add_argument("--destino", type=Path, default=ROOT / "data/multinivel")
    args = p.parse_args()
    if not (2019 <= args.inicio <= args.fim <= 2025):
        p.error("Intervalo fora de 2019–2025")
    cliente = ClienteHTTP(intervalo=1.5, tentativas=5)
    total = 0
    ocorrencias = []
    for ano in range(args.inicio, args.fim+1):
        try:
            itens, url = coletar_ano(cliente, ano)
            print("ALMG_PROPOSICOES", ano, len(itens), flush=True)
            por_mes = {m: [] for m in range(1,13)}
            sem_data = 0
            for item in itens:
                data = item.get("data_hora")
                if data and data.startswith(str(ano)):
                    por_mes[int(data[5:7])].append(item)
                else:
                    sem_data += 1
            for mes, registros in por_mes.items():
                pasta = args.destino / str(ano) / f"{mes:02d}"
                pasta.mkdir(parents=True, exist_ok=True)
                salvar_jsonl(pasta / "almg_proposicoes.jsonl", registros)
                manifesto = {
                    "periodo": [f"{ano}-{mes:02d}-01", f"{ano}-{mes:02d}-28"],
                    "data_extracao": datetime.now(timezone.utc).isoformat(),
                    "cobertura_camara": "nao_coletada",
                    "texto_senado": False,
                    "fontes": {"almg_proposicoes": {
                        "status": "ok", "registros": len(registros),
                        "com_resumo": sum(bool(r["resumo"]) for r in registros),
                        "com_texto_integral": 0,
                        "arquivo": f"{ano}/{mes:02d}/almg_proposicoes.jsonl",
                        "exportacao": url,
                        "desfecho": "situacao_atual_da_proposicao_na_data_da_extracao",
                    }},
                }
                (pasta / "manifesto_almg_proposicoes.json").write_text(
                    json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            total += len(itens)
            if sem_data:
                print("ALMG_SEM_DATA", ano, sem_data, flush=True)
        except Exception as exc:
            ocorrencias.append({"ano": ano, "tipo": type(exc).__name__, "motivo": str(exc)})
            print("ALMG_PROPOSICOES_ERRO", ano, type(exc).__name__, str(exc), flush=True)
    args.destino.mkdir(parents=True, exist_ok=True)
    status = {
        "fonte": "ALMG CSV anual de proposições",
        "anos_consultados": list(range(args.inicio, args.fim + 1)),
        "registros_recebidos": total,
        "status": "indisponivel" if total == 0 else ("parcial" if ocorrencias else "disponivel"),
        "falhas": ocorrencias,
        "observacao": "Indisponibilidade da fonte não representa zero proposições; dados não foram imputados.",
    }
    (args.destino / "status_exportacao_almg_proposicoes.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("ALMG_PROPOSICOES_STATUS", json.dumps(status, ensure_ascii=False), flush=True)
    resumo = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumo:
        with open(resumo, "a", encoding="utf-8") as f:
            f.write("### ALMG: exportação anual de proposições\\n\\n")
            f.write(f"**Estado:** {status['status']} · **Registros recebidos:** {total}\\n\\n")
            f.write("Não foram imputados zeros nem classificadas ausências como rejeição de projetos.\\n")
    if ocorrencias:
        print("::warning::ALMG: consulte status_exportacao_almg_proposicoes.json; há períodos sem dados")
    inesperados = [x for x in ocorrencias if x["motivo"] != "resposta_sem_conteudo_204_ou_zero_bytes"]
    if inesperados:
        raise RuntimeError("Falhas inesperadas de coleta: consulte status_exportacao_almg_proposicoes.json")


if __name__ == "__main__":
    main()
