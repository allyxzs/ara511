"""UI-objeto do ARA 511: uma pasta sanfonada de apólices com selos.

Divisórias de papelão kraft por tipo de seguro saem do topo da pasta,
as laterais têm as dobras da sanfona, cada apólice é uma folha de papel
com selo carimbado (VIGENTE, RENOVA EM BREVE, VENCIDA, FUTURA) e os
sinistros ganham carimbo próprio por status. Sem CDN, sem fonte
externa: só HTML/CSS/JS embutidos, dados da API local.
"""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 511 — Seguros · pasta sanfonada de apólices</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:Georgia,'Times New Roman',serif;color:#2b2118;
background:#4a3a28;background-image:repeating-linear-gradient(90deg,#4a3a28 0 46px,#443522 46px 92px);
min-height:100vh;padding:26px 14px 42px}
h1{color:#f4ecd8;text-align:center;margin:0;font-size:31px;letter-spacing:1px}
.sub{color:#d8c9a3;text-align:center;margin:6px 0 20px;font-style:italic}
.pasta{max-width:920px;margin:0 auto;background:#b98d57;
border:3px solid #6e4f2a;border-radius:8px 8px 14px 14px;
padding:16px 34px 20px;position:relative;
box-shadow:0 20px 44px rgba(0,0,0,.5),inset 0 2px 0 #d3ab77}
.pasta:before,.pasta:after{content:"";position:absolute;top:0;bottom:0;width:26px;
background:repeating-linear-gradient(90deg,#8a6238 0 6px,#c49a68 6px 12px,#6e4f2a 12px 13px)}
.pasta:before{left:0;border-radius:8px 0 0 14px}
.pasta:after{right:0;border-radius:0 8px 14px 0}
.etiqueta{background:#f4ecd8;border:2px solid #6e4f2a;border-radius:4px;
text-align:center;padding:7px;font-variant:small-caps;letter-spacing:3px;
font-weight:bold;color:#4a3418;margin-bottom:14px}
.divisorias{display:flex;gap:5px;flex-wrap:wrap;align-items:flex-end}
.divisoria{background:#cfa96e;border:2px solid #6e4f2a;border-bottom:none;
border-radius:10px 10px 0 0;padding:8px 16px 12px;cursor:pointer;font:inherit;
font-size:15px;color:#4a3418;font-variant:small-caps;letter-spacing:1px}
.divisoria:nth-child(even){background:#c29a5c}
.divisoria.ativa{background:#f8f1dc;font-weight:bold;padding-top:14px}
.divisoria .n{background:#a33b2e;color:#fff;border-radius:9px;
padding:0 7px;font-size:12px;margin-left:6px}
.bolso{background:#8a6238;border:2px solid #6e4f2a;border-radius:4px;
padding:18px 16px 8px;box-shadow:inset 0 12px 24px rgba(0,0,0,.45)}
.folha{background:#f8f1dc;border:1px solid #cbb98d;border-radius:3px;
padding:16px 20px 14px;margin-bottom:14px;position:relative;
box-shadow:3px 4px 0 rgba(0,0,0,.28)}
.folha h3{margin:0 130px 2px 0;font-size:19px;color:#22304a}
.folha .quem{color:#6b5a3e;font-style:italic;margin-bottom:10px}
.linhas{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:4px 18px}
.linhas div{border-bottom:1px dashed #cbb98d;padding:3px 0;font-size:15px}
.linhas b{font-variant:small-caps;letter-spacing:1px;color:#6b5a3e;font-size:12px;display:block}
.selo{position:absolute;top:14px;right:16px;transform:rotate(-7deg);
border:3px double currentColor;border-radius:6px;padding:4px 10px;
font-weight:bold;letter-spacing:2px;font-size:14px;text-transform:uppercase;
opacity:.88;background:rgba(248,241,220,.55)}
.selo.vigente{color:#2e5e4e}.selo.renova{color:#a33b2e}
.selo.vencida{color:#7a1f16}.selo.futura{color:#22304a}
.selo.sinistro{color:#7a4a2b}
.prazo{height:12px;background:#e4d5ae;border:1px solid #b39b6b;border-radius:6px;
overflow:hidden;margin-top:10px}
.prazo i{display:block;height:100%;background:#2e5e4e}
.prazo.urgente i{background:#a33b2e}
.controles{max-width:920px;margin:18px auto 0;background:#f4ecd8;
border:3px solid #6e4f2a;border-radius:10px;padding:16px 22px;
box-shadow:0 10px 26px rgba(0,0,0,.35)}
.controles h2{margin:2px 0 10px;font-size:19px;font-variant:small-caps;letter-spacing:2px}
.controles label{font-size:15px}
.controles input{font:inherit;width:76px;padding:4px 8px;border:2px solid #6e4f2a;
border-radius:4px;background:#fffdf4}
.controles button{font:inherit;padding:7px 18px;border-radius:20px;cursor:pointer;
border:2px solid #4a3418;background:#2e5e4e;color:#f4ecd8;font-weight:bold}
#resumo{margin-top:12px;font-size:16px;line-height:1.55}
.ressalva{max-width:920px;margin:16px auto 0;color:#d8c9a3;text-align:center;
font-style:italic;font-size:14px}
</style></head><body>
<h1>ARA 511 — Seguros</h1>
<p class="sub">a pasta sanfonada que sabe quando cada apólice renova</p>

<div class="pasta">
  <div class="etiqueta">Apólices · Coberturas · Sinistros · Renovações</div>
  <div class="divisorias" id="divisorias"></div>
  <div class="bolso" id="bolso"><p style="color:#f4ecd8">abrindo a pasta…</p></div>
</div>

<div class="controles">
  <h2>Conferir a pasta</h2>
  <label>Janela de renovação:
    <input id="janela" type="number" min="0" max="365" value="60"> dias
  </label>
  <button id="conferir" type="button">Carimbar de novo</button>
  <div id="resumo"></div>
</div>

<p class="ressalva">Organização de papéis, só na sua máquina: este agente não
recomenda seguro nem interpreta cobertura de apólice. Em caso de dúvida ou
sinistro, vale o contrato e o canal oficial da seguradora.</p>

<script>
const ROTULO = {vigente:"vigente", renova_em_breve:"renova em breve",
                vencida:"vencida", futura:"futura"};
const CLASSE = {vigente:"vigente", renova_em_breve:"renova",
                vencida:"vencida", futura:"futura"};
let dados = null, aba = "todas";

function brl(centavos){
  return (centavos/100).toLocaleString("pt-BR",
    {style:"currency", currency:"BRL"});
}
function esc(t){ const d = document.createElement("div");
  d.textContent = t ?? ""; return d.innerHTML; }

function folhaApolice(a){
  const urgente = a.estado === "renova_em_breve" || a.estado === "vencida";
  const prazo = a.estado === "vencida"
    ? "venceu há " + Math.abs(a.dias_para_vencer) + " dias"
    : a.estado === "futura" ? "começa em " + a.inicio
    : "faltam " + a.dias_para_vencer + " dias para o fim da vigência";
  return `<article class="folha">
    <span class="selo ${CLASSE[a.estado]}">${ROTULO[a.estado]}</span>
    <h3>${esc(a.numero)}</h3>
    <div class="quem">${esc(a.tipo)} · ${esc(a.seguradora)}<br>${esc(a.bem_segurado)}</div>
    <div class="linhas">
      <div><b>vigência</b>${a.inicio} → ${a.fim}</div>
      <div><b>cobertura</b>${brl(a.cobertura_centavos)}</div>
      <div><b>prêmio anual</b>${brl(a.premio_anual_centavos)}</div>
      <div><b>franquia</b>${brl(a.franquia_centavos)}</div>
    </div>
    <div class="prazo${urgente ? " urgente" : ""}">
      <i style="width:${a.decorrido_pct}%"></i></div>
    <div>${prazo} · ${String(a.decorrido_pct).replace(".", ",")}% da vigência decorrida</div>
  </article>`;
}

function folhaSinistro(s){
  return `<article class="folha">
    <span class="selo sinistro">${esc(s.status.replace("_", " "))}</span>
    <h3>${esc(s.protocolo)}</h3>
    <div class="quem">apólice ${esc(s.apolice)} · ${esc(s.evento)}</div>
    <div class="linhas">
      <div><b>data</b>${s.data}</div>
      <div><b>pleiteado</b>${brl(s.valor_pleiteado_centavos)}</div>
      <div><b>pago</b>${brl(s.valor_pago_centavos)}</div>
    </div>
  </article>`;
}

function desenhar(){
  const tipos = [...new Set(dados.apolices.map(a => a.tipo))];
  const urgentes = dados.resumo.renova_em_breve;
  let abas = `<button class="divisoria${aba==="todas"?" ativa":""}"
    data-aba="todas">todas${urgentes?`<span class="n">${urgentes}</span>`:""}</button>`;
  for (const t of tipos)
    abas += `<button class="divisoria${aba===t?" ativa":""}" data-aba="${esc(t)}">${esc(t)}</button>`;
  abas += `<button class="divisoria${aba==="sinistros"?" ativa":""}"
    data-aba="sinistros">sinistros<span class="n">${dados.sinistros.abertos}</span></button>`;
  document.getElementById("divisorias").innerHTML = abas;
  document.querySelectorAll(".divisoria").forEach(b =>
    b.addEventListener("click", () => { aba = b.dataset.aba; desenhar(); }));

  const bolso = document.getElementById("bolso");
  if (aba === "sinistros")
    bolso.innerHTML = dados.sinistros.lista.map(folhaSinistro).join("");
  else {
    const lista = aba === "todas" ? dados.apolices
      : dados.apolices.filter(a => a.tipo === aba);
    bolso.innerHTML = lista.map(folhaApolice).join("");
  }
  const r = dados.resumo;
  document.getElementById("resumo").innerHTML =
    `Referência <b>${dados.referencia}</b>, janela de ` +
    `<b>${dados.janela_renovacao_dias} dias</b>: ${r.apolices} apólices, ` +
    `<b>${r.vigentes} vigentes</b> (${brl(r.cobertura_vigentes_centavos)} de ` +
    `cobertura, ${brl(r.premio_anual_vigentes_centavos)}/ano de prêmio), ` +
    `<b>${r.renova_em_breve} renovando em breve</b>, ${r.vencidas} vencida(s), ` +
    `${r.futuras} futura(s) e ${r.sinistros_abertos} sinistro(s) em aberto.`;
}

async function carregar(){
  const resp = await fetch("/api/demo");
  dados = await resp.json();
  desenhar();
}
document.getElementById("conferir").addEventListener("click", async () => {
  const janela = parseInt(document.getElementById("janela").value, 10) || 0;
  const resp = await fetch("/api/analisar", {method:"POST",
    headers:{"Content-Type":"application/json"},
    body: JSON.stringify({janela_dias: janela})});
  dados = await resp.json();
  desenhar();
});
carregar();
</script></body></html>
"""
