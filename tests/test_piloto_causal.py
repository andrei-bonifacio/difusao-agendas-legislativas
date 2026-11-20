import unittest

from legis.piloto_causal import (
    SEMANAS, analisar_piloto, classificar, painel_balanceado, UFS,
)


class TestPilotoCausal(unittest.TestCase):
    def test_dicionario_sem_toponimos(self):
        self.assertTrue(classificar("Foi aprovado um auxílio emergencial"))
        self.assertTrue(classificar("Famílias desabrigadas pelas enchentes"))
        self.assertFalse(classificar("Rio Grande do Sul"))
        self.assertFalse(classificar("A educação infantil foi discutida"))

    def test_painel_zero_silencio(self):
        pessoas = [{"id": str(i), "nome": str(i), "siglaUf": uf}
                   for i, uf in enumerate(UFS, 1)]
        painel = painel_balanceado(pessoas, [])
        self.assertEqual(len(painel), len(UFS) * len(SEMANAS))
        self.assertEqual(sum(r["falou_tema"] for r in painel), 0)

    def test_did_conhecido(self):
        pessoas = [{"id": str(i), "nome": str(i), "siglaUf": uf}
                   for i, uf in enumerate(UFS, 1)]
        painel = painel_balanceado(pessoas, [])
        for row in painel:
            if row["uf"] == "RS" and row["pos"]:
                row["falou_tema"] = 1
        saida = analisar_piloto(painel)
        self.assertAlmostEqual(saida["principal"]["did"], 1.0)
        self.assertAlmostEqual(saida["pre_tendencia_4x4"], 0.0)
        self.assertAlmostEqual(saida["placebo_educacao"]["did"], 0.0)

    def test_semana_evento_excluida(self):
        pessoas = [{"id": "1", "siglaUf": "RS"}]
        discursos = [
            {"id_registro": "x", "id_orador": "1", "data_hora": "2024-05-02",
             "texto": "A calamidade atingiu famílias"},
            {"id_registro": "y", "id_orador": "1", "data_hora": "2024-05-06",
             "texto": "A calamidade atingiu famílias"},
        ]
        painel = painel_balanceado(pessoas, discursos)
        self.assertEqual(sum(r["discursos"] for r in painel), 1)


if __name__ == "__main__":
    unittest.main()
