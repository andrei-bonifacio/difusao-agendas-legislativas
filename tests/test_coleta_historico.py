"""Testes de paginação e partição mensal sem acesso à rede."""
import unittest
from datetime import date
from scripts.coletar_historico import meses, paginas_camara


class TestColetaHistorica(unittest.TestCase):
    def test_mes_virada(self):
        m = list(meses(date(2024, 12, 15), date(2025, 2, 10)))
        self.assertEqual(m, [(date(2024, 12, 15), date(2024, 12, 31)),
                             (date(2025, 1, 1), date(2025, 1, 31)),
                             (date(2025, 2, 1), date(2025, 2, 10))])

    def test_paginacao_e_deduplicacao(self):
        class Cliente:
            def json(self, url, params):
                if params["pagina"] == 1:
                    return {"dados": [{"id": 1}, {"id": 2}]}
                return {"dados": [{"id": 2}, {"id": 3}]}
        saida = list(paginas_camara(Cliente(), date(2024, 1, 1), date(2024, 1, 31), itens=2))
        self.assertEqual([r["id"] for r in saida], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
