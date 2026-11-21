"""Inventário, pareamento conservador e deduplicação de registros legislativos.

Nenhuma correspondência textual/audiovisual é comprovada por data isolada.
Registros não conciliados ficam fora do conjunto analítico por padrão.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INVENTARIO = ROOT / "config" / "instituicoes_nacionais.json"
UFS = frozenset((
    "AC", "AL", "AP", "AM", "BA", "CE", "ES", "GO", "MA", "MT",
    "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS",
    "RO", "RR", "SC", "SP", "SE", "TO",
))
QUALIDADE = {
    "nota_taquigrafica_revisada": 6,
    "transcricao_oficial": 5,
    "transcricao_manual_revisada": 4,
    "asr_revisado": 3,
    "asr_automatico": 2,
    "resumo": 1,
    "sem_texto": 0,
}


def carregar_inventario(caminho: Path = INVENTARIO) -> list[dict]:
    """Carrega o universo de 53 casas e valida unicidade e dimensão institucional."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    casas = dados["instituicoes"]
    ids = [r["id"] for r in casas]
    if len(casas) != 53 or len(set(ids)) != 53:
        raise ValueError("Inventário deve conter 53 instituições distintas")
    por_tipo = defaultdict(set)
    for r in casas:
        por_tipo[r["esfera"]].add(r["uf"])
        if r["uf"] not in UFS | {"DF"}:
            raise ValueError("Unidade federativa inválida: " + str(r["uf"]))
        if r["periodo_alvo"]["inicio"] != "2019-01-01" or r["periodo_alvo"]["fim"] != "2025-12-31":
            raise ValueError("Período-alvo inconsistente: " + r["id"])
    if (por_tipo["estadual"] != UFS
            or por_tipo["municipal_capital"] != UFS
            or por_tipo["distrital"] != {"DF"}):
        raise ValueError("Inventário não cobre todos os estados/capitais e DF")
    return casas


def _texto_obrigatorio(registro: dict, campo: str) -> str:
    valor = str(registro.get(campo) or "").strip()
    if not valor:
        raise ValueError("Campo obrigatório ausente: " + campo)
    return valor


def chave_sessao(registro: dict) -> str | None:
    """Chave prudente: casa + dia + tipo + número. Data isolada nunca basta.

    Sessões sem número identificável não recebem pareamento automático.
    O campo legislatura, quando disponível em ambas as fontes, é verificado
    em parear_sessoes para impedir confusões de mandatos.
    """
    campos = ("casa_id", "data_sessao", "tipo_sessao", "numero_sessao")
    if any(registro.get(k) in (None, "") for k in campos):
        return None
    casa = str(registro["casa_id"]).strip().lower()
    data = str(registro["data_sessao"])[:10]
    date.fromisoformat(data)
    tipo = str(registro["tipo_sessao"]).strip().lower()
    numero = str(registro["numero_sessao"]).strip()
    if not numero.isdigit():
        return None
    return "|".join((casa, data, tipo, str(int(numero))))


def parear_sessoes(fontes: list[dict]) -> list[dict]:
    """Candidatos entre fonte textual e gravação; NÃO valida identidade de falas."""
    grupos = defaultdict(list)
    for fonte in fontes:
        chave = chave_sessao(fonte)
        if chave:
            grupos[chave].append(fonte)
    resultado = []
    for chave, itens in sorted(grupos.items()):
        escritos = [r for r in itens if r.get("modalidade") == "escrita"]
        gravacoes = [r for r in itens if r.get("modalidade") == "audiovisual"]
        for t in escritos:
            for v in gravacoes:
                if t["id_fonte"] == v["id_fonte"]:
                    continue
                if (t.get("legislatura") and v.get("legislatura")
                        and str(t["legislatura"]) != str(v["legislatura"])):
                    continue
                resultado.append({
                    "chave_sessao": chave,
                    "fonte_escrita": _texto_obrigatorio(t, "id_fonte"),
                    "fonte_audiovisual": _texto_obrigatorio(v, "id_fonte"),
                    "status": "candidato_por_metadados",
                    "aviso": "Não deduplicar falas sem ID compartilhado ou revisão humana",
                })
    return resultado


def _identidade_intervencao(item: dict) -> tuple[str, str]:
    """Requer identificador oficial da fala ou associação conferida por pessoa."""
    verificado = item.get("vinculo_verificado") is True
    if verificado and item.get("id_reconciliacao"):
        return ("revisao", str(item["id_reconciliacao"]))
    if item.get("modalidade") == "escrita" and item.get("id_intervencao_oficial"):
        return ("oficial", str(item["id_intervencao_oficial"]))
    return ("pendente", _texto_obrigatorio(item, "id_registro_fonte"))


def conciliar_intervencoes(registros: list[dict]) -> list[dict]:
    """Consolida falas comprovadas; ASR/legendas não verificadas não são observações.

    Vínculo audiovisual-textual exige id_reconciliacao + vinculo_verificado=True
    em ambos os registros. Mesmo orador e mesma sessão não comprovam identidade.
    """
    grupos = defaultdict(list)
    for r in registros:
        casa = _texto_obrigatorio(r, "casa_id")
        sessao = _texto_obrigatorio(r, "id_sessao")
        modalidade = _texto_obrigatorio(r, "modalidade")
        if modalidade not in ("escrita", "audiovisual"):
            raise ValueError("Modalidade inválida: " + modalidade)
        fonte = _texto_obrigatorio(r, "id_fonte")
        registro_fonte = _texto_obrigatorio(r, "id_registro_fonte")
        if not r.get("url_fonte"):
            raise ValueError("URL/proveniência da fonte ausente: " + fonte)
        modo, identidade = _identidade_intervencao(r)
        # IDs pendentes são exclusivos da origem (não há unificação especulativa).
        chave = (casa, sessao, modo, identidade, fonte if modo == "pendente" else "")
        grupos[chave].append(r)

    resultado = []
    for chave, itens in sorted(grupos.items()):
        casa, sessao, modo, identidade, _ = chave
        # Registros duplicados do mesmo arquivo e identificador não contam duas vezes.
        distintos = {}
        for item in itens:
            distintos[(item["id_fonte"], item["id_registro_fonte"])] = item
        variantes = list(distintos.values())
        oradores = {str(r["id_orador"]) for r in variantes if r.get("id_orador")}
        conflito = len(oradores) > 1
        elegiveis = [r for r in variantes if str(r.get("texto") or "").strip()]
        principal = max(
            elegiveis or variantes,
            key=lambda r: (QUALIDADE.get(r.get("qualidade_texto"), -1),
                           len(str(r.get("texto") or ""))),
        )
        confirmado = modo != "pendente" and not conflito and bool(elegiveis)
        resultado.append({
            "casa_id": casa,
            "id_sessao": sessao,
            "id_intervencao": modo + ":" + identidade,
            "status": ("conflito_oradores" if conflito else
                       "confirmado_por_revisao" if modo == "revisao" and confirmado else
                       "confirmado_por_id_oficial" if confirmado else
                       "pendente_de_verificacao"),
            "incluida_analise": confirmado,
            "id_orador": principal.get("id_orador"),
            "texto": principal.get("texto") if confirmado else None,
            "qualidade_texto": principal.get("qualidade_texto"),
            "fontes": [
                {"id_fonte": r["id_fonte"],
                 "id_registro_fonte": r["id_registro_fonte"],
                 "modalidade": r["modalidade"],
                 "url_fonte": r["url_fonte"],
                 "qualidade_texto": r.get("qualidade_texto")}
                for r in variantes
            ],
            "n_fontes": len(variantes),
        })
    return resultado
