"""A grade de 630 é derivada, nunca escrita à mão."""
from __future__ import annotations

import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legis.analise_multinivel import EIXOS, LAGS, MODELOS
from legis.especificacoes import (
    AMOSTRAS, CONTROLES_TIPO, INSTITUICOES, RELACOES_TEMPORAIS,
    contagens, especificacoes_cox, especificacoes_logit,
    especificacoes_temporais,
)


class GradeTest(unittest.TestCase):
    def test_quatro_instituicoes_e_doze_pares_ordenados(self):
        self.assertEqual(len(INSTITUICOES), 4)
        self.assertEqual(len(RELACOES_TEMPORAIS), 12)
        self.assertEqual(len(set(RELACOES_TEMPORAIS)), 12)
        for origem, destino in RELACOES_TEMPORAIS:
            self.assertNotEqual(origem, destino)
            self.assertIn(origem, INSTITUICOES)
            self.assertIn(destino, INSTITUICOES)

    def test_contagens_derivadas(self):
        self.assertEqual(contagens(), {
            "temporal": 576, "logit": 36, "cox": 18, "total": 630,
        })
        self.assertEqual(12 * len(EIXOS) * len(LAGS) * len(MODELOS), 576)
        self.assertEqual(len(EIXOS) * len(AMOSTRAS) * len(CONTROLES_TIPO), 36)
        self.assertEqual(len(EIXOS) * len(AMOSTRAS), 18)

    def test_especificacoes_temporais_na_ordem_dos_pares(self):
        linhas = especificacoes_temporais()
        self.assertEqual(len(linhas), 576)
        pares = []
        for linha in linhas:
            par = (linha["origem"], linha["destino"])
            if not pares or pares[-1] != par:
                pares.append(par)
            for campo in ("desfecho", "eixo", "defasagem_meses", "modelo"):
                self.assertIn(campo, linha)
        self.assertEqual(pares, RELACOES_TEMPORAIS)
        self.assertEqual(linhas[0]["origem"], "camara_deputados")
        self.assertEqual(linhas[0]["destino"], "senado")
        self.assertEqual(linhas[-1]["origem"], "cmsp_proposicoes")
        self.assertEqual(linhas[-1]["destino"], "almg")

    def test_blocos_logit_e_cox(self):
        logit = especificacoes_logit()
        cox = especificacoes_cox()
        self.assertEqual(len(logit), 36)
        self.assertEqual(len(cox), 18)
        self.assertEqual({(x["eixo"], x["amostra"], x["controle_tipo"]) for x in logit},
                         {(e, a, c) for e in EIXOS for a in AMOSTRAS
                          for c in CONTROLES_TIPO})
        self.assertEqual({(x["eixo"], x["amostra"]) for x in cox},
                         {(e, a) for e in EIXOS for a in AMOSTRAS})


if __name__ == "__main__":
    unittest.main()
