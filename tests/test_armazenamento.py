import tempfile
import unittest
from pathlib import Path

from legis.armazenamento import auditar, ler_jsonl, salvar_incremental
from legis.normalizacao import normalizar_importado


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


if __name__ == "__main__":
    unittest.main()
