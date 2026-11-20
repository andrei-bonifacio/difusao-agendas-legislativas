"""Reestimação auditável do estudo-piloto, exclusivamente com dados reais já coletados.

Uso: python scripts/reestimar_econometria.py --painel painel_deputado_semana.csv
Não interpreta os coeficientes como impacto causal de discurso em políticas públicas.
"""
import argparse
import json
from pathlib import Path

import pandas as pd
import statsmodels.formula.api as smf

SEMANAS = ["2024-02-26", "2024-03-04", "2024-03-11", "2024-03-18",
           "2024-03-25", "2024-04-01", "2024-04-08", "2024-04-15",
           "2024-05-06", "2024-05-13", "2024-05-20", "2024-05-27",
           "2024-06-03", "2024-06-10", "2024-06-17", "2024-06-24"]

VARIAVEIS = ("falou_tema", "discursos_tema", "discursos", "ativo",
             "falou_placebo", "discursos_placebo", "proporcao_tematica")


def did(df, y, controles=None):
    if controles is None:
        controles = set(df["uf"].unique()) - {"RS"}
    d = df[df["uf"].isin(set(controles) | {"RS"})]
    t = d[d.uf.eq("RS")].groupby("pos")[y].mean()
    c = d[d.uf.ne("RS")].groupby("pos")[y].mean()
    if len(t) != 2 or len(c) != 2:
        raise ValueError("Grupos sem observações pré ou pós")
    return {"rs_pre": float(t.loc[0]), "rs_pos": float(t.loc[1]),
            "controle_pre": float(c.loc[0]), "controle_pos": float(c.loc[1]),
            "did": float((t.loc[1] - t.loc[0]) - (c.loc[1] - c.loc[0])),
            "n": len(d), "n_deputados": int(d.id_deputado.nunique())}


def modelo_fe(df, y):
    m = smf.ols(y + " ~ tratado:pos + C(id_deputado) + C(semana)", data=df).fit()
    coef = "tratado:pos"
    i = list(m.params.index).index(coef)
    se_estado = m.get_robustcov_results(cov_type="cluster", groups=df.uf).bse[i]
    se_deputado = m.get_robustcov_results(cov_type="cluster", groups=df.id_deputado).bse[i]
    return {"coef": float(m.params[coef]), "se_uf_diagnostico": float(se_estado),
            "se_deputado_diagnostico": float(se_deputado), "r2": float(m.rsquared)}


def rotacionar(df, y):
    a = df.groupby(["uf", "pos"])[y].mean().unstack()
    mudanca = a[1] - a[0]
    vals = {uf: float(mudanca[uf] - mudanca.drop(uf).mean()) for uf in sorted(mudanca.index)}
    rs = vals["RS"]
    return {"valores": vals,
            "fracao_com_modulo_maior_ou_igual": sum(abs(v) >= abs(rs) - 1e-12 for v in vals.values()) / len(vals),
            "nota": "Contrastes descritivos; o estado afetado não foi aleatorizado."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--painel", required=True, type=Path)
    parser.add_argument("--saida", type=Path, default=Path("piloto/analise_ampliada"))
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.painel, dtype={"id_deputado": str, "semana": str, "uf": str})
    assert len(df) == 2112 and df.id_deputado.nunique() == 132
    assert sorted(df.semana.unique()) == SEMANAS
    assert not df.duplicated(["id_deputado", "semana"]).any()
    assert set(df.groupby("uf").id_deputado.nunique()) == {12}
    assert (df.discursos_tema <= df.discursos).all()

    df["ativo"] = (df.discursos > 0).astype(int)
    df["proporcao_tematica"] = (df.discursos_tema / df.discursos.replace(0, float("nan"))).fillna(0)
    resultados = {}
    linhas = []
    for y in VARIAVEIS:
        medias = did(df, y)
        fe = modelo_fe(df, y)
        resultados[y] = {"medias": medias, "efeitos_fixos": fe}
        linhas.append({"variavel": y, **medias, **fe})
    pd.DataFrame(linhas).to_csv(args.saida / "estimativas_7_variaveis.csv", index=False)

    pre = df[df.semana.isin(SEMANAS[:8])].copy()
    pre["pos"] = pre.semana.isin(SEMANAS[4:8]).astype(int)
    pos = df[df.semana.isin(SEMANAS[8:])].copy()
    pos["pos"] = pos.semana.isin(SEMANAS[12:]).astype(int)
    estados = sorted(set(df.uf.unique()) - {"RS"})
    loo = {uf: did(df, "falou_tema", set(estados) - {uf})["did"] for uf in estados}
    serie = []
    for semana, grupo in df.groupby("semana"):
        t = grupo[grupo.uf.eq("RS")].falou_tema.mean()
        c = grupo[grupo.uf.ne("RS")].falou_tema.mean()
        serie.append({"semana": semana, "rs": float(t), "controles": float(c),
                      "diferenca": float(t - c)})
    pd.DataFrame(serie).to_csv(args.saida / "serie_semanal.csv", index=False)
    pd.DataFrame({"uf_excluida": list(loo), "estimativa": list(loo.values())}).to_csv(
        args.saida / "sensibilidade_uf.csv", index=False)

    todos = {"modelos": resultados, "pre_falso_4x4": did(pre, "falou_tema"),
             "dinamica_pos_4x4": did(pos, "falou_tema"),
             "somente_SC_PR": did(df, "falou_tema", {"SC", "PR"}),
             "SC_PR_SP": did(df, "falou_tema", {"SC", "PR", "SP"}),
             "sem_RJ": did(df, "falou_tema", set(estados) - {"RJ"}),
             "retirada_uf": loo, "rotacao_uf": rotacionar(df, "falou_tema"),
             "observacoes_sem_discursos": int(df.discursos.eq(0).sum()),
             "deputados_com_discursos": int(df.groupby("id_deputado").discursos.sum().gt(0).sum()),
             "restricao": "Um estado tratado; indicadores lexicais não validados; sem efeitos sobre decisões legislativas."}
    with (args.saida / "resultados_econometricos.json").open("w", encoding="utf-8") as fp:
        json.dump(todos, fp, ensure_ascii=False, indent=2)
    print("DiD principal:", resultados["falou_tema"]["medias"]["did"])
    print("Modelos:", len(resultados))
    print("Saída:", args.saida)


if __name__ == "__main__":
    main()
