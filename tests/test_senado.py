import unittest
from datetime import date

from legis.coleta.senado import coletar, periodos, registros_pronunciamentos


class TestSenado(unittest.TestCase):
    def test_periodos_sem_sobreposicao(self):
        self.assertEqual(
            list(periodos(date(2025, 1, 1), date(2025, 1, 4), dias=3)),
            [(date(2025, 1, 1), date(2025, 1, 3)), (date(2025, 1, 4), date(2025, 1, 4))]
        )

    def test_resposta_aninhada(self):
        entrada = {"ListaDiscursos": {"Discursos": {"Discurso": [
            {"CodigoPronunciamento": "9", "DataPronunciamento": "2025-01-01"},
            {"CodigoPronunciamento": "10", "DataPronunciamento": "2025-01-01"},
        ]}}}
        self.assertEqual(len(registros_pronunciamentos(entrada)), 2)

    def test_coleta_texto_sob_demanda(self):
        urls = []
        def lista(url):
            urls.append(url)
            return {"Discurso": [{"CodigoPronunciamento": "9", "NomeParlamentar": "Pessoa"}]}
        def texto(url):
            urls.append(url)
            return "Texto integral"
        saida = coletar(date(2025, 1, 1), date(2025, 1, 1),
                       incluir_texto=True, requisitar_json=lista, requisitar_texto=texto)
        self.assertEqual(len(saida), 1)
        self.assertEqual(saida[0]["texto"], "Texto integral")
        self.assertEqual(len(urls), 2)
        self.assertIn("20250101/20250101.json", urls[0])
        self.assertTrue(urls[1].endswith("/9"))


if __name__ == "__main__":
    unittest.main()
