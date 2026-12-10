"""Coletor dos discursos da Câmara na API v2, com auditoria por deputado.

A transcrição RTF/Base64 é normalizada pelo módulo de normalização antes de
entrar no corpus. Cada deputado tem um registro de auditoria próprio.
"""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from legis.normalizacao import normalizar_camara

BASE = "https://dadosabertos.camara.leg.br/api/v2"
ITENS = 100

STATUS_COM_DISCURSOS = "ok_com_discursos"
STATUS_SEM_DISCURSOS = "ok_sem_discursos"
STATUS_ERRO = "erro"


def obter_json(caminho: str, parametros: dict[str, object], tentativas: int = 3) -> dict:
    url = BASE + caminho + "?" + urlencode(parametros)
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "PesquisaAgendasLegislativas/0.1"})
    for tentativa in range(tentativas):
        try:
            with urlopen(req, timeout=30) as resposta:
                dados = json.load(resposta)
            if not isinstance(dados, dict) or not isinstance(dados.get("dados"), list):
                raise ValueError("Resposta inesperada da API: campo 'dados' ausente ou inválido")
            return dados
        except (HTTPError, URLError, TimeoutError) as exc:
            # Falhas permanentes de autenticação ou rota não devem ser repetidas.
            if isinstance(exc, HTTPError) and exc.code in (400, 401, 403, 404):
                raise
            if tentativa == tentativas - 1:
                raise
            time.sleep(2 ** tentativa)
    raise RuntimeError("Falha não tratada na requisição")


def normalizar(registro: dict, deputado_id: int) -> dict:
    return {
        "fonte": "camara_deputados",
        "casa": "camara_deputados",
        "id_parlamentar": deputado_id,
        "data_hora": registro.get("dataHoraInicio"),
        "tipo_discurso": registro.get("tipoDiscurso"),
        "sumario": registro.get("sumario"),
        "transcricao_bruta": registro.get("transcricao"),
        "url_original": registro.get("urlTexto"),
        "id_evento": registro.get("idEvento"),
        "registro_original": registro,
    }


def _ordenar(registros: list[dict]) -> list[dict]:
    return sorted(registros, key=lambda r: (r.get("data_hora") or "", r.get("id_registro") or ""))


def auditar_deputado(
    deputado: dict,
    inicio: date,
    fim: date,
    requisitar: Callable[[str, dict[str, object]], dict] = obter_json,
    max_paginas: int = 25,
) -> tuple[list[dict], dict]:
    """Coleta os discursos de um deputado e devolve o registro de auditoria."""
    deputado_id = int(deputado["id"])
    if deputado_id <= 0 or max_paginas < 1:
        raise ValueError("deputado_id deve ser positivo e max_paginas >= 1")
    auditoria = {
        "id_parlamentar": deputado_id,
        "nome": deputado.get("nome"),
        "uf": deputado.get("siglaUf"),
        "partido": deputado.get("siglaPartido"),
        "status": STATUS_SEM_DISCURSOS,
        "paginas_lidas": 0,
        "discursos": 0,
        "textos_integrais": 0,
        "erro": None,
    }
    caminho = "/deputados/" + str(deputado_id) + "/discursos"
    por_id: dict[str, dict] = {}
    truncado = False
    try:
        for pagina in range(1, max_paginas + 1):
            parametros: dict[str, object] = {
                "dataInicio": inicio.isoformat(),
                "dataFim": fim.isoformat(),
                "itens": ITENS,
                "pagina": pagina,
                "ordem": "ASC",
            }
            resposta = requisitar(caminho, parametros)
            itens = resposta.get("dados")
            if not isinstance(itens, list):
                raise ValueError("Resposta sem lista 'dados'")
            auditoria["paginas_lidas"] += 1
            for item in itens:
                registro = normalizar_camara({
                    "id_parlamentar": deputado_id,
                    "idDiscurso": item.get("idDiscurso") or item.get("id"),
                    "data_hora": item.get("dataHoraInicio"),
                    "tipo_discurso": item.get("tipoDiscurso"),
                    "sumario": item.get("sumario"),
                    "transcricao_bruta": item.get("transcricao"),
                    "url_original": item.get("urlTexto") or item.get("uriEvento"),
                    "registro_original": item,
                })
                registro["uf"] = deputado.get("siglaUf")
                registro["nome_orador"] = deputado.get("nome")
                registro["partido"] = deputado.get("siglaPartido")
                por_id.setdefault(registro["id_registro"], registro)
            if len(itens) < ITENS:
                break
        else:
            truncado = True
    except Exception as exc:
        auditoria["erro"] = {"tipo": type(exc).__name__, "mensagem": str(exc)}
    registros = _ordenar(list(por_id.values()))
    auditoria["discursos"] = len(registros)
    auditoria["textos_integrais"] = sum(r.get("texto") is not None for r in registros)
    if truncado:
        auditoria["erro"] = {
            "tipo": "Truncamento",
            "mensagem": f"Paginação interrompida em {max_paginas} páginas",
        }
    if auditoria["erro"] is not None:
        auditoria["status"] = STATUS_ERRO
    elif registros:
        auditoria["status"] = STATUS_COM_DISCURSOS
    else:
        auditoria["status"] = STATUS_SEM_DISCURSOS
    return registros, auditoria


def coletar_deputados(
    deputados: list[dict],
    inicio: date,
    fim: date,
    requisitar: Callable[[str, dict[str, object]], dict] = obter_json,
    max_paginas: int = 25,
    limite_deputados: int = 0,
) -> tuple[list[dict], list[dict]]:
    """Coleta todos os deputados da lista, isolando falhas por deputado.

    Devolve (registros, auditoria) com registros deduplicados por id_registro.
    """
    if limite_deputados < 0:
        raise ValueError("limite_deputados não pode ser negativo")
    if limite_deputados:
        deputados = deputados[:limite_deputados]
    registros: list[dict] = []
    auditoria: list[dict] = []
    for deputado in deputados:
        lidos, registro = auditar_deputado(
            deputado, inicio, fim, requisitar=requisitar, max_paginas=max_paginas,
        )
        registros.extend(lidos)
        auditoria.append(registro)
    unicos: dict[str, dict] = {}
    for registro in registros:
        unicos.setdefault(registro["id_registro"], registro)
    return _ordenar(list(unicos.values())), auditoria
