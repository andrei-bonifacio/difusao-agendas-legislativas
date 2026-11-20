"""Painel exploratório: mostra somente registros efetivamente coletados."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
ARQUIVO = RAIZ / "data/processed/discursos_camara.jsonl"
st.set_page_config(page_title="Agendas legislativas", layout="wide")
st.title("Difusão de agendas legislativas")
st.caption("Protótipo exploratório: dados reais da API quando disponíveis; sem índices de sentimento ou causalidade.")

if not ARQUIVO.exists() or ARQUIVO.stat().st_size == 0:
    st.info("Ainda não há registros processados. Execute o coletor piloto conforme o README.")
    st.stop()

registros = []
with ARQUIVO.open(encoding="utf-8") as f:
    for linha in f:
        if linha.strip():
            registros.append(json.loads(linha))
if not registros:
    st.info("O arquivo local não contém registros.")
    st.stop()

df = pd.DataFrame(registros)
df["data_hora"] = pd.to_datetime(df["data_hora"], errors="coerce")
df["eixos_preliminares"] = df["eixos_preliminares"].apply(
    lambda valores: valores if isinstance(valores, list) else []
)
eixos = sorted({eixo for valores in df["eixos_preliminares"] for eixo in valores})
escolha = st.selectbox("Eixo temático", ["Todos"] + eixos)
visao = df if escolha == "Todos" else df[df["eixos_preliminares"].apply(lambda x: escolha in x)]
st.metric("Registros na seleção", len(visao))
st.warning("Categorias obtidas por expressões no sumário; não constituem validação semântica ou de posicionamento.")

series = visao.dropna(subset=["data_hora"]).copy()
if not series.empty:
    series["mes"] = series["data_hora"].dt.to_period("M").dt.to_timestamp()
    frequencia = series.groupby("mes").size().rename("discursos")
    st.subheader("Registros por mês")
    st.line_chart(frequencia)
else:
    st.info("Sem datas válidas nos registros selecionados.")

colunas = ["data_hora", "id_parlamentar", "sumario", "url_original", "eixos_preliminares"]
st.subheader("Registros e fontes")
st.dataframe(visao[colunas], hide_index=True, use_container_width=True)
st.caption("Próximas versões: comparar casas, transcrições completas, proposições e difusão temporal.")
