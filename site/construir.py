"""Monta o site estático em _site/: simulador, regras e as páginas do comparativo.

    uv run python site/construir.py

As páginas do comparativo vêm de docs/comparativo/*.md. Links para outros arquivos do repositório viram links do
GitHub; links entre temas viram links entre páginas.
"""

import html
import re
import shutil
from pathlib import Path

import markdown
from markdown.extensions.toc import slugify_unicode

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
SAIDA = RAIZ / "_site"
GITHUB = "https://github.com/gustavoaguiar-cmd/comparador-brasil-portugal/blob/main"

MODELO = """<!DOCTYPE html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo} · Comparador Brasil × Portugal</title>
<link rel="stylesheet" href="../estilo.css">
</head>
<body>
<header class="topo"><div class="largura">
  <a class="marca" href="../">Comparador <span>Brasil × Portugal</span></a>
  <nav><a href="../#simulador">Simulador</a><a href="../#comparativo">Comparativo</a><a href="{fonte}">Texto no GitHub</a></nav>
</div></header>
<main class="texto">
<a class="voltar" href="../#comparativo">← Todos os temas</a>
{corpo}
</main>
<footer class="rodape"><div class="largura"><span>Comparador Brasil × Portugal · rascunho para revisão jurídica</span>
<a href="https://github.com/gustavoaguiar-cmd/comparador-brasil-portugal">GitHub</a></div></footer>
</body>
</html>
"""


def ajustar_links(texto: str, origem: Path) -> str:
    def troca(m: re.Match) -> str:
        rotulo, alvo = m.group(1), m.group(2)
        if alvo.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        caminho, _, ancora = alvo.partition("#")
        destino = (origem.parent / caminho).resolve()
        if destino.parent == origem.parent and destino.suffix == ".md" and destino.name != "README.md":
            novo = destino.with_suffix(".html").name + (f"#{slugify_unicode(ancora, '-')}" if ancora else "")
        elif destino.name == "README.md" and destino.parent == origem.parent:
            novo = "../#comparativo"
        else:
            novo = f"{GITHUB}/{destino.relative_to(RAIZ).as_posix()}" + (f"#{ancora}" if ancora else "")
        return f"[{rotulo}]({novo})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", troca, texto)


def pagina(md: Path) -> str:
    texto = ajustar_links(md.read_text(encoding="utf-8"), md)
    titulo = re.search(r"^# (.+)$", texto, re.MULTILINE).group(1)
    corpo = markdown.markdown(
        texto,
        extensions=["tables", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": slugify_unicode}},
    )
    corpo = corpo.replace("<table>", '<div class="tabela"><table>').replace("</table>", "</table></div>")
    fonte = f"{GITHUB}/{md.relative_to(RAIZ).as_posix()}"
    return MODELO.format(titulo=html.escape(titulo), corpo=corpo, fonte=fonte)


def main() -> None:
    shutil.rmtree(SAIDA, ignore_errors=True)
    (SAIDA / "comparativo").mkdir(parents=True)
    for nome in ("index.html", "estilo.css", "app.js", "simulador.js", "dados.html", "dados.js"):
        shutil.copy(SITE / nome, SAIDA / nome)
    dados = RAIZ / "dados" / "brasil_portugal.json"
    if dados.exists():
        shutil.copy(dados, SAIDA / "brasil_portugal.json")
    shutil.copy(RAIZ / "regras" / "regras.json", SAIDA / "regras.json")
    (SAIDA / ".nojekyll").write_text("")
    for md in sorted((RAIZ / "docs" / "comparativo").glob("*.md")):
        if md.name == "README.md":
            continue
        (SAIDA / "comparativo" / f"{md.stem}.html").write_text(pagina(md), encoding="utf-8")
        print("página:", md.stem)


if __name__ == "__main__":
    main()
