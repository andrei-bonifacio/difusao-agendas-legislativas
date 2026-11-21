"""Paginação de índices ALMG sem interpretar lacunas como cobertura completa."""
from datetime import date
import unittest
from urllib.parse import parse_qs, urlparse

from legis.indices_escritos import descobrir_periodo_almg


def html_url(id_doc, dia, proxima=False):
    a = f'<a href="/pronunciamentos/deputado-exemplo/{dia}/{id_doc}">Deputado exemplo</a>'
    if proxima:
        a += '<a href="?pagina=2">Próxima</a>'
    return ("<html><body>" + a + "</body></html>").encode("utf-8")


class ClienteFake:
    def __init__(self, paginas):
        self.paginas = paginas
        self.chamadas = []

    def obter(self, url, accept=None):
        self.chamadas.append(url)
        p = int(parse_qs(urlparse(url).query)["pagina"][0])
        return self.paginas[p]


class TestIndiceEscrito(unittest.TestCase):
    def setUp(self):
        self.ini = date(2024, 2, 20)
        self.fim = date(2024, 2, 20)

    def test_liga_paginacao_sem_contar_mes_completo(self):
        cliente = ClienteFake({
            1: html_url(49285, "2024-02-20", True),
            2: html_url(49286, "2024-02-20", False),
        })
        resultado = descobrir_periodo_almg(cliente, self.ini, self.fim, 5)
        self.assertEqual(resultado["documentos_candidatos"], 2)
        self.assertEqual(len(cliente.chamadas), 2)
        self.assertEqual(resultado["status"], "fim_visual_da_paginacao_nao_validado_externamente")
        self.assertIn("dataInicio=20%2F02%2F2024", cliente.chamadas[0])
        self.assertIn("não", resultado["aviso"].lower())

    def test_limite_de_paginas_nao_declara_fechamento(self):
        cliente = ClienteFake({
            1: html_url(49285, "2024-02-20", True),
            2: html_url(49286, "2024-02-20", True),
        })
        r = descobrir_periodo_almg(cliente, self.ini, self.fim, 1)
        self.assertEqual(r["status"], "limite_max_paginas_atribuido")
        self.assertEqual(r["documentos_candidatos"], 1)

    def test_resposta_repetida_sinalizada(self):
        pagina = html_url(49285, "2024-02-20", True)
        cliente = ClienteFake({1: pagina, 2: pagina})
        r = descobrir_periodo_almg(cliente, self.ini, self.fim, 4)
        self.assertEqual(r["status"], "paginacao_repetida")

    def test_links_de_outros_anos_ficam_fora(self):
        cliente = ClienteFake({1: html_url(99285, "2023-02-20", False)})
        r = descobrir_periodo_almg(cliente, self.ini, self.fim, 3)
        self.assertEqual(r["status"], "sem_links_verificaveis_na_consulta")
        self.assertEqual(r["documentos_candidatos"], 0)

    def test_periodo_fora_do_escopo_recusado(self):
        with self.assertRaisesRegex(ValueError, "Período"):
            descobrir_periodo_almg(
                ClienteFake({}), date(2026, 1, 1), date(2026, 1, 2)
            )


if __name__ == "__main__":
    unittest.main()
