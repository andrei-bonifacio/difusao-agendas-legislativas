"""Coleta de pronunciamentos em períodos curtos via API oficial do Senado.

Fonte: /plenario/lista/discursos/{AAAAMMDD}/{AAAAMMDD}.json
Texto integral: /discurso/texto-integral/{codigoPronunciamento}
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable

from legis.coleta.rede import ClienteHTTP
from legis.normalizacao import escolher, normalizar_senado

BASE = "https://legis.senado.leg.br/dadosabertos"


def caminhar(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for valor in obj.values():
            yield from caminhar(valor)
    elif isinstance(obj, list):
        for valor in obj:
            yield from caminhar(valor)


_CHAVES_DE_SESSOES = {
    "sessoes", "sessao", "pronunciamentos", "pronunciamento",
    "discursos", "discurso",
}


def _formato_reconhecido(obj: Any) -> bool:
    for no in caminhar(obj):
        if any(str(chave).lower() in _CHAVES_DE_SESSOES for chave in no):
            return True
    return False


def _tem_conteudo(obj: Any) -> bool:
    if isinstance(obj, (dict, list)):
        return bool(obj)
    return False


def registros_pronunciamentos(resposta: Any) -> list[dict]:
    """Localiza nós com CodigoPronunciamento; falha se o formato mudar."""
    encontrados = []
    vistos = set()
    for obj in caminhar(resposta):
        codigo = escolher(obj, "CodigoPronunciamento")
        if codigo is not None and str(codigo) not in vistos:
            encontrados.append(obj)
            vistos.add(str(codigo))
    if not encontrados and _tem_conteudo(resposta) and not _formato_reconhecido(resposta):
        raise ValueError(
            "Resposta do Senado em formato desconhecido: sem CodigoPronunciamento "
            "e sem estrutura de sessões reconhecível"
        )
    return encontrados


def periodos(inicio: date, fim: date, dias: int = 14):
    if fim < inicio or dias < 1:
        raise ValueError("Período inválido")
    atual = inicio
    while atual <= fim:
        proximo = min(atual + timedelta(days=dias - 1), fim)
        yield atual, proximo
        atual = proximo + timedelta(days=1)


def coletar(
    inicio: date, fim: date,
    incluir_texto: bool = False,
    max_registros: int | None = None,
    cliente: ClienteHTTP | None = None,
    requisitar_json: Callable[[str], Any] | None = None,
    requisitar_texto: Callable[[str], str] | None = None,
) -> list[dict]:
    if max_registros is not None and max_registros < 1:
        raise ValueError("max_registros deve ser >= 1")
    cliente = cliente or ClienteHTTP(intervalo=1.2)
    obter_json = requisitar_json or cliente.json
    obter_texto = requisitar_texto or cliente.texto
    resultado = []
    for dia_inicio, dia_fim in periodos(inicio, fim):
        url = f"{BASE}/plenario/lista/discursos/{dia_inicio:%Y%m%d}/{dia_fim:%Y%m%d}.json"
        resposta = obter_json(url)
        registros = registros_pronunciamentos(resposta)
        for bruto in registros:
            codigo = escolher(bruto, "CodigoPronunciamento")
            texto = None
            if incluir_texto:
                url_texto = f"{BASE}/discurso/texto-integral/{codigo}"
                texto = obter_texto(url_texto)
            resultado.append(normalizar_senado(bruto, texto=texto))
            if max_registros and len(resultado) >= max_registros:
                return resultado
    return resultado
