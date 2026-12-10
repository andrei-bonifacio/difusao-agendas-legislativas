"""Extração escrita oficial: documentos sem dupla contagem nem falsa cobertura."""
import csv
import errno
from urllib.error import URLError
from datetime import date
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from legis.registros_escritos import (
    carregar_politica, validar_url_oficial, extrair_almg, extrair_pdf,
    extrair_documento, extrair_html_generico, descobrir_links_almg,
)
from scripts.coletar_registros_escritos import executar


URL = "https://www.almg.gov.br/pronunciamentos/deputado-exemplo/2024-02-20/49285"
HTML_ALMG = ("""
<html><head><title>Discurso - ALMG</title></head>
<body><nav>MENU repetido na página</nav><main>
<h1>DEPUTADO EXEMPLO</h1>
<p>Resumo: Manifesta-se sobre o orçamento.</p>
<h4>Palavras do deputado Exemplo</h4>
<p>O deputado Exemplo – Sr. Presidente, o serviço público é
essencial para o atendimento à população. A Assembleia precisa discutir
soluções concretas em matéria de educação e saúde pública.</p>
<p>Este texto integra uma fala longa e revisada com argumentos,
questionamentos e referências aos serviços do Estado, para validar
a extração documental sem inventar o texto dos resumos.</p>
<h3>Como funciona o Plenário?</h3>
<p>Menu de notícias, contatos e redes sociais</p>
</main></body></html>
""").encode("utf-8")


def entrada(**extras):
    return {
        "casa_id": "almg", "url_fonte": URL,
        "formato": "almg_pronunciamento_html",
        "data_documento": "2024-02-20", "id_sessao": "almg-2024-02-20-2",
        **extras,
    }


class ClienteFake:
    def __init__(self, dados):
        self.dados = dados
        self.chamadas = []

    def obter(self, url, accept=None):
        self.chamadas.append(url)
        return self.dados[url]


