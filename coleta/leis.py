"""Baixa os textos oficiais das leis e testa o acesso aos portais de dados.

Cada fonte de fontes.toml é baixada para fontes/<pais>/<id>.<ext>. O resultado de cada
tentativa (endereço, código HTTP, tamanho, SHA-256 e data) vai para fontes/manifesto.json,
para que se saiba exatamente qual versão foi usada no comparativo.

Uma fonte que falha não interrompe as outras: o manifesto registra a falha e, se já havia
uma versão baixada, ela continua valendo (com a falha anotada em "ultima_falha").

Como rodar:
    uv run python -m coleta.leis
"""

import hashlib
import json
import sys
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "fontes"
CABECALHOS = {
    "User-Agent": "comparador-brasil-portugal/0.1 (+https://github.com/gustavoaguiar-cmd/comparador-brasil-portugal)",
    "Accept-Language": "pt-PT,pt;q=0.9",
}


def extensao(tipo: str) -> str:
    if "pdf" in tipo:
        return "pdf"
    if "json" in tipo:
        return "json"
    if "xml" in tipo:
        return "xml"
    return "html"


def baixar(cliente: httpx.Client, fonte: dict) -> dict:
    registro = {"id": fonte["id"], "pais": fonte["pais"], "nome": fonte["nome"], "url": fonte["url"],
                "quando": datetime.now(UTC).isoformat(timespec="seconds")}
    cabecalhos = {}
    if "aceita" in fonte:
        cabecalhos["Accept"] = fonte["aceita"]
    if "idioma" in fonte:
        cabecalhos["Accept-Language"] = fonte["idioma"]
    for tentativa in range(3):
        try:
            r = cliente.get(fonte["url"], headers=cabecalhos)
            break
        except httpx.TransportError as erro:
            if tentativa == 2:
                return registro | {"ok": False, "erro": f"{type(erro).__name__}: {erro}"}
            time.sleep(10)
        except httpx.HTTPError as erro:
            return registro | {"ok": False, "erro": f"{type(erro).__name__}: {erro}"}
    registro |= {"status": r.status_code, "url_final": str(r.url), "tipo": r.headers.get("content-type", ""),
                 "bytes": len(r.content)}
    if r.status_code != 200 or not r.content:
        return registro | {"ok": False}
    espera_pdf = fonte["url"].lower().endswith(".pdf") or fonte.get("formato") == "pdf"
    if espera_pdf and not r.content.startswith(b"%PDF"):
        # Uma página de verificação ou de erro no lugar do documento não conta como baixada.
        return registro | {"ok": False, "erro": "esperava um PDF e veio outra coisa"}
    destino = FONTES / fonte["pais"] / f"{fonte['id']}.{extensao(registro['tipo'])}"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(r.content)
    return registro | {"ok": True, "arquivo": str(destino.relative_to(RAIZ)),
                       "sha256": hashlib.sha256(r.content).hexdigest()}


def main() -> None:
    fontes = tomllib.loads((RAIZ / "fontes.toml").read_text())["fonte"]
    manifesto = FONTES / "manifesto.json"
    anteriores = {r["id"]: r for r in json.loads(manifesto.read_text())} if manifesto.exists() else {}
    with httpx.Client(timeout=httpx.Timeout(30, read=120), follow_redirects=True, headers=CABECALHOS) as cliente:
        resultados = []
        for fonte in fontes:
            r = baixar(cliente, fonte)
            antes = anteriores.get(fonte["id"])
            if not r["ok"] and antes and antes.get("ok") and (RAIZ / antes["arquivo"]).exists():
                # A versão baixada antes continua valendo; a falha de hoje fica anotada.
                r = antes | {"ultima_falha": {k: r[k] for k in ("quando", "status", "erro") if k in r}}
            resultados.append(r)
    FONTES.mkdir(exist_ok=True)
    manifesto.write_text(json.dumps(resultados, ensure_ascii=False, indent=1) + "\n")
    print(f"{'id':32} {'status':>6} {'bytes':>10}  resultado")
    for r in resultados:
        print(f"{r['id']:32} {r.get('status', '-')!s:>6} {r.get('bytes', 0):>10}  "
              f"{'ok' if r['ok'] else 'FALHOU ' + r.get('erro', '')}"
              f"{'  (falhou hoje; mantida a versão anterior)' if 'ultima_falha' in r else ''}")
    falhas = sum(not r["ok"] for r in resultados)
    print(f"\n{len(resultados) - falhas} de {len(resultados)} fontes baixadas")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
