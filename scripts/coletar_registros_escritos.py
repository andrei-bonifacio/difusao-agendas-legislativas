"""Coletar registros escritos oficiais selecionados com trilha de auditoria.

Exemplo:
  python scripts/coletar_registros_escritos.py \
    --entrada config/amostra_documentos_escritos.jsonl --limite 1 \
    --saida data/registros_escritos_piloto

Esta rotina NÃO infere que todas as sessões de uma casa foram coletadas.
A coleta nacional virá por índices/páginas validados de cada casa nos PRs seguintes.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.rede import ClienteHTTP
from legis.registros_escritos import (
    auditar_fontes_documentais,
    carregar_politica,
    extrair_documento,
    validar_url_oficial,
)
from legis.validacao_dupla import carregar_inventario


def ler_jsonl(arquivo: Path) -> list[dict]:
    with arquivo.open(encoding="utf-8") as fp:
        return [json.loads(linha) for linha in fp if linha.strip()]


def gravar_jsonl(arquivo: Path, itens: list[dict]) -> None:
    temp = arquivo.with_suffix(arquivo.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as fp:
        for r in itens:
            fp.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(temp, arquivo)


def cobertura_nacional(casas: list[dict], eventos: list[dict], saida: Path) -> None:
    """Células sem fonte permanecem NAO COLETADAS; 1 PDF não preenche um ano."""
    agregado = defaultdict(list)
    for r in eventos:
        agregado[(r["casa_id"], str(r.get("data_documento") or "")[:4])].append(r)

    with (saida / "cobertura_53_casas_2019_2025.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as fp:
        colunas = ("casa_id", "uf", "esfera", "ano", "status",
                   "documentos_ok_amostra", "documentos_erro_amostra")
        escritor = csv.DictWriter(fp, fieldnames=colunas)
        escritor.writeheader()
        for casa in casas:
            for ano in range(2019, 2026):
                registros = agregado.get((casa["id"], str(ano)), [])
                n_ok = sum(x["status"] == "ok" for x in registros)
                n_erro = len(registros) - n_ok
                estado = ("amostra_documental_nao_exaustiva" if n_ok else
                          "tentativa_com_erro" if n_erro else
                          "nao_coletado")
                escritor.writerow({
                    "casa_id": casa["id"], "uf": casa["uf"],
                    "esfera": casa["esfera"], "ano": ano, "status": estado,
                    "documentos_ok_amostra": n_ok, "documentos_erro_amostra": n_erro,
                })


def executar(fontes: list[dict], saida: Path, cliente: ClienteHTTP) -> dict:
    politica = carregar_politica()
    casas = carregar_inventario()
    saida.mkdir(parents=True, exist_ok=True)
    brutos_dir = saida / "brutos"
    brutos_dir.mkdir(parents=True, exist_ok=True)
    eventos, registros = [], []
    vistos = set()

    for f in fontes:
        casa = str(f.get("casa_id") or "")
        url = str(f.get("url_fonte") or "")
        data = str(f.get("data_documento") or "")[:10]
        evento = {"casa_id": casa, "url_fonte": url, "data_documento": data}
        try:
            validar_url_oficial(casa, url, politica)
            # Erros são explícitos, não convertidos para ano com zero pronunciamentos.
            date.fromisoformat(data)
            if not ("2019-01-01" <= data <= "2025-12-31"):
                raise ValueError("Data fora do intervalo histórico")
            chave = (casa, url)
            if chave in vistos:
                evento["status"] = "duplicata_na_lista"
                # Não fazer duas chamadas nem considerar duplicata como falha de cobertura.
                eventos.append(evento)
                continue
            vistos.add(chave)
            bruto = cliente.obter(url, accept="text/html,application/pdf")
            registro = extrair_documento(f, bruto, politica)
            hash_bruto = registro["sha256_original"]
            extensao = "pdf" if f["formato"] == "pdf" else "html"
            caminho = brutos_dir / f"{hash_bruto}.{extensao}"
            if not caminho.exists():
                temp = caminho.with_suffix(caminho.suffix + ".tmp")
                temp.write_bytes(bruto)
                os.replace(temp, caminho)
            registro["arquivo_original"] = str(caminho.relative_to(saida))
            registros.append(registro)
            evento.update(status="ok", id_fonte=registro["id_fonte"],
                          sha256=hash_bruto, caracteres=len(registro["texto"]))
        except Exception as exc:
            # Um erro de rede não prova ausência de documento no portal.
            motivo = getattr(exc, "reason", None)
            codigo_rede = getattr(motivo, "errno", None)
            falha_rede = isinstance(exc, (URLError, TimeoutError, ConnectionError))
            evento.update(
                status="erro",
                categoria_erro="rede_indisponivel" if falha_rede else "extracao_ou_fonte",
                tipo_erro=type(exc).__name__,
                errno_rede=codigo_rede if falha_rede else None,
                motivo=str(exc),
            )
        eventos.append(evento)
        print("DOCUMENTO", casa, data, evento["status"],
              evento.get("categoria_erro", ""),
              evento.get("tipo_erro", ""), evento.get("motivo", ""),
              url, flush=True)

    gravar_jsonl(saida / "documentos_escritos.jsonl", registros)
    # Catálogo compatível com o pareamento de sessões do PR10. Sem data/número
    # de sessão verificados, a fonte não será pareada automaticamente.
    gravar_jsonl(saida / "fontes_para_pareamento.jsonl", [{
        chave: r.get(chave) for chave in (
            "id_fonte", "casa_id", "modalidade", "url_fonte",
            "id_sessao", "data_sessao", "tipo_sessao", "numero_sessao",
            "legislatura",
        )
    } for r in registros])
    gravar_jsonl(saida / "auditoria_documentos.jsonl", eventos)
    cobertura_nacional(casas, eventos, saida)
    auditoria = auditar_fontes_documentais(
        [x for x in eventos if x["status"] != "duplicata_na_lista"]
    )
    auditoria.update({
        "erros_de_rede": sum(e.get("categoria_erro") == "rede_indisponivel" for e in eventos),
        "erros_de_extracao": sum(e.get("categoria_erro") == "extracao_ou_fonte" for e in eventos),
        "universo_institucional": len(casas),
        "periodo_alvo": "2019-2025",
        "documentos_distintos_extraidos": len(registros),
        "intervencoes_individualizadas": 0,
        "advertencia": ("Registro de documento NÃO constitui prova de cobertura "
                        "de sessão, ano ou instituição. A segmentação de falas "
                        "e dupla validação ainda são etapas posteriores."),
    })
    (saida / "resumo.json").write_text(
        json.dumps(auditoria, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("RESUMO", json.dumps(auditoria, ensure_ascii=False), flush=True)
    return auditoria


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entrada", type=Path, required=True, help="JSONL de URLs documentais oficiais verificadas")
    p.add_argument("--saida", type=Path, default=ROOT / "data/registros_escritos")
    p.add_argument("--limite", type=int, default=0,
                   help="0 = todas as URLs fornecidas; não significa coleção exaustiva")
    p.add_argument("--intervalo", type=float, default=1.5)
    p.add_argument("--tentativas", type=int, default=3,
                   help="Sondagem de disponibilidade pode usar 1 tentativa")
    p.add_argument("--timeout", type=float, default=45,
                   help="Segundos de espera por requisição (padrão: 45)")
    args = p.parse_args()
    if args.limite < 0:
        p.error("--limite deve ser >= 0")
    dados = ler_jsonl(args.entrada)
    if args.limite:
        dados = dados[:args.limite]
    result = executar(
        dados, args.saida,
        ClienteHTTP(intervalo=args.intervalo, tentativas=args.tentativas,
                    timeout=args.timeout),
    )
    if result["documentos_com_erro"]:
        # 3 = todas as tentativas falharam por rede; 2 = houve falha de
        # extração/estrutura. Nenhum dos dois significa cobertura.
        sys.exit(3 if result["documentos_extraidos"] == 0
                 and result["erros_de_rede"] == result["documentos_com_erro"]
                 else 2)


if __name__ == "__main__":
    main()