class TestEscritos(unittest.TestCase):
    def test_politica_cobre_casas_e_bloqueia_urls_de_outros_dominios(self):
        pol = carregar_politica()
        self.assertEqual(len(pol), 53)
        self.assertEqual(validar_url_oficial("almg", URL, pol), URL)
        with self.assertRaisesRegex(ValueError, "Domínio não auditado"):
            validar_url_oficial("almg", "https://example.org/ato", pol)
        with self.assertRaisesRegex(ValueError, "não é HTTPS"):
            validar_url_oficial("almg", "http://www.almg.gov.br/ato", pol)
        with self.assertRaisesRegex(ValueError, "Domínio não auditado"):
            validar_url_oficial("al_ac", URL, pol)

    def test_extracao_almg_descarta_resumo_e_rodape(self):
        texto, meta = extrair_almg(HTML_ALMG, URL)
        self.assertIn("essencial para o atendimento", texto)
        self.assertNotIn("Menu de notícias", texto)
        self.assertNotIn("Resumo: Manifesta-se", texto)
        self.assertEqual(meta["id_documento_oficial"], "49285")
        self.assertEqual(meta["segmentacao"], "pendente_apartes_e_orador")

    def test_sem_marcador_nao_confunde_resumo_com_discurso(self):
        with self.assertRaisesRegex(ValueError, "marco de início"):
            extrair_almg(b"<html><main><p>Resumo oficial apenas.</p></main></html>", URL)

    def test_html_generico_exige_seletor_especifico(self):
        with self.assertRaisesRegex(ValueError, "seletor CSS específico"):
            extrair_html_generico(HTML_ALMG, "body")
        text, info = extrair_html_generico(
            b"<html><nav>menu</nav><div id='taq'>"
            + b"Este e o texto oficial de uma sessao " * 7
            + b"</div></html>", "#taq",
        )
        self.assertNotIn("menu", text)
        self.assertEqual(info["segmentacao"], "nao_segmentado")

    def test_documento_e_fonte_nao_intervencao_analitica(self):
        r = extrair_documento(entrada(), HTML_ALMG, carregar_politica())
        self.assertEqual(r["tipo_registro"], "documento_escrito_pendente_conciliacao")
        self.assertEqual(r["casa_id"], "almg")
        self.assertTrue(r["sha256_original"])
        self.assertEqual(r["id_sessao"], "almg-2024-02-20-2")
        self.assertEqual(r["modalidade"], "escrita")

    def test_datas_fora_de_2019_2025_rejeitadas(self):
        with self.assertRaisesRegex(ValueError, "fora do escopo"):
            extrair_documento(entrada(data_documento="2026-01-01"),
                              HTML_ALMG, carregar_politica())

    def test_descoberta_almg_filtra_por_periodo_e_host(self):
        html = ("""
        <a href="/pronunciamentos/deputada-um/2024-02-20/49285">Pronunciamento</a>
        <a href="/pronunciamentos/deputada-um/2024-02-20/49285">Duplicado</a>
        <a href="/pronunciamentos/deputada-um/2024-03-20/49286">Fora da data</a>
        <a href="https://example.org/pronunciamentos/fora/2024-02-20/1">Externo</a>
        """).encode("utf-8")
        links = descobrir_links_almg(
            html, "https://www.almg.gov.br/atividade-parlamentar/plenario/pronunciamentos",
            date(2024, 2, 1), date(2024, 2, 29),
        )
        self.assertEqual(links, ["https://www.almg.gov.br/pronunciamentos/deputada-um/2024-02-20/49285"])

    def test_pdf_sem_texto_exige_revisao_nao_fabrica_transcricao(self):
        from pypdf import PdfWriter
        pdf = io.BytesIO()
        w = PdfWriter()
        w.add_blank_page(width=200, height=200)
        w.write(pdf)
        with self.assertRaisesRegex(ValueError, "sem camada de texto"):
            extrair_pdf(pdf.getvalue())

    def test_amostra_nao_marca_ano_como_completo(self):
        cliente = ClienteFake({URL: HTML_ALMG})
        with TemporaryDirectory() as d:
            pasta = Path(d)
            r = executar([entrada(), entrada()], pasta, cliente)
            self.assertEqual(r["documentos_extraidos"], 1)
            self.assertEqual(r["intervencoes_individualizadas"], 0)
            self.assertEqual(len(cliente.chamadas), 1)
            docs = (pasta / "documentos_escritos.jsonl").read_text(encoding="utf-8")
            self.assertEqual(len(docs.splitlines()), 1)
            fontes = [json.loads(x) for x in
                      (pasta / "fontes_para_pareamento.jsonl").read_text(
                          encoding="utf-8").splitlines()]
            self.assertEqual(len(fontes), 1)
            self.assertEqual(fontes[0]["casa_id"], "almg")
            self.assertIsNone(fontes[0]["data_sessao"])
            with (pasta / "cobertura_53_casas_2019_2025.csv").open(
                encoding="utf-8-sig", newline=""
            ) as fp:
                linhas = list(csv.DictReader(fp))
            self.assertEqual(len(linhas), 53 * 7)
            celula = next(x for x in linhas if x["casa_id"] == "almg" and x["ano"] == "2024")
            self.assertEqual(celula["status"], "amostra_documental_nao_exaustiva")
            nao_coletado = next(x for x in linhas if x["casa_id"] == "cmsp" and x["ano"] == "2024")
            self.assertEqual(nao_coletado["status"], "nao_coletado")
            brutos = list((pasta / "brutos").glob("*.html"))
            self.assertEqual(len(brutos), 1)
            self.assertEqual(brutos[0].read_bytes(), HTML_ALMG)

    def test_rede_inacessivel_eh_pendente_nao_zero_documentos(self):
        class ClienteSemRota:
            def obter(self, url, accept=None):
                raise URLError(OSError(errno.ENETUNREACH, "Network is unreachable"))

        with TemporaryDirectory() as diretorio:
            pasta = Path(diretorio)
            resultado = executar([entrada()], pasta, ClienteSemRota())
            self.assertEqual(resultado["documentos_extraidos"], 0)
            self.assertEqual(resultado["erros_de_rede"], 1)
            self.assertEqual(resultado["erros_de_extracao"], 0)
            eventos = [json.loads(x) for x in
                       (pasta / "auditoria_documentos.jsonl").read_text(
                           encoding="utf-8").splitlines()]
            self.assertEqual(eventos[0]["categoria_erro"], "rede_indisponivel")
            self.assertEqual(eventos[0]["errno_rede"], errno.ENETUNREACH)
            self.assertFalse((pasta / "documentos_escritos.jsonl").read_text(
                encoding="utf-8").strip())
            with (pasta / "cobertura_53_casas_2019_2025.csv").open(
                    encoding="utf-8-sig", newline="") as arq:
                linhas = list(csv.DictReader(arq))
            almg_2024 = next(x for x in linhas
                             if x["casa_id"] == "almg" and x["ano"] == "2024")
            self.assertEqual(almg_2024["status"], "tentativa_com_erro")

    def test_erro_registrado_sem_inventar_ausencia_de_discursos(self):
        with TemporaryDirectory() as d:
            r = executar([entrada(url_fonte="https://example.org/ato")],
                         Path(d), ClienteFake({}))
            self.assertEqual(r["documentos_extraidos"], 0)
            self.assertEqual(r["documentos_com_erro"], 1)
            dados = json.loads((Path(d) / "resumo.json").read_text(encoding="utf-8"))
            self.assertEqual(dados["intervencoes_individualizadas"], 0)


if __name__ == "__main__":
    unittest.main()
