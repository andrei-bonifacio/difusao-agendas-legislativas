"""Coletor piloto dos metadados de discursos na API v2 da Câmara.

Não interpreta transcrições em Base64/RTF como texto puro.
"""
from __future__ import annotations

import json
import time
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://dadosabertos.camara.leg.br/api/v2"
ITENS = 100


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


def coletar_discursos(
    deputado_id: int,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    max_paginas: int = 1,
    requisitar: Callable[[str, dict[str, object]], dict] = obter_json,
) -> list[dict]:
    """Coleta um número explicitamente limitado de páginas (máximo 100 itens cada)."""
    if deputado_id <= 0 or max_paginas < 1:
        raise ValueError("deputado_id deve ser positivo e max_paginas >= 1")
    caminho = "/deputados/" + str(deputado_id) + "/discursos"
    saida: list[dict] = []
    for pagina in range(1, max_paginas + 1):
        parametros: dict[str, object] = {"pagina": pagina, "itens": ITENS, "ordem": "ASC"}
        if data_inicio:
            parametros["dataInicio"] = data_inicio
        if data_fim:
            parametros["dataFim"] = data_fim
        resposta = requisitar(caminho, parametros)
        itens = resposta.get("dados")
        if not isinstance(itens, list):
            raise ValueError("Resposta sem lista 'dados'")
        saida.extend(normalizar(item, deputado_id) for item in itens)
        if len(itens) < ITENS:
            break
    return saida
