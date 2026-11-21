from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from legis.corpus_multinivel import coletar_mes_camara

DEPUTADOS = [
    {"id": 1, "nome": "Ana", "siglaUf": "SP", "siglaPartido": "PT"},
    {"id": 2, "nome": "Bia", "siglaUf": "MG", "siglaPartido": "PSDB"},
]


class ClienteFalso:
    """Cliente HTTP mínimo: serve /deputados e /deputados/{id}/discursos."""

    def __init__(self, falhar: set[int] | None = None, vazio: set[int] | None = None):
        self.chamadas: list[tuple[str, dict]] = []
        self.falhar = falhar or set()
        self.vazio = vazio or set()

    def json(self, url: str, parametros: dict | None = None) -> dict:
        self.chamadas.append((url, dict(parametros or {})))
        if url.endswith("/discursos"):
            deputado_id = int(url.rstrip("/").rsplit("/", 2)[1])
            if deputado_id in self.falhar:
                raise RuntimeError(f"falha simulada em {deputado_id}")
            if deputado_id in self.vazio:
                return {"dados": []}
            return {"dados": [{
                "dataHoraInicio": "2025-03-05T10:00:00",
                "sumario": f"Fala da deputada {deputado_id}",
                "transcricao": "Transcrição integral",
                "idEvento": 500 + deputado_id,
            }]}
        return {"dados": DEPUTADOS}


class TestColetaMesCamara(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.saida = Path(self.tmp.name)
        self.pasta = self.saida / "2025" / "03"

    def ler_json(self, nome: str):
        return json.loads((self.pasta / nome).read_text(encoding="utf-8"))

    def test_mes_completo_grava_tres_arquivos(self):
        resumo = coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida)

        for nome in ("camara.jsonl", "camara_auditoria.json", "manifesto.json"):
            self.assertTrue((self.pasta / nome).exists(), nome)
        manifesto = self.ler_json("manifesto.json")
        fonte = manifesto["fontes"]["camara"]
        self.assertEqual(manifesto["cobertura_camara"], "completa")
        self.assertEqual(fonte["status"], "ok")
        self.assertEqual(fonte["registros"], 2)
        self.assertEqual(fonte["com_texto_integral"], 2)
        self.assertEqual(fonte["deputados_esperados"], 2)
        self.assertEqual(fonte["deputados_ok"], 2)
        self.assertEqual(fonte["sem_discursos"], 0)
        self.assertEqual(fonte["deputados_com_erro"], 0)
        self.assertEqual(fonte["arquivo"], "2025/03/camara.jsonl")
        self.assertEqual(fonte["auditoria_arquivo"], "2025/03/camara_auditoria.json")
        self.assertEqual(resumo["status"], "coletado")
        self.assertEqual(len(self.ler_json("camara_auditoria.json")), 2)

    def test_reexecucao_mantem_ids_unicos_e_contagens(self):
        coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida)
        antes = (self.pasta / "camara.jsonl").read_text(encoding="utf-8")

        resumo = coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida, refazer=True)

        depois = (self.pasta / "camara.jsonl").read_text(encoding="utf-8")
        linhas = [json.loads(linha) for linha in depois.splitlines()]
        ids = [linha["id_registro"] for linha in linhas]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(antes, depois)
        self.assertEqual(resumo["fonte"]["registros"], 2)

    def test_falha_em_um_deputado_marca_parcial(self):
        resumo = coletar_mes_camara(ClienteFalso(falhar={2}), 2025, 3, self.saida)

        manifesto = self.ler_json("manifesto.json")
        fonte = manifesto["fontes"]["camara"]
        self.assertEqual(manifesto["cobertura_camara"], "parcial")
        self.assertEqual(fonte["status"], "parcial")
        self.assertEqual(fonte["deputados_com_erro"], 1)
        self.assertEqual(fonte["deputados_ok"], 1)
        self.assertEqual(fonte["registros"], 1)
        self.assertEqual(resumo["cobertura_camara"], "parcial")

    def test_limite_de_deputados_marca_amostra(self):
        coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida, limite_deputados=1)

        manifesto = self.ler_json("manifesto.json")
        fonte = manifesto["fontes"]["camara"]
        self.assertEqual(manifesto["cobertura_camara"], "amostra")
        self.assertEqual(fonte["deputados_esperados"], 1)
        self.assertEqual(len(self.ler_json("camara_auditoria.json")), 1)
        self.assertEqual(fonte["registros"], 1)

    def test_amostra_nao_e_retomada_como_completa(self):
        coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida, limite_deputados=1)
        cliente = ClienteFalso()

        resumo = coletar_mes_camara(cliente, 2025, 3, self.saida)

        self.assertTrue(cliente.chamadas)
        self.assertEqual(resumo["status"], "coletado")
        self.assertEqual(self.ler_json("manifesto.json")["cobertura_camara"], "completa")

    def test_mes_completo_nao_consulta_a_rede(self):
        coletar_mes_camara(ClienteFalso(), 2025, 3, self.saida)
        cliente = ClienteFalso()

        resumo = coletar_mes_camara(cliente, 2025, 3, self.saida)

        self.assertEqual(cliente.chamadas, [])
        self.assertEqual(resumo["status"], "retomado")
        self.assertEqual(resumo["fonte"]["registros"], 2)

    def test_mes_sem_discursos_e_observacao_legitima(self):
        resumo = coletar_mes_camara(ClienteFalso(vazio={1, 2}), 2025, 3, self.saida)

        fonte = self.ler_json("manifesto.json")["fontes"]["camara"]
        self.assertEqual(fonte["status"], "ok")
        self.assertEqual(fonte["registros"], 0)
        self.assertEqual(fonte["sem_discursos"], 2)
        self.assertEqual(fonte["deputados_com_erro"], 0)
        self.assertEqual(resumo["cobertura_camara"], "completa")


if __name__ == "__main__":
    unittest.main()
