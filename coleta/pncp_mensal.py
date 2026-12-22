"""Agregados mensais do PNCP para a página "Dados reais", rodando no GitHub Actions.

A API de consulta do PNCP limita o ritmo: com várias conexões ao mesmo tempo ela deixa de responder, e com um
pedido de cada vez, com pausa, responde normalmente (teste de dezembro de 2026: 42 de 42). Por isso aqui tudo é
sequencial e lento; a execução leva perto de uma hora.

Grava dados/pncp_agregado.json, no mesmo formato de coleta/pncp_navegador.js (a versão para rodar num navegador):
  - contagens: total de contratações por modalidade e mês, desde janeiro de 2025 (exato, campo totalRegistros);
  - por_modalidade: nos três últimos meses completos, número exato e valor estimado; nas modalidades grandes o
    valor sai de uma amostra de páginas sorteadas (média × total), e o tamanho da amostra fica registrado;
  - faixas_dispensa: dispensas por valor (art. 75, I e II) em faixas de 10% do limite, na amostra.

Só agregados: nenhum registro individual é gravado nem impresso.

    uv run python -m coleta.pncp_mensal                 # meses automáticos
    uv run python -m coleta.pncp_mensal 2026-09 2026-11 # primeiro e último mês detalhado
"""

import calendar
import json
import random
import re
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "dados" / "pncp_agregado.json"
API = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao"
INICIO_CONTAGENS = "2025-01"
LIMITES = {2025: {"I": 125451.15, "II": 62725.59}, 2026: {"I": 130984.20, "II": 65492.11}}
ART75 = re.compile(r"Art\.?\s*75,?\s*(?:inciso\s*)?(I{1,2})(?![IVX])", re.IGNORECASE)
PAUSA = 1.2
PAGINAS_AMOSTRA = 20
NOMES = {1: "Leilão - Eletrônico", 2: "Diálogo Competitivo", 3: "Concurso", 4: "Concorrência - Eletrônica",
         5: "Concorrência - Presencial", 6: "Pregão - Eletrônico", 7: "Pregão - Presencial", 8: "Dispensa",
         9: "Inexigibilidade", 10: "Manifestação de Interesse", 11: "Pré-qualificação", 12: "Credenciamento",
         13: "Leilão - Presencial", 14: "Inaplicabilidade da Licitação"}


class Indisponivel(Exception):
    pass


def periodo(mes: str) -> tuple[str, str]:
    a, m = map(int, mes.split("-"))
    return f"{a}{m:02d}01", f"{a}{m:02d}{calendar.monthrange(a, m)[1]}"


