import unittest

from legis.nlp.temas import classificar_eixos, simplificar


class TestTemas(unittest.TestCase):
    def test_acentos(self):
        self.assertEqual(simplificar("Educação e SAÚDE!"), "educacao e saude")

    def test_multilabel(self):
        mapa = {"saude": ["vacinação"], "educacao": ["educação"]}
        self.assertEqual(
            classificar_eixos("A vacinação e a educação são discutidas", mapa),
            ["saude", "educacao"],
        )

    def test_expressao_completa(self):
        self.assertEqual(classificar_eixos("impostos", {"tributacao": ["imposto"]}), [])

    def test_sem_posicionamento_inferido(self):
        mapa = {"saude": ["vacinação"]}
        self.assertEqual(classificar_eixos("Contra a vacinação", mapa), ["saude"])


if __name__ == "__main__":
    unittest.main()
