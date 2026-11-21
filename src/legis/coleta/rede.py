"""Acesso HTTP serial, com limite de requisições, repetição e mensagens de erro."""
from __future__ import annotations

import json
from http.client import IncompleteRead, RemoteDisconnected, BadStatusLine
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlencode


class ClienteHTTP:
    def __init__(self, intervalo: float = 1.2, tentativas: int = 3,
                 timeout: float = 45):
        self.intervalo = max(float(intervalo), 0)
        self.tentativas = max(int(tentativas), 1)
        if not 0 < float(timeout) <= 120:
            raise ValueError("timeout deve estar entre 0 e 120 segundos")
        self.timeout = float(timeout)
        self._ultimo_acesso: float | None = None

    def obter(self, url: str, parametros: dict | None = None, accept: str = "application/json") -> bytes:
        if parametros:
            url += ("&" if "?" in url else "?") + urlencode(parametros)
        for tentativa in range(self.tentativas):
            if self._ultimo_acesso is not None:
                espera = self.intervalo - (time.monotonic() - self._ultimo_acesso)
                if espera > 0:
                    time.sleep(espera)
            req = Request(url, headers={"Accept": accept, "User-Agent": "PesquisaAgendasLegislativas/0.2 (academic research)"})
            try:
                with urlopen(req, timeout=self.timeout) as resposta:
                    return resposta.read()
            except HTTPError as erro:
                if erro.code not in (429, 500, 502, 503, 504) or tentativa == self.tentativas - 1:
                    raise
                time.sleep(min(2 ** tentativa, 15))
            except (URLError, TimeoutError, IncompleteRead, RemoteDisconnected, BadStatusLine, ConnectionResetError):
                if tentativa == self.tentativas - 1:
                    raise
                time.sleep(min(2 ** tentativa, 15))
            finally:
                self._ultimo_acesso = time.monotonic()
        raise RuntimeError("Falha inesperada na requisição")

    def json(self, url: str, parametros: dict | None = None):
        return json.loads(self.obter(url, parametros).decode("utf-8-sig"))

    def texto(self, url: str) -> str:
        conteudo = self.obter(url, accept="text/plain")
        return conteudo.decode("utf-8-sig", errors="replace").strip()
