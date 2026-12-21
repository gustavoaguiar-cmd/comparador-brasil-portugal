"""Coleta do PNCP (API de consulta), para a comparação com o portal BASE.

    uv run python -m coleta.pncp contagens 2025-01 2026-11   # total de contratações por modalidade e mês
    uv run python -m coleta.pncp registros 2026-11           # todas as contratações publicadas no mês
    uv run python -m coleta.pncp agregar                     # dados/pncp_agregado.json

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


class Indisponivel(Exception):
    pass


def pegar(cliente: httpx.Client, params: dict, tentativas: int = 8) -> dict | None:
    ultimo = ""
    for tentativa in range(tentativas):
        try:
            r = cliente.get(API, params=params)
            if r.status_code == 204:
                return None
            if r.status_code < 400:
                return r.json()
            ultimo = f"HTTP {r.status_code}: {r.text[:200]}"
            if r.status_code not in (408, 429, 500, 502, 503, 504):
                raise Indisponivel(ultimo)
        except (httpx.HTTPError, ValueError) as erro:
            ultimo = f"{type(erro).__name__}: {erro}"
        print(f"    tentativa {tentativa + 1}: {ultimo}", flush=True)
        time.sleep(min(90, 5 * 2**tentativa))
    raise Indisponivel(f"{ultimo} {params}")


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
            print(mes, sum(x["total"] for x in linhas if x["mes"] == mes), flush=True)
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
    faltando: dict[int, int] = {}
    esperados: dict[int, int] = {}
    with httpx.Client(timeout=90, headers=CABECALHOS) as c:
        for cod in MODALIDADES:
            base = {"dataInicial": d0, "dataFinal": d1, "codigoModalidadeContratacao": cod, "tamanhoPagina": 50}
            primeira = pegar(c, {**base, "pagina": 1})
            if not primeira:
                continue
            total_paginas = primeira.get("totalPaginas", 1)
            linhas += [_linha(r) for r in primeira["data"]]

            def pagina(p: int, base=base) -> list[dict] | None:
                try:
                    j = pegar(c, {**base, "pagina": p}, tentativas=6)
                except Indisponivel:
                    return None
                return [_linha(r) for r in j["data"]] if j else []

            with ThreadPoolExecutor(max_workers=2) as ex:
                for lote in ex.map(pagina, range(2, total_paginas + 1)):
                    if lote is None:
                        faltando[cod] = faltando.get(cod, 0) + 1
                    else:
                        linhas += lote
            esperados[cod] = primeira.get("totalRegistros", 0)
            print(f"{mes} modalidade {cod}: {total_paginas} páginas, {len(linhas)} registros acumulados", flush=True)
    SAIDA.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame(linhas, infer_schema_length=None).unique(subset=["id"])
    df.write_parquet(SAIDA / f"contratacoes_{mes}.parquet")
    total = sum(esperados.values())
    (SAIDA / f"cobertura_{mes}.json").write_text(json.dumps(
        {"mes": mes, "esperados": total, "obtidos": df.height, "paginas_faltando": faltando}))
    print(f"{mes}: {df.height} de {total} contratações ({df.height / max(total, 1):.1%}); páginas faltando: {faltando}")


def agregar() -> None:
    """Mesma estrutura de coleta/pncp_navegador.js, a partir dos ficheiros baixados por este coletor."""
    from analise.brasil_portugal import LIMITES_DISPENSA, inciso_dispensa

    df = pl.concat([pl.read_parquet(a) for a in sorted(SAIDA.glob("contratacoes_*.parquet"))], how="vertical_relaxed")
    df = df.with_columns(mes=pl.col("data").str.slice(0, 7))
    por_mod = df.group_by(["mes", "modalidade"]).agg(
        nome=pl.col("modalidade_nome").first(), n=pl.len(), valor=pl.col("valor_estimado").fill_null(0).sum().round())
    faixas = [0] * 11
    sem = 0
    for r in df.filter(pl.col("modalidade") == 8).iter_rows(named=True):
        inc, v = inciso_dispensa(r["amparo"]), r["valor_estimado"] or 0
        if not inc or v <= 0:
            sem += 1
            continue
        lim = LIMITES_DISPENSA.get(int(r["mes"][:4]), LIMITES_DISPENSA[2026])[inc]
        faixas[min(10, int(v / lim * 10))] += 1
    cobertura = [json.loads(a.read_text()) for a in sorted(SAIDA.glob("cobertura_*.json"))]
    (RAIZ / "dados" / "pncp_agregado.json").write_text(json.dumps({
        "gerado": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "contagens": json.loads((SAIDA / "contagens.json").read_text()),
        "por_modalidade": por_mod.to_dicts(),
        "faixas_dispensa": [{"faixa": i, "n": n} for i, n in enumerate(faixas)],
        "dispensa_sem_inciso": sem,
        "cobertura": cobertura,
    }, ensure_ascii=False))


if __name__ == "__main__":
    modo, *args = sys.argv[1:]
    if modo == "contagens":
        contagens(*args)
    elif modo == "registros":
        for m in args:
            registros(m)
    elif modo == "agregar":
        agregar()
    else:
        raise SystemExit(__doc__)
