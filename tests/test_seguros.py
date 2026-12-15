"""Testes do ARA 511 Seguros — núcleo, demo/gráfico e servidor, offline."""
import io
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from seguros import cli, core, server  # noqa: E402

REF = "2026-12-15"


def apolice(numero="A-1", tipo="auto", inicio="2026-01-01", fim="2026-12-31",
            premio=1200.00, cobertura=50000.00, franquia=1000.00):
    return {"numero": numero, "tipo": tipo, "seguradora": "Fictícia",
            "bem_segurado": "bem fictício", "inicio": inicio, "fim": fim,
            "premio_anual": premio, "cobertura": cobertura,
            "franquia": franquia}


class TestValidacao(unittest.TestCase):
    def test_apolice_valida_normaliza_centavos(self):
        a = core.validar_apolice(apolice(premio=1234.56))
        self.assertEqual(a["premio_anual_centavos"], 123456)
        self.assertEqual(a["cobertura_centavos"], 5000000)

    def test_fim_antes_do_inicio_recusado(self):
        with self.assertRaises(core.ErroSeguros):
            core.validar_apolice(apolice(inicio="2026-12-31", fim="2026-01-01"))

    def test_cobertura_zero_e_premio_negativo_recusados(self):
        with self.assertRaises(core.ErroSeguros):
            core.validar_apolice(apolice(cobertura=0))
        with self.assertRaises(core.ErroSeguros):
            core.validar_apolice(apolice(premio=-1))

    def test_data_invalida_recusada(self):
        with self.assertRaises(core.ErroSeguros):
            core.validar_apolice(apolice(fim="31/12/2026"))

    def test_numero_repetido_recusado(self):
        with self.assertRaises(core.ErroSeguros):
            core.analisar({"apolices": [apolice(), apolice()]}, REF)

    def test_sinistro_status_desconhecido_recusado(self):
        with self.assertRaises(core.ErroSeguros):
            core.validar_sinistro({"protocolo": "S-1", "apolice": "A-1",
                                   "data": REF, "status": "talvez",
                                   "valor_pleiteado": 10})

    def test_sinistro_pago_sem_valor_recusado(self):
        with self.assertRaises(core.ErroSeguros):
            core.validar_sinistro({"protocolo": "S-1", "apolice": "A-1",
                                   "data": REF, "status": "pago",
                                   "valor_pleiteado": 10, "valor_pago": 0})

    def test_sinistro_de_apolice_fora_da_carteira_recusado(self):
        carteira = {"apolices": [apolice()],
                    "sinistros": [{"protocolo": "S-1", "apolice": "X-9",
                                   "data": REF, "status": "aberto",
                                   "valor_pleiteado": 10}]}
        with self.assertRaises(core.ErroSeguros):
            core.analisar(carteira, REF)


class TestSituacaoERenovacoes(unittest.TestCase):
    def situacao(self, fim, inicio="2026-01-01", janela=60):
        a = core.validar_apolice(apolice(inicio=inicio, fim=fim))
        return core.situacao(a, REF, janela)

    def test_estados(self):
        self.assertEqual(self.situacao("2027-12-31")["estado"], "vigente")
        self.assertEqual(self.situacao("2027-01-10")["estado"],
                         "renova_em_breve")
        self.assertEqual(self.situacao("2026-11-30")["estado"], "vencida")
        self.assertEqual(
            self.situacao("2027-02-20", inicio="2027-02-01")["estado"],
            "futura")

    def test_limite_da_janela_incluido(self):
        # 2026-12-15 + 60 dias = 2027-02-13
        self.assertEqual(self.situacao("2027-02-13")["estado"],
                         "renova_em_breve")
        self.assertEqual(self.situacao("2027-02-14")["estado"], "vigente")

    def test_dias_e_progresso(self):
        s = self.situacao("2026-12-31")
        self.assertEqual(s["dias_para_vencer"], 16)
        self.assertEqual(s["vigencia_dias"], 364)
        self.assertAlmostEqual(s["decorrido_pct"], 95.6, places=1)

    def test_renovacoes_ordenadas_e_so_na_janela(self):
        apolices = [apolice("LONGE", fim="2027-12-31"),
                    apolice("PERTO", fim="2027-01-10"),
                    apolice("VENCIDA", fim="2026-11-30"),
                    apolice("ANTES", fim="2026-12-28")]
        r = core.renovacoes_proximas(apolices, REF, 60)
        self.assertEqual([a["numero"] for a in r], ["ANTES", "PERTO"])

    def test_janela_negativa_recusada(self):
        with self.assertRaises(core.ErroSeguros):
            core.renovacoes_proximas([apolice()], REF, -1)


