"""Exploração da API de consulta do PNCP: totais por modalidade num mês e estrutura de um registro.

    uv run python -m coleta.explorar_pncp 202511
"""

import sys
import time

import httpx

API = "https://pncp.gov.br/api/consulta/v1"
mes = sys.argv[1] if len(sys.argv) > 1 else "202511"
ini, fim = f"{mes}01", f"{mes}28"


def pegar(c, url, params):
    for t in range(5):
        try:
            r = c.get(url, params=params)
            if r.status_code == 204:
                return None
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as e:
            print("  falhou:", type(e).__name__, getattr(e, "response", None) and e.response.status_code)
            time.sleep(10)
    return None


with httpx.Client(timeout=60, headers={"User-Agent": "comparador-brasil-portugal/0.1"}) as c:
    exemplo = None
    for cod in range(1, 15):
        j = pegar(c, f"{API}/contratacoes/publicacao", {"dataInicial": ini, "dataFinal": fim,
                                                         "codigoModalidadeContratacao": cod, "pagina": 1,
                                                         "tamanhoPagina": 50})
        if not j:
            print(f"modalidade {cod}: sem dados")
            continue
        d = j.get("data") or []
        nome = d[0].get("modalidadeNome") if d else "?"
        print(f"modalidade {cod} ({nome}): totalRegistros={j.get('totalRegistros')}, paginas={j.get('totalPaginas')}")
        if d and exemplo is None:
            exemplo = d[0]
    if exemplo:
        print("\nchaves de um registro:", sorted(exemplo))
        for k in ("valorTotalEstimado", "valorTotalHomologado", "srp", "amparoLegal", "orgaoEntidade", "unidadeOrgao",
                  "situacaoCompraNome", "dataPublicacaoPncp"):
            v = exemplo.get(k)
            print(f"  {k}: {type(v).__name__}", sorted(v) if isinstance(v, dict) else "")
    j = pegar(c, f"{API}/contratos", {"dataInicial": ini, "dataFinal": fim, "pagina": 1, "tamanhoPagina": 500})
    if j:
        print(f"\ncontratos no período: totalRegistros={j.get('totalRegistros')}, paginas={j.get('totalPaginas')}")
        print("chaves de um contrato:", sorted(j["data"][0]))
