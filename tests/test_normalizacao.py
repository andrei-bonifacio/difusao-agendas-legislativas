import base64
import unittest

from legis.normalizacao import (
    CAMPOS, data_iso, decodificar_rtf_base64,
    normalizar_camara, normalizar_importado, normalizar_senado,
)


class TestNormalizacao(unittest.TestCase):
    def test_datas(self):
        self.assertEqual(data_iso("20250115"), "2025-01-15")
        self.assertEqual(data_iso("15/01/2025"), "2025-01-15")
        self.assertIsNone(data_iso("data inválida"))

    def test_camara_integral(self):
        texto = r"{\rtf1\ansi Texto de teste sobre sa\'fade.}"
        cod = base64.b64encode(texto.encode("cp1252")).decode()
        integral, qualidade = decodificar_rtf_base64(cod)
        self.assertEqual(qualidade, "integral_convertido_rtf")
        self.assertIn("saúde", integral)
        registro = normalizar_camara({
            "id_parlamentar": 1, "id_evento": 5,
            "data_hora": "2025-01-15T14:20:00", "sumario": "Saúde",
            "transcricao_bruta": cod, "url_original": "https://exemplo.org",
        })
        self.assertEqual(set(registro), set(CAMPOS))
        self.assertEqual(registro["texto"], integral)
        self.assertEqual(registro["qualidade_texto"], "integral_convertido_rtf")

    def test_camara_texto_plano(self):
        transcricao = "O SR. PARLAMENTAR - Discute-se a educação e a saúde."
        texto, qualidade = decodificar_rtf_base64(transcricao)
        self.assertEqual(texto, transcricao)
        self.assertEqual(qualidade, "integral_texto_plano")
        registro = normalizar_camara({"id_parlamentar": 1, "sumario": "Educação", "transcricao_bruta": transcricao})
        self.assertEqual(registro["qualidade_texto"], "integral_texto_plano")

    def test_texto_curto_sem_espacos_nao_e_base64(self):
        self.assertEqual(decodificar_rtf_base64("Obrigado"), ("Obrigado", "integral_texto_plano"))

    def test_texto_plano_com_espacos_continua_plano(self):
        self.assertEqual(decodificar_rtf_base64("Bom dia"), ("Bom dia", "integral_texto_plano"))

    def test_camara_resumo_nao_virar_discurso(self):
        registro = normalizar_camara({"id_parlamentar": 1, "sumario": "Vacinas"})
        self.assertIsNone(registro["texto"])
        self.assertEqual(registro["qualidade_texto"], "resumo_apenas")

    def test_senado_campos(self):
        a = normalizar_senado({
            "CodigoPronunciamento": "1234", "NomeParlamentar": "Exemplo",
            "DataPronunciamento": "2025-01-01",
        }, texto="Texto")
        b = normalizar_senado({"CodigoPronunciamento": "1234"})
        self.assertEqual(a["id_registro"], b["id_registro"])
        self.assertEqual(a["nome_orador"], "Exemplo")

    def test_senado_casas_de_sessao_conjunta(self):
        congresso = normalizar_senado({"CodigoPronunciamento": "1", "Casa": "Congresso Nacional"})
        senado = normalizar_senado({"CodigoPronunciamento": "2", "Casa": "Senado Federal"})
        camara = normalizar_senado({"CodigoPronunciamento": "3", "Casa": "Câmara dos Deputados"})
        self.assertEqual(congresso["casa"], "congresso_nacional")
        self.assertEqual(senado["casa"], "senado")
        self.assertEqual(camara["casa"], "camara_deputados")
        self.assertEqual(congresso["fonte"], "senado")
        self.assertEqual(congresso["extra"]["casa_fonte"], "Congresso Nacional")
        self.assertNotEqual(congresso["id_registro"], senado["id_registro"])

    def test_senado_casa_ausente_usa_senado(self):
        registro = normalizar_senado({"CodigoPronunciamento": "4"})
        self.assertEqual(registro["casa"], "senado")

    def test_senado_casa_desconhecida_falha(self):
        with self.assertRaisesRegex(ValueError, "Casa desconhecida"):
            normalizar_senado({"CodigoPronunciamento": "5", "Casa": "Assembleia Legislativa"})

    def test_importacao_id_estavel_ao_enriquecer(self):
        base = {"data_hora": "2025-01-01", "resumo": "Resumo", "id_externo": "abc"}
        resumo = normalizar_importado(base, fonte="x", esfera="municipal", casa="x")
        completo = normalizar_importado(
            {**base, "texto": "Texto integral"}, fonte="x", esfera="municipal", casa="x",
        )
        self.assertEqual(resumo["id_registro"], completo["id_registro"])
        self.assertEqual(completo["texto"], "Texto integral")

    def test_importacao_id_sem_externo_ignora_resumo_e_texto(self):
        base = {"data_hora": "01/01/2025", "id_orador": "7", "url_fonte": "https://exemplo.org/7"}
        resumo = normalizar_importado({**base, "resumo": "Resumo"}, fonte="x", esfera="municipal", casa="x")
        completo = normalizar_importado(
            {**base, "resumo": "Outro resumo", "texto": "Texto integral"},
            fonte="x", esfera="municipal", casa="x",
        )
        self.assertEqual(resumo["id_registro"], completo["id_registro"])

    def test_importacao_invalida(self):
        with self.assertRaises(ValueError):
            normalizar_importado({"data_hora": "2025-02-30", "texto": "a"}, fonte="x", esfera="municipal", casa="x")


if __name__ == "__main__":
    unittest.main()
