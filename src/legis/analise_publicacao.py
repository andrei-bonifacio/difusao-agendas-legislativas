"""Desfechos de projeto da CMSP e blocos logit e Cox da grade de 630.

O desfecho de promulgação vem do motivo oficial de encerramento, comparado
sem diferenciar maiúsculas de minúsculas. O campo ``dataNorma`` nunca é usado:
ele aparece em projetos não promulgados e não define aprovação.

Toda especificação devolve uma linha. Quando o ajuste é impossível, a linha
traz ``status="nao_estimavel"`` e um ``motivo`` com a causa. Nenhum valor é
imputado como zero.
"""
from __future__ import annotations

import json
import math

import pandas as pd
import statsmodels.api as sm

from legis.analise_multinivel import detectar
from legis.datas import data_hora_local
from legis.especificacoes import VARIANTES_COX, VARIANTES_LOGIT
from legis.normalizacao import escolher

COLUNAS = (
    "bloco", "eixo", "amostra", "controle_tipo", "desfecho", "status",
    "coeficiente", "erro_padrao", "p_valor", "ic95_inferior", "ic95_superior",
    "n_observacoes", "motivo",
)

COLUNAS_PROJETOS = (
    "id", "ano", "tipo", "mes_apresentacao", "eixos", "promulgado",
    "mes_encerramento", "duracao_meses", "evento",
)

# Grafias conhecidas nos registros da CMSP. A busca ignora maiúsculas.
CAMPOS_DATA_PROJETO = (
    "data", "dataapresentacao", "dataleitura", "dataprotocolo", "datacriacao",
)
CAMPOS_DATA_ENCERRAMENTO = (
    "dataencerramento", "datafim", "dataevento", "data", "dataconclusao",
)
CAMPOS_MOTIVO = (
    "motivo", "motivoencerramento", "descricaomotivo", "situacao", "descricaosituacao",
)

# Projetos ainda sem encerramento são censurados no fim do período-alvo, não
# descartados. Descartá-los deixaria no risco apenas os projetos já encerrados,
# que é uma amostra selecionada.
FIM_DO_ESTUDO = pd.Timestamp("2025-12-31")


def _original(registro: dict) -> dict:
    """Devolve o item bruto do registro envelopado, ou o próprio registro."""
    bruto = registro.get("original")
    return bruto if isinstance(bruto, dict) else registro


def _chave(registro: dict) -> str | None:
    bruto = _original(registro)
    valor = escolher(registro, "id_externo", "chave") or escolher(
        bruto, "chave", "id", "codigo", "idexterno"
    )
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _serializado(bruto: dict) -> str:
    return json.dumps(bruto, sort_keys=True, ensure_ascii=False, default=str)


def _data(bruto: dict, campos: tuple[str, ...]):
    for campo in campos:
        valor = escolher(bruto, campo)
        if valor is None:
            continue
        data = data_hora_local(valor)
        if data is None:
            continue
        # Timestamps sem fuso, para comparar com FIM_DO_ESTUDO e medir duração.
        return pd.Timestamp(data).tz_localize(None)
    return pd.NaT


def _ano(registro: dict, bruto: dict, data) -> float:
    valor = escolher(registro, "ano") or escolher(bruto, "ano", "anoapresentacao")
    if valor is not None:
        try:
            return int(valor)
        except (TypeError, ValueError):
            pass
    if not pd.isna(data):
        return int(data.year)
    return math.nan


def _texto(bruto: dict) -> str:
    for campo in ("ementa", "resumo", "descricao", "objeto"):
        valor = escolher(bruto, campo)
        if valor:
            return str(valor)
    return ""


def _item_encerramento(registro: dict) -> dict:
    bruto = _original(registro)
    motivo = next((valor for campo in CAMPOS_MOTIVO
                   if (valor := escolher(bruto, campo)) is not None), None)
    data = _data(bruto, CAMPOS_DATA_ENCERRAMENTO)
    return {
        "promulgado": str(motivo).strip().casefold() == "promulgado" if motivo else False,
        "motivo": str(motivo) if motivo else None,
        "data": data,
        "mes_encerramento": int(data.month) if not pd.isna(data) else math.nan,
    }


