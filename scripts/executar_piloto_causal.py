"""Amostra de deputados e estimação DiD de agenda legislativa federal."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.coleta.camara import BASE as BASE_CAMARA
from legis.coleta.rede import ClienteHTTP
from legis.normalizacao import normalizar_camara
from legis.piloto_causal import INICIO, FIM, UFS, analisar_piloto, painel_balanceado


def amostrar_deputados(cliente: ClienteHTTP, por_uf: int) -> list[dict]:
    if por_uf < 2:
        raise ValueError("É necessário selecionar ao menos dois deputados por UF")
    encontrados = {}
    pagina = 1
    while pagina <= 30:
        resp = cliente.json(BASE_CAMARA + "/deputados", {
            "idLegislatura": 57, "pagina": pagina, "itens": 100,
            "ordem": "ASC", "ordenarPor": "id",
        })
        itens = resp.get("dados")
        if not isinstance(itens, list):
            raise ValueError("API da Câmara retornou lista de deputados inválida")
        for item in itens:
            ident = item.get("id")
            uf = item.get("siglaUf")
            if ident and uf in UFS:
                encontrados[str(ident)] = {
                    "id": str(ident), "nome": item.get("nome", ""),
                    "siglaUf": uf, "url": item.get("uri", ""),
                }
        if len(itens) < 100:
            break
        pagina += 1
    else:
        raise ValueError("Limite de paginação atingido na listagem de deputados")
    saida = []
    for uf in UFS:
        possiveis = [p for p in encontrados.values() if p["siglaUf"] == uf]
        if len(possiveis) < por_uf:
            raise ValueError(f"Somente {len(possiveis)} deputados disponíveis para {uf}; esperados {por_uf}")
        possiveis.sort(key=lambda p: hashlib.sha256(
            f"piloto-enchentes-2024-v1:{p['id']}".encode("utf-8")).hexdigest())
        saida.extend(possiveis[:por_uf])
    return saida


def coletar_parlamentar(cliente: ClienteHTTP, deputado: dict, max_paginas: int) -> list[dict]:
    total = []
    caminho = f"/deputados/{deputado['id']}/discursos"

    def consultar(pagina: int) -> list:
        resp = cliente.json(BASE_CAMARA + caminho, {
            "dataInicio": INICIO.isoformat(), "dataFim": FIM.isoformat(),
            "pagina": pagina, "itens": 100, "ordem": "ASC",
        })
        itens = resp.get("dados")
        if not isinstance(itens, list):
            raise ValueError("API da Câmara retornou lista de discursos inválida")
        return itens

    for pagina in range(1, max_paginas + 1):
        itens = consultar(pagina)
        for item in itens:
            orig = {
                "id_parlamentar": deputado["id"],
                "data_hora": item.get("dataHoraInicio"),
                "tipo_discurso": item.get("tipoDiscurso"),
                "sumario": item.get("sumario"),
                "transcricao_bruta": item.get("transcricao"),
                "url_original": item.get("urlTexto") or item.get("uriEvento"),
                "registro_original": item,
            }
            convertido = normalizar_camara(orig)
            convertido["nome_orador"] = deputado["nome"]
            convertido["uf"] = deputado["siglaUf"]
            total.append(convertido)
        if len(itens) < 100:
            return total
    # A última página cheia não prova truncamento; só a existência de uma
    # página seguinte com itens indica que a amostra foi cortada.
    if consultar(max_paginas + 1):
        raise ValueError(f"Deputado {deputado['id']}: limite de {max_paginas} páginas atingido; não usar amostra truncada")
    return total


def salvar_csv(caminho: Path, registros: list[dict], campos: list[str]) -> None:
    with caminho.open("w", encoding="utf-8", newline="") as fp:
        gravador = csv.DictWriter(fp, fieldnames=campos, extrasaction="ignore")
        gravador.writeheader()
        gravador.writerows(registros)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--deputados-por-uf", type=int, default=12)
    parser.add_argument("--max-paginas", type=int, default=5)
    parser.add_argument("--intervalo", type=float, default=1.0)
    parser.add_argument("--saida", type=Path, default=ROOT / "piloto/outputs")
    args = parser.parse_args()
    if args.max_paginas < 1:
        parser.error("max-paginas precisa ser >= 1")
    args.saida.mkdir(parents=True, exist_ok=True)
    cliente = ClienteHTTP(intervalo=args.intervalo, tentativas=4)
    pessoas = amostrar_deputados(cliente, args.deputados_por_uf)
    print("Parlamentares selecionados:", len(pessoas), flush=True)
    discursos = []
    for indice, parlamentar in enumerate(pessoas, 1):
        observacoes = coletar_parlamentar(cliente, parlamentar, args.max_paginas)
        discursos.extend(observacoes)
        print(f"{indice}/{len(pessoas)} {parlamentar['siglaUf']} ID {parlamentar['id']}: {len(observacoes)}", flush=True)
    painel = painel_balanceado(pessoas, discursos)
    resultado = analisar_piloto(painel)
    resultado["amostra"]["coletados_brutos"] = len(discursos)
    resultado["amostra"]["integral_disponivel"] = sum(bool(d.get("texto")) for d in discursos)
    resultado["amostra"]["sem_fonte_url"] = sum(not d.get("url_fonte") for d in discursos)
    resultado["amostra"]["ids_oradores"] = len({d.get("id_orador") for d in discursos})
    resultado["proveniencia"] = {
        "fonte": BASE_CAMARA + "/deputados/{id}/discursos",
        "listagem": BASE_CAMARA + "/deputados?idLegislatura=57",
        "data_inicio": INICIO.isoformat(),
        "data_fim": FIM.isoformat(),
        "por_uf": args.deputados_por_uf,
        "max_paginas_por_parlamentar": args.max_paginas,
        "selecao": "primeiros N por hash estável de id dentro de UF, legislatura 57",
        "restricao": "a listagem atual da legislatura não verifica exercício do mandato em 2024",
        "estado_da_inferencia": "exploratoria; sem reivindicacao causal conclusiva",
    }
    salvar_csv(args.saida / "painel_deputado_semana.csv", painel,
               ["id_deputado", "nome", "uf", "tratado", "semana", "pos",
                "discursos", "discursos_com_texto", "discursos_tema",
                "discursos_placebo", "falou_tema", "falou_placebo"])
    salvar_csv(args.saida / "parlamentares.csv", pessoas, ["id", "nome", "siglaUf", "url"])
    exemplos = []
    for d in discursos:
        if d.get("texto"):
            exemplos.append({
                "data_hora": d["data_hora"], "uf": d["uf"], "nome": d["nome_orador"],
                "url_fonte": d["url_fonte"],
                "trecho": " ".join(d["texto"].split())[:240],
            })
        if len(exemplos) >= 200:
            break
    salvar_csv(args.saida / "amostra_trechos.csv", exemplos,
               ["data_hora", "uf", "nome", "url_fonte", "trecho"])
    with (args.saida / "resultado.json").open("w", encoding="utf-8") as fp:
        json.dump(resultado, fp, ensure_ascii=False, indent=2)
    print("PILOTO_RESULTADO " + json.dumps({
        "n_parlamentares": resultado["amostra"]["n_parlamentares"],
        "n_discursos": resultado["amostra"]["n_discursos"],
        "integral_disponivel": resultado["amostra"]["integral_disponivel"],
        "did_pontos_percentuais": round(resultado["principal"]["did"] * 100, 3),
        "placebo_educacao_pp": round(resultado["placebo_educacao"]["did"] * 100, 3),
        "pretrend_pp": round(resultado["pre_tendencia_4x4"] * 100, 3),
        "frac_sem_fala": round(resultado["amostra"]["frac_sem_fala"], 3),
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
