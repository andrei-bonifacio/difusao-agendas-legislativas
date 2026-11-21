"""Matriz exaustiva de modelos discursivos e legislativos.

Uma linha por hipótese/especificação. Não omite estimativas não-significativas,
não identificadas ou fontes ausentes. Nenhuma associação é rotulada causal.
"""
from __future__ import annotations

from pathlib import Path
import json
import re
import unicodedata

import numpy as np
import pandas as pd
import statsmodels.api as sm

from legis.datas import mes_local

EIXOS = {
    "saude": (
        "saude publica", "sistema unico de saude", "sus", "vacina", "hospital",
        "atencao basica", "saude mental", "medicamento", "saude reprodutiva",
    ),
    "educacao": (
        "educacao", "ensino", "escola", "professor", "universidade", "alfabetiz",
        "educacao inclusiva", "curriculo escolar", "merenda",
    ),
    "seguranca_publica": (
        "seguranca publica", "policia", "guarda municipal", "homicid", "violencia",
        "sistema prisional", "seguranca urbana",
    ),
    "tributacao": (
        "tribut", "reforma tributaria", "imposto", "taxa municipal", "icms", "iss",
        "isencao fiscal", "simples nacional", "contribuicao tributaria",
    ),
    "politicas_sociais": (
        "assistencia social", "cras", "creas", "cadastro unico", "bolsa familia",
        "protecao social", "seguranca alimentar", "situacao de rua", "habita",
    ),
    "costumes": (
        "aborto", "direitos lgbt", "liberdade religiosa", "religiao",
        "drogas", "familia tradicional", "educacao sexual", "identidade de genero",
        "direitos reprodutivos", "casamento homoafetivo",
    ),
}

# As relações temporais são derivadas em legis.especificacoes. Este módulo
# importa os descritores dentro de executar_matriz para evitar ciclo de import.
LAGS = (0, 1, 2, 3)
MODELOS = ("tendencia_sazonal_hac", "primeira_diferenca_hac")


def limpar(texto: str | None) -> str:
    s = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(x for x in s if not unicodedata.combining(x))


def detectar(texto: str | None) -> list[str]:
    s = limpar(texto)
    return [eixo for eixo, termos in EIXOS.items()
            if any(re.search(r"(?<!\w)" + re.escape(t), s) for t in termos)]


def carregar_jsonl(caminho: Path) -> list[dict]:
    registros = []
    with caminho.open(encoding="utf-8") as f:
        for l in f:
            if l.strip():
                registros.append(json.loads(l))
    return registros