def preparar_projetos(registros_projetos: list[dict],
                      registros_encerrados: list[dict]) -> pd.DataFrame:
    """Uma linha por projeto da CMSP, com desfecho e tempo até encerramento.

    A junção usa ``id_externo`` ou ``chave``; sem chave, tenta a serialização
    canônica do item bruto. O evento ``promulgado`` exige motivo oficial igual
    a PROMULGADO. Um encerramento por outro motivo continua visível em
    ``evento`` e não é tratado como censura silenciosa.
    """
    if not registros_projetos:
        return pd.DataFrame({c: pd.Series(dtype=object) for c in COLUNAS_PROJETOS})

    encerramentos: dict[str, dict] = {}
    for registro in registros_encerrados or []:
        chave = _chave(registro)
        if chave:
            encerramentos.setdefault(chave, _item_encerramento(registro))

    linhas = []
    vistos: set[str] = set()
    for registro in registros_projetos:
        bruto = _original(registro)
        chave = _chave(registro)
        ident = chave or _serializado(bruto)
        if ident in vistos:
            continue
        vistos.add(ident)

        data_apresentacao = _data(bruto, CAMPOS_DATA_PROJETO)
        ano = _ano(registro, bruto, data_apresentacao)
        mes_apresentacao = int(data_apresentacao.month) if not pd.isna(data_apresentacao) else math.nan
        tipo = escolher(registro, "tipo_projeto", "tipo") or escolher(bruto, "tipo", "tipoprojeto")

        encerramento = encerramentos.get(chave) if chave else None

        if encerramento is None:
            # Sem encerramento: censura administrativa no fim do período-alvo.
            if not pd.isna(data_apresentacao) and data_apresentacao <= FIM_DO_ESTUDO:
                evento = "censurado_fim_do_estudo"
                duracao = float((FIM_DO_ESTUDO - data_apresentacao).days / 30.4375)
            else:
                evento = "sem_encerramento"
                duracao = math.nan
            promulgado = False
            mes_encerramento = math.nan
        else:
            promulgado = bool(encerramento["promulgado"])
            evento = "promulgado" if promulgado else "outro_motivo"
            mes_encerramento = encerramento["mes_encerramento"]
            data_encerramento = encerramento["data"]
            if not pd.isna(data_apresentacao) and not pd.isna(data_encerramento):
                duracao = float((data_encerramento - data_apresentacao).days / 30.4375)
            else:
                duracao = math.nan

        linhas.append({
            "id": ident,
            "ano": ano,
            "tipo": str(tipo).upper() if tipo else None,
            "mes_apresentacao": mes_apresentacao,
            "eixos": detectar(_texto(bruto)),
            "promulgado": promulgado,
            "mes_encerramento": mes_encerramento,
            "duracao_meses": duracao,
            "evento": evento,
        })
    return pd.DataFrame(linhas, columns=list(COLUNAS_PROJETOS))


def _linha_vazia(bloco: str, eixo: str, amostra: str, controle, desfecho: str,
                 motivo: str, n: int = 0) -> dict:
    return {
        "bloco": bloco, "eixo": eixo, "amostra": amostra,
        "controle_tipo": controle, "desfecho": desfecho,
        "status": "nao_estimavel", "coeficiente": None, "erro_padrao": None,
        "p_valor": None, "ic95_inferior": None, "ic95_superior": None,
        "n_observacoes": int(n), "motivo": motivo,
    }


