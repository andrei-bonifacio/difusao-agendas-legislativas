from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from legis.coleta.camara import (
    STATUS_COM_DISCURSOS,
    STATUS_ERRO,
    STATUS_SEM_DISCURSOS,
    auditar_deputado,
    coletar_deputados,
    normalizar,
)
from legis.corpus_multinivel import mesclar_jsonl
from legis.normalizacao import normalizar_camara

INICIO = date(2025, 3, 1)
FIM = date(2025, 3, 31)


def discurso(indice: int, dia: int = 5) -> dict:
    return {
        "dataHoraInicio": f"2025-03-{dia:02d}T10:{indice % 60:02d}:00",
        "sumario": f"Fala {indice}",
        "transcricao": "Transcrição integral",
        "idEvento": 100 + indice,
    }


def deputado(codigo: int, nome: str = "Parlamentar") -> dict:
    return {"id": codigo, "nome": nome, "siglaUf": "SP", "siglaPartido": "PT"}


class TestColetaCamara(unittest.TestCase):
    def test_normaliza_preservando_original(self):
        entrada = {"sumario": "Discussão de vacinação", "urlTexto": "https://exemplo.org/doc"}
        saida = normalizar(entrada, 42)
        self.assertEqual(saida["id_parlamentar"], 42)
        self.assertEqual(saida["registro_original"], entrada)
        self.assertEqual(saida["url_original"], entrada["urlTexto"])

    def test_tres_deputados_isolam_falhas_e_status(self):
        def fake(caminho, parametros):
            if caminho.endswith("/1/discursos"):
                return {"dados": [discurso(1)]}
            if caminho.endswith("/2/discursos"):
                return {"dados": []}
            raise RuntimeError("falha simulada")

        registros, auditoria = coletar_deputados(
            [deputado(1, "Ana"), deputado(2, "Bia"), deputado(3, "Caio")],
            INICIO, FIM, requisitar=fake,
        )
        self.assertEqual(
            [r["status"] for r in auditoria],
            [STATUS_COM_DISCURSOS, STATUS_SEM_DISCURSOS, STATUS_ERRO],
        )
        self.assertEqual(len(registros), 1)
        self.assertEqual(registros[0]["id_orador"], "1")
        self.assertEqual(auditoria[0]["discursos"], 1)
        self.assertEqual(auditoria[0]["textos_integrais"], 1)
        self.assertEqual(auditoria[0]["paginas_lidas"], 1)
        self.assertEqual(auditoria[1]["discursos"], 0)
        self.assertEqual(auditoria[1]["erro"], None)
        self.assertEqual(auditoria[2]["erro"]["tipo"], "RuntimeError")
        self.assertEqual(auditoria[2]["paginas_lidas"], 0)

    def test_repeticao_devolve_os_mesmos_ids_sem_duplicar(self):
        def fake(caminho, parametros):
            return {"dados": [discurso(1)]}

        primeira, _ = coletar_deputados([deputado(7)], INICIO, FIM, requisitar=fake)
        segunda, _ = coletar_deputados([deputado(7)], INICIO, FIM, requisitar=fake)
        self.assertEqual(
            [r["id_registro"] for r in primeira],
            [r["id_registro"] for r in segunda],
        )
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "camara.jsonl"
            self.assertEqual(mesclar_jsonl(caminho, primeira), 1)
            self.assertEqual(mesclar_jsonl(caminho, segunda), 1)
            ids = [json.loads(linha)["id_registro"]
                   for linha in caminho.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(ids, [primeira[0]["id_registro"]])

    def test_truncamento_registra_erro_e_preserva_registros(self):
        def fake(caminho, parametros):
            pagina = int(parametros["pagina"])
            return {"dados": [discurso(pagina * 100 + i) for i in range(100)]}

        registros, auditoria = auditar_deputado(
            deputado(9, "Bia"), INICIO, FIM, requisitar=fake, max_paginas=2,
        )
        self.assertEqual(len(registros), 200)
        self.assertEqual(auditoria["paginas_lidas"], 2)
        self.assertEqual(auditoria["discursos"], 200)
        self.assertEqual(auditoria["status"], STATUS_ERRO)
        self.assertEqual(auditoria["erro"]["tipo"], "Truncamento")

    def test_limite_deputados_le_apenas_os_primeiros(self):
        chamadas: list[str] = []

        def fake(caminho, parametros):
            chamadas.append(caminho)
            return {"dados": []}

        _, auditoria = coletar_deputados(
            [deputado(1), deputado(2), deputado(3)],
            INICIO, FIM, requisitar=fake, limite_deputados=2,
        )
        self.assertEqual(len(auditoria), 2)
        self.assertEqual({c.split("/")[2] for c in chamadas}, {"1", "2"})

    def test_discursos_no_mesmo_evento_e_horario_nao_colidem(self):
        def fake(caminho, parametros):
            return {"dados": [
                {"dataHoraInicio": "2025-03-05T10:00:00", "idEvento": 7,
                 "idDiscurso": 11, "sumario": "Ordem"},
                {"dataHoraInicio": "2025-03-05T10:00:00", "idEvento": 7,
                 "idDiscurso": 12, "sumario": "Ordem"},
            ]}

        registros, auditoria = coletar_deputados(
            [deputado(1)], INICIO, FIM, requisitar=fake,
        )
        self.assertEqual(len(registros), 2)
        self.assertEqual(len({r["id_registro"] for r in registros}), 2)
        self.assertEqual({r["id_externo"] for r in registros}, {"11", "12"})
        self.assertEqual(auditoria[0]["discursos"], 2)

    def test_id_oficial_prevalece_sobre_sumario_mutavel(self):
        base = {
            "idDiscurso": 99, "id_parlamentar": 1, "sumario": "Texto antigo",
            "data_hora": "2025-03-05T10:00:00",
            "registro_original": {"idEvento": 7},
        }
        primeiro = normalizar_camara(dict(base))
        segundo = normalizar_camara({**base, "sumario": "Texto corrigido pela API"})
        self.assertEqual(primeiro["id_registro"], segundo["id_registro"])

    def test_sem_id_oficial_o_resumo_ainda_separa_falas(self):
        base = {"id_parlamentar": 1, "sumario": "Fala A",
                "data_hora": "2025-03-05T10:00:00", "registro_original": {}}
        primeiro = normalizar_camara(dict(base))
        segundo = normalizar_camara({**base, "sumario": "Fala B"})
        self.assertNotEqual(primeiro["id_registro"], segundo["id_registro"])

    def test_ordem_deterministica_por_data_e_id(self):
        def fake(caminho, parametros):
            return {"dados": [discurso(2, dia=9), discurso(1, dia=2)]}

        registros, _ = coletar_deputados([deputado(5)], INICIO, FIM, requisitar=fake)
        self.assertEqual([r["data_hora"] for r in registros],
                         sorted(r["data_hora"] for r in registros))


if __name__ == "__main__":
    unittest.main()
