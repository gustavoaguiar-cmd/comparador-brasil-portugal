"""Gera o PDF de estudo com todo o comparativo (usa o Chrome sem janela).

    uv run python site/pdf.py [saida.pdf]
"""

import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import markdown
from markdown.extensions.toc import slugify_unicode

RAIZ = Path(__file__).resolve().parent.parent
ORDEM = [
    "ambito-principios-planejamento",
    "procedimentos-e-valores",
    "prazos-julgamento-habilitacao",
    "recursos-execucao-controle",
    "protecao-de-dados",
]

ESTILO = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font: 10.5pt/1.45 "Source Sans 3", "DejaVu Sans", Arial, sans-serif; color: #1c2230; }
h1, h2, h3 { font-family: Georgia, "DejaVu Serif", serif; font-weight: 600; break-after: avoid; }
.capa { height: 250mm; display: flex; flex-direction: column; justify-content: center; break-after: page; }
.capa h1 { font-size: 30pt; line-height: 1.1; margin: 0 0 10mm; }
.capa p { font-size: 12pt; color: #5b6272; max-width: 140mm; }
.capa .autor { margin-top: 20mm; color: #1c2230; }
.tema { break-before: page; }
.tema h1 { font-size: 19pt; border-bottom: 3px solid #1c2230; padding-bottom: 3mm; }
h2 { font-size: 13.5pt; margin-top: 8mm; color: #1f5c99; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0 4mm; font-size: 9pt; }
th, td { border: 1px solid #d5d0c4; padding: 2mm 2.4mm; vertical-align: top; text-align: left; }
th { background: #f0ede6; }
tr { break-inside: avoid; }
blockquote { margin: 3mm 0; padding: 2mm 4mm; background: #fff7e6; border-left: 3px solid #d39b2a; }
.indice li { margin: 1.5mm 0; font-size: 12pt; }
.guia { break-before: page; }
.guia li { margin: 1.5mm 0; }
a { color: inherit; text-decoration: none; }
"""

GUIA = """
<section class="guia">
<h1>Como usar este material</h1>
<ul>
<li>Cada tema compara o texto das leis com o artigo de cada lado. Leia a coluna do país que conhece e depois a do outro.</li>
<li>O parágrafo <strong>Diferença prática</strong> ao fim de cada bloco é o resumo para entrevista: uma frase sobre o que muda.</li>
<li>Os <strong>Pontos para a revisão</strong> no fim de cada tema são o roteiro de estudo: o que ainda falta conferir.</li>
<li>Valores de Portugal são estimados, sem IVA. Valores do Brasil são os de 2026 (Decreto 12.807/2025).</li>
<li>Para o CIPP/E e o CIPM, concentre-se no tema de proteção de dados, itens 2, 3, 5 e 7.</li>
</ul>
<h2>Números para memorizar</h2>
<table>
<tr><th></th><th>Portugal</th><th>Brasil</th></tr>
<tr><td>Contratação direta por valor, obras</td><td>Ajuste direto abaixo de 150 000 €; consulta prévia abaixo de 1 000 000 €</td><td>Dispensa abaixo de R$ 130.984,20</td></tr>
<tr><td>Contratação direta por valor, bens e serviços</td><td>Ajuste direto abaixo de 75 000 €; consulta prévia abaixo de 130 000 €</td><td>Dispensa abaixo de R$ 65.492,11</td></tr>
<tr><td>Compra mínima</td><td>Ajuste direto simplificado até 5 000 € (bens) e 10 000 € (obras)</td><td>Contrato verbal até R$ 13.098,41</td></tr>
<tr><td>Limiares europeus 2026–2027</td><td>Obras 5 404 000 €; bens e serviços 140 000 € (Estado) ou 216 000 €</td><td>—</td></tr>
<tr><td>Prazo mínimo de propostas</td><td>6 dias corridos (bens e serviços) e 14 (obras) sem anúncio europeu; 30 com anúncio</td><td>8 a 60 dias úteis, conforme objeto e critério</td></tr>
<tr><td>Tribunal de contas</td><td>Visto prévio a partir de 7 500 000 €; comunicação acima de 950 000 €</td><td>Sem visto prévio; cautelar com decisão em 25 dias úteis</td></tr>
<tr><td>Alteração do contrato</td><td>Até 50% (complementares ou imprevistos); pequenas: abaixo de 10% (15% em obras) e do limiar europeu</td><td>Unilateral até 25% (50% em reforma)</td></tr>
<tr><td>Multas contratuais</td><td>Até 20% do preço (30% se não resolver)</td><td>De 0,5% a 30%</td></tr>
<tr><td>Proteção de dados: multa máxima</td><td>20 M€ ou 4% do volume de negócios mundial</td><td>2% do faturamento no Brasil, até R$ 50 milhões por infração</td></tr>
<tr><td>Incidente de segurança</td><td>72 horas para a CNPD</td><td>Prazo definido pela ANPD</td></tr>
</table>
</section>
"""


def html_tema(nome: str) -> str:
    md = (RAIZ / "docs" / "comparativo" / f"{nome}.md").read_text(encoding="utf-8")
    corpo = markdown.markdown(md, extensions=["tables", "toc", "sane_lists"],
                              extension_configs={"toc": {"slugify": slugify_unicode}})
    return f'<section class="tema">{corpo}</section>'


def main() -> None:
    saida = Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "_site" / "comparativo-brasil-portugal.pdf").resolve()
    titulos = []
    for nome in ORDEM:
        primeira = (RAIZ / "docs" / "comparativo" / f"{nome}.md").read_text(encoding="utf-8").splitlines()[0]
        titulos.append(primeira.lstrip("# "))
    indice = "".join(f"<li>{t}</li>" for t in titulos)
    pagina = f"""<!DOCTYPE html><html lang="pt"><head><meta charset="utf-8"><style>{ESTILO}</style></head><body>
<section class="capa">
<h1>Contratação pública e proteção de dados<br>Brasil × Portugal</h1>
<p>Lei 14.133/2021 e Código dos Contratos Públicos (revisto pelo Decreto-Lei 177/2026); Constituição, Lei 8.443/1992 e
Lei 71/2026 (Tribunal de Contas); LGPD, RGPD e Lei 58/2019. Comparativo artigo a artigo.</p>
<ol class="indice">{indice}</ol>
<p class="autor">Gustavo de Antonio Aguiar · versão de {date.today().strftime('%d/%m/%Y')} · rascunho para revisão<br>
github.com/gustavoaguiar-cmd/comparador-brasil-portugal</p>
</section>
{GUIA}
{''.join(html_tema(n) for n in ORDEM)}
</body></html>"""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("Chrome não encontrado")
    with tempfile.TemporaryDirectory() as tmp:
        arq = Path(tmp) / "comparativo.html"
        arq.write_text(pagina, encoding="utf-8")
        saida.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={saida}", arq.as_uri()], check=True, capture_output=True)
    print(saida)


if __name__ == "__main__":
    main()