def _recorte(projetos: pd.DataFrame, eixo: str, amostra: str) -> pd.DataFrame:
    df = projetos.copy()
    df["tema"] = df["eixos"].apply(lambda valor: int(eixo in (valor or [])))
    df["ano"] = pd.to_numeric(df["ano"], errors="coerce")
    df = df[df["ano"].notna() & df["promulgado"].notna()]
    if amostra == "coorte_2019_2023":
        df = df[df["ano"] <= 2023]
    elif amostra == "somente_pl":
        if "tipo" not in df.columns:
            return df.iloc[0:0]
        df = df[df["tipo"].astype(str).str.upper() == "PL"]
    return df


def _motivo_recorte(df: pd.DataFrame) -> str | None:
    n = len(df)
    if n == 0:
        return "Amostra sem observações"
    if df["tema"].nunique() < 2:
        return f"Sem variação do tema no recorte (N={n})"
    if df["promulgado"].nunique() < 2:
        return f"Sem variação do desfecho no recorte (N={n})"
    return None


def _erro(exc: Exception) -> str:
    return f"Erro de estimação ({type(exc).__name__}): {str(exc).replace(chr(10), ' ')}"


def _coeficientes(ajuste, termo: str) -> tuple[float, float, float, float, float] | None:
    """Extrai coeficiente, erro, p e IC do termo, aceitando Series ou ndarray.

    ``PHReg.from_formula`` devolve parâmetros como ndarray sem índice, embora
    preserve os nomes em ``model.exog_names``. O logit devolve Series.
    """
    params, bse, pvalues = ajuste.params, ajuste.bse, ajuste.pvalues
    intervalo = ajuste.conf_int()
    if isinstance(params, pd.Series):
        if termo not in params.index:
            return None
        linha = intervalo.loc[termo]
        inferior, superior = float(linha.iloc[0]), float(linha.iloc[1])
        return (float(params.loc[termo]), float(bse.loc[termo]),
                float(pvalues.loc[termo]), inferior, superior)
    else:
        nomes = list(getattr(ajuste.model, "exog_names", []) or [])
        if termo not in nomes:
            return None
        posicao = nomes.index(termo)
        inferior, superior = float(intervalo[posicao][0]), float(intervalo[posicao][1])
        return (float(params[posicao]), float(bse[posicao]), float(pvalues[posicao]),
                inferior, superior)


def _resultado_estimado(bloco: str, eixo: str, amostra: str, controle,
                        desfecho: str, ajuste, termo: str, n: int) -> dict:
    retornos = getattr(ajuste, "mle_retvals", None) or {}
    if retornos.get("converged") is False:
        return _linha_vazia(bloco, eixo, amostra, controle, desfecho,
                            "Ajuste não convergiu", n)
    valores = _coeficientes(ajuste, termo)
    if valores is None:
        return _linha_vazia(bloco, eixo, amostra, controle, desfecho,
                            "Coeficiente do tema não identificado", n)
    if not all(math.isfinite(valor) for valor in valores):
        return _linha_vazia(bloco, eixo, amostra, controle, desfecho,
                            "Estimativa não finita (separação ou colinearidade)", n)
    return {
        "bloco": bloco, "eixo": eixo, "amostra": amostra,
        "controle_tipo": controle, "desfecho": desfecho, "status": "estimado",
        "coeficiente": valores[0],
        "erro_padrao": valores[1],
        "p_valor": valores[2],
        "ic95_inferior": valores[3], "ic95_superior": valores[4],
        "n_observacoes": int(n), "motivo": None,
    }


