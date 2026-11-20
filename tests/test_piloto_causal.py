import importlib.util
from pathlib import Path
import unittest

from legis.piloto_causal import (
    SEMANAS, analisar_piloto, classificar, painel_balanceado, UFS,
)


def _pessoas() -> list[dict]:
    return [{"id": str(i), "nome": str(i), "siglaUf": uf}
            for i, uf in enumerate(UFS, 1)]


def _modulo_coleta():
    caminho = Path(__file__).resolve().parents[1] / "scripts" / "executar_piloto_causal.py"
    spec = importlib.util.spec_from_file_location("executar_piloto_causal_teste", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class _ClienteFalso:
    def __init__(self, paginas: dict[int, list]):
        self.paginas = paginas
        self.chamadas: list[int] = []

    def json(self, caminho: str, params: dict) -> dict:
        self.chamadas.append(params["pagina"])
        return {"dados": self.paginas.get(params["pagina"], [])}


class TestPilotoCausal(unittest.TestCase):
    def test_dicionario_sem_toponimos(self):
        self.assertTrue(classificar("Foi aprovado um auxílio emergencial"))
        self.assertTrue(classificar("Famílias desabrigadas pelas enchentes"))
        self.assertFalse(classificar("Rio Grande do Sul"))
        self.assertFalse(classificar("A educação infantil foi discutida"))

    def test_painel_zero_silencio(self):
        pessoas = [{"id": str(i), "nome": str(i), "siglaUf": uf}
                   for i, uf in enumerate(UFS, 1)]
        painel = painel_balanceado(pessoas, [])
        self.assertEqual(len(painel), len(UFS) * len(SEMANAS))
        self.assertEqual(sum(r["falou_tema"] for r in painel), 0)

    def test_did_conhecido(self):
        pessoas = [{"id": str(i), "nome": str(i), "siglaUf": uf}
                   for i, uf in enumerate(UFS, 1)]
        painel = painel_balanceado(pessoas, [])
        for row in painel:
            if row["uf"] == "RS" and row["pos"]:
                row["falou_tema"] = 1
        saida = analisar_piloto(painel)
        self.assertAlmostEqual(saida["principal"]["did"], 1.0)
        self.assertAlmostEqual(saida["pre_tendencia_4x4"], 0.0)
        self.assertAlmostEqual(saida["placebo_educacao"]["did"], 0.0)

    def test_semana_evento_excluida(self):
        pessoas = [{"id": "1", "siglaUf": "RS"}]
        discursos = [
            {"id_registro": "x", "id_orador": "1", "data_hora": "2024-05-02",
             "texto": "A calamidade atingiu famílias"},
            {"id_registro": "y", "id_orador": "1", "data_hora": "2024-05-06",
             "texto": "A calamidade atingiu famílias"},
        ]
        painel = painel_balanceado(pessoas, discursos)
        self.assertEqual(sum(r["discursos"] for r in painel), 1)

    def test_discurso_sem_texto_conta_como_fala(self):
        discursos = [{"id_registro": "sem-texto", "id_orador": "1",
                      "data_hora": "2024-03-04T10:00:00", "texto": None}]
        painel = painel_balanceado(_pessoas(), discursos)
        linha = next(r for r in painel
                     if r["id_deputado"] == "1" and r["semana"] == "2024-03-04")
        self.assertEqual(linha["discursos"], 1)
        self.assertEqual(linha["discursos_com_texto"], 0)
        self.assertEqual(linha["falou_tema"], 0)
        saida = analisar_piloto(painel)
        self.assertEqual(saida["amostra"]["n_discursos"], 1)
        self.assertEqual(saida["amostra"]["n_discursos_com_texto"], 0)
        self.assertAlmostEqual(
            saida["amostra"]["frac_sem_fala"],
            (len(painel) - 1) / len(painel),
        )
        self.assertLess(saida["amostra"]["frac_sem_fala"], 1.0)

    def test_frac_sem_transcricao_quando_todos_sem_texto(self):
        discursos = [
            {"id_registro": "a", "id_orador": "1",
             "data_hora": "2024-03-04T10:00:00", "texto": None},
            {"id_registro": "b", "id_orador": "2",
             "data_hora": "2024-03-05T09:00:00", "texto": ""},
        ]
        saida = analisar_piloto(painel_balanceado(_pessoas(), discursos))
        self.assertEqual(saida["amostra"]["n_discursos"], 2)
        self.assertEqual(saida["amostra"]["n_discursos_com_texto"], 0)
        self.assertEqual(saida["amostra"]["frac_sem_transcricao"], 1.0)

    def test_painel_completo_e_aceito(self):
        painel = painel_balanceado(_pessoas(), [])
        saida = analisar_piloto(painel)
        self.assertEqual(saida["amostra"]["n_deputado_semanas"],
                         len(UFS) * len(SEMANAS))

    def test_painel_rejeita_semana_duplicada_com_falta_compensatoria(self):
        painel = painel_balanceado(_pessoas(), [])
        removida = painel.pop(0)
        duplicada = next(r for r in painel
                         if r["id_deputado"] == "2" and r["semana"] == removida["semana"])
        painel.append(dict(duplicada))
        self.assertEqual(len(painel), len(UFS) * len(SEMANAS))
        with self.assertRaises(ValueError):
            analisar_piloto(painel)


class TestColetaPiloto(unittest.TestCase):
    deputado = {"id": "1", "nome": "Teste", "siglaUf": "RS"}

    def test_pagina_extra_vazia_confirma_amostra_completa(self):
        modulo = _modulo_coleta()
        cliente = _ClienteFalso({1: [{}] * 100, 2: [{}] * 100})
        registros = modulo.coletar_parlamentar(cliente, self.deputado, 2)
        self.assertEqual(len(registros), 200)
        self.assertEqual(cliente.chamadas, [1, 2, 3])

    def test_pagina_extra_com_itens_aborta(self):
        modulo = _modulo_coleta()
        cliente = _ClienteFalso({1: [{}] * 100, 2: [{}] * 100, 3: [{}]})
        with self.assertRaises(ValueError):
            modulo.coletar_parlamentar(cliente, self.deputado, 2)
        self.assertEqual(cliente.chamadas, [1, 2, 3])

    def test_pagina_curta_retorna_sem_sondar(self):
        modulo = _modulo_coleta()
        cliente = _ClienteFalso({1: [{}] * 3})
        registros = modulo.coletar_parlamentar(cliente, self.deputado, 5)
        self.assertEqual(len(registros), 3)
        self.assertEqual(cliente.chamadas, [1])


if __name__ == "__main__":
    unittest.main()
