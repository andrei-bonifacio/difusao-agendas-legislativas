"""Dashboard APENAS do piloto; não inventa dados nem afirma causalidade conclusiva."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.piloto_causal import UFS_CONTROLE, analisar_piloto

st.set_page_config(page_title="Piloto DiD | Discursos", page_icon="📊", layout="wide")
st.title("Piloto | Enchentes de 2024 e agenda legislativa")
st.caption("Dados reais da Câmara dos Deputados · Diferenças-em-Diferenças exploratórias · RS versus outros estados")
st.warning("A estimativa NÃO mede o efeito dos discursos sobre políticas públicas. Nem demonstra causalidade da enchente sem hipóteses adicionais.")

PASTA = ROOT / "piloto/outputs"
CAMINHO = PASTA / "painel_deputado_semana.csv"
RESULTADO = PASTA / "resultado.json"

if not CAMINHO.exists() or not RESULTADO.exists():
    st.info("Arquivos do piloto ainda não disponíveis neste checkout. Execute o GitHub Actions e baixe o artefato para piloto/outputs/ ou utilize um checkout com os dados gerados.")
    st.code("python scripts/executar_piloto_causal.py --deputados-por-uf 12\nstreamlit run app/piloto_causal.py")
    st.stop()

painel = pd.read_csv(CAMINHO, dtype={"id_deputado": str, "uf": str, "semana": str})
with RESULTADO.open(encoding="utf-8") as fp:
    resultado = json.load(fp)

if painel.empty or not set(["uf", "semana", "tratado", "pos", "falou_tema", "falou_placebo"]).issubset(painel.columns):
    st.error("Painel inválido ou incompleto")
    st.stop()
if not painel["uf"].eq("RS").any() or not painel["uf"].ne("RS").any():
    st.error("Dados sem grupos tratado e controle")
    st.stop()

principal = resultado["principal"]
amostra = resultado["amostra"]
with st.container():
    a, b, c, d = st.columns(4)
    a.metric("Deputados", f'{amostra["n_parlamentares"]:,}')
    b.metric("Discursos no recorte", f'{amostra["n_discursos"]:,}')
    c.metric("DiD exploratória (p.p.)", f'{principal["did"] * 100:+.2f}')
    d.metric("Sem atividade semanal", f'{amostra["frac_sem_fala"] * 100:.1f}%')

tab_est, tab_dinam, tab_audit = st.tabs(["Estimativa", "Trajetórias semanais", "Dados e limitações"])

with tab_est:
    st.subheader("Comparação entre os períodos")
    base = pd.DataFrame({
        "Grupo": ["RS", "Outros estados"],
        "Pré": [principal["tratado_pre"] * 100, principal["controle_pre"] * 100],
        "Pós": [principal["tratado_pos"] * 100, principal["controle_pos"] * 100],
    })
    st.dataframe(base.style.format({"Pré": "{:.2f}%", "Pós": "{:.2f}%"}), hide_index=True, use_container_width=True)
    st.write("Estimativa = (RS pós − RS pré) − (Controles pós − Controles pré).")
    st.write(f"Resultado: **{principal['did'] * 100:+.2f} pontos percentuais** na probabilidade de um deputado fazer pelo menos uma fala sobre a pauta em uma semana.")
    st.caption("Outcome lexical de assistência social, proteção de famílias, socorro e resposta a desastres. Não é modelo de sentimento nem de posicionamento.")
    col_1, col_2 = st.columns(2)
    with col_1:
        st.subheader("Falso efeito no pré-período")
        st.metric("Primeiras 4 vs últimas 4 semanas", f'{resultado["pre_tendencia_4x4"] * 100:+.2f} p.p.')
        st.caption("Mudança diferencial antes do choque. Não demonstra tendências paralelas, mesmo quando próxima de zero.")
    with col_2:
        st.subheader("Placebo temático")
        st.metric("Educação", f'{resultado["placebo_educacao"]["did"] * 100:+.2f} p.p.')
        st.caption("Outras pautas também podem ser afetadas; o placebo é apenas um diagnóstico.")
    st.subheader("Sensibilidade aos estados de comparação")
    sens = pd.DataFrame([{"UF excluída": uf, "DiD (p.p.)": val * 100}
                         for uf, val in resultado["robustez_sem_uf"].items()])
    st.bar_chart(sens.set_index("UF excluída"))
    st.caption("Cada barra recalcula o estimador removendo um estado controle por vez.")

with tab_dinam:
    st.subheader("Atividade temática por semana")
    serie = pd.DataFrame(resultado["serie_semanal"])
    serie["semana"] = pd.to_datetime(serie["semana"])
    figur = go.Figure()
    figur.add_trace(go.Scatter(
        x=serie["semana"], y=serie["rs"] * 100,
        mode="lines+markers", name="RS", hovertemplate="%{x|%d/%m/%Y}<br>RS: %{y:.2f}%<extra></extra>"))
    figur.add_trace(go.Scatter(
        x=serie["semana"], y=serie["controle"] * 100,
        mode="lines+markers", name="Estados de comparação",
        hovertemplate="%{x|%d/%m/%Y}<br>Controles: %{y:.2f}%<extra></extra>"))
    figur.add_vline(x=pd.Timestamp("2024-05-06").timestamp() * 1000,
                    line_dash="dash", annotation_text="Início pós")
    figur.update_layout(xaxis_title="Semana iniciada em", yaxis_title="Deputados com ≥1 fala temática (%)",
                        legend=dict(orientation="h"), height=390)
    st.plotly_chart(figur, use_container_width=True)
    st.caption("As semanas de 22/04 e 29/04 foram excluídas. A unidade é deputado-semana (inclusive silêncio).")
    st.subheader("Registros por UF e participação semanal")
    por_uf = painel.groupby("uf", as_index=False).agg(
        deputados=("id_deputado", "nunique"),
        discursos=("discursos", "sum"),
        fala_tematica=("falou_tema", "mean"),
        semanas_sem_discurso=("discursos", lambda x: (x == 0).mean()),
    )
    st.dataframe(por_uf.style.format({"fala_tematica": "{:.1%}", "semanas_sem_discurso": "{:.1%}"}),
                 hide_index=True, use_container_width=True)

with tab_audit:
    st.subheader("Transparência e validade")
    st.json(resultado["proveniencia"], expanded=False)
    st.json(resultado["desenho"], expanded=False)
    st.caption("A amostra atual deriva do cadastro da legislatura 57, sem comprovação individual de exercício do mandato em 2024.")
    st.write("**Ameaças à identificação:** efeitos do desastre também nos controles; tendências prévias; composição e participação parlamentar; classificação lexical não validada; efeitos diretos da calamidade sobre normas e decisões.")
    st.write("**O que falta para o projeto central:** vincular discursos, propostas, votações e leis entre as esferas federal, estadual e municipal e procurar uma estratégia de exposição exógena ao discurso.")
    st.download_button("Baixar painel deputado-semana",
                       CAMINHO.read_bytes(), "painel_deputado_semana.csv", "text/csv")
    st.download_button("Baixar indicadores e metodologia", RESULTADO.read_bytes(),
                       "resultado.json", "application/json")
    trecho_path = PASTA / "amostra_trechos.csv"
    if trecho_path.exists():
        with st.expander("Amostras de trechos e links originais (até 200)"):
            amostras = pd.read_csv(trecho_path)
            st.dataframe(amostras, use_container_width=True, hide_index=True)
st.caption("Somente visualização do piloto. Não é uma interface publicada na internet.")
