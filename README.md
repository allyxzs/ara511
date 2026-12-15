# ARA 511 — Seguros

![demo](assets/demo.gif)

<img src="assets/logo.svg" width="96" alt="logo do ARA 511: pasta sanfonada de apólices com selo carimbado">

**A pasta sanfonada que sabe quando cada apólice renova.**

Agente de domínio de seguros da família ARA: apólices, coberturas,
sinistros e renovações organizados na sua máquina, sem conta, sem nuvem
e sem IA fingida. Sua carteira é um arquivo JSON seu, editável em
qualquer editor — a pasta só carimba a situação de cada folha.

> **Ressalva explícita:** isto é **organização de papéis**. O ARA 511
> **não recomenda seguro, não interpreta cobertura de apólice** e não
> substitui corretor, seguradora nem as condições gerais do seu
> contrato. Em caso de dúvida ou sinistro, vale o que está escrito na
> apólice e o canal oficial da seguradora.

![print da interface](assets/print.png)

## O que ele faz

- **Apólices com vigência e prêmio**: número, tipo, seguradora, bem
  segurado, início/fim da vigência, prêmio anual, cobertura e franquia.
  Valores são somados em centavos inteiros, sem erro de arredondamento.
- **Situação carimbada por data de referência**: `vigente`,
  `renova_em_breve`, `vencida` ou `futura`, com dias para o fim da
  vigência e % da vigência já decorrida.
- **Renovações próximas**: as apólices cujo fim cai dentro de uma
  janela de dias que você escolhe (padrão 60, limites incluídos), da
  mais urgente para a mais distante — para nenhuma renovação te pegar
  de surpresa.
- **Cobertura total por tipo**: soma de cobertura e prêmio por tipo
  (auto, residencial, vida…), contando só as apólices dentro da
  vigência na data de referência.
- **Sinistros e status**: protocolo ligado à apólice, evento, status
  (`aberto`, `em_analise`, `aprovado`, `negado`, `pago`, `encerrado`),
  valores pleiteados e pagos e quantos seguem em aberto.

## Exemplo real (demo determinística, 2026-12-15)

Com a carteira fictícia de `exemplo/carteira.json` (6 apólices, 4
sinistros, janela de 60 dias), a demo encontra **4 apólices vigentes**,
somando **R$ 787.000,00 de cobertura** e **R$ 6.432,00/ano de prêmio**,
com **2 renovando em breve**, 1 vencida, 1 futura e 1 sinistro em
aberto:

| apólice | tipo | situação | fim da vigência | cobertura |
|---|---|---|---|---|
| SAUDE-2025-0871 | saude | vencida há 15 dias | 2026-11-30 | R$ 500.000,00 |
| CASA-2026-0093 | residencial | renova em 13 dias | 2026-12-28 | R$ 380.000,00 |
| AUTO-2026-0417 | auto | renova em 26 dias | 2027-01-10 | R$ 95.000,00 |
| VIAGEM-2027-0150 | viagem | futura | 2027-02-20 | R$ 150.000,00 |
| EQUIP-2026-0338 | equipamentos | vigente (90 dias) | 2027-03-15 | R$ 12.000,00 |
| VIDA-2025-2210 | vida | vigente (197 dias) | 2027-06-30 | R$ 300.000,00 |

Nos sinistros: 4 no total, R$ 8.650,00 pleiteados e R$ 2.300,00 pagos
(26,6%); o que segue em aberto é o SIN-2026-118 (colisão fictícia, em
análise). A cobertura vigente por tipo fica assim:

![cobertura vigente por tipo](assets/grafico.svg)

O gráfico acima é gerado pelo próprio código do agente
(`./bin/ara511 grafico`) e conferido byte a byte no CI. Repare que a
apólice de saúde vencida e a de viagem futura ficam fora dele: só entra
quem está dentro da vigência na data de referência.

## Como rodar

Só Python 3.10+ da biblioteca padrão — nada para instalar.

```bash
./bin/ara511 demo                                   # demonstração offline
./bin/ara511 serve                                  # interface web local
./bin/ara511 analisar exemplo/carteira.json --referencia 2026-12-15 --janela 60
./bin/ara511 renovacoes exemplo/carteira.json --referencia 2026-12-15 --janela 30
./bin/ara511 grafico assets/grafico.svg
make test                                           # 25 testes, 100% offline
```

## Interface web

`./bin/ara511 serve` sobe uma **pasta sanfonada de papelão kraft** em
<http://127.0.0.1:5110> (só localhost): divisórias por tipo de seguro
saindo do topo, dobras de sanfona nas laterais, cada apólice como folha
de papel com **selo carimbado** da situação (VIGENTE, RENOVA EM BREVE,
VENCIDA, FUTURA), barra da vigência decorrida e uma divisória de
sinistros com carimbo por status. O campo de janela recalcula os selos
chamando a API local.

## API JSON (local)

| rota | o que devolve |
|---|---|
| `GET /api/health` | `{"ok": true, "agente": "ara511", "porta": 5110}` |
| `GET /api/demo` | relatório completo da carteira fictícia |
| `GET /api/renovacoes` | renovações próximas da demo (janela de 60 dias) |
| `POST /api/analisar` | `{apolices, sinistros, referencia, janela_dias}` → relatório; sem `apolices`, usa a demo |

## Formato dos seus dados

A carteira é um JSON simples — veja `exemplo/carteira.json`:

```json
{
  "apolices": [
    {"numero": "AUTO-2026-0417", "tipo": "auto",
     "seguradora": "Seguradora Horizonte (fictícia)",
     "bem_segurado": "hatch 2022, placa fictícia ABC1D23",
     "inicio": "2026-01-11", "fim": "2027-01-10",
     "premio_anual": 3840.00, "cobertura": 95000.00, "franquia": 3200.00}
  ],
  "sinistros": [
    {"protocolo": "SIN-2026-118", "apolice": "AUTO-2026-0417",
     "data": "2026-11-02", "evento": "colisão leve fictícia",
     "status": "em_analise", "valor_pleiteado": 4850.00, "valor_pago": 0}
  ]
}
```

Copie, troque pelos dados das suas apólices e aponte a CLI para o seu
arquivo. Número repetido, vigência invertida, cobertura zerada ou
sinistro apontando para apólice fora da carteira são recusados com erro
claro, em vez de entrarem calados na soma.

## Privacidade

Tudo local e privado: o servidor escuta só em `127.0.0.1`, não há rede
externa, telemetria nem dependências além da biblioteca padrão do
Python. Nenhuma apólice, prêmio ou sinistro sai da sua máquina.

## Testes

```bash
make test    # unittest: validação, situação, janela, cobertura, sinistros, servidor
make check   # testes + demo + analisar no exemplo + gráfico byte a byte
```

## Licença

MIT — veja [LICENSE](LICENSE). Copyright (c) 2026 allyxzs.
