"""Testes da coleta mensal de proposições, sem depender da rede."""
import unittest
from datetime import date

from legis.corpus_multinivel import camara_proposicoes, mes_limites


class ClienteFake:
    def __init__(self, paginas):
        self.paginas = paginas
        self.chamadas = []

    def json(self, url, params):
        self.chamadas.append((url, params))
        return self.paginas.get(params["pagina"], {"dados": []})


class TestProposicoesCamara(unittest.TestCase):
    def test_mes_bissexto(self):
        self.assertEqual(mes_limites(2024, 2),
                         (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(mes_limites(2025, 12),
                         (date(2025, 12, 1), date(2025, 12, 31)))

    def test_paginacao_realista_e_deduplicacao(self):
        cliente = ClienteFake({
            1: {"dados": [{"id": 10, "ementa": "Educação"},
                          {"id": 11, "ementa": "Saúde"}]},
            2: {"dados": [{"id": 11, "ementa": "Saúde"},
                          {"id": 12, "ementa": "Tributação"}]},
            3: {"dados": []},
        })
        registros = camara_proposicoes(
            cliente, date(2024, 1, 1), date(2024, 1, 31),
            itens_por_pagina=2, limite_paginas=5,
        )
        self.assertEqual([r["id_externo"] for r in registros], ["10", "11", "12"])
        self.assertEqual(len(cliente.chamadas), 3)
        self.assertEqual(cliente.chamadas[0][1]["dataInicio"], "2024-01-01")
        self.assertEqual(cliente.chamadas[0][1]["dataFim"], "2024-01-31")
        self.assertEqual(registros[0]["qualidade_texto"], "ementa_oficial_nao_integral")
        self.assertIsNone(registros[0]["texto"])
        self.assertEqual(registros[0]["tipo_registro"], "proposicao")
        self.assertEqual(registros[0]["casa"], "camara_proposicoes")

    def test_pagina_repetida_nao_e_cobertura_completa(self):
        class ClienteRepetido:
            def json(self, url, params):
                return {"dados": [{"id": 1}, {"id": 2}]}

        with self.assertRaisesRegex(ValueError, "sem novos IDs"):
            camara_proposicoes(
                ClienteRepetido(), date(2025, 3, 1), date(2025, 3, 31),
                itens_por_pagina=2, limite_paginas=5,
            )

    def test_limite_nao_trunca_silenciosamente(self):
        cliente = ClienteFake({1: {"dados": [{"id": 1}, {"id": 2}]}})
        with self.assertRaisesRegex(RuntimeError, "coleta interrompida"):
            camara_proposicoes(
                cliente, date(2025, 3, 1), date(2025, 3, 31),
                itens_por_pagina=2, limite_paginas=1,
            )

    def test_resposta_invalida(self):
        cliente = ClienteFake({1: {"outra_chave": []}})
        with self.assertRaisesRegex(ValueError, "resposta de proposições inválida"):
            camara_proposicoes(cliente, date(2025, 3, 1), date(2025, 3, 31))

    def test_pagina_final_vazia_e_coleta_verdadeiramente_vazia(self):
        cliente = ClienteFake({1: {"dados": []}})
        registros = camara_proposicoes(
            cliente, date(2025, 3, 1), date(2025, 3, 31),
            itens_por_pagina=100,
        )
        self.assertEqual(registros, [])
        self.assertEqual(len(cliente.chamadas), 1)


if __name__ == "__main__":
    unittest.main()
