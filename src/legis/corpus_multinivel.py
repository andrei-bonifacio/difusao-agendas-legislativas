"""Coleta e padronização de registros oficiais de múltiplos níveis.

Não substitui textos ausentes por ementas. APIs de proveniência distinta são
guardadas separadamente. Todas as rotas são documentadas e utilizam limites.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from legis.armazenamento import ler_jsonl
from legis.coleta.camara import STATUS_ERRO, STATUS_SEM_DISCURSOS, coletar_deputados
from legis.coleta.rede import ClienteHTTP
from legis.coleta.senado import coletar as discursos_senado

CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
ALMG = "https://dadosabertos.almg.gov.br/api/v2"
CMSP = "https://splegisws.saopaulo.sp.leg.br/ws/ws2.asmx"


def mes_limites(ano: int, mes: int) -> tuple[date, date]:
    inicio = date(ano, mes, 1)
    proximo = date(ano + (mes == 12), mes % 12 + 1, 1)
    return inicio, proximo - timedelta(days=1)


def nome_xml(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def texto_xml(item: ET.Element, nome: str) -> str | None:
    for elem in item.iter():
        if nome_xml(elem.tag) == nome.lower() and elem.text:
            return elem.text.strip()
    return None


def almg_pronunciamentos(cliente: ClienteHTTP, inicio: date, fim: date,
                         max_paginas: int = 80) -> list[dict]:
    """Resultado institucional: metadados/resumos, NÃO íntegra da fala."""
    saida = []
    for pagina in range(1, max_paginas + 1):
        params = {
            "ini": inicio.strftime("%Y%m%d"),
            "fim": fim.strftime("%Y%m%d"),
            "tp": 100,
            "p": pagina,
        }
        url = ALMG + "/pronunciamentos/pesquisa/direcionada"
        bruto = cliente.obter(url + "?" + __import__("urllib.parse", fromlist=["urlencode"]).urlencode(params),
                              accept="application/xml")
        raiz = ET.fromstring(bruto)
        itens = [item for item in raiz.iter() if nome_xml(item.tag) == "pronunciamento"]
        if not itens:
            return saida
        for item in itens:
            controle = texto_xml(item, "controle")
            data = texto_xml(item, "dataPronunciamento")
            resumo = texto_xml(item, "resumo")
            if not controle:
                raise ValueError("ALMG: pronunciamento sem controle")
            saida.append({
                "id_registro": "almg:" + controle, "casa": "almg",
                "esfera": "estadual", "uf": "MG",
                "id_orador": None, "nome_orador": texto_xml(item, "autor"),
                "partido": texto_xml(item, "partido"),
                "data_hora": data, "texto": None, "resumo": resumo,
                "assunto": texto_xml(item, "assunto"),
                "tipo_registro": texto_xml(item, "tipo"),
                "url_fonte": url + "?" + __import__("urllib.parse", fromlist=["urlencode"]).urlencode(params),
                "qualidade_texto": "resumo_oficial_nao_integral",
                "id_externo": controle,
            })
        if len(itens) < 100:
            return saida
    raise ValueError("ALMG: paginação atingiu limite; intervalo deve ser subdividido")


def camara_deputados(cliente: ClienteHTTP, legislatura: int) -> list[dict]:
    resultado = {}
    for pagina in range(1, 35):
        resp = cliente.json(CAMARA + "/deputados", {
            "idLegislatura": legislatura, "itens": 100, "pagina": pagina, "ordem": "ASC",
            "ordenarPor": "id",
        })
        lista = resp.get("dados")
        if not isinstance(lista, list):
            raise ValueError("Câmara: resposta inválida /deputados")
        for item in lista:
            resultado[str(item["id"])] = item
        if len(lista) < 100:
            return list(resultado.values())
    raise ValueError("Câmara: lista excede 34 páginas")


def mesclar_jsonl(caminho: Path, registros: list[dict]) -> int:
    """Funde registros por id_registro com o arquivo existente e devolve o total.

    O registro já gravado vence, para que uma repetição não sobrescreva dados
    auditados. A escrita é ordenada por (data_hora, id_registro) e atômica.
    """
    unicos: dict[str, dict] = {}
    for registro in ler_jsonl(caminho) + registros:
        chave = registro.get("id_registro")
        if not chave:
            raise ValueError("Registro sem id_registro")
        unicos.setdefault(chave, registro)
    ordenados = sorted(
        unicos.values(),
        key=lambda r: (r.get("data_hora") or "", r.get("id_registro") or ""),
    )
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=caminho.parent,
                                     suffix=".tmp", delete=False) as fp:
        temporario = Path(fp.name)
        for registro in ordenados:
            fp.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
    os.replace(temporario, caminho)
    return len(ordenados)


def _ler_manifesto(caminho: Path) -> dict:
    if not caminho.exists():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))


def _entrada_camara(pasta: Path, saida: Path, auditoria: list[dict]) -> dict:
    """Resumo do manifesto e da auditoria lidos do disco, sem estado em memória."""
    relativo = pasta.relative_to(saida).as_posix()
    registros = ler_jsonl(pasta / "camara.jsonl")
    erros = sum(registro.get("status") == STATUS_ERRO for registro in auditoria)
    return {
        "status": "ok" if erros == 0 else "parcial",
        "registros": len(registros),
        "com_texto_integral": sum(r.get("texto") is not None for r in registros),
        "com_resumo": sum(bool(r.get("resumo")) for r in registros),
        "arquivo": f"{relativo}/camara.jsonl",
        "deputados_esperados": len(auditoria),
        "deputados_ok": len(auditoria) - erros,
        "sem_discursos": sum(r.get("status") == STATUS_SEM_DISCURSOS for r in auditoria),
        "deputados_com_erro": erros,
        "auditoria_arquivo": f"{relativo}/camara_auditoria.json",
    }


def _mes_completo(pasta: Path) -> list[dict] | None:
    """Devolve a auditoria de um mês completo, ou None quando precisa refazer."""
    arquivo_registros = pasta / "camara.jsonl"
    arquivo_auditoria = pasta / "camara_auditoria.json"
    arquivo_manifesto = pasta / "manifesto.json"
    if not all(p.exists() for p in (arquivo_registros, arquivo_auditoria, arquivo_manifesto)):
        return None
    try:
        auditoria = json.loads(arquivo_auditoria.read_text(encoding="utf-8"))
        manifesto = json.loads(arquivo_manifesto.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(auditoria, list) or not auditoria:
        return None
    # A amostra por limite de deputados nunca conta como mês completo.
    if manifesto.get("cobertura_camara") != "completa":
        return None
    if any(r.get("status") == STATUS_ERRO for r in auditoria):
        return None
    discursos_auditados = sum(int(r.get("discursos") or 0) for r in auditoria)
    if len(ler_jsonl(arquivo_registros)) < discursos_auditados:
        return None
    return auditoria


def coletar_mes_camara(
    cliente: ClienteHTTP,
    ano: int,
    mes: int,
    saida: Path,
    max_paginas: int = 25,
    limite_deputados: int = 0,
    refazer: bool = False,
) -> dict:
    """Coleta um mês da Câmara com auditoria por deputado e retomada idempotente."""
    saida = Path(saida)
    inicio, fim = mes_limites(ano, mes)
    pasta = saida / str(ano) / f"{mes:02d}"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo_auditoria = pasta / "camara_auditoria.json"
    arquivo_manifesto = pasta / "manifesto.json"

    if not refazer:
        auditoria = _mes_completo(pasta)
        if auditoria is not None:
            return {
                "status": "retomado",
                "cobertura_camara": "completa",
                "fonte": _entrada_camara(pasta, saida, auditoria),
            }

    legislatura = 56 if ano <= 2022 else 57
    deputados = camara_deputados(cliente, legislatura)
    registros, auditoria = coletar_deputados(
        deputados, inicio, fim,
        requisitar=lambda caminho, parametros: cliente.json(CAMARA + caminho, parametros),
        max_paginas=max_paginas,
        limite_deputados=limite_deputados,
    )
    arquivo_auditoria.write_text(
        json.dumps(auditoria, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    mesclar_jsonl(pasta / "camara.jsonl", registros)

    erros = sum(r.get("status") == STATUS_ERRO for r in auditoria)
    if limite_deputados > 0:
        cobertura = "amostra"
    elif erros:
        cobertura = "parcial"
    else:
        cobertura = "completa"

    anterior = _ler_manifesto(arquivo_manifesto)
    manifesto = dict(anterior)
    manifesto["periodo"] = [inicio.isoformat(), fim.isoformat()]
    manifesto["data_extracao"] = datetime.now(timezone.utc).isoformat()
    manifesto.setdefault(
        "observacao",
        "Coleta por fonte; discurso integral e resumo não são intercambiáveis",
    )
    fontes = dict(anterior.get("fontes", {}))
    fontes["camara"] = _entrada_camara(pasta, saida, auditoria)
    manifesto["fontes"] = fontes
    manifesto["cobertura_camara"] = cobertura
    manifesto.setdefault(
        "cobertura_territorial",
        "ALMG e CMSP não formam cadeia territorial estadual-municipal alinhada",
    )
    arquivo_manifesto.write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    return {
        "status": "coletado",
        "cobertura_camara": cobertura,
        "fonte": fontes["camara"],
    }



def camara_proposicoes(cliente: ClienteHTTP, inicio: date, fim: date,
                       itens_por_pagina: int = 100,
                       limite_paginas: int = 5000) -> list[dict]:
    """Coleta oficial de proposições por mês, com paginação e deduplicação.

    Um retorno cheio com nenhum ID novo é considerado resposta inconsistente,
    não uma coleta completa. Não confundir ementa com texto integral.
    """
    if fim < inicio:
        raise ValueError("Câmara: fim anterior ao início")
    if itens_por_pagina < 1 or limite_paginas < 1:
        raise ValueError("Câmara: limites de paginação devem ser positivos")

    resultado = []
    vistos = set()
    for pagina in range(1, limite_paginas + 1):
        resp = cliente.json(CAMARA + "/proposicoes", {
            "dataInicio": inicio.isoformat(),
            "dataFim": fim.isoformat(),
            "pagina": pagina,
            "itens": itens_por_pagina,
            "ordem": "ASC",
            "ordenarPor": "id",
        })
        dados = resp.get("dados") if isinstance(resp, dict) else None
        if not isinstance(dados, list):
            raise ValueError(f"Câmara: resposta de proposições inválida, página {pagina}")
        if len(dados) > itens_por_pagina:
            raise ValueError("Câmara: API retornou mais itens que o tamanho de página solicitado")

        novos = 0
        for item in dados:
            if not isinstance(item, dict) or item.get("id") is None:
                raise ValueError("Câmara: proposição sem ID oficial")
            codigo = str(item["id"])
            if codigo in vistos:
                continue
            vistos.add(codigo)
            novos += 1
            resultado.append({
                "id_registro": "camara_proposicoes:" + codigo,
                "id_externo": codigo,
                "casa": "camara_proposicoes",
                "esfera": "federal",
                "tipo_registro": "proposicao",
                "tipo_projeto": item.get("siglaTipo"),
                "numero": item.get("numero"),
                "ano": item.get("ano"),
                "data_hora": item.get("dataApresentacao"),
                "resumo": item.get("ementa"),
                "texto": None,
                "qualidade_texto": "ementa_oficial_nao_integral",
                "url_fonte": item.get("uri") or f"{CAMARA}/proposicoes/{codigo}",
                "status_proposicao": item.get("statusProposicao"),
                "original": item,
            })

        if len(dados) < itens_por_pagina:
            return resultado
        if novos == 0:
            raise ValueError(
                f"Câmara: página {pagina} cheia sem novos IDs; "
                "paginação repetida ou inconsistente (cobertura não confirmada)"
            )

    raise RuntimeError(
        f"Câmara: mais de {limite_paginas} páginas no período; "
        "coleta interrompida sem declarar cobertura completa"
    )

def senado_pronunciamentos(cliente: ClienteHTTP, inicio: date, fim: date,
                           incluir_texto: bool = False) -> list[dict]:
    # A função existente utiliza janelas quinzenais e preserva ID oficial.
    return discursos_senado(inicio, fim, incluir_texto=incluir_texto, cliente=cliente)


def cmsp_projetos(cliente: ClienteHTTP, ano: int) -> list[dict]:
    """Projetos da CMSP pelo método GET ProjetosPorAnoJSON.

    O serviço ASP.NET retorna JSON envelopado em XML. Se o fornecedor mudar
    formato, falha explicitamente em vez de devolver uma base vazia.
    """
    url = f"{CMSP}/ProjetosPorAnoJSON?Ano={ano}"
    raw = cliente.obter(url, accept="application/json")
    if raw.lstrip().startswith((b"[", b"{")):
        data = json.loads(raw.decode("utf-8-sig"))
    else:
        try:
            raiz = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise ValueError("CMSP: resposta não JSON/XML " + repr(raw[:100])) from exc
        conteudo = (raiz.text or "").strip()
        if not conteudo:
            conteudo = next((e.text.strip() for e in raiz.iter()
                             if e.text and e.text.strip().startswith(("[", "{"))), "")
        if not conteudo:
            raise ValueError("CMSP: resposta XML sem JSON reconhecível")
        data = json.loads(conteudo)
    if isinstance(data, dict):
        possiveis = [v for v in data.values() if isinstance(v, list)]
        if len(possiveis) == 1:
            data = possiveis[0]
    if not isinstance(data, list):
        raise ValueError("CMSP: formato da lista anual não reconhecido")
    resultado = []
    for item in data:
        if not isinstance(item, dict) or item.get("tipo") not in {"PL", "PDL", "PR", "PLO", "PLC"}:
            continue
        if str(item.get("ano")) != str(ano):
            raise ValueError("CMSP: ano de apresentação inconsistente")
        serial = json.dumps(item, sort_keys=True, ensure_ascii=False)
        identificador = str(item.get("chave") or hashlib.sha256(serial.encode("utf-8")).hexdigest()[:24])
        resultado.append({
            "id_registro": "cmsp:projeto:" + identificador,
            "casa": "cmsp", "esfera": "municipal", "municipio": "São Paulo",
            "uf": "SP", "ano": ano,
            "tipo_registro": "proposicao", "id_externo": item.get("chave"),
            "data_hora": item.get("data"), "tipo_projeto": item.get("tipo"),
            "texto": None, "qualidade_texto": "metadados_projeto",
            "resumo": next((str(v) for k, v in item.items()
                            if k.lower() in ("ementa", "resumo", "descricao") and v), None),
            "url_fonte": url, "original": item,
        })
    return resultado


def cmsp_encerrados(cliente: ClienteHTTP, ano: int) -> list[dict]:
    url = f"{CMSP}/ProjetosEncerradosJSON?ano={ano}"
    raw = cliente.obter(url, accept="text/xml")
    if raw.lstrip().startswith((b"[", b"{")):
        v = json.loads(raw.decode("utf-8-sig"))
    else:
        raiz = ET.fromstring(raw)
        json_texto = next((x.text.strip() for x in raiz.iter()
                           if x.text and x.text.strip().startswith(("[", "{"))), None)
        if not json_texto:
            raise ValueError("CMSP: nenhum JSON reconhecido em projetos encerrados")
        v = json.loads(json_texto)
    if isinstance(v, dict):
        arrays = [x for x in v.values() if isinstance(x, list)]
        if len(arrays) == 1:
            v = arrays[0]
    if not isinstance(v, list):
        raise ValueError("CMSP: formato encerrados diferente do esperado")
    return [r for r in v if isinstance(r, dict) and
            r.get("tipo") in {"PL", "PDL", "PR", "PLO", "PLC"}]


def salvar_jsonl(arquivo: Path, registros: list[dict]) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", encoding="utf-8") as out:
        for registro in registros:
            out.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
