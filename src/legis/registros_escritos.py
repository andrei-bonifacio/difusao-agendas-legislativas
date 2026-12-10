"""Extração de registros oficiais escritos com proveniência e sem falsa segmentação.

Operações: catálogo de domínios oficiais, documentos HTML/PDF, manifestações
de cobertura e links candidatos de pronunciamentos da ALMG. Nenhum documento
de sessão é automaticamente uma fala individual. Não alimenta regressões.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse

from legis.validacao_dupla import carregar_inventario

BASE = Path(__file__).resolve().parents[2]
PERMISSOES = BASE / "config" / "fontes_escritas_nacionais.json"
LIMITE_BYTES = 30 * 1024 * 1024
LIMITE_PAGINAS = 600
URL_ALMG = re.compile(
    r"^/pronunciamentos/[^/?#]+/20(?:19|2[0-5])-\d{2}-\d{2}/\d+/?$"
)
MARCADOR_ALMG = re.compile(r"(?im)^\s*palavras d[ao] deputad[oa]\s+.+$")
RODAPE_ALMG = re.compile(
    r"(?im)^\s*(?:como funciona o plenário\??|a assembleia|serviços|portal da almg|"
    r"atividade parlamentar|institucional|transparência)\s*$"
)


def normalizar_texto(valor: str) -> str:
    return "\n".join(re.sub(r"[ \t]+", " ", l).strip()
                     for l in valor.replace("\r", "\n").split("\n") if l.strip())


def carregar_politica(caminho: Path = PERMISSOES) -> dict:
    configuracao = json.loads(Path(caminho).read_text(encoding="utf-8"))
    inventario = {x["id"] for x in carregar_inventario()}
    fontes = configuracao["fontes"]
    if set(fontes) != inventario:
        raise ValueError("A política deve registrar as 53 instituições, inclusive as não auditadas")
    for casa, info in fontes.items():
        dominios = info.get("dominios_permitidos", [])
        if len(set(dominios)) != len(dominios):
            raise ValueError("Domínios duplicados: " + casa)
    return fontes


def validar_url_oficial(casa_id: str, url: str, politica: dict) -> str:
    """Somente HTTPS em domínio EXPLICITAMENTE auditado para aquela casa."""
    if casa_id not in politica:
        raise ValueError("Instituição fora do inventário: " + casa_id)
    u = urlparse(url)
    if (u.scheme != "https" or u.username or u.password or u.port
            or not u.hostname or u.fragment):
        raise ValueError("URL não é HTTPS institucional canônica")
    host = u.hostname.lower()
    if host not in politica[casa_id].get("dominios_permitidos", []):
        raise ValueError(f"Domínio não auditado para {casa_id}: {host}")
    if not u.path or u.path == "/":
        raise ValueError("Página inicial não é um registro parlamentar")
    return url


def extrair_almg(html: bytes, url: str) -> tuple[str, dict]:
    """Extrai o corpo após 'Palavras do deputado' em página individual da ALMG.

    Marcadores textuais são auditáveis; ausência de marcador é falha explícita.
    Possíveis apartes internos ainda exigem segmentação e conferência humana.
    """
    from bs4 import BeautifulSoup

    sopa = BeautifulSoup(html, "html.parser")
    for tag in sopa(["script", "style", "noscript", "svg", "nav", "header", "footer"]):
        tag.decompose()
    bloco = sopa.find("main") or sopa.find(attrs={"role": "main"}) or sopa.body
    if bloco is None:
        raise ValueError("ALMG: corpo HTML ausente")
    texto = normalizar_texto(bloco.get_text(separator="\n"))
    marcador = MARCADOR_ALMG.search(texto)
    if not marcador:
        raise ValueError("ALMG: marco de início do pronunciamento não identificado")
    anterior = texto[:marcador.start()]
    corpo = texto[marcador.end():].lstrip()
    rodape = RODAPE_ALMG.search(corpo)
    if rodape:
        corpo = corpo[:rodape.start()].rstrip()
    if len(corpo) < 120:
        raise ValueError("ALMG: corpo de pronunciamento insuficiente")
    if len(corpo) > 2_000_000:
        raise ValueError("ALMG: texto inesperadamente extenso")
    titulo = sopa.title.get_text(" ", strip=True) if sopa.title else ""
    match = URL_ALMG.match(urlparse(url).path)
    identificador = urlparse(url).path.rstrip("/").split("/")[-1] if match else None
    return corpo, {
        "titulo": titulo,
        "id_documento_oficial": identificador,
        "tipo_documento": "pronunciamento_individual_pagina",
        "resumo_presente_no_cabecalho": bool("Resumo" in anterior),
        "qualidade_texto": "transcricao_oficial_pagina_web_pendente_revisao",
        "segmentacao": "pendente_apartes_e_orador",
    }


def extrair_html_generico(html: bytes, seletor: str) -> tuple[str, dict]:
    """Exige seletor explícito específico da instituição; nunca raspa o menu."""
    from bs4 import BeautifulSoup

    if not seletor or seletor in ("html", "body", "main", "*"):
        raise ValueError("HTML genérico exige seletor CSS específico auditado")
    sopa = BeautifulSoup(html, "html.parser")
    blocos = sopa.select(seletor)
    if len(blocos) != 1:
        raise ValueError(f"Seletor {seletor!r}: encontrados {len(blocos)} blocos, esperado 1")
    bloco = blocos[0]
    for x in bloco(["script", "style", "nav", "footer", "header"]):
        x.decompose()
    texto = normalizar_texto(bloco.get_text(separator="\n"))
    if len(texto) < 120:
        raise ValueError("Documento HTML insuficiente para registro escrito")
    return texto, {
        "tipo_documento": "documento_sessao_nao_segmentado",
        "qualidade_texto": "transcricao_html_pendente_revisao",
        "segmentacao": "nao_segmentado",
    }


def extrair_pdf(pdf: bytes) -> tuple[str, dict]:
    from pypdf import PdfReader

    if not pdf.startswith(b"%PDF"):
        raise ValueError("Resposta não começa com cabeçalho PDF")
    leitor = PdfReader(BytesIO(pdf), strict=False)
    paginas = len(leitor.pages)
    if paginas > LIMITE_PAGINAS:
        raise ValueError(f"PDF excede o limite de {LIMITE_PAGINAS} páginas")
    texto = normalizar_texto("\n".join((p.extract_text() or "") for p in leitor.pages))
    if len(texto) < 120:
        raise ValueError("PDF sem camada de texto suficiente; requer OCR e revisão")
    return texto, {
        "tipo_documento": "documento_sessao_nao_segmentado",
        "qualidade_texto": "pdf_texto_extraido_pendente_revisao",
        "segmentacao": "nao_segmentado",
        "paginas": paginas,
    }


def extrair_documento(fonte: dict, bruto: bytes, politica: dict) -> dict:
    casa = str(fonte["casa_id"])
    url = validar_url_oficial(casa, str(fonte["url_fonte"]), politica)
    formato = fonte.get("formato")
    if len(bruto) > LIMITE_BYTES:
        raise ValueError("Documento excede limite de bytes")
    if formato == "almg_pronunciamento_html":
        if casa != "almg" or not URL_ALMG.match(urlparse(url).path):
            raise ValueError("Adaptador ALMG exige URL de pronunciamento oficial individual")
        texto, campos = extrair_almg(bruto, url)
    elif formato == "html":
        texto, campos = extrair_html_generico(bruto, fonte.get("seletor_css"))
    elif formato == "pdf":
        texto, campos = extrair_pdf(bruto)
    else:
        raise ValueError("Formato indisponível ou não implementado: " + str(formato))
    if not fonte.get("data_documento"):
        raise ValueError("Data documental não fornecida/auditada")
    data = date.fromisoformat(str(fonte["data_documento"])[:10])
    if data < date(2019, 1, 1) or data > date(2025, 12, 31):
        raise ValueError("Data fora do escopo 2019–2025")
    digest = hashlib.sha256(bruto).hexdigest()
    url_id = hashlib.sha256((casa + "|" + url).encode()).hexdigest()[:20]
    # A chave identifica a fonte física, não a fala nem uma sessão sem ID.
    return {
        "id_fonte": "escrita:" + casa + ":" + url_id,
        "casa_id": casa,
        "modalidade": "escrita",
        "tipo_registro": "documento_escrito_pendente_conciliacao",
        "url_fonte": url,
        "data_documento": data.isoformat(),
        "data_sessao": fonte.get("data_sessao"),
        "id_sessao": fonte.get("id_sessao"),
        "tipo_sessao": fonte.get("tipo_sessao"),
        "numero_sessao": fonte.get("numero_sessao"),
        "legislatura": fonte.get("legislatura"),
        "titulo": campos.get("titulo") or fonte.get("titulo"),
        "texto": texto,
        "sha256_original": digest,
        "bytes_original": len(bruto),
        "extracao_em": datetime.now(timezone.utc).isoformat(),
        "metodo_extracao": formato,
        **campos,
    }


def descobrir_links_almg(html: bytes, pagina: str, data_inicio: date, data_fim: date) -> list[str]:
    """Busca candidatos sem inventar completude de paginação/intervalo."""
    from bs4 import BeautifulSoup

    validar_url_oficial(
        "almg", pagina,
        {"almg": {"dominios_permitidos": ["www.almg.gov.br"]}},
    )
    urls = set()
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        absoluta = urljoin(pagina, a["href"])
        u = urlparse(absoluta)
        if u.hostname != "www.almg.gov.br" or not URL_ALMG.match(u.path):
            continue
        data_caminho = date.fromisoformat(u.path.split("/")[-2])
        if data_inicio <= data_caminho <= data_fim:
            urls.add(u._replace(query="", fragment="").geturl())
    return sorted(urls)


def auditar_fontes_documentais(resultados: list[dict]) -> dict:
    """Não confundir URLs não verificadas com documentos baixados."""
    contagem = Counter(x["status"] for x in resultados)
    return {
        "documentos_tentados": len(resultados),
        "documentos_extraidos": contagem["ok"],
        "documentos_com_erro": len(resultados) - contagem["ok"],
        "por_status": dict(contagem),
        "aviso": "O total não corresponde a sessões completas nem a falas segmentadas.",
    }
