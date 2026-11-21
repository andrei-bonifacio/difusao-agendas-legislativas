"""Promulgação municipal, logit e Cox preservam linhas não estimáveis."""
from __future__ import annotations

import sys
from pathlib import Path
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.analise_multinivel import EIXOS
from legis.analise_publicacao import (
    COLUNAS, COLUNAS_PROJETOS, executar_cox, executar_logit, preparar_projetos,
)


def projetos_sinteticos() -> pd.DataFrame:
    """Tema aumenta a promulgação sem prever perfeitamente, para haver ajuste."""
    import random

    rng = random.Random(7)
    linhas = []
    for i in range(200):
        tema = rng.random() < 0.5
        promulgado = rng.random() < (0.55 if tema else 0.2)
        linhas.append({
            "id": f"P{i:03d}",
            "ano": 2019 + (i % 4),
            "tipo": "PL" if (i // 4) % 2 == 0 else "PDL",
            "mes_apresentacao": 1 + (i % 12),
            "eixos": ["saude"] if tema else ["educacao"],
            "promulgado": promulgado,
            "mes_encerramento": 6,
            "duracao_meses": float(rng.randint(1, 20) if promulgado
                                   else rng.randint(10, 40)),
            "evento": "promulgado" if promulgado else "outro_motivo",
        })
    return pd.DataFrame(linhas)


class PrepararProjetosTest(unittest.TestCase):
    def test_junta_por_chave_e_usa_motivo_oficial(self):
        projetos = [
            {"id_externo": "A1", "ano": 2019, "original": {
                "chave": "A1", "tipo": "PL", "ano": 2019,
                "data": "10/03/2019", "ementa": "Saúde pública",
                "dataNorma": "01/01/2019",
            }},
            {"original": {
                "chave": "A2", "tipo": "PDL", "ano": 2019,
                "data": "2019-04-01", "ementa": "Educação básica",
            }},
            {"id_externo": "A3", "original": {
                "chave": "A3", "tipo": "PL", "ano": 2019,
                "data": "2019-06-01", "ementa": "Segurança pública",
                "dataNorma": "2019-06-02",
            }},
        ]
        encerrados = [
            {"original": {"chave": "A1", "motivo": "promulgado",
                          "data": "10/09/2019"}},
            {"original": {"chave": "A2", "motivo": "ARQUIVADO",
                          "data": "2019-05-01"}},
        ]
        df = preparar_projetos(projetos, encerrados)
        self.assertEqual(len(df), 3)
        self.assertEqual(tuple(df.columns), COLUNAS_PROJETOS)
        por_id = df.set_index("id")

        self.assertTrue(bool(por_id.loc["A1", "promulgado"]))
        self.assertEqual(por_id.loc["A1", "evento"], "promulgado")
        self.assertEqual(por_id.loc["A1", "mes_encerramento"], 9)
        self.assertGreater(por_id.loc["A1", "duracao_meses"], 0)

        self.assertFalse(bool(por_id.loc["A2", "promulgado"]))
        self.assertEqual(por_id.loc["A2", "evento"], "outro_motivo")

        self.assertFalse(bool(por_id.loc["A3", "promulgado"]))
        self.assertEqual(por_id.loc["A3", "evento"], "censurado_fim_do_estudo")
        self.assertGreater(por_id.loc["A3", "duracao_meses"], 0)

    def test_sem_dados_devolve_colunas(self):
        df = preparar_projetos([], [])
        self.assertTrue(df.empty)
        self.assertEqual(tuple(df.columns), COLUNAS_PROJETOS)


class BlocosTest(unittest.TestCase):
    def test_logit_produz_linha_estimavel_e_36_linhas(self):
        df = executar_logit(projetos_sinteticos(), EIXOS)
        self.assertEqual(len(df), 36)
        self.assertEqual(tuple(df.columns), COLUNAS)
        saude = df[(df.eixo == "saude") & (df.amostra == "todos")
                   & (df.controle_tipo == False)]  # noqa: E712
        self.assertEqual(len(saude), 1)
        self.assertEqual(saude.iloc[0]["status"], "estimado")
        self.assertLess(float(saude.iloc[0]["p_valor"]), 0.05)

    def test_logit_sem_desfecho_nao_estima_e_explica(self):
        df = executar_logit(projetos_sinteticos().drop(columns=["promulgado"]), EIXOS)
        self.assertEqual(len(df), 36)
        self.assertTrue(df.status.eq("nao_estimavel").all())
        self.assertTrue(df.motivo.str.contains("promulgado").all())
        self.assertTrue(df.coeficiente.isna().all())

    def test_cox_uma_linha_por_eixo_e_amostra(self):
        df = executar_cox(projetos_sinteticos(), EIXOS)
        self.assertEqual(len(df), 18)
        self.assertEqual(tuple(df.columns), COLUNAS)
        self.assertEqual(df.groupby(["eixo", "amostra"]).size().max(), 1)
        self.assertTrue(df.bloco.eq("cox").all())

    def test_cox_estima_e_nao_mascara_erro_de_ajuste(self):
        df = executar_cox(projetos_sinteticos(), EIXOS)
        saude = df[df.eixo == "saude"]
        self.assertTrue(saude.status.eq("estimado").any())
        self.assertFalse(saude.motivo.fillna("").str.contains("Erro de estimação").any())
        estimado = saude[saude.status == "estimado"].iloc[0]
        self.assertGreater(int(estimado["n_observacoes"]), 0)
        self.assertLess(float(estimado["p_valor"]), 0.05)

    def test_projeto_sem_data_de_encerramento_e_censurado(self):
        projetos = [
            {"original": {"chave": "B1", "tipo": "PL", "ano": 2020,
                          "data": "2020-01-15", "ementa": "Saúde"}},
        ]
        df = preparar_projetos(projetos, [])
        self.assertEqual(df.iloc[0]["evento"], "censurado_fim_do_estudo")
        self.assertFalse(bool(df.iloc[0]["promulgado"]))
        self.assertGreater(df.iloc[0]["duracao_meses"], 60)

    def test_projeto_sem_data_de_apresentacao_fica_sem_duracao(self):
        projetos = [{"original": {"chave": "C1", "tipo": "PL", "ano": 2020,
                                  "ementa": "Saúde"}}]
        df = preparar_projetos(projetos, [])
        self.assertEqual(df.iloc[0]["evento"], "sem_encerramento")
        self.assertTrue(pd.isna(df.iloc[0]["duracao_meses"]))

    def test_vazio_nao_imputa_zero(self):
        vazio = pd.DataFrame({c: pd.Series(dtype=object) for c in COLUNAS_PROJETOS})
        logit = executar_logit(vazio, EIXOS)
        cox = executar_cox(vazio, EIXOS)
        self.assertEqual(len(logit), 36)
        self.assertEqual(len(cox), 18)
        for df in (logit, cox):
            self.assertTrue(df.status.eq("nao_estimavel").all())
            self.assertTrue(df.motivo.eq("Insumo ausente").all())
            self.assertTrue(df.coeficiente.isna().all())


if __name__ == "__main__":
    unittest.main()
