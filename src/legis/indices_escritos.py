"""Descoberta auditável de URLs de pronunciamentos integrais da ALMG.

Não garante cobertura integral: mesmo uma última página sem "próxima" precisa
ser confrontada com o acervo/contagens oficiais antes de fechar um mês.
Esta etapa gera manifestos candidatos, não falas analíticas.
"""
from __future__ import annotations

from datetime import date
import hashlib
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from legis.registros_escritos import descobrir_links_almg


INDICE_ALMG = "https://www.almg.gov.br/atividade-parlamentar/plenario/pronunciamentos"


def pagina_tem_proxima(html: bytes) -> bool:
    sopa = BeautifulSoup(html, "html.parser")
    for a in sopa.find_all("a", href=True):
        rotulo = " ".join((a.get_text(" ", strip=True), str(a.get("aria-label") or ""))).lower()
        if "próxima" in rotulo or "proxima" in rotulo or rotulo.strip() in ("next", ">"):
            return True
    return False


def descobrir_periodo_almg(cliente, inicio: date, fim: date,
                           max_paginas: int = 5) -> dict:
    """Tenta encontrar os links com filtros oficiais, sem inventar exaustividade."""
    if fim < inicio or not (date(2019, 1, 1) <= inicio <= fim <= date(2025, 12, 31)):
        raise ValueError("Período fora de 2019–2025")
    if not 1 <= max_paginas <= 100:
        raise ValueError("max_paginas deve ficar entre 1 e 100")
    vistos_paginas = set()
    urls = set()
    tentativas = []
    status = "nao_determinado"
    for pagina in range(1, max_paginas + 1):
        parametros = {
            "pesquisou": "true",
            "dataInicio": inicio.strftime("%d/%m/%Y"),
            "dataFim": fim.strftime("%d/%m/%Y"),
            "ordem": 4,
            "pagina": pagina,
        }
        url = INDICE_ALMG + "?" + urlencode(parametros)
        html = cliente.obter(url, accept="text/html")
        digest = hashlib.sha256(html).hexdigest()
        if digest in vistos_paginas:
            status = "paginacao_repetida"
            tentativas.append({"pagina": pagina, "status": status})
            break
        vistos_paginas.add(digest)
        candidatos = descobrir_links_almg(html, INDICE_ALMG, inicio, fim)
        novos = len(set(candidatos) - urls)
        urls.update(candidatos)
        tem_proxima = pagina_tem_proxima(html)
        tentativas.append({
            "pagina": pagina, "status": "pagina_lida",
            "candidatos_deste_recorte": len(candidatos),
            "novos_candidatos": novos, "proxima": tem_proxima,
            "sha256_html": digest,
        })
        if not candidatos and pagina == 1:
            status = "sem_links_verificaveis_na_consulta"
            break
        if not tem_proxima:
            status = "fim_visual_da_paginacao_nao_validado_externamente"
            break
        if novos == 0:
            status = "pagina_sem_novos_ids"
            break
    else:
        status = "limite_max_paginas_atribuido"

    return {
        "casa_id": "almg", "inicio": inicio.isoformat(), "fim": fim.isoformat(),
        "consulta": INDICE_ALMG,
        "status": status,
        "paginas_tentadas": tentativas,
        "documentos_candidatos": len(urls),
        "entrada_extracao": [
            {"casa_id": "almg", "url_fonte": url,
             "formato": "almg_pronunciamento_html",
             "data_documento": url.rstrip("/").split("/")[-2]}
            for url in sorted(urls)
        ],
        "aviso": ("Este resultado NÃO comprova a cobertura integral do período; "
                  "as datas retornadas foram filtradas pela própria URL oficial. "
                  "Não confundir documentos descobertos com falas conferidas."),
    }
