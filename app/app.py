"""Dashboard descritivo de registros reais; não apresenta inferências de PLN não validadas."""
from pathlib import Path
import json

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
CORPUS = RAIZ / "data/processed/corpus.jsonl"
st.set_page_config(page_title="Agendas legislativas", layout="wide")
st.title("Difusão de agendas legislativas")
st.caption("Visualização exploratória de registros coletados. Ainda não representa análise de difusão, sentimento ou posicionamento político.")

if not CORPUS.exists() or CORPUS.stat().st_size == 0:
    st.info("Ainda não existem dados no corpus local. Consulte docs/fontes_e_cobertura.md e execute um coletor.")
    st.stop()

with CORPUS.open(encoding="utf-8") as fp:
    registros = [json.loads(linha) for linha in fp if linha.strip()]
if not registros:
    st.info("Corpus sem registros.")
    st.stop()
df = pd.DataFrame(registros)
df["data_hora"] = pd.to_datetime(df["data_hora"], errors="coerce", utc=True)
df["mes"] = df["data_hora"].dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None).dt.to_period("M").dt.to_timestamp()
opcoes_casas = sorted(df["casa"].dropna().unique().tolist())
opcoes_qualidade = sorted(df["qualidade_texto"].dropna().unique().tolist())

c1, c2 = st.columns(2)
with c1:
    casa = st.multiselect("Casas legislativas", opcoes_casas, default=opcoes_casas)
with c2:
    qualidade = st.multiselect("Qualidade do texto", opcoes_qualidade, default=opcoes_qualidade)

recorte = df[df["casa"].isin(casa) & df["qualidade_texto"].isin(qualidade)].copy()
a, b, c = st.columns(3)
a.metric("Registros", len(recorte))
b.metric("Com texto integral", int(recorte["texto"].notna().sum()))
c.metric("Casas representadas", int(recorte["casa"].nunique()))
st.warning("Cobertura e formatos diferem entre as casas. Contagens brutas não medem atenção política comparável.")

if not recorte.empty:
    tendencia = recorte.dropna(subset=["mes"]).groupby(["mes", "casa"]).size().unstack(fill_value=0)
    if not tendencia.empty:
        st.subheader("Registros por mês e casa")
        st.line_chart(tendencia)
    st.subheader("Registros e fontes originais")
    colunas = ["data_hora", "casa", "nome_orador", "id_orador", "partido", "resumo", "qualidade_texto", "url_fonte"]
    st.dataframe(recorte[colunas].fillna(""), hide_index=True, use_container_width=True)
    st.download_button(
        "Exportar seleção em CSV",
        recorte[colunas].to_csv(index=False).encode("utf-8-sig"),
        "selecao_discursos.csv", mime="text/csv",
    )

st.caption("Próximas etapas: cobertura temporal auditada, classificação supervisionada dos seis eixos e vinculação a proposições.")
