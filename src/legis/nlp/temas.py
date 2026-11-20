"""Classificação preliminar multilabel, não validada para inferência científica."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path


def simplificar(texto: str) -> str:
    sem_acentos = unicodedata.normalize("NFKD", texto or "")
    sem_acentos = "".join(c for c in sem_acentos if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", sem_acentos.lower())).strip()


def carregar_taxonomia(caminho: str | Path) -> dict[str, list[str]]:
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


def classificar_eixos(texto: str, taxonomia: dict[str, list[str]]) -> list[str]:
    """Retorna todos os eixos com correspondência de expressão completa.

    Não detecta contexto, ironia, negação, apoio ou oposição.
    """
    alvo = " " + simplificar(texto) + " "
    resultado = []
    for eixo, expressoes in taxonomia.items():
        if any(" " + simplificar(expressao) + " " in alvo for expressao in expressoes):
            resultado.append(eixo)
    return resultado
