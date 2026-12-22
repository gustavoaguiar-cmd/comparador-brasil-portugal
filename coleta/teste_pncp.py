"""Teste: a API de consulta do PNCP responde às máquinas do GitHub quando consultada devagar?

Um pedido de cada vez, com pausa, e só imprime status e tempo (nada dos registros).
"""

import sys
import time

import httpx

API = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao"
PAUSA = float(sys.argv[1]) if len(sys.argv) > 1 else 1.2
ok = falhas = 0
with httpx.Client(timeout=httpx.Timeout(10, read=60), headers={"User-Agent": "comparador-brasil-portugal/0.1"}) as c:
    for mes, fim in [("202609", "30"), ("202610", "31"), ("202611", "30")]:
        for cod in range(1, 15):
            t0 = time.monotonic()
            try:
                r = c.get(API, params={"dataInicial": f"{mes}01", "dataFinal": f"{mes}{fim}",
                                       "codigoModalidadeContratacao": cod, "pagina": 1, "tamanhoPagina": 50})
                estado = r.status_code
                ok += estado in (200, 204)
                falhas += estado not in (200, 204)
            except httpx.HTTPError as e:
                estado = type(e).__name__
                falhas += 1
            print(f"{mes} modalidade {cod:2}: {estado} em {time.monotonic() - t0:.1f}s", flush=True)
            time.sleep(PAUSA)
print(f"respostas boas: {ok}; falhas: {falhas}")
sys.exit(0 if ok and not falhas else 1)
