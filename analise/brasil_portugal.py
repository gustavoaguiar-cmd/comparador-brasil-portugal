"""Indicadores comparáveis Brasil (PNCP) × Portugal (portal BASE), gravados em dados/brasil_portugal.json.

    uv run python -m analise.brasil_portugal

Entradas: dados/pncp_agregado.json (agregados do PNCP, por coleta/pncp.py agregar ou coleta/pncp_navegador.js) e a
base de comparação publicada pelo verificador de contratação pública (portal BASE, Portugal).

Cuidados de leitura, repetidos na página:
- No PNCP a unidade é a contratação (o processo, que pode gerar vários contratos); no BASE é o contrato.
- O valor do PNCP é o estimado da contratação; o do BASE é o preço contratual.
- O PNCP ainda não recebe tudo de todos os municípios; o BASE é obrigatório para todas as entidades.
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx
import polars as pl

RAIZ = Path(__file__).resolve().parent.parent
PNCP = RAIZ / "dados" / "pncp"
SAIDA = RAIZ / "dados" / "brasil_portugal.json"
BASE_URL = "https://gustavoaguiar-cmd.github.io/verificador-contratacao-publica/dados/comparavel.json"

FAMILIA_BR = {
    2: "concorrencial", 3: "concorrencial", 4: "concorrencial", 5: "concorrencial", 6: "concorrencial",
    7: "concorrencial", 8: "direta", 9: "direta", 14: "direta", 10: "auxiliar", 11: "auxiliar", 12: "auxiliar",
    1: "venda", 13: "venda",
}
# Limites da dispensa por valor (Lei 14.133, art. 75, I e II), atualizados todo 1º de janeiro (art. 182).
LIMITES_DISPENSA = {
    2025: {"I": 125_451.15, "II": 62_725.59},   # Decreto 12.343/2024
    2026: {"I": 130_984.20, "II": 65_492.11},   # Decreto 12.807/2025
}
_ART75 = re.compile(r"Art\.?\s*75,?\s*(?:inciso\s*)?(I{1,2})(?![IVX])", re.IGNORECASE)


def familia_pt(procedimento: str) -> str:
    p = (procedimento or "").lower()
    if "acordo-quadro" in p:
        return "acordo_quadro"
    if "exclu" in p or "isenção" in p:
        return "fora"
    if "ajuste" in p or "consulta" in p:
        return "direta"
    return "concorrencial"


def inciso_dispensa(amparo: str | None) -> str | None:
    m = _ART75.search(amparo or "")
    return m.group(1).upper() if m else None


def carregar_base() -> dict:
    local = RAIZ / "dados" / "base_comparavel.json"
    if local.exists():
        return json.loads(local.read_text())
    r = httpx.get(BASE_URL, timeout=120, follow_redirects=True)
    r.raise_for_status()
    local.write_text(r.text)
    return r.json()


def main() -> None:
    agg = json.loads((RAIZ / "dados" / "pncp_agregado.json").read_text())
    contagens = pl.DataFrame(agg["contagens"])
    por_mod = pl.DataFrame(agg["por_modalidade"])
    if "amostra" not in por_mod.columns:
        por_mod = por_mod.with_columns(amostra=pl.col("n"))
    por_mod = por_mod.with_columns(
        familia=pl.col("modalidade").replace_strict(FAMILIA_BR, default="outros"))
    meses_br = sorted(por_mod["mes"].unique().to_list())
    base = carregar_base()
    pt = pl.DataFrame(base["por_tipo"]).with_columns(
        familia=pl.col("procedimento").map_elements(familia_pt, return_dtype=pl.Utf8))
    meses = [m for m in meses_br if m in set(pt["mes"].to_list())]

    br = por_mod.filter(pl.col("mes").is_in(meses))
    composicao_br = br.filter(pl.col("familia") != "venda").group_by("familia").agg(
        n=pl.col("n").sum(), valor=pl.col("valor").sum()).sort("familia").to_dicts()
    ptm = pt.filter(pl.col("mes").is_in(meses))
    composicao_pt = ptm.group_by("familia").agg(n=pl.col("n").sum(), valor=pl.col("valor").sum()).sort("familia").to_dicts()
    modalidades_br = br.group_by(["modalidade"]).agg(
        modalidade_nome=pl.col("nome").drop_nulls().first(), n=pl.col("n").sum(), valor=pl.col("valor").sum()
    ).sort("n", descending=True).to_dicts()
    procedimentos_pt = ptm.group_by("procedimento").agg(n=pl.col("n").sum(), valor=pl.col("valor").sum()) \
        .sort("n", descending=True).to_dicts()
    faixas_br = [f for f in agg["faixas_dispensa"] if f["n"]]
    faixas_pt = pl.DataFrame(base["faixas_ajuste_direto"]).filter(pl.col("mes").is_in(meses)).group_by("faixa") \
        .agg(n=pl.col("n").sum()).sort("faixa").to_dicts()
    serie_br = contagens.with_columns(familia=pl.col("modalidade").replace_strict(FAMILIA_BR, default="outros")) \
        .group_by(["mes", "familia"]).agg(n=pl.col("total").sum()).sort(["mes", "familia"]).to_dicts()
    serie_pt = pt.group_by(["mes", "familia"]).agg(n=pl.col("n").sum()).sort(["mes", "familia"]).filter(
        pl.col("mes") >= min(contagens["mes"])).to_dicts()

    resultado = {
        "gerado": datetime.now(UTC).isoformat(timespec="minutes"),
        "pncp_coletado": agg.get("gerado"),
        "meses": meses,
        "cobertura_pncp": [
            {"mes": m, "contratacoes": int(g["n"].sum()), "amostra": int(g["amostra"].fill_null(g["n"]).sum()),
             "paginas_falhas": next((c.get("paginas_falhas", 0) for c in agg.get("cobertura", []) if c["mes"] == m), 0)}
            for m in meses for g in [por_mod.filter(pl.col("mes") == m)]],
        "composicao": {"brasil": composicao_br, "portugal": composicao_pt},
        "detalhe": {"brasil": modalidades_br, "portugal": procedimentos_pt},
        "faixas": {"brasil": faixas_br, "portugal": faixas_pt,
                   "brasil_total": sum(f["n"] for f in agg["faixas_dispensa"]),
                   "brasil_sem_inciso": agg.get("dispensa_sem_inciso", 0)},
        "serie": {"brasil": serie_br, "portugal": serie_pt},
    }
    SAIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=float))
    print(f"meses comparados: {meses}")
    print(json.dumps({k: resultado[k] for k in ("composicao", "faixas", "cobertura_pncp")}, ensure_ascii=False,
                     default=float)[:4000])


if __name__ == "__main__":
    main()
