import unittest

from legis.coleta.camara import coletar_discursos, normalizar


class TestColetaCamara(unittest.TestCase):
    def test_normaliza_preservando_original(self):
        entrada = {"sumario": "Discussão de vacinação", "urlTexto": "https://exemplo.org/doc"}
        saida = normalizar(entrada, 42)
        self.assertEqual(saida["id_parlamentar"], 42)
        self.assertEqual(saida["registro_original"], entrada)
        self.assertEqual(saida["url_original"], entrada["urlTexto"])

    def test_paginacao_limitada(self):
        chamadas = []

        def fake(caminho, params):
            chamadas.append((caminho, params))
            return {"dados": [{"sumario": "Educação"}]}

        registros = coletar_discursos(10, max_paginas=8, requisitar=fake)
        self.assertEqual(len(registros), 1)
        self.assertEqual(len(chamadas), 1)

    def test_erro_em_resposta_inesperada(self):
        with self.assertRaises(ValueError):
            coletar_discursos(10, requisitar=lambda *_: {})


if __name__ == "__main__":
    unittest.main()