def executar_logit(projetos: pd.DataFrame, eixos: dict) -> pd.DataFrame:
    """36 linhas: 6 eixos x 3 amostras x 2 controles de tipo, HC1."""
    faltantes = [c for c in ("eixos", "promulgado", "ano")
                 if c not in projetos.columns]

    linhas = []
    for eixo in eixos:
        for amostra, controle in VARIANTES_LOGIT:
            if faltantes:
                linhas.append(_linha_vazia(
                    "logit", eixo, amostra, controle, "promulgado",
                    "Coluna ausente: " + ", ".join(faltantes),
                ))
                continue
            if projetos.empty:
                linhas.append(_linha_vazia(
                    "logit", eixo, amostra, controle, "promulgado", "Insumo ausente"))
                continue

            df = _recorte(projetos, eixo, amostra)
            motivo = _motivo_recorte(df)
            if motivo is None and controle and "tipo" not in df.columns:
                motivo = "Coluna ausente: tipo"
            if motivo is not None:
                linhas.append(_linha_vazia(
                    "logit", eixo, amostra, controle, "promulgado", motivo, len(df)))
                continue

            try:
                ajuste_df = df.astype({"promulgado": int, "ano": int}).copy()
                formula = "promulgado ~ tema + C(ano)"
                if controle:
                    ajuste_df["tipo"] = ajuste_df["tipo"].astype(str)
                    formula += " + C(tipo)"
                modelo = sm.Logit.from_formula(formula, data=ajuste_df)
                ajuste = modelo.fit(disp=0, cov_type="HC1")
                linhas.append(_resultado_estimado(
                    "logit", eixo, amostra, controle, "promulgado",
                    ajuste, "tema", len(ajuste_df),
                ))
            except Exception as exc:
                linhas.append(_linha_vazia(
                    "logit", eixo, amostra, controle, "promulgado",
                    _erro(exc), len(df),
                ))
    return pd.DataFrame(linhas, columns=list(COLUNAS))


def executar_cox(projetos: pd.DataFrame, eixos: dict) -> pd.DataFrame:
    """18 linhas: 6 eixos x 3 amostras, tempo até promulgação."""
    faltantes = [c for c in ("eixos", "promulgado", "ano", "duracao_meses")
                 if c not in projetos.columns]
    linhas = []
    for eixo in eixos:
        for amostra in VARIANTES_COX:
            if faltantes:
                linhas.append(_linha_vazia(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    "Coluna ausente: " + ", ".join(faltantes),
                ))
                continue
            if projetos.empty:
                linhas.append(_linha_vazia(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    "Insumo ausente",
                ))
                continue

            df = _recorte(projetos, eixo, amostra)
            duracao = pd.to_numeric(df["duracao_meses"], errors="coerce")
            sem_duracao = int((duracao.isna() | (duracao <= 0)).sum())
            df = df[duracao.gt(0)].copy()
            motivo = _motivo_recorte(df)
            eventos = int(pd.to_numeric(df["promulgado"], errors="coerce").fillna(0).sum())
            if motivo is None and eventos == 0:
                motivo = (f"Sem evento de promulgação no recorte (N={len(df)}, "
                          f"censurados={len(df)})")
            if motivo is not None:
                if sem_duracao and "Sem variação" not in motivo:
                    motivo += f"; {sem_duracao} registro(s) sem duracao_meses"
                linhas.append(_linha_vazia(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    motivo, len(df),
                ))
                continue
            if "tipo" not in df.columns:
                linhas.append(_linha_vazia(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    "Coluna ausente: tipo", len(df),
                ))
                continue

            try:
                ajuste_df = df.copy()
                ajuste_df["ano"] = ajuste_df["ano"].astype(int)
                ajuste_df["tipo"] = ajuste_df["tipo"].astype(str)
                modelo = sm.duration.PHReg.from_formula(
                    "duracao_meses ~ tema + C(ano) + C(tipo)",
                    data=ajuste_df,
                    status=ajuste_df["promulgado"].astype(int).to_numpy(),
                )
                ajuste = modelo.fit()
                linhas.append(_resultado_estimado(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    ajuste, "tema", len(ajuste_df),
                ))
            except Exception as exc:
                motivo = _erro(exc)
                if sem_duracao:
                    motivo += f"; {sem_duracao} registro(s) sem duracao_meses"
                linhas.append(_linha_vazia(
                    "cox", eixo, amostra, None, "tempo_ate_promulgacao",
                    motivo, len(df),
                ))
    return pd.DataFrame(linhas, columns=list(COLUNAS))
