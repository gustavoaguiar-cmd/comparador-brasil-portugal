const NS = "http://www.w3.org/2000/svg";
const num = new Intl.NumberFormat("pt-PT");
const pct = (x) => `${(100 * x).toFixed(1).replace(".", ",")}%`;
const moeda = { brasil: new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", notation: "compact" }),
  portugal: new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR", notation: "compact" }) };

// Ordem fixa das famílias (cor segue a família, nunca a posição).
const FAMILIAS = [
  { id: "concorrencial", nome: "Procedimento aberto à concorrência", cor: "var(--series-1)" },
  { id: "direta", nome: "Contratação direta / ajuste direto e consulta prévia", cor: "var(--series-2)" },
  { id: "acordo_quadro", nome: "Ao abrigo de acordo-quadro (PT)", cor: "var(--series-3)" },
  { id: "auxiliar", nome: "Procedimentos auxiliares (BR)", cor: "#9aa0aa" },
  { id: "fora", nome: "Contratação excluída do regime (PT)", cor: "var(--series-4)" },
];

const dica = document.createElement("div");
dica.className = "dica-flutuante";
dica.hidden = true;
document.body.append(dica);
function comDica(alvo, texto) {
  alvo.addEventListener("pointermove", (e) => { dica.hidden = false; dica.textContent = texto; dica.style.left = `${e.clientX + 12}px`; dica.style.top = `${e.clientY + 12}px`; });
  alvo.addEventListener("pointerleave", () => { dica.hidden = true; });
}

function s(tag, attrs = {}, texto) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (texto !== undefined) e.textContent = texto;
  return e;
}

function legenda(itens) {
  const d = document.createElement("div");
  d.className = "legenda";
  for (const i of itens) { const sp = document.createElement("span"); sp.style.setProperty("--c", i.cor); sp.textContent = i.nome; d.append(sp); }
  return d;
}

function barras100(caixa, D, campo) {
  const largura = 760, alt = 44, esq = 120, topo = 6;
  const paises = [["brasil", "Brasil (PNCP)"], ["portugal", "Portugal (BASE)"]];
  const presentes = FAMILIAS.filter((f) => paises.some(([p]) => D.composicao[p].some((x) => x.familia === f.id && x[campo] > 0)));
  caixa.append(legenda(presentes));
  const svg = s("svg", { viewBox: `0 0 ${largura} ${topo + paises.length * (alt + 14)}`, role: "img", width: "100%",
    "aria-label": `Composição por ${campo === "n" ? "número" : "valor"}` });
  paises.forEach(([p, rot], i) => {
    const y = topo + i * (alt + 14);
    svg.append(s("text", { x: 0, y: y + alt / 2 + 4 }, rot));
    const total = D.composicao[p].reduce((a, x) => a + (x[campo] || 0), 0);
    let x = esq;
    const w = largura - esq;
    for (const f of FAMILIAS) {
      const item = D.composicao[p].find((z) => z.familia === f.id);
      if (!item || !item[campo]) continue;
      const parte = item[campo] / total;
      const bw = Math.max(0, parte * w - 2);
      const r = s("rect", { x, y, width: bw, height: alt, rx: 4, fill: f.cor });
      comDica(r, `${rot} · ${f.nome}: ${pct(parte)} (${campo === "n" ? num.format(item.n) : moeda[p].format(item.valor)})`);
      svg.append(r);
      if (bw > 48) svg.append(s("text", { x: x + 8, y: y + alt / 2 + 4, "pointer-events": "none" }, pct(parte)));
      x += parte * w;
    }
  });
  caixa.append(svg);
}

