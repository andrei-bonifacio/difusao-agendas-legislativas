import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import legis.armazenamento as armazenamento
from legis.armazenamento import auditar, ler_jsonl, salvar_incremental
from legis.normalizacao import normalizar_importado


def registro_importado(id_externo: str) -> dict:
    return normalizar_importado(
        {"data_hora": "2025-01-01", "texto": f"Discurso {id_externo}", "id_externo": id_externo,
         "url_fonte": f"https://exemplo.org/{id_externo}"},
        fonte="camara_teste", esfera="municipal", casa="camara_teste",
    )


class TestArmazenamento(unittest.TestCase):
    def test_incremental_idempotente(self):
        registro = normalizar_importado(
            {"data_hora": "2025-01-01", "texto": "Discurso", "id_externo": "123",
             "url_fonte": "https://exemplo.org"},
            fonte="camara_teste", esfera="municipal", casa="camara_teste",
        )
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "corpus.jsonl"
            salvar_incremental(caminho, [registro])
            salvar_incremental(caminho, [registro])
            self.assertEqual(len(ler_jsonl(caminho)), 1)
            self.assertEqual(auditar(ler_jsonl(caminho))["duplicatas"], 0)

    def test_incremental_atualiza_resumo_para_texto(self):
        base = {
            "data_hora": "2025-01-01", "resumo": "Resumo do discurso",
            "id_externo": "77", "url_fonte": "https://exemplo.org/77",
        }
        resumo = normalizar_importado(
            base, fonte="camara_teste", esfera="municipal", casa="camara_teste",
        )
        completo = normalizar_importado(
            {**base, "texto": "Texto integral"}, fonte="camara_teste",
            esfera="municipal", casa="camara_teste",
        )
        self.assertEqual(resumo["id_registro"], completo["id_registro"])
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "corpus.jsonl"
            salvar_incremental(caminho, [resumo])
            salvar_incremental(caminho, [completo])
            registros = ler_jsonl(caminho)
            self.assertEqual(len(registros), 1)
            self.assertEqual(registros[0]["texto"], "Texto integral")

    def test_incremental_serializa_leituras_concorrentes(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "corpus.jsonl"
            ativos = 0
            maximo = 0
            contador = threading.Lock()
            original = armazenamento.ler_jsonl

            def ler_lento(alvo):
                nonlocal ativos, maximo
                with contador:
                    ativos += 1
                    maximo = max(maximo, ativos)
                try:
                    time.sleep(0.2)
                    return original(alvo)
                finally:
                    with contador:
                        ativos -= 1

            barreira = threading.Barrier(2)
            erros = []

            def executar(registro):
                barreira.wait()
                try:
                    salvar_incremental(caminho, [registro])
                except Exception as exc:  # registra para falhar fora da thread
                    erros.append(exc)

            with mock.patch.object(armazenamento, "ler_jsonl", ler_lento):
                threads = [
                    threading.Thread(target=executar, args=(registro_importado("1"),)),
                    threading.Thread(target=executar, args=(registro_importado("2"),)),
                ]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=10)

            self.assertEqual(erros, [])
            self.assertTrue(all(not thread.is_alive() for thread in threads))
            self.assertEqual(maximo, 1)
            self.assertEqual(len(ler_jsonl(caminho)), 2)

    def test_trava_liberada_apos_erro(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "corpus.jsonl"
            with self.assertRaises(ValueError):
                salvar_incremental(caminho, [{"id_registro": "incompleto"}])

            concluido = []

            def salvar():
                salvar_incremental(caminho, [registro_importado("1")])
                concluido.append(True)

            thread = threading.Thread(target=salvar, daemon=True)
            thread.start()
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(concluido, [True])
            self.assertEqual(len(ler_jsonl(caminho)), 1)


if __name__ == "__main__":
    unittest.main()
