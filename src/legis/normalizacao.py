"""Esquema homogêneo, proveniência e IDs estáveis para múltiplas fontes."""
from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import datetime
from typing import Any

CAMPOS = (
    "id_registro", "fonte", "esfera", "casa", "uf", "municipio",
    "id_orador", "nome_orador", "partido", "data_hora",
    "tipo_registro", "resumo", "texto", "qualidade_texto", "url_fonte",
    "id_externo", "id_evento", "extra",
)


def data_iso(valor: Any) -> str | None:
    if valor is None or str(valor).strip() == "":
        return None
    texto = str(valor).strip()
    if len(texto) == 8 and texto.isdigit():
        return datetime.strptime(texto, "%Y%m%d").date().isoformat()
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).isoformat()
    except ValueError:
        try:
            return datetime.strptime(texto[:10], "%d/%m/%Y").date().isoformat()
        except ValueError:
            return None


def identificador(fonte: str, identificadores: list[Any]) -> str:
    chave = json.dumps([fonte, *identificadores], ensure_ascii=False, sort_keys=True, default=str)
    return fonte + ":" + hashlib.sha256(chave.encode("utf-8")).hexdigest()[:24]


def limpar_espacos(texto: str | None) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\r\n?", "\n", texto or "")).strip()


def decodificar_rtf_base64(conteudo: str | None) -> tuple[str | None, str]:
    """Transcrição da Câmara: texto plano ou RTF (direto ou em Base64).

    A documentação descreve RTF/Base64, mas respostas da API podem vir
    como texto já decodificado. O formato é identificado pelo conteúdo.
    """
    if not conteudo:
        return None, "sem_texto"
    original = str(conteudo).strip()
    if not original:
        return None, "sem_texto"

    def converter_rtf(rtf: str) -> tuple[str | None, str]:
        try:
            from striprtf.striprtf import rtf_to_text
            texto = limpar_espacos(rtf_to_text(rtf))
            return (texto or None), ("integral_convertido_rtf" if texto else "texto_vazio")
        except Exception as exc:
            return None, "falha_conversao_" + type(exc).__name__

    if original.lstrip().startswith(r"{\rtf"):
        return converter_rtf(original)

    # Um texto contendo espaços, pontuação não Base64 ou acentos é uma
    # transcrição já legível, não uma carga RTF em Base64.
    if " " in original or any(ord(c) > 127 for c in original) or not re.fullmatch(r"[A-Za-z0-9+/\s=]+", original):
        return limpar_espacos(original), "integral_texto_plano"

    try:
        bruto = base64.b64decode(original, validate=False)
        rtf = bruto.decode("cp1252")
        if rtf.lstrip().startswith(r"{\rtf"):
            return converter_rtf(rtf)
        # Não inferir a codificação de conteúdos binários desconhecidos.
        return None, "formato_desconhecido"
    except (ValueError, UnicodeError) as exc:
        return None, "falha_conversao_" + type(exc).__name__



def normalizar_camara(dado: dict) -> dict:
    bruta = dado.get("transcricao_bruta")
    texto, qualidade = decodificar_rtf_base64(bruta)
    resumo = dado.get("sumario")
    bruto_original = dado.get("registro_original") or {}
    uri_evento = dado.get("id_evento") or bruto_original.get("uriEvento")
    codigo_evento = str(uri_evento).rstrip("/").rsplit("/", 1)[-1] if uri_evento else None
    externo = dado.get("idDiscurso") or dado.get("id")
    identificadores = [externo, dado.get("id_parlamentar"), codigo_evento, dado.get("data_hora"), resumo]
    return {
        "id_registro": identificador("camara_deputados", identificadores),
        "fonte": "camara_deputados",
        "esfera": "federal", "casa": "camara_deputados", "uf": None, "municipio": None,
        "id_orador": str(dado.get("id_parlamentar")) if dado.get("id_parlamentar") is not None else None,
        "nome_orador": None, "partido": None,
        "data_hora": data_iso(dado.get("data_hora")), "tipo_registro": dado.get("tipo_discurso"),
        "resumo": resumo, "texto": texto,
        "qualidade_texto": qualidade if texto else (qualidade if qualidade.startswith("falha_conversao_") or qualidade == "formato_desconhecido" else ("resumo_apenas" if resumo else qualidade)),
        "url_fonte": dado.get("url_original"), "id_externo": str(externo) if externo else None,
        "id_evento": codigo_evento,
        "extra": {"endpoint": "deputados/{id}/discursos", "uri_evento": uri_evento, "raw_disponivel": bool(bruta)},
    }


