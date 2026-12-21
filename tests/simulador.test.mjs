// node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { simular, converter } from "../site/simulador.js";

const R = JSON.parse(readFileSync(new URL("../regras/regras.json", import.meta.url)));
const nomes = (lado) => lado.caminhos.map((c) => c.nome);
const principal = (lado) => lado.caminhos.find((c) => c.tipo === "principal").nome;

test("conversão de moeda nos dois sentidos", () => {
  assert.deepEqual(converter(100, "EUR", 6), { eur: 100, brl: 600 });
  assert.deepEqual(converter(600, "BRL", 6), { eur: 100, brl: 600 });
  assert.deepEqual(converter("", "EUR", 6), { eur: 0, brl: 0 });
});

test("Portugal: limites do ajuste direto e da consulta prévia (CCP, arts. 19.º e 20.º)", () => {
  const bens = (v) => nomes(simular({ objeto: "bens", valor: v, moeda: "EUR" }, R).portugal);
  assert.ok(bens(74999).includes("Ajuste direto"));
  assert.ok(!bens(75000).includes("Ajuste direto"), "o limite é 'inferior a' 75 000 €");
  assert.ok(bens(129999).includes("Consulta prévia"));
  assert.ok(!bens(130000).includes("Consulta prévia"));
  const obra = (v) => nomes(simular({ objeto: "obras", valor: v, moeda: "EUR" }, R).portugal);
  assert.ok(obra(149999).includes("Ajuste direto"));
  assert.ok(!obra(150000).includes("Ajuste direto"));
  assert.ok(obra(999999).includes("Consulta prévia"));
  assert.ok(!obra(1000000).includes("Consulta prévia"));
});

test("Portugal: ajuste direto simplificado até 5 000 € (bens) e 10 000 € (obras)", () => {
  assert.equal(principal(simular({ objeto: "bens", valor: 5000 }, R).portugal), "Ajuste direto simplificado");
  assert.notEqual(principal(simular({ objeto: "bens", valor: 5001 }, R).portugal), "Ajuste direto simplificado");
  assert.equal(principal(simular({ objeto: "obras", valor: 10000 }, R).portugal), "Ajuste direto simplificado");
});

test("Portugal: limiar europeu depende da entidade (140 000 € Estado, 216 000 € outras)", () => {
  const estado = simular({ objeto: "servicos", valor: 150000, entidadePT: "estado" }, R).portugal;
  const outra = simular({ objeto: "servicos", valor: 150000, entidadePT: "outra" }, R).portugal;
  assert.ok(nomes(estado).some((n) => n.includes("Jornal Oficial")));
  assert.ok(!nomes(outra).some((n) => n.includes("Jornal Oficial")));
  assert.match(estado.prazo.texto, /^30 dias/);
  assert.match(outra.prazo.texto, /^6 dias/);
});

test("Portugal: consulta prévia especial só com enquadramento, abaixo do limiar e de 2 M€", () => {
  const ti = (v) => nomes(simular({ objeto: "obras", valor: v, enquadramentoPT: "digital" }, R).portugal);
  assert.ok(ti(1500000).includes("Consulta prévia especial"));
  assert.ok(!ti(2000000).includes("Consulta prévia especial"));
  assert.ok(!nomes(simular({ objeto: "obras", valor: 1500000 }, R).portugal).includes("Consulta prévia especial"));
  const servicosTI = nomes(simular({ objeto: "servicos", valor: 200000, enquadramentoPT: "digital", entidadePT: "outra" }, R).portugal);
  assert.ok(servicosTI.includes("Consulta prévia especial"));
  const acimaLimiar = nomes(simular({ objeto: "servicos", valor: 300000, enquadramentoPT: "digital" }, R).portugal);
  assert.ok(!acimaLimiar.includes("Consulta prévia especial"));
});

