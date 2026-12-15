#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460) da saída real da demo.

A cena é a pasta sanfonada: divisórias por tipo no topo, folha da apólice
que renova primeiro e o selo carimbado girado. No GIF a folha sobe do
bolso e o carimbo RENOVA EM BREVE cai sobre ela.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from seguros import core  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

W, H = 820, 460
FUNDO, KRAFT, KRAFT_ESC, KRAFT_CLARO, PAPEL, TINTA, VERMELHO, VERDE = (
    (74, 58, 40), (185, 141, 87), (110, 79, 42), (207, 169, 110),
    (248, 241, 220), (34, 48, 74), (163, 59, 46), (46, 94, 78))


def fonte(tamanho, negrito=False):
    for caminho in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
                    if negrito else
                    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def cena(demo, subida=1.0, carimbo=False):
    """subida: 0 = folha dentro do bolso, 1 = folha fora (animação)."""
    im = Image.new("RGB", (W, H), FUNDO)
    d = ImageDraw.Draw(im)
    d.text((W // 2, 32), "ARA 511 — Seguros", font=fonte(30, True),
           fill=PAPEL, anchor="mm")
    d.text((W // 2, 62), "a pasta sanfonada que sabe quando cada apólice renova",
           font=fonte(16), fill=(216, 201, 163), anchor="mm")

    # corpo da pasta com sanfonas laterais
    d.rounded_rectangle([60, 92, W - 60, 396], 12, fill=KRAFT,
                        outline=KRAFT_ESC, width=3)
    for lado in (60, W - 86):
        for i in range(4):
            x = lado + i * 6
            d.rectangle([x, 96, x + 6, 392],
                        fill=KRAFT_ESC if i % 2 else KRAFT_CLARO)
    # etiqueta
    d.rectangle([240, 104, W - 240, 134], fill=PAPEL, outline=KRAFT_ESC, width=2)
    d.text((W // 2, 119), "A P Ó L I C E S", font=fonte(16, True),
           fill=(74, 52, 24), anchor="mm")

    # divisórias por tipo (dados reais), a primeira renovação destacada
    tipos = []
    for a in demo["apolices"]:
        if a["tipo"] not in tipos:
            tipos.append(a["tipo"])
    primeira = demo["renovacoes_proximas"][0]
    x = 100
    for t in tipos:
        largura = 24 + len(t) * 8
        ativa = t == primeira["tipo"]
        topo = 140 if ativa else 150
        d.rounded_rectangle([x, topo, x + largura, 182], 8,
                            fill=PAPEL if ativa else KRAFT_CLARO,
                            outline=KRAFT_ESC, width=2)
        d.text((x + largura // 2, topo + 16), t, font=fonte(13, ativa),
               fill=(74, 52, 24), anchor="mm")
        x += largura + 7

    # bolso e folha da apólice que renova primeiro
    d.rectangle([92, 182, W - 92, 384], fill=(138, 98, 56),
                outline=KRAFT_ESC, width=2)
    folha_topo = int(300 - 104 * subida)
    d.rectangle([150, folha_topo + 6, W - 144, 378], fill=(60, 44, 26))
    d.rectangle([144, folha_topo, W - 150, 372], fill=PAPEL,
                outline=(203, 185, 141), width=2)
    if subida > 0.55:
        d.text((170, folha_topo + 26), primeira["numero"],
               font=fonte(24, True), fill=TINTA, anchor="lm")
        d.text((170, folha_topo + 56),
               f"{primeira['tipo']} · {primeira['seguradora']}",
               font=fonte(14), fill=(107, 90, 62), anchor="lm")
        linhas = [
            f"vigência {primeira['inicio']} → {primeira['fim']}",
            f"cobertura {core.formatar_brl(primeira['cobertura_centavos'])}"
            f" · prêmio {core.formatar_brl(primeira['premio_anual_centavos'])}/ano",
            f"faltam {primeira['dias_para_vencer']} dias para renovar",
        ]
        for i, linha in enumerate(linhas):
            y = folha_topo + 92 + i * 28
            d.text((170, y), linha, font=fonte(16), fill=(43, 33, 24),
                   anchor="lm")
            d.line([170, y + 14, W - 176, y + 14], fill=(203, 185, 141),
                   width=1)
    if carimbo:
        selo = Image.new("RGBA", (300, 64), (0, 0, 0, 0))
        sd = ImageDraw.Draw(selo)
        sd.rounded_rectangle([4, 4, 296, 60], 8, outline=VERMELHO + (235,),
                             width=5)
        sd.rounded_rectangle([12, 12, 288, 52], 5, outline=VERMELHO + (235,),
                             width=2)
        sd.text((150, 32), "RENOVA EM BREVE", font=fonte(24, True),
                fill=VERMELHO + (235,), anchor="mm")
        selo = selo.rotate(7, expand=True, resample=Image.BICUBIC)
        im.paste(selo, (W - 452, folha_topo + 6), selo)
        d = ImageDraw.Draw(im)

    # rodapé com números reais da demo
    r = demo["resumo"]
    d.text((W // 2, 418),
           f"{r['vigentes']} vigentes · {r['renova_em_breve']} renovando em breve"
           f" · {core.formatar_brl(r['cobertura_vigentes_centavos'])} de cobertura",
           font=fonte(17, True), fill=PAPEL, anchor="mm")
    d.text((W // 2, 442),
           "organização de papéis · 100% local · não recomenda seguro",
           font=fonte(14), fill=(216, 201, 163), anchor="mm")
    return im


def main():
    demo = core.demo()
    raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    cena(demo, subida=1.0, carimbo=True).save(
        os.path.join(raiz, "assets/print.png"))
    quadros = ([cena(demo, 0.0)] * 2
               + [cena(demo, v / 5) for v in range(1, 6)]
               + [cena(demo, 1.0)] * 2
               + [cena(demo, 1.0, carimbo=True)] * 4)
    quadros[0].save(os.path.join(raiz, "assets/demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=420, loop=0)
    print(f"print.png e demo.gif gerados ({len(quadros)} quadros)")


if __name__ == "__main__":
    main()