def meses_entre(ini: str, fim: str) -> list[str]:
    a, m = map(int, ini.split("-"))
    fa, fm = map(int, fim.split("-"))
    out = []
    while (a, m) <= (fa, fm):
        out.append(f"{a}-{m:02d}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def mes_anterior(d: date, n: int = 1) -> str:
    a, m = d.year, d.month
    for _ in range(n):
        a, m = (a - 1, 12) if m == 1 else (a, m - 1)
    return f"{a}-{m:02d}"


def limite(mes: str, inciso: str) -> float:
    return LIMITES.get(int(mes[:4]), LIMITES[max(LIMITES)])[inciso]


def faixa(valor: float, lim: float) -> int:
    return min(10, int(valor / lim * 10))


def pegar(cliente: httpx.Client, params: dict) -> dict | None:
    """Um pedido, com pausa antes; None quando não há dados (204). Insiste com espera crescente."""
    for t in range(8):
        time.sleep(PAUSA)
        try:
            r = cliente.get(API, params=params)
            if r.status_code == 204:
                return None
            if r.status_code == 200:
                return r.json()
            espera = 30 * (t + 1) if r.status_code == 429 else 5 * (t + 1)
            print(f"  HTTP {r.status_code}; nova tentativa em {espera}s", flush=True)
        except (httpx.HTTPError, ValueError) as e:
            espera = 5 * (t + 1)
            print(f"  {type(e).__name__}; nova tentativa em {espera}s", flush=True)
        time.sleep(espera)
    raise Indisponivel(str(params))


def processar(lista: list[dict], cod: int, mes: str, vistos: set, r: dict, faixas: list[int]) -> float:
    """Soma o valor estimado dos registros ainda não vistos e, na dispensa, conta amparo legal e faixa de valor."""
    soma = 0.0
    for x in lista:
        chave = x.get("numeroControlePNCP")
        if chave in vistos:
            continue
        vistos.add(chave)
        v = float(x.get("valorTotalEstimado") or 0)
        soma += v
        if cod != 8:
            continue
        nome = (x.get("amparoLegal") or {}).get("nome") or ""
        r["amparos_dispensa"][nome] = r["amparos_dispensa"].get(nome, 0) + 1
        m = ART75.search(nome)
        if not m or v <= 0:
            r["dispensa_sem_inciso"] += 1
            continue
        faixas[faixa(v, limite(mes, m.group(1).upper()))] += 1
    return soma


def agregar(meses_detalhe: list[str]) -> dict:
    r = {"gerado": datetime.now(UTC).isoformat(timespec="seconds"), "metodo": "coleta/pncp_mensal.py",
         "contagens": [], "por_modalidade": [], "faixas_dispensa": [], "dispensa_sem_inciso": 0,
         "amparos_dispensa": {}, "cobertura": []}
    faixas = [0] * 11
    with httpx.Client(timeout=httpx.Timeout(15, read=90),
                      headers={"User-Agent": "comparador-brasil-portugal/0.1 (dados abertos)"}) as c:
        for mes in meses_entre(INICIO_CONTAGENS, meses_detalhe[-1]):
            d0, d1 = periodo(mes)
            for cod, nome_mod in NOMES.items():
                try:
                    j = pegar(c, {"dataInicial": d0, "dataFinal": d1, "codigoModalidadeContratacao": cod,
                                  "pagina": 1, "tamanhoPagina": 10})
                    total = (j or {}).get("totalRegistros", 0)
                except Indisponivel:
                    total = None
                r["contagens"].append({"mes": mes, "modalidade": cod, "nome": nome_mod, "total": total})
            print(f"contagens {mes}: {sum(x['total'] or 0 for x in r['contagens'] if x['mes'] == mes)}", flush=True)

        for mes in meses_detalhe:
            d0, d1 = periodo(mes)
            falhas = 0
            for cod, nome_mod in NOMES.items():
                base = {"dataInicial": d0, "dataFinal": d1, "codigoModalidadeContratacao": cod, "tamanhoPagina": 50}
                try:
                    primeira = pegar(c, {**base, "pagina": 1})
                except Indisponivel:
                    falhas += 1
                    continue
                if not primeira:
                    continue
                total, n_pag = primeira.get("totalRegistros", 0), primeira.get("totalPaginas", 1)
                paginas = list(range(2, n_pag + 1))
                if n_pag > PAGINAS_AMOSTRA:
                    paginas = sorted(random.Random(cod * 1000 + int(mes.replace("-", ""))).sample(
                        paginas, PAGINAS_AMOSTRA - 1))
                vistos: set[str] = set()
                soma = 0.0

                soma += processar(primeira.get("data", []), cod, mes, vistos, r, faixas)
                for p in paginas:
                    try:
                        j = pegar(c, {**base, "pagina": p})
                    except Indisponivel:
                        falhas += 1
                        continue
                    if j:
                        soma += processar(j.get("data", []), cod, mes, vistos, r, faixas)
                amostra = len(vistos)
                r["por_modalidade"].append({"mes": mes, "modalidade": cod, "nome": nome_mod, "n": total,
                                            "amostra": amostra, "exato": amostra >= total,
                                            "valor": round(soma / amostra * total) if amostra else 0})
                print(f"{mes} modalidade {cod}: {total} contratações, amostra {amostra}", flush=True)
            r["cobertura"].append({"mes": mes, "paginas_falhas": falhas})
    r["faixas_dispensa"] = [{"faixa": i, "n": n} for i, n in enumerate(faixas)]
    return r


def main() -> None:
    if len(sys.argv) == 3:
        meses = meses_entre(sys.argv[1], sys.argv[2])
    else:
        hoje = datetime.now(UTC).date()
        meses = [mes_anterior(hoje, 3), mes_anterior(hoje, 2), mes_anterior(hoje, 1)]
    resultado = agregar(meses)
    faltando = sum(1 for x in resultado["contagens"] if x["total"] is None)
    falhas = sum(c["paginas_falhas"] for c in resultado["cobertura"])
    print(f"contagens sem resposta: {faltando}; páginas com falha: {falhas}")
    if faltando > 10 or falhas > 20:
        sys.exit("PNCP respondeu mal demais; o arquivo anterior fica como está")
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=1))
    print(f"gravado {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
