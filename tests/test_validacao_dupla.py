"""Regras nacionais de cobertura e dupla validação sem chamadas à rede."""
import unittest

from legis.validacao_dupla import (
    carregar_inventario, chave_sessao, conciliar_intervencoes, parear_sessoes,
)


def fala(id_fonte, reg, modalidade, qualidade, texto, **extra):
    return {
        "casa_id": "cmsp", "id_sessao": "plenaria-2024-09-12-1",
        "id_fonte": id_fonte, "id_registro_fonte": reg,
        "modalidade": modalidade, "qualidade_texto": qualidade,
        "url_fonte": "https://www.camara.sp.gov.br/atividade-legislativa/",
        "texto": texto, "id_orador": "parl-1", **extra,
    }


class TestUniversoNacional(unittest.TestCase):
    def test_cobertura_exatamente_53_casas(self):
        casas = carregar_inventario()
        self.assertEqual(len(casas), 53)
        self.assertEqual(sum(r["esfera"] == "estadual" for r in casas), 26)
        self.assertEqual(sum(r["esfera"] == "distrital" for r in casas), 1)
        self.assertEqual(sum(r["esfera"] == "municipal_capital" for r in casas), 26)
        self.assertEqual(len({r["id"] for r in casas}), 53)
        self.assertNotIn("cm_df", {r["id"] for r in casas})
        self.assertEqual(next(r["nome"] for r in casas if r["id"] == "cldf"),
                         "Câmara Legislativa do Distrito Federal")

    def test_identificacao_de_fonte_nao_e_cobertura_completa(self):
        for casa in carregar_inventario():
            self.assertEqual(casa["situacao_cobertura"], "nao_auditada")


class TestPareamentoSessoes(unittest.TestCase):
    def setUp(self):
        self.texto = {
            "id_fonte": "ata-01", "casa_id": "cmsp", "data_sessao": "2024-09-12",
            "tipo_sessao": "plenaria", "numero_sessao": 34,
            "legislatura": "18", "modalidade": "escrita",
        }
        self.video = {
            **self.texto, "id_fonte": "youtube-01", "modalidade": "audiovisual",
        }

    def test_metadados_coincidentes_geram_apenas_candidato(self):
        pares = parear_sessoes([self.texto, self.video])
        self.assertEqual(len(pares), 1)
        self.assertEqual(pares[0]["status"], "candidato_por_metadados")

    def test_data_sozinha_ou_numero_ausente_nao_bastam(self):
        sem_numero = {**self.video, "numero_sessao": None}
        self.assertIsNone(chave_sessao(sem_numero))
        self.assertEqual(parear_sessoes([self.texto, sem_numero]), [])

    def test_diferentes_casas_ou_legislaturas_nao_pareiam(self):
        self.assertEqual(parear_sessoes([
            self.texto, {**self.video, "casa_id": "alesp"}]), [])
        self.assertEqual(parear_sessoes([
            self.texto, {**self.video, "legislatura": "19"}]), [])


class TestConsolidacao(unittest.TestCase):
    def test_registro_escrito_mais_video_nao_verificado_so_uma_fala(self):
        t = fala("taquigrafia", "p1", "escrita", "nota_taquigrafica_revisada",
                 "Texto revisado da intervenção", id_intervencao_oficial="123")
        v = fala("youtube", "min-03", "audiovisual", "asr_automatico",
                 "Texto automático semelhante")
        saida = conciliar_intervencoes([t, v])
        self.assertEqual(len(saida), 2)
        self.assertEqual(sum(s["incluida_analise"] for s in saida), 1)
        self.assertEqual(sum(not s["incluida_analise"] for s in saida), 1)

    def test_dois_registros_da_mesma_fala_so_uma_observacao(self):
        t = fala("taquigrafia", "p1", "escrita", "nota_taquigrafica_revisada",
                 "Texto original revisado", id_reconciliacao="i-1",
                 vinculo_verificado=True)
        v = fala("video", "seg-1", "audiovisual", "asr_revisado",
                 "Texto aproximado", id_reconciliacao="i-1",
                 vinculo_verificado=True)
        saida = conciliar_intervencoes([t, v])
        self.assertEqual(len(saida), 1)
        self.assertTrue(saida[0]["incluida_analise"])
        self.assertEqual(saida[0]["n_fontes"], 2)
        self.assertEqual(saida[0]["texto"], t["texto"])
        self.assertEqual(saida[0]["status"], "confirmado_por_revisao")

    def test_oradores_divergentes_bloqueiam_consolidacao(self):
        a = fala("taquigrafia", "p1", "escrita", "transcricao_oficial",
                 "Orador A", id_reconciliacao="i-1", vinculo_verificado=True)
        b = fala("video", "p1", "audiovisual", "asr_revisado",
                 "Orador B", id_reconciliacao="i-1",
                 vinculo_verificado=True, id_orador="orador-b")
        saida = conciliar_intervencoes([a, b])
        self.assertEqual(saida[0]["status"], "conflito_oradores")
        self.assertFalse(saida[0]["incluida_analise"])

    def test_registro_repetido_mesmo_identificador_nao_dobra(self):
        t = fala("ata", "p1", "escrita", "transcricao_oficial",
                 "Fala", id_intervencao_oficial="123")
        saida = conciliar_intervencoes([t, t])
        self.assertEqual(len(saida), 1)
        self.assertEqual(saida[0]["n_fontes"], 1)

    def test_asr_revisado_sem_identificacao_de_intervencao_nao_conta(self):
        t = fala("youtube", "segmento", "audiovisual",
                 "asr_revisado", "Fala sem vínculo confirmado")
        saida = conciliar_intervencoes([t])
        self.assertFalse(saida[0]["incluida_analise"])
        self.assertIsNone(saida[0]["texto"])

    def test_falta_de_proveniencia_interrompe_importacao(self):
        t = fala("ata", "p1", "escrita", "transcricao_oficial",
                 "Fala", id_intervencao_oficial="123")
        del t["url_fonte"]
        with self.assertRaisesRegex(ValueError, "proveniência"):
            conciliar_intervencoes([t])


if __name__ == "__main__":
    unittest.main()
