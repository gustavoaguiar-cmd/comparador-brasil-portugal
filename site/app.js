import { simular } from "./simulador.js";

const $ = (id) => document.getElementById(id);
const campos = ["objeto", "valor", "moeda", "cambio", "complexidade", "situacao", "entidadePT", "enquadramentoPT"];
const eur = new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 2 });
const ETIQUETA = { principal: "mais simples", alternativa: "também cabe", excecao: "exceção" };

// Aceita "100.000", "100 000", "100000,50" e "1.5e6".
function numero(texto) {
  const t = String(texto).trim().replace(/\s/g, "");
  if (!t) return 0;
  if (/^\d+(\.\d+)?e\d+$/i.test(t)) return Number(t);
  const limpo = t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t.replace(/\.(?=\d{3}(\D|$))/g, "");
  const n = Number(limpo);
  return Number.isFinite(n) && n >= 0 ? n : NaN;
}

function el(tag, classe, texto) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto !== undefined) e.textContent = texto;
  return e;
}

function bloco(titulo, itens, classe = "item") {
  const frag = document.createDocumentFragment();
  frag.append(el("h3", "", titulo));
  for (const i of itens) {
    const d = el("div", classe);
    d.append(el("p", "", i.texto), el("span", "artigo", i.artigo));
    frag.append(d);
  }
  return frag;
}

function lado(r, tituloControle) {
  const frag = document.createDocumentFragment();
  frag.append(el("h3", "", "Caminhos possíveis"));
  for (const c of r.caminhos) {
    const d = el("div", `caminho ${c.tipo}`);
    const nome = el("div", "nome");
    nome.append(el("span", "", c.nome), el("span", "etiqueta", ETIQUETA[c.tipo]));
    d.append(nome, el("p", "", c.texto), el("span", "artigo", c.artigo));
    frag.append(d);
  }
  frag.append(bloco("Prazo mínimo para propostas", [r.prazo]));
  frag.append(bloco(tituloControle, r.controle));
  frag.append(bloco("Publicação", [r.publicacao]));
  frag.append(bloco("Atenção", r.alertas, "item alerta"));
  return frag;
}

function ler() {
  const e = Object.fromEntries(campos.map((c) => [c, $(c).value]));
  e.valor = numero(e.valor);
  e.cambio = numero(e.cambio);
  return e;
}

let regras;
function atualizar() {
  const e = ler();
  if (Number.isNaN(e.valor) || Number.isNaN(e.cambio) || e.cambio <= 0) {
    $("resumo").textContent = "Digite um valor e um câmbio válidos (por exemplo, 250000 ou 250.000,00).";
    return;
  }
  const r = simular(e, regras);
  const pt = r.portugal.caminhos.find((c) => c.tipo === "principal").nome;
  const br = r.brasil.caminhos.find((c) => c.tipo === "principal").nome;
  $("resumo").replaceChildren(
    `${eur.format(r.eur)} ≈ ${brl.format(r.brl)}. Caminho mais simples: `,
    el("strong", "", pt), " em Portugal; ", el("strong", "", br), " no Brasil.",
  );
  const conv = (t) => el("p", "convertido", t);
  $("r-portugal").replaceChildren(conv(`Valor considerado: ${eur.format(r.eur)} · limiar europeu: ${eur.format(r.portugal.limiar)}`), lado(r.portugal, "Tribunal de Contas"));
  $("r-brasil").replaceChildren(conv(`Valor considerado: ${brl.format(r.brl)} · dispensa por valor: abaixo de ${brl.format(r.brasil.limite)}`), lado(r.brasil, "Tribunal de contas"));
  const params = new URLSearchParams(campos.map((c) => [c, $(c).value]));
  history.replaceState(null, "", `?${params}${location.hash}`);
}

async function iniciar() {
  regras = await (await fetch("regras.json")).json();
  $("versao").textContent = regras.versao;
  $("cambio").value = regras.cambio_referencia.brl_por_eur.toFixed(2).replace(".", ",");
  const salvo = new URLSearchParams(location.search);
  for (const c of campos) if (salvo.has(c)) $(c).value = salvo.get(c);
  $("form").addEventListener("input", atualizar);
  $("form").addEventListener("submit", (ev) => ev.preventDefault());
  atualizar();
}

iniciar().catch(() => {
  $("resumo").textContent = "Não foi possível carregar as regras do simulador. Recarregue a página.";
});