function faixas(caixa, D) {
  const series = [["portugal", "Portugal: ajuste direto por valor", "var(--pt)"], ["brasil", "Brasil: dispensa por valor", "var(--br)"]];
  caixa.append(legenda(series.map(([, nome, cor]) => ({ nome, cor }))));
  const W = 760, H = 260, esq = 44, base = 220, topo = 10;
  const dist = Object.fromEntries(series.map(([p]) => {
    const linhas = D.faixas[p].filter((f) => f.faixa < 10);
    const total = linhas.reduce((a, f) => a + f.n, 0);
    return [p, Array.from({ length: 10 }, (_, k) => (linhas.find((f) => f.faixa === k)?.n || 0) / (total || 1))];
  }));
  const max = Math.ceil(Math.max(...Object.values(dist).flat(), 0.01) * 20) / 20;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": "Distribuição em relação ao limite" });
  for (let t = 0; t <= 4; t++) {
    const v = (max * t) / 4, y = base - (base - topo) * (v / max);
    svg.append(s("line", { x1: esq, x2: W, y1: y, y2: y, stroke: "var(--grade)" }));
    svg.append(s("text", { x: esq - 6, y: y + 4, "text-anchor": "end", class: "eixo" }, `${Math.round(v * 100)}%`));
  }
  const grupo = (W - esq) / 10, bw = (grupo - 10) / 2;
  for (let k = 0; k < 10; k++) {
    const gx = esq + k * grupo + 5;
    series.forEach(([p, nome, cor], j) => {
      const v = dist[p][k], h = (base - topo) * (v / max);
      const r = s("rect", { x: gx + j * (bw + 2), y: base - h, width: bw, height: Math.max(h, 0.5), rx: 4, fill: cor });
      comDica(r, `${nome}, ${k * 10}–${k * 10 + 10}% do limite: ${pct(v)}`);
      svg.append(r);
      if (k === 9) svg.append(s("text", { x: gx + j * (bw + 2) + bw / 2, y: base - h - 6, "text-anchor": "middle" }, pct(v)));
    });
    svg.append(s("text", { x: gx + grupo / 2 - 5, y: base + 16, "text-anchor": "middle", class: "eixo" }, `${k * 10}–${k * 10 + 10}%`));
  }
  svg.append(s("text", { x: esq + (W - esq) / 2, y: base + 36, "text-anchor": "middle", class: "eixo" }, "valor em relação ao limite da compra direta"));
  caixa.append(svg);
  const nota = document.createElement("p");
  nota.className = "sub";
  nota.textContent = `Base: ${num.format(D.faixas.brasil_total)} dispensas por valor com inciso identificado no Brasil (${num.format(D.faixas.brasil_sem_inciso)} dispensas sem o inciso I ou II no amparo legal ficam de fora) e ${num.format(D.faixas.portugal.reduce((a, f) => a + f.n, 0))} ajustes diretos por valor em Portugal.`;
  caixa.append(nota);
}

function tabela(el, linhas, nome, pais) {
  const total = linhas.reduce((a, x) => a + x.n, 0);
  el.innerHTML = "";
  const cab = el.createTHead().insertRow();
  for (const [t, c] of [[nome], ["Quantidade", "num"], ["%", "num"], ["Valor", "num"]]) { const th = document.createElement("th"); th.textContent = t; if (c) th.className = c; cab.append(th); }
  const corpo = el.createTBody();
  for (const x of linhas) {
    const r = corpo.insertRow();
    for (const [v, c] of [[x.modalidade_nome || x.procedimento || "—"], [num.format(x.n), "num"], [pct(x.n / total), "num"], [moeda[pais].format(x.valor || 0), "num"]]) {
      const td = r.insertCell(); td.textContent = v; if (c) td.className = c;
    }
  }
}

async function iniciar() {
  const D = await (await fetch("brasil_portugal.json")).json();
  const [a, b] = [D.meses[0], D.meses.at(-1)];
  document.getElementById("periodo").textContent = `Período comparado: ${a}${a !== b ? ` a ${b}` : ""}.`;
  barras100(document.getElementById("g-composicao"), D, "n");
  barras100(document.getElementById("g-composicao-valor"), D, "valor");
  faixas(document.getElementById("g-faixas"), D);
  tabela(document.getElementById("t-br"), D.detalhe.brasil, "Modalidade", "brasil");
  tabela(document.getElementById("t-pt"), D.detalhe.portugal, "Procedimento", "portugal");
  const cob = (D.cobertura_pncp || []).map((c) => `${c.mes}: ${num.format(c.obtidos)} de ${num.format(c.esperados)}`).join("; ");
  document.getElementById("fonte").textContent = (cob ? `Contratações do PNCP baixadas por mês (obtidas de esperadas): ${cob}. ` : "") + `Fontes: API de consulta do PNCP e dados abertos do portal BASE (IMPIC) via verificador de contratação pública. Gerado em ${D.gerado.slice(0, 10)}.`;
}

iniciar().catch(() => { document.querySelector("main").prepend(Object.assign(document.createElement("p"), { textContent: "Os dados ainda não foram gerados." })); });
