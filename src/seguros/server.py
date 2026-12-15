"""Servidor local do ARA 511 — só 127.0.0.1, só stdlib."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core
from .web import PAGINA

PORTA = 5110


def fazer_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def do_GET(self):
            try:
                if self.path == "/":
                    self._enviar(200, PAGINA, "text/html; charset=utf-8")
                elif self.path == "/api/health":
                    self._json(200, {"ok": True, "agente": "ara511",
                                     "porta": PORTA})
                elif self.path == "/api/demo":
                    self._json(200, core.demo())
                elif self.path == "/api/renovacoes":
                    d = core.demo()
                    self._json(200, {
                        "referencia": d["referencia"],
                        "janela_renovacao_dias": d["janela_renovacao_dias"],
                        "renovacoes_proximas": d["renovacoes_proximas"]})
                else:
                    self._json(404, {"erro": "rota não encontrada"})
            except core.ErroSeguros as e:
                self._json(400, {"erro": str(e)})

        def do_POST(self):
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > 1_000_000:
                    raise core.ErroSeguros("corpo grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                if self.path == "/api/analisar":
                    carteira = ({"apolices": corpo["apolices"],
                                 "sinistros": corpo.get("sinistros", [])}
                                if "apolices" in corpo else core.dados_demo())
                    referencia = (corpo.get("referencia")
                                  or core.REFERENCIA_DEMO.isoformat())
                    janela = int(corpo.get("janela_dias", core.JANELA_DEMO))
                    self._json(200, core.analisar(carteira, referencia, janela))
                else:
                    self._json(404, {"erro": "rota não encontrada"})
            except (core.ErroSeguros, KeyError, TypeError, ValueError) as e:
                self._json(400, {"erro": str(e)})

    return Handler


def servir(porta=PORTA):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler())
    print(f"ARA 511 Seguros em http://127.0.0.1:{porta} (Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