test("Portugal: Tribunal de Contas (visto a partir de 7,5 M€, comunicação acima de 950 mil €)", () => {
  const tc = (v, enq = "nenhum") => simular({ objeto: "obras", valor: v, enquadramentoPT: enq }, R).portugal.controle[0].texto;
  assert.match(tc(7500000), /Visto prévio/);
  assert.match(tc(7499999), /comunicado/);
  assert.match(tc(950001), /comunicado/);
  assert.match(tc(950000), /Sem visto prévio nem comunicação/);
  assert.match(tc(2000000, "fundos_europeus"), /Sem visto prévio nem comunicação/);
  assert.match(tc(8000000, "fundos_europeus"), /fundos europeus/);
});

test("Brasil: dispensa por valor de 2026 (art. 75, I e II; Decreto 12.807/2025)", () => {
  const br = (objeto, v) => nomes(simular({ objeto, valor: v, moeda: "BRL" }, R).brasil);
  assert.ok(br("bens", 65492.10).includes("Dispensa de licitação por valor"));
  assert.ok(!br("bens", 65492.11).includes("Dispensa de licitação por valor"), "o limite é 'inferior a'");
  assert.ok(br("obras", 130984.19).includes("Dispensa de licitação por valor"));
  assert.ok(!br("obras", 130984.20).includes("Dispensa de licitação por valor"));
});

test("Brasil: modalidade pelo objeto, não pelo valor", () => {
  const mod = (entrada) => nomes(simular({ moeda: "BRL", valor: 5e6, ...entrada }, R).brasil);
  assert.ok(mod({ objeto: "bens" }).includes("Pregão (obrigatório)"));
  assert.ok(mod({ objeto: "servicos" }).includes("Pregão (obrigatório)"));
  assert.ok(mod({ objeto: "servicos", complexidade: "especial" }).includes("Concorrência"));
  assert.ok(mod({ objeto: "obras" }).includes("Concorrência"));
  assert.ok(mod({ objeto: "servicos_intelectuais" }).some((n) => n.startsWith("Concorrência, de preferência")));
});

test("Brasil: prazos mínimos em dias úteis (art. 55)", () => {
  const prazo = (entrada) => simular({ moeda: "BRL", valor: 1e6, ...entrada }, R).brasil.prazo.texto;
  assert.match(prazo({ objeto: "bens" }), /^8 dias úteis/);
  assert.match(prazo({ objeto: "servicos" }), /^10 dias úteis/);
  assert.match(prazo({ objeto: "servicos", complexidade: "especial" }), /^25 dias úteis/);
  assert.match(prazo({ objeto: "servicos_intelectuais" }), /^35 dias úteis/);
});

test("Situações especiais aparecem nos dois países com o artigo certo", () => {
  const r = simular({ objeto: "bens", valor: 1e6, situacao: "exclusivo" }, R);
  assert.ok(r.portugal.caminhos.some((c) => c.tipo === "excecao" && c.artigo.includes("art. 24.º")));
  assert.ok(r.brasil.caminhos.some((c) => c.tipo === "excecao" && c.artigo.includes("art. 74, I")));
  const u = simular({ objeto: "obras", valor: 1e6, situacao: "urgencia" }, R);
  assert.ok(u.brasil.caminhos.some((c) => c.artigo.includes("art. 75, VIII")));
});

test("Valor zero ou objeto inválido", () => {
  const r = simular({ objeto: "bens", valor: 0 }, R);
  assert.equal(principal(r.portugal), "Ajuste direto simplificado");
  assert.throws(() => simular({ objeto: "imovel", valor: 1 }, R), /objeto desconhecido/);
});

test("Todo caminho cita um artigo", () => {
  for (const objeto of ["obras", "bens", "servicos", "servicos_intelectuais"]) {
    for (const valor of [1000, 100000, 1e6, 1e7]) {
      for (const situacao of ["nenhuma", "urgencia", "exclusivo", "deserta"]) {
        const r = simular({ objeto, valor, situacao, enquadramentoPT: "digital" }, R);
        for (const lado of [r.portugal, r.brasil]) {
          for (const c of [...lado.caminhos, lado.prazo, ...lado.controle, lado.publicacao, ...lado.alertas]) {
            assert.ok(c.artigo && c.artigo.length > 5, `${objeto} ${valor} ${situacao}: ${c.nome || c.texto}`);
          }
        }
      }
    }
  }
});