def preparar_registros(root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Mantém separação de fala integral, resumo ALMG e projetos CMSP."""
    resumo = []
    cobertura = []
    for manifesto_path in sorted(root.glob("[0-9][0-9][0-9][0-9]/[0-1][0-9]/manifesto*.json")):
        manifest = json.loads(manifesto_path.read_text(encoding="utf-8"))
        periodo = manifest.get("periodo")
        for fonte, info in manifest.get("fontes", {}).items():
            cobertura.append({
                "mes": str(periodo[0])[:7],
                "fonte": fonte,
                "status": info.get("status"),
                "registros": info.get("registros", 0),
                "com_texto_integral": info.get("com_texto_integral", 0),
                "cobertura_camara": manifest.get("cobertura_camara", ""),
                "texto_senado": manifest.get("texto_senado", False),
            })
            if info.get("status") != "ok":
                continue
            local = info.get("arquivo")
            if not local:
                continue
            caminho = root / local
            if not caminho.exists():
                continue
            registros = carregar_jsonl(caminho)
            for item in registros:
                # CMSP é consulta por ano; o endpoint retorna projetos de todo
                # o ano. Não espalhar indevidamente por meses sem data oficial.
                casa = str(item.get("casa") or info.get("fonte") or fonte)
                if fonte == "cmsp_projetos":
                    original = item.get("original", {})
                    data = next((v for k,v in original.items()
                                 if k.lower() in ("data", "dataapresentacao", "dataleitura",
                                                  "dataprotocolo", "datacriacao") and v), None)
                    tipo = "proposicao"
                    texto = item.get("resumo") or ""
                    qualidade = "ementa_projeto" if texto else "sem_ementa"
                    casa = "cmsp_proposicoes"
                elif fonte == "almg_proposicoes":
                    data = item.get("data_hora")
                    tipo = "proposicao"
                    texto = item.get("resumo") or ""
                    qualidade = "ementa_almg"
                    casa = "almg_proposicoes"
                else:
                    data = item.get("data_hora")
                    tipo = "pronunciamento"
                    qualidade = item.get("qualidade_texto")
                    if fonte == "almg":
                        texto = item.get("resumo") or ""
                        qualidade = "resumo_almg"
                    else:
                        texto = item.get("texto") or ""
                if not data:
                    continue
                mes = mes_local(data)
                if mes is None:
                    continue
                if not texto:
                    continue
                resumo.append({
                    "id": item.get("id_registro"), "casa": casa, "fonte": fonte,
                    "mes": mes.strftime("%Y-%m"), "tipo": tipo,
                    "qualidade": qualidade, "eixos": detectar(texto),
                    "texto_caracteres": len(texto),
                })
    dados = pd.DataFrame(resumo)
    if not dados.empty:
        # O mesmo arquivo anual pode aparecer em mais de um manifesto.
        dados = dados.drop_duplicates("id")
    return dados, pd.DataFrame(cobertura)


def _linhas_serie(grade: list[dict], casa: str, mes: str,
                  registros: pd.DataFrame) -> None:
    """Uma linha por eixo para a casa e o mês, com denominador explícito."""
    tipo = "proposicao" if casa in ("cmsp_proposicoes", "almg_proposicoes") else "pronunciamento"
    tmp = registros[registros.tipo == tipo]
    denominador = len(tmp)
    if denominador == 0:
        # Ausência de texto elegível não é igual a ausência de discurso.
        return
    for eixo in EIXOS:
        num = int(sum(eixo in valores for valores in tmp.eixos))
        grade.append({
            "casa": casa, "mes": mes, "eixo": eixo,
            "total_registros": denominador, "registros_eixo": num,
            "proporcao_eixo": num/denominador,
            "tipo": tipo,
        })


def construir_series(registros: pd.DataFrame, cobertura: pd.DataFrame) -> pd.DataFrame:
    if cobertura.empty:
        return pd.DataFrame()
    # Série apenas para fontes com cobertura identificada como completa.
    # Câmara amostral e Senado sem texto integral NÃO são denominadores comparáveis.
    camara_completa = cobertura.cobertura_camara.isin(("completa", "toda_lista_57_ou_56"))
    validas = cobertura[
        (cobertura.status == "ok") &
        (
            (cobertura.fonte == "almg") |
            ((cobertura.fonte == "senado") & (cobertura.texto_senado == True)) |
            ((cobertura.fonte == "camara") & camara_completa) |
            (cobertura.fonte == "cmsp_projetos")
        )
    ].copy()
    grade: list[dict] = []
    if registros.empty:
        return pd.DataFrame()
    for _, r in validas[validas.fonte != "cmsp_projetos"].iterrows():
        casa = "camara_deputados" if r.fonte == "camara" else r.fonte
        tmp = registros[(registros.casa == casa) & (registros.mes == r.mes)]
        if not tmp.empty:
            _linhas_serie(grade, casa, r.mes, tmp)
    # A CMSP é coletada por ano e cada projeto traz a data de apresentação.
    # A série mensal usa o mês do próprio projeto, não a pasta do manifesto.
    if bool(validas.fonte.eq("cmsp_projetos").any()):
        base = registros[registros.casa == "cmsp_proposicoes"]
        for mes in sorted(base.mes.unique()):
            _linhas_serie(grade, "cmsp_proposicoes", mes, base[base.mes == mes])
    return pd.DataFrame(grade).drop_duplicates(["casa","mes","eixo"]) if grade else pd.DataFrame()


def _resultado_vazio(causa: str) -> dict:
    return dict(status="nao_estimavel", motivo=causa,
                coeficiente=None, erro_padrao=None, p_valor=None,
                ic95_inferior=None, ic95_superior=None, n_observacoes=0,
                r_quadrado=None)


def estimar(serie: pd.DataFrame, origem: str, destino: str,
            eixo: str, lag: int, modelo: str) -> dict:
    if serie.empty:
        return _resultado_vazio("Insumo ausente")
    s = serie[serie.eixo == eixo]
    a = s[s.casa == origem].set_index("mes")["proporcao_eixo"].sort_index()
    b = s[s.casa == destino].set_index("mes")["proporcao_eixo"].sort_index()
    if a.empty or b.empty:
        return _resultado_vazio("Casa sem registros elegíveis ou textos indisponíveis")
    # Calendário completo para que saltos de meses NÃO sejam lags de 1 mês.
    inicio = min(pd.Period(a.index.min(), "M"), pd.Period(b.index.min(), "M"))
    fim = max(pd.Period(a.index.max(), "M"), pd.Period(b.index.max(), "M"))
    calendario = pd.period_range(inicio, fim, freq="M").astype(str)
    quadro = pd.DataFrame(index=calendario)
    quadro["y"] = b
    # Deslocamento sobre meses do calendário, não sobre linhas observadas.
    quadro["x"] = a.reindex(calendario).shift(lag)
    quadro = quadro.dropna().copy()
    # Mínimo de 24 meses na regressão. A primeira diferença consome um mês,
    # então exige 25 alinhados para chegar a 24 observações.
    minimo = 25 if modelo == "primeira_diferenca_hac" else 24
    if len(quadro) < minimo:
        return _resultado_vazio(
            f"Somente {len(quadro)} meses alinhados; mínimo de {minimo}")
    quadro["t"] = np.arange(len(quadro))
    quadro["mes_calendario"] = pd.PeriodIndex(quadro.index, freq="M").month
    try:
        if modelo == "tendencia_sazonal_hac":
            mes_dummies = pd.get_dummies(quadro.mes_calendario.astype(str), drop_first=True, dtype=float)
            X = pd.concat([quadro[["x","t"]].reset_index(drop=True),
                           mes_dummies.reset_index(drop=True)], axis=1)
            y = quadro["y"].reset_index(drop=True)
        elif modelo == "primeira_diferenca_hac":
            d = quadro[["x","y"]].diff().dropna()
            X = d[["x"]].reset_index(drop=True)
            y = d["y"].reset_index(drop=True)
        else:
            return _resultado_vazio("Especificação desconhecida")
        if len(y) < 24 or float(X["x"].std()) < 1e-10:
            return _resultado_vazio("Sem graus de liberdade ou variação do preditor")
        X = sm.add_constant(X, has_constant="add").astype(float)
        if np.linalg.matrix_rank(X.to_numpy(dtype=float)) < X.shape[1]:
            return _resultado_vazio("Matriz de desenho com posto deficiente (colinearidade)")
        ajuste = sm.OLS(y.astype(float), X).fit(cov_type="HAC", cov_kwds={"maxlags":3})
        if "x" not in ajuste.params.index:
            return _resultado_vazio("Coeficiente não identificado")
        ci = ajuste.conf_int().loc["x"]
        return dict(status="estimado", motivo=None,
                    coeficiente=float(ajuste.params["x"]),
                    erro_padrao=float(ajuste.bse["x"]),
                    p_valor=float(ajuste.pvalues["x"]),
                    ic95_inferior=float(ci.iloc[0]),
                    ic95_superior=float(ci.iloc[1]),
                    n_observacoes=int(ajuste.nobs),
                    r_quadrado=float(ajuste.rsquared))
    except Exception as exc:  # uma especificação com falha não derruba a grade
        return _resultado_vazio(
            f"Erro de estimação ({type(exc).__name__}): {str(exc).replace(chr(10), ' ')}"
        )


def executar_matriz(serie: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por especificação temporal, inclusive as não estimáveis."""
    from legis.especificacoes import especificacoes_temporais

    saida = []
    for spec in especificacoes_temporais():
        row = {"bloco": "temporal", **spec}
        row.update(estimar(serie, spec["origem"], spec["destino"],
                           spec["eixo"], spec["defasagem_meses"], spec["modelo"]))
        saida.append(row)
    df = pd.DataFrame(saida)
    df["q_bh"] = np.nan
    estimados = df[df.status == "estimado"].index
    if len(estimados):
        p = df.loc[estimados, "p_valor"].to_numpy(dtype=float)
        n = len(p)
        ordem = np.argsort(p)
        q = np.empty(n)
        rank = np.arange(1, n + 1)
        ordenado = p[ordem] * n / rank
        ordenado = np.minimum.accumulate(ordenado[::-1])[::-1]
        q[ordem] = np.minimum(ordenado, 1)
        df.loc[estimados, "q_bh"] = q
    return df
