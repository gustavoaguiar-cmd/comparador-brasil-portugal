"""Coleta do PNCP (API de consulta), para a comparação com o portal BASE.

    uv run python -m coleta.pncp contagens 2025-01 2026-11   # total de contratações por modalidade e mês
    uv run python -m coleta.pncp registros 2026-11           # todas as contratações publicadas no mês

As contagens usam só o campo totalRegistros (uma consulta por modalidade e mês). Os registros completos de um mês
ficam em dados/pncp/contratacoes_AAAA-MM.parquet, com as colunas necessárias para os indicadores.
"""

import calendar
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import polars as pl

API = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao"
RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados" / "pncp"
MODALIDADES = range(1, 15)
CABECALHOS = {"User-Agent": "comparador-brasil-portugal/0.1 (projeto aberto de dados)"}


def periodo(mes: str) -> tuple[str, str]:
    ano, m = (int(x) for x in mes.split("-"))
    return f"{ano}{m:02d}01", f"{ano}{m:02d}{calendar.monthrange(ano, m)[1]:02d}"


def meses(ini: str, fim: str) -> list[str]:
    a, m = (int(x) for x in ini.split("-"))
    fa, fm = (int(x) for x in fim.split("-"))
    out = []
    while (a, m) <= (fa, fm):
        out.append(f"{a}-{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def pegar(cliente: httpx.Client, params: dict) -> dict | None:
    for tentativa in range(8):
        try:
            r = cliente.get(API, params=params)
            if r.status_code == 204:
                return None
            if r.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError("temporário", request=r.request, response=r)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError:
            time.sleep(min(60, 5 * 2**tentativa))
    raise RuntimeError(f"PNCP não respondeu: {params}")


def contagens(ini: str, fim: str) -> None:
    linhas = []
    with httpx.Client(timeout=60, headers=CABECALHOS) as c:
        for mes in meses(ini, fim):
            d0, d1 = periodo(mes)
            for cod in MODALIDADES:
                j = pegar(c, {"dataInicial": d0, "dataFinal": d1, "codigoModalidadeContratacao": cod,
                              "pagina": 1, "tamanhoPagina": 10})
                total = j.get("totalRegistros", 0) if j else 0
                nome = (j["data"][0].get("modalidadeNome") if j and j.get("data") else None)
                linhas.append({"mes": mes, "modalidade": cod, "nome": nome, "total": total})
            print(mes, sum(x["total"] for x in linhas if x["mes"] == mes))
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / "contagens.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=0))


def _linha(r: dict) -> dict:
    amparo = r.get("amparoLegal") or {}
    orgao = r.get("orgaoEntidade") or {}
    unidade = r.get("unidadeOrgao") or {}
    return {
        "id": r.get("numeroControlePNCP"),
        "modalidade": r.get("modalidadeId"),
        "modalidade_nome": r.get("modalidadeNome"),
        "amparo_codigo": amparo.get("codigo"),
        "amparo": amparo.get("nome"),
        "valor_estimado": r.get("valorTotalEstimado"),
        "valor_homologado": r.get("valorTotalHomologado"),
        "srp": r.get("srp"),
        "situacao": r.get("situacaoCompraNome"),
        "data": (r.get("dataPublicacaoPncp") or "")[:10],
        "esfera": orgao.get("esferaId"),
        "uf": unidade.get("ufSigla"),
    }


def registros(mes: str) -> None:
    d0, d1 = periodo(mes)
    linhas: list[dict] = []
    with httpx.Client(timeout=90, headers=CABECALHOS) as c:
        for cod in MODALIDADES:
            base = {"dataInicial": d0, "dataFinal": d1, "codigoModalidadeContratacao": cod, "tamanhoPagina": 50}
            primeira = pegar(c, {**base, "pagina": 1})
            if not primeira:
                continue
            total_paginas = primeira.get("totalPaginas", 1)
            linhas += [_linha(r) for r in primeira["data"]]

            def pagina(p: int, base=base) -> list[dict]:
                j = pegar(c, {**base, "pagina": p})
                return [_linha(r) for r in j["data"]] if j else []

            with ThreadPoolExecutor(max_workers=4) as ex:
                for lote in ex.map(pagina, range(2, total_paginas + 1)):
                    linhas += lote
            print(f"{mes} modalidade {cod}: {total_paginas} páginas, {len(linhas)} registros acumulados")
    SAIDA.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame(linhas, infer_schema_length=None).unique(subset=["id"])
    df.write_parquet(SAIDA / f"contratacoes_{mes}.parquet")
    print(f"{mes}: {df.height} contratações")


if __name__ == "__main__":
    modo, *args = sys.argv[1:]
    if modo == "contagens":
        contagens(*args)
    elif modo == "registros":
        for m in args:
            registros(m)
    else:
        raise SystemExit(__doc__)