def escolher(obj: dict, *nomes: str):
    """Busca ignorando maiúsculas, sem adivinhar campos semanticamente distintos."""
    mapa = {str(chave).lower(): valor for chave, valor in obj.items()}
    for nome in nomes:
        if nome.lower() in mapa and mapa[nome.lower()] not in ("", None):
            return mapa[nome.lower()]
    return None


CASAS_SENADO = {
    "senado federal": "senado",
    "congresso nacional": "congresso_nacional",
    "câmara dos deputados": "camara_deputados",
    "camara dos deputados": "camara_deputados",
}


def mapear_casa_senado(valor: Any) -> str:
    if valor is None or str(valor).strip() == "":
        return "senado"
    chave = " ".join(str(valor).split()).casefold()
    try:
        return CASAS_SENADO[chave]
    except KeyError as exc:
        raise ValueError(f"Casa desconhecida em pronunciamento do Senado: {valor!r}") from exc


def normalizar_senado(obj: dict, texto: str | None = None) -> dict:
    cod = escolher(obj, "CodigoPronunciamento", "codigoPronunciamento", "codigo")
    if cod is None:
        raise ValueError("Pronunciamento sem identificador na fonte")
    data = escolher(obj, "DataPronunciamento", "DataSessao", "Data", "data")
    casa_fonte = escolher(obj, "Casa")
    return {
        "id_registro": identificador("senado", [cod]),
        "fonte": "senado",
        "esfera": "federal", "casa": mapear_casa_senado(casa_fonte), "uf": escolher(obj, "UfParlamentar", "Uf"),
        "municipio": None,
        "id_orador": str(escolher(obj, "CodigoParlamentar", "CodigoSenador") or "") or None,
        "nome_orador": escolher(obj, "NomeAutor", "NomeParlamentar", "NomeSenador", "NomeOrador"),
        "partido": escolher(obj, "SiglaPartido", "Partido"),
        "data_hora": data_iso(data), "tipo_registro": escolher(obj, "TipoDiscurso", "TipoUsoPalavra"),
        "resumo": escolher(obj, "Resumo", "Assunto", "Sumario"),
        "texto": limpar_espacos(texto) if texto else None,
        "qualidade_texto": "integral_fonte_oficial" if texto else "metadados_apenas",
        "url_fonte": f"https://legis.senado.leg.br/dadosabertos/discurso/texto-integral/{cod}",
        "id_externo": str(cod), "id_evento": str(escolher(obj, "CodigoSessao") or "") or None,
        "extra": {
            "endpoint": "plenario/lista/discursos", "campos_fonte": list(obj),
            "casa_fonte": casa_fonte,
        },
    }


def normalizar_importado(dado: dict, *, fonte: str, esfera: str, casa: str) -> dict:
    data = data_iso(dado.get("data_hora"))
    texto = limpar_espacos(dado.get("texto"))
    if not data or not (texto or dado.get("resumo")):
        raise ValueError("Importação requer data_hora válida e texto ou resumo")
    id_externo = dado.get("id_externo")
    if id_externo not in (None, ""):
        identificadores = [id_externo]
    else:
        identificadores = [data, dado.get("id_orador"), dado.get("url_fonte")]
    return {
        "id_registro": identificador(fonte, identificadores),
        "fonte": fonte, "esfera": esfera, "casa": casa,
        "uf": dado.get("uf"), "municipio": dado.get("municipio"),
        "id_orador": dado.get("id_orador"), "nome_orador": dado.get("nome_orador"),
        "partido": dado.get("partido"), "data_hora": data,
        "tipo_registro": dado.get("tipo_registro"), "resumo": dado.get("resumo"),
        "texto": texto or None, "qualidade_texto": "integral_importado_nao_auditado" if texto else "resumo_apenas",
        "url_fonte": dado.get("url_fonte"), "id_externo": dado.get("id_externo"),
        "id_evento": dado.get("id_evento"), "extra": {"proveniencia": "importacao"},
    }
