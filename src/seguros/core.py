"""Núcleo do ARA 511 Seguros — apólices, coberturas, sinistros e renovações.

Organização local e determinística: vigência e prêmio de cada apólice,
renovações dentro de uma janela de dias a partir de uma data de
referência, cobertura total por tipo e o andamento dos sinistros.

Ressalva: isto é organização de papéis. O agente não recomenda seguro,
não interpreta cobertura de apólice e não substitui corretor, seguradora
nem as condições gerais do seu contrato — em caso de dúvida ou sinistro,
vale o que está escrito na apólice e o canal oficial da seguradora.
"""
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape

VERSAO = "1.0.0"
REFERENCIA_DEMO = date(2026, 12, 15)
JANELA_DEMO = 60

STATUS_SINISTRO = ("aberto", "em_analise", "aprovado", "negado", "pago",
                   "encerrado")
STATUS_ABERTOS = ("aberto", "em_analise")


class ErroSeguros(ValueError):
    pass


def _data(valor, campo="data"):
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        raise ErroSeguros(f"{campo} inválida (esperado AAAA-MM-DD): {valor!r}")


def _dinheiro(valor, campo):
    """Reais (número no JSON) -> centavos inteiros, sem erro de float."""
    try:
        centavos = int((Decimal(str(valor)) * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        raise ErroSeguros(f"{campo} precisa ser um número: {valor!r}")
    if centavos < 0:
        raise ErroSeguros(f"{campo} não pode ser negativo: {valor!r}")
    return centavos


def formatar_brl(centavos):
    """123456 -> 'R$ 1.234,56'."""
    sinal = "-" if centavos < 0 else ""
    reais, cent = divmod(abs(int(centavos)), 100)
    inteiro = f"{reais:,}".replace(",", ".")
    return f"{sinal}R$ {inteiro},{cent:02d}"


def validar_apolice(apolice):
    """Confere os campos de uma apólice e devolve a versão normalizada."""
    if not isinstance(apolice, dict):
        raise ErroSeguros("apólice precisa ser um objeto JSON")
    numero = str(apolice.get("numero", "")).strip()
    tipo = str(apolice.get("tipo", "")).strip().lower()
    if not numero:
        raise ErroSeguros("apólice sem número")
    if not tipo:
        raise ErroSeguros(f"apólice {numero}: sem tipo (auto, vida, ...)")
    inicio = _data(apolice.get("inicio"), f"apólice {numero}: início")
    fim = _data(apolice.get("fim"), f"apólice {numero}: fim")
    if fim <= inicio:
        raise ErroSeguros(f"apólice {numero}: fim precisa ser depois do início")
    cobertura = _dinheiro(apolice.get("cobertura"), f"apólice {numero}: cobertura")
    if cobertura <= 0:
        raise ErroSeguros(f"apólice {numero}: cobertura precisa ser positiva")
    return {
        "numero": numero,
        "tipo": tipo,
        "seguradora": str(apolice.get("seguradora", "")).strip(),
        "bem_segurado": str(apolice.get("bem_segurado", "")).strip(),
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "premio_anual_centavos": _dinheiro(
            apolice.get("premio_anual"), f"apólice {numero}: prêmio anual"),
        "cobertura_centavos": cobertura,
        "franquia_centavos": _dinheiro(
            apolice.get("franquia", 0), f"apólice {numero}: franquia"),
    }


def validar_sinistro(sinistro, numeros_apolices=None):
    if not isinstance(sinistro, dict):
        raise ErroSeguros("sinistro precisa ser um objeto JSON")
    protocolo = str(sinistro.get("protocolo", "")).strip()
    if not protocolo:
        raise ErroSeguros("sinistro sem protocolo")
    apolice = str(sinistro.get("apolice", "")).strip()
    if numeros_apolices is not None and apolice not in numeros_apolices:
        raise ErroSeguros(
            f"sinistro {protocolo}: apólice {apolice!r} não está na carteira")
    status = str(sinistro.get("status", "")).strip().lower()
    if status not in STATUS_SINISTRO:
        raise ErroSeguros(
            f"sinistro {protocolo}: status {status!r} fora de "
            f"{', '.join(STATUS_SINISTRO)}")
    pleiteado = _dinheiro(sinistro.get("valor_pleiteado"),
                          f"sinistro {protocolo}: valor pleiteado")
    pago = _dinheiro(sinistro.get("valor_pago", 0),
                     f"sinistro {protocolo}: valor pago")
    if status == "pago" and pago <= 0:
        raise ErroSeguros(f"sinistro {protocolo}: status pago sem valor pago")
    return {
        "protocolo": protocolo,
        "apolice": apolice,
        "data": _data(sinistro.get("data"),
                      f"sinistro {protocolo}: data").isoformat(),
        "evento": str(sinistro.get("evento", "")).strip(),
        "status": status,
        "valor_pleiteado_centavos": pleiteado,
        "valor_pago_centavos": pago,
    }


def situacao(apolice, referencia=REFERENCIA_DEMO, janela_dias=JANELA_DEMO):
    """Situação de uma apólice (já validada) na data de referência.

    futura          referência antes do início
    vigente         dentro da vigência e fora da janela de renovação
    renova_em_breve dentro da vigência, fim a até `janela_dias` dias
    vencida         referência depois do fim
    """
    if janela_dias < 0:
        raise ErroSeguros("janela de renovação não pode ser negativa")
    referencia = _data(referencia, "referência")
    inicio, fim = _data(apolice["inicio"]), _data(apolice["fim"])
    dias_para_vencer = (fim - referencia).days
    if referencia < inicio:
        estado = "futura"
    elif referencia > fim:
        estado = "vencida"
    elif dias_para_vencer <= janela_dias:
        estado = "renova_em_breve"
    else:
        estado = "vigente"
    total = (fim - inicio).days
    decorrido = min(max((referencia - inicio).days, 0), total)
    return {
        "estado": estado,
        "dias_para_vencer": dias_para_vencer,
        "vigencia_dias": total,
        "decorrido_pct": round(100 * decorrido / total, 1) if total else 100.0,
    }


def _enriquecer(apolices, referencia, janela_dias):
    vistas = set()
    saida = []
    for bruta in apolices:
        a = validar_apolice(bruta)
        if a["numero"] in vistas:
            raise ErroSeguros(f"número de apólice repetido: {a['numero']}")
        vistas.add(a["numero"])
        a.update(situacao(a, referencia, janela_dias))
        saida.append(a)
    return sorted(saida, key=lambda a: (a["fim"], a["numero"]))


def renovacoes_proximas(apolices, referencia=REFERENCIA_DEMO,
                        janela_dias=JANELA_DEMO):
    """Apólices cuja vigência termina de hoje até `janela_dias` dias
    (limites incluídos), da mais urgente para a mais distante."""
    enriquecidas = _enriquecer(apolices, referencia, janela_dias)
    return [a for a in enriquecidas if a["estado"] == "renova_em_breve"]


def cobertura_por_tipo(apolices, referencia=REFERENCIA_DEMO,
                       janela_dias=JANELA_DEMO, apenas_vigentes=True):
    """Cobertura, prêmio e contagem somados por tipo de seguro.

    Com `apenas_vigentes`, entram só as apólices dentro da vigência na
    data de referência (vigente + renova_em_breve)."""
    por_tipo = {}
    for a in _enriquecer(apolices, referencia, janela_dias):
        if apenas_vigentes and a["estado"] not in ("vigente", "renova_em_breve"):
            continue
        t = por_tipo.setdefault(a["tipo"], {
            "tipo": a["tipo"], "apolices": 0, "cobertura_centavos": 0,
            "premio_anual_centavos": 0})
        t["apolices"] += 1
        t["cobertura_centavos"] += a["cobertura_centavos"]
        t["premio_anual_centavos"] += a["premio_anual_centavos"]
    return sorted(por_tipo.values(),
                  key=lambda t: (-t["cobertura_centavos"], t["tipo"]))


def resumo_sinistros(sinistros, numeros_apolices=None):
    validados = [validar_sinistro(s, numeros_apolices) for s in sinistros]
    por_status = {s: 0 for s in STATUS_SINISTRO}
    for s in validados:
        por_status[s["status"]] += 1
    pleiteado = sum(s["valor_pleiteado_centavos"] for s in validados)
    pago = sum(s["valor_pago_centavos"] for s in validados)
    return {
        "total": len(validados),
        "abertos": sum(por_status[s] for s in STATUS_ABERTOS),
        "por_status": por_status,
        "valor_pleiteado_centavos": pleiteado,
        "valor_pago_centavos": pago,
        "pago_sobre_pleiteado_pct": (round(100 * pago / pleiteado, 1)
                                     if pleiteado else 0.0),
        "lista": sorted(validados, key=lambda s: (s["data"], s["protocolo"])),
    }


def analisar(carteira, referencia=REFERENCIA_DEMO, janela_dias=JANELA_DEMO):
    """Relatório completo da carteira: {apolices: [...], sinistros: [...]}."""
    if not isinstance(carteira, dict) or "apolices" not in carteira:
        raise ErroSeguros("carteira precisa ser {apolices: [...], sinistros: [...]}")
    referencia = _data(referencia, "referência")
    apolices = _enriquecer(carteira["apolices"], referencia, janela_dias)
    numeros = {a["numero"] for a in apolices}
    vigentes = [a for a in apolices
                if a["estado"] in ("vigente", "renova_em_breve")]
    sinistros = resumo_sinistros(carteira.get("sinistros", []), numeros)
    return {
        "agente": "ara511",
        "referencia": referencia.isoformat(),
        "janela_renovacao_dias": janela_dias,
        "resumo": {
            "apolices": len(apolices),
            "vigentes": len(vigentes),
            "renova_em_breve": sum(1 for a in apolices
                                   if a["estado"] == "renova_em_breve"),
            "vencidas": sum(1 for a in apolices if a["estado"] == "vencida"),
            "futuras": sum(1 for a in apolices if a["estado"] == "futura"),
            "premio_anual_vigentes_centavos": sum(
                a["premio_anual_centavos"] for a in vigentes),
            "cobertura_vigentes_centavos": sum(
                a["cobertura_centavos"] for a in vigentes),
            "sinistros_abertos": sinistros["abertos"],
        },
        "apolices": apolices,
        "renovacoes_proximas": [a for a in apolices
                                if a["estado"] == "renova_em_breve"],
        "cobertura_por_tipo": cobertura_por_tipo(
            carteira["apolices"], referencia, janela_dias),
        "sinistros": sinistros,
        "ressalva": ("Organização de papéis: não recomenda seguro nem "
                     "interpreta cobertura de apólice."),
    }


def dados_demo():
    """Carteira fictícia fixa (seguradoras inventadas) para a demo offline."""
    return {
        "apolices": [
            {"numero": "AUTO-2026-0417", "tipo": "auto",
             "seguradora": "Seguradora Horizonte (fictícia)",
             "bem_segurado": "hatch 2022, placa fictícia ABC1D23",
             "inicio": "2026-01-11", "fim": "2027-01-10",
             "premio_anual": 3840.00, "cobertura": 95000.00,
             "franquia": 3200.00},
            {"numero": "CASA-2026-0093", "tipo": "residencial",
             "seguradora": "Seguradora Horizonte (fictícia)",
             "bem_segurado": "apartamento fictício, bairro Centro",
             "inicio": "2025-12-29", "fim": "2026-12-28",
             "premio_anual": 612.00, "cobertura": 380000.00,
             "franquia": 900.00},
            {"numero": "VIDA-2025-2210", "tipo": "vida",
             "seguradora": "Vida Serena Seguros (fictícia)",
             "bem_segurado": "titular fictício",
             "inicio": "2025-07-01", "fim": "2027-06-30",
             "premio_anual": 1440.00, "cobertura": 300000.00,
             "franquia": 0},
            {"numero": "SAUDE-2025-0871", "tipo": "saude",
             "seguradora": "Plano Vitta (fictício)",
             "bem_segurado": "família fictícia, 3 vidas",
             "inicio": "2025-12-01", "fim": "2026-11-30",
             "premio_anual": 18960.00, "cobertura": 500000.00,
             "franquia": 0},
            {"numero": "VIAGEM-2027-0150", "tipo": "viagem",
             "seguradora": "Vida Serena Seguros (fictícia)",
             "bem_segurado": "viagem fictícia de fevereiro",
             "inicio": "2027-02-01", "fim": "2027-02-20",
             "premio_anual": 210.00, "cobertura": 150000.00,
             "franquia": 0},
            {"numero": "EQUIP-2026-0338", "tipo": "equipamentos",
             "seguradora": "Seguradora Horizonte (fictícia)",
             "bem_segurado": "notebook fictício de trabalho",
             "inicio": "2026-03-16", "fim": "2027-03-15",
             "premio_anual": 540.00, "cobertura": 12000.00,
             "franquia": 600.00},
        ],
        "sinistros": [
            {"protocolo": "SIN-2026-118", "apolice": "AUTO-2026-0417",
             "data": "2026-11-02", "evento": "colisão leve fictícia",
             "status": "em_analise", "valor_pleiteado": 4850.00,
             "valor_pago": 0},
            {"protocolo": "SIN-2026-072", "apolice": "CASA-2026-0093",
             "data": "2026-08-19", "evento": "vazamento fictício na cozinha",
             "status": "pago", "valor_pleiteado": 2600.00,
             "valor_pago": 2300.00},
            {"protocolo": "SIN-2026-131", "apolice": "AUTO-2026-0417",
             "data": "2026-12-01", "evento": "vidro fictício trincado",
             "status": "aprovado", "valor_pleiteado": 780.00,
             "valor_pago": 0},
            {"protocolo": "SIN-2026-045", "apolice": "SAUDE-2025-0871",
             "data": "2026-05-27", "evento": "reembolso fictício de exame",
             "status": "negado", "valor_pleiteado": 420.00,
             "valor_pago": 0},
        ],
    }


def demo():
    return analisar(dados_demo(), REFERENCIA_DEMO, JANELA_DEMO)


def carregar_json(caminho):
    with open(caminho, encoding="utf-8") as arq:
        return json.load(arq)


def grafico_svg():
    """Barras da cobertura vigente por tipo (demo), determinístico.

    Papel creme, tinta azul-marinho e carimbo vermelho — a cara da pasta
    sanfonada, sem depender de fonte externa."""
    dados = demo()["cobertura_por_tipo"]
    largura, altura = 760, 120 + 56 * len(dados)
    maior = max(t["cobertura_centavos"] for t in dados)
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" '
        f'height="{altura}" viewBox="0 0 {largura} {altura}">',
        f'<rect width="{largura}" height="{altura}" fill="#f4ecd8"/>',
        '<text x="36" y="44" font-family="Georgia, serif" font-size="24" '
        'fill="#22304a">ARA 511 — cobertura vigente por tipo</text>',
        '<text x="36" y="70" font-family="Georgia, serif" font-size="14" '
        'fill="#6b5a3e">demo fictícia · referência 2026-12-15 · só apólices '
        'dentro da vigência</text>',
    ]
    cores = ["#2e5e4e", "#22304a", "#a33b2e", "#b07d2b", "#5d6e46", "#7a4a2b"]
    for i, t in enumerate(dados):
        y = 96 + 56 * i
        barra = round(430 * t["cobertura_centavos"] / maior)
        partes.append(
            f'<text x="36" y="{y + 20}" font-family="Georgia, serif" '
            f'font-size="16" fill="#22304a">{escape(t["tipo"])}</text>')
        partes.append(
            f'<rect x="170" y="{y}" width="{barra}" height="26" '
            f'fill="{cores[i % len(cores)]}"/>')
        partes.append(
            f'<text x="{182 + barra}" y="{y + 19}" '
            f'font-family="Georgia, serif" font-size="15" fill="#22304a">'
            f'{escape(formatar_brl(t["cobertura_centavos"]))}</text>')
    partes.append(
        f'<text x="36" y="{altura - 18}" font-family="Georgia, serif" '
        'font-size="12" fill="#6b5a3e">organização de papéis — não recomenda '
        'seguro nem interpreta cobertura</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
