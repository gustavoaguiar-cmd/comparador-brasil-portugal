// Agregação do PNCP feita num navegador com conexão brasileira, devagar e por amostra.
//
// Por que existe: a API de consulta do PNCP limita o número de pedidos ("Limite de requisições excedido", HTTP 429)
// e deixou de responder às máquinas do GitHub Actions. Este script roda numa aba aberta em pncp.gov.br, faz um
// pedido de cada vez (com pausa) e devolve só agregados, gravados em dados/pncp_agregado.json:
//   - contagens: total de contratações publicadas por modalidade e mês (campo totalRegistros, exato);
//   - por_modalidade: para os meses detalhados, número exato e valor estimado; nas modalidades grandes o valor é
//     estimado por amostra de páginas sorteadas (média da amostra × total), e o JSON guarda o tamanho da amostra;
//   - faixas_dispensa: distribuição das dispensas por valor (art. 75, I e II) em relação ao limite, na amostra.
//
// Uso, no console de uma aba em pncp.gov.br:
//   const r = await agregarPNCP(["2026-09", "2026-10", "2026-11"], "2025-01");

const API = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao";
const LIMITES = { 2025: { I: 125451.15, II: 62725.59 }, 2026: { I: 130984.2, II: 65492.11 } };
const ART75 = /Art\.?\s*75,?\s*(?:inciso\s*)?(I{1,2})(?![IVX])/i;
const RITMO_MS = 1200;
const PAGINAS_AMOSTRA = 20;

const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));

function periodo(mes) {
  const [a, m] = mes.split("-").map(Number);
  return [`${a}${String(m).padStart(2, "0")}01`, `${a}${String(m).padStart(2, "0")}${new Date(a, m, 0).getDate()}`];
}

function mesesEntre(ini, fim) {
  const out = [];
  let [a, m] = ini.split("-").map(Number);
  const [fa, fm] = fim.split("-").map(Number);
  while (a < fa || (a === fa && m <= fm)) {
    out.push(`${a}-${String(m).padStart(2, "0")}`);
    [a, m] = m === 12 ? [a + 1, 1] : [a, m + 1];
  }
  return out;
}

// Sorteio reprodutível (mulberry32), para a mesma amostra em cada execução.
function sorteador(semente) {
  let s = semente >>> 0;
  return () => { s += 0x6d2b79f5; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

async function pegar(params) {
  const url = `${API}?${new URLSearchParams(params)}`;
  for (let t = 0; t < 8; t++) {
    await dormir(RITMO_MS);
    try {
      const r = await fetch(url);
      if (r.status === 204) return null;
      if (r.ok) return await r.json();
      if (r.status === 429) { await dormir(30000 * (t + 1)); continue; }
    } catch (e) { /* rede: tenta de novo */ }
    await dormir(5000 * (t + 1));
  }
  return undefined;
}

async function agregarPNCP(mesesDetalhe, inicioContagens) {
  const R = { gerado: new Date().toISOString(), metodo: "pncp_navegador.js", contagens: [], por_modalidade: [],
    faixas_dispensa: [], dispensa_sem_inciso: 0, amparos_dispensa: {}, cobertura: [] };
  for (const mes of mesesEntre(inicioContagens, mesesDetalhe.at(-1))) {
    const [d0, d1] = periodo(mes);
    for (let cod = 1; cod <= 14; cod++) {
      const j = await pegar({ dataInicial: d0, dataFinal: d1, codigoModalidadeContratacao: cod, pagina: 1, tamanhoPagina: 10 });
      R.contagens.push({ mes, modalidade: cod, nome: j?.data?.[0]?.modalidadeNome ?? null, total: j === undefined ? null : (j?.totalRegistros ?? 0) });
    }
    globalThis.__prog = `contagens ${mes}`;
  }
  const faixas = new Array(11).fill(0);
  for (const mes of mesesDetalhe) {
    const [d0, d1] = periodo(mes);
    const ano = Number(mes.slice(0, 4));
    let falhas = 0;
    for (let cod = 1; cod <= 14; cod++) {
      const base = { dataInicial: d0, dataFinal: d1, codigoModalidadeContratacao: cod, tamanhoPagina: 50 };
      const primeira = await pegar({ ...base, pagina: 1 });
      if (!primeira) continue;
      const total = primeira.totalRegistros || 0, nPag = primeira.totalPaginas || 1;
      let paginas = Array.from({ length: nPag - 1 }, (_, i) => i + 2);
      if (nPag > PAGINAS_AMOSTRA) {
        const sorte = sorteador(cod * 1000 + Number(mes.replace("-", "")));
        paginas = paginas.map((p) => [sorte(), p]).sort((a, b) => a[0] - b[0]).slice(0, PAGINAS_AMOSTRA - 1).map((x) => x[1]);
      }
      const vistos = new Set();
      let soma = 0;
      const somar = (lista) => {
        for (const r of lista) {
          if (vistos.has(r.numeroControlePNCP)) continue;
          vistos.add(r.numeroControlePNCP);
          const v = Number(r.valorTotalEstimado) || 0;
          soma += v;
          if (cod === 8) {
            const nome = r.amparoLegal?.nome || "";
            R.amparos_dispensa[nome] = (R.amparos_dispensa[nome] || 0) + 1;
            const m = ART75.exec(nome);
            if (!m || v <= 0) { R.dispensa_sem_inciso++; continue; }
            faixas[Math.min(10, Math.floor((v / (LIMITES[ano] || LIMITES[2026])[m[1].toUpperCase()]) * 10))]++;
          }
        }
      };
      somar(primeira.data);
      for (const p of paginas) {
        const j = await pegar({ ...base, pagina: p });
        if (j === undefined) falhas++; else if (j) somar(j.data);
        globalThis.__prog = `${mes} modalidade ${cod}: ${vistos.size} registros`;
      }
      const amostra = vistos.size;
      R.por_modalidade.push({ mes, modalidade: cod, nome: primeira.data[0]?.modalidadeNome, n: total, amostra,
        valor: Math.round(amostra ? (soma / amostra) * total : 0), exato: amostra >= total });
    }
    R.cobertura.push({ mes, paginas_falhas: falhas });
  }
  R.faixas_dispensa = faixas.map((n, faixa) => ({ faixa, n }));
  return R;
}

globalThis.agregarPNCP = agregarPNCP;