class TestCoberturaESinistros(unittest.TestCase):
    def test_cobertura_por_tipo_so_vigentes(self):
        apolices = [apolice("A-1", "auto", cobertura=50000),
                    apolice("A-2", "auto", cobertura=30000),
                    apolice("V-1", "vida", fim="2026-11-30",
                            cobertura=999999)]
        tipos = core.cobertura_por_tipo(apolices, REF)
        self.assertEqual(len(tipos), 1)
        self.assertEqual(tipos[0]["tipo"], "auto")
        self.assertEqual(tipos[0]["apolices"], 2)
        self.assertEqual(tipos[0]["cobertura_centavos"], 8000000)
        todas = core.cobertura_por_tipo(apolices, REF, apenas_vigentes=False)
        self.assertEqual(todas[0]["tipo"], "vida")

    def test_resumo_sinistros(self):
        sinistros = [
            {"protocolo": "S-2", "apolice": "A-1", "data": "2026-10-01",
             "status": "em_analise", "valor_pleiteado": 1000},
            {"protocolo": "S-1", "apolice": "A-1", "data": "2026-09-01",
             "status": "pago", "valor_pleiteado": 500, "valor_pago": 450},
            {"protocolo": "S-3", "apolice": "A-1", "data": "2026-11-01",
             "status": "aberto", "valor_pleiteado": 200},
        ]
        r = core.resumo_sinistros(sinistros, {"A-1"})
        self.assertEqual(r["total"], 3)
        self.assertEqual(r["abertos"], 2)
        self.assertEqual(r["valor_pleiteado_centavos"], 170000)
        self.assertEqual(r["valor_pago_centavos"], 45000)
        self.assertEqual(r["pago_sobre_pleiteado_pct"], 26.5)
        self.assertEqual([s["protocolo"] for s in r["lista"]],
                         ["S-1", "S-2", "S-3"])

    def test_formatar_brl(self):
        self.assertEqual(core.formatar_brl(123456), "R$ 1.234,56")
        self.assertEqual(core.formatar_brl(78700000), "R$ 787.000,00")
        self.assertEqual(core.formatar_brl(0), "R$ 0,00")


class TestDemoEGrafico(unittest.TestCase):
    def test_demo_deterministica_e_numeros(self):
        d1, d2 = core.demo(), core.demo()
        self.assertEqual(d1, d2)
        self.assertEqual(d1["referencia"], "2026-12-15")
        r = d1["resumo"]
        self.assertEqual((r["apolices"], r["vigentes"],
                          r["renova_em_breve"], r["vencidas"], r["futuras"]),
                         (6, 4, 2, 1, 1))
        self.assertEqual(r["cobertura_vigentes_centavos"], 78700000)
        self.assertEqual(r["premio_anual_vigentes_centavos"], 643200)
        self.assertEqual(
            [a["numero"] for a in d1["renovacoes_proximas"]],
            ["CASA-2026-0093", "AUTO-2026-0417"])
        self.assertEqual(d1["sinistros"]["abertos"], 1)
        self.assertIn("não recomenda seguro", d1["ressalva"])

    def test_exemplo_igual_a_demo(self):
        caminho = os.path.join(os.path.dirname(__file__), "..",
                               "exemplo", "carteira.json")
        carteira = core.carregar_json(caminho)
        self.assertEqual(core.analisar(carteira, REF, 60), core.demo())

    def test_grafico_deterministico(self):
        svg1, svg2 = core.grafico_svg(), core.grafico_svg()
        self.assertEqual(svg1, svg2)
        self.assertIn("residencial", svg1)
        self.assertIn("R$ 380.000,00", svg1)
        self.assertNotIn("saude", svg1)  # vencida fica fora do gráfico

    def test_cli_demo_e_versao(self):
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(cli.main(["demo"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["agente"], "ara511")
        with self.assertRaises(SystemExit) as ctx:
            with redirect_stdout(io.StringIO()):
                cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0),
                                           server.fazer_handler())
        cls.porta = cls.servidor.server_address[1]
        cls.thread = threading.Thread(target=cls.servidor.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _get(self, rota):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.porta}{rota}", timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_health_exato(self):
        status, corpo = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo),
                         {"ok": True, "agente": "ara511", "porta": 5110})

    def test_demo_e_pagina(self):
        status, corpo = self._get("/api/demo")
        self.assertEqual(json.loads(corpo)["resumo"]["apolices"], 6)
        status, pagina = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("pasta sanfonada", pagina)
        self.assertIn("não\nrecomenda seguro", pagina)

    def test_post_analisar_janela_menor(self):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/api/analisar",
            data=json.dumps({"janela_dias": 20}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
        # com 20 dias, só a residencial (13 dias) renova em breve
        self.assertEqual(dados["resumo"]["renova_em_breve"], 1)

    def test_post_carteira_propria_e_erro(self):
        corpo = {"apolices": [apolice()], "sinistros": [],
                 "referencia": REF, "janela_dias": 60}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/api/analisar",
            data=json.dumps(corpo).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(dados["resumo"]["vigentes"], 1)
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/api/analisar",
            data=json.dumps({"apolices": [apolice(cobertura=0)]}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_rota_desconhecida_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/nada")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
