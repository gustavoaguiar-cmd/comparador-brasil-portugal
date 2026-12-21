"""Indicadores comparáveis Brasil (PNCP) × Portugal (portal BASE), gravados em dados/brasil_portugal.json.

    uv run python -m analise.brasil_portugal

Entradas: dados/pncp/contagens.json e dados/pncp/contratacoes_AAAA-MM.parquet (coleta/pncp.py) e a base de
comparação publicada pelo verificador de contratação pública (portal BASE, Portugal).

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
    contagens = pl.DataFrame(json.loads((PNCP / "contagens.json").read_text()))
    arquivos = sorted(PNCP.glob("contratacoes_*.parquet"))
    br = pl.concat([pl.read_parquet(a) for a in arquivos], how="vertical_relaxed").with_columns(
        mes=pl.col("data").str.slice(0, 7),
        familia=pl.col("modalidade").replace_strict(FAMILIA_BR, default="outros"),
    )
    meses_br = sorted(br["mes"].unique().to_list())
    base = carregar_base()
    pt = pl.DataFrame(base["por_tipo"]).with_columns(
        familia=pl.col("procedimento").map_elements(familia_pt, return_dtype=pl.Utf8))
    meses = [m for m in meses_br if m in set(pt["mes"].to_list())]

    def composicao_br():
        x = br.filter(pl.col("mes").is_in(meses) & (pl.col("familia") != "venda"))
        return x.group_by("familia").agg(n=pl.len(), valor=pl.col("valor_estimado").sum()).sort("familia").to_dicts()

    def composicao_pt():
        x = pt.filter(pl.col("mes").is_in(meses))
        return x.group_by("familia").agg(n=pl.col("n").sum(), valor=pl.col("valor").sum()).sort("familia").to_dicts()

    def modalidades_br():
        x = br.filter(pl.col("mes").is_in(meses))
        return x.group_by(["modalidade", "modalidade_nome"]).agg(n=pl.len(), valor=pl.col("valor_estimado").sum()) \
            .sort("n", descending=True).to_dicts()

    def procedimentos_pt():
        x = pt.filter(pl.col("mes").is_in(meses))
        return x.group_by("procedimento").agg(n=pl.col("n").sum(), valor=pl.col("valor").sum()) \
            .sort("n", descending=True).to_dicts()

    # Distribuição da dispensa por valor em relação ao limite (faixas de 10%).
    disp = br.filter(pl.col("mes").is_in(meses) & (pl.col("modalidade") == 8)).with_columns(
        inciso=pl.col("amparo").map_elements(inciso_dispensa, return_dtype=pl.Utf8),
        ano=pl.col("mes").str.slice(0, 4).cast(pl.Int32),
    ).filter(pl.col("inciso").is_not_null() & (pl.col("valor_estimado") > 0))
    disp = disp.with_columns(
        limite=pl.struct("ano", "inciso").map_elements(
            lambda s: LIMITES_DISPENSA.get(s["ano"], LIMITES_DISPENSA[2026])[s["inciso"]], return_dtype=pl.Float64),
    ).with_columns(faixa=(pl.col("valor_estimado") / pl.col("limite") * 10).floor().clip(0, 10).cast(pl.Int8))
    faixas_br = disp.group_by("faixa").agg(n=pl.len()).sort("faixa").to_dicts()
    faixas_pt = pl.DataFrame(base["faixas_ajuste_direto"]).filter(pl.col("mes").is_in(meses)).group_by("faixa") \
        .agg(n=pl.col("n").sum()).sort("faixa").to_dicts()

    serie_br = contagens.with_columns(familia=pl.col("modalidade").replace_strict(FAMILIA_BR, default="outros")) \
        .group_by(["mes", "familia"]).agg(n=pl.col("total").sum()).sort(["mes", "familia"]).to_dicts()
    serie_pt = pt.group_by(["mes", "familia"]).agg(n=pl.col("n").sum()).sort(["mes", "familia"]).filter(
        pl.col("mes") >= min(contagens["mes"])).to_dicts()

    cobertura = [json.loads(a.read_text()) for a in sorted(PNCP.glob("cobertura_*.json"))]
    SAIDA.write_text(json.dumps({
        "gerado": datetime.now(UTC).isoformat(timespec="minutes"),
        "meses": meses,
        "cobertura_pncp": [c for c in cobertura if c["mes"] in meses],
        "composicao": {"brasil": composicao_br(), "portugal": composicao_pt()},
        "detalhe": {"brasil": modalidades_br(), "portugal": procedimentos_pt()},
        "faixas": {"brasil": faixas_br, "portugal": faixas_pt,
                   "brasil_total": disp.height, "brasil_sem_inciso": int(
                       br.filter(pl.col("mes").is_in(meses) & (pl.col("modalidade") == 8)).height - disp.height)},
        "serie": {"brasil": serie_br, "portugal": serie_pt},
    }, ensure_ascii=False, indent=1, default=float))
    print(f"meses comparados: {meses}")
    print(json.dumps({"composicao_br": composicao_br(), "composicao_pt": composicao_pt(),
                      "faixas_br": faixas_br, "faixas_pt": faixas_pt}, ensure_ascii=False, default=float)[:3000])
    print("amparos mais comuns na dispensa:",
          br.filter(pl.col("modalidade") == 8)["amparo"].value_counts(sort=True).head(8).to_dicts())


if __name__ == "__main__":
    main()
