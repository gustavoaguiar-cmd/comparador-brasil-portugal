# Plano

## Etapa 1: o corpus

Baixar os textos consolidados de [fontes.md](fontes.md) para `fontes/`, cada um com a data da versão e o endereço de
origem, e convertê-los em texto dividido por artigo (um arquivo por lei, com número do artigo, epígrafe e texto). Assim
cada linha do comparativo pode citar o artigo exato.

A coleta roda no GitHub Actions (`coleta/leis.py`, toda segunda-feira). Fontes: `data.dre.pt` (Portugal),
`publications.europa.eu` (União Europeia), `camara.leg.br` (Brasil), `pncp.gov.br`, `base.gov.pt` e `dados.gov.pt`.

## Etapa 2: o comparativo (revisão jurídica do autor)

Os temas prontos ficam em [comparativo/](comparativo/README.md).

Uma tabela por tema, sempre com o artigo de cada lado e uma nota curta sobre a diferença prática.

**Contratação pública**

1. Âmbito: quem está sujeito (entidades adjudicantes × órgãos e entidades da Administração).
2. Princípios.
3. Planejamento: plano anual de contratações, estudo técnico preliminar, fundamentação da necessidade.
4. Procedimentos e modalidades: ajuste direto, consulta prévia, concurso público, concurso limitado, negociação,
   diálogo concorrencial, parceria para a inovação × pregão, concorrência, concurso, leilão, diálogo competitivo,
   contratação direta.
5. Limites de valor de cada procedimento e os limiares europeus.
6. Prazos mínimos de apresentação de propostas.
7. Critérios de adjudicação/julgamento.
8. Habilitação e impedimentos.
9. Preço anormalmente baixo × inexequibilidade.
10. Recursos e impugnações (contencioso pré-contratual × recursos administrativos).
11. Execução: gestor do contrato, modificação, reequilíbrio, sanções.
12. Controle externo: visto prévio e comunicação ao Tribunal de Contas (Lei 71/2026) × controle do TCU; responsabilidade
    financeira; peso da jurisprudência.
13. Transparência: Portal BASE × PNCP.

**Proteção de dados**

1. Âmbito e conceitos.
2. Bases legais do tratamento.
3. Direitos do titular.
4. Encarregado (DPO) e obrigações no setor público.
5. Relatório de impacto × avaliação de impacto.
6. Transferência internacional.
7. Autoridade de controle (ANPD × CNPD) e sanções.
8. Proteção de dados na contratação pública (art. 27.º da Lei 58/2019; LGPD no poder público).

## Etapa 3: o simulador

Página web estática (sem servidor) em que a pessoa informa o tipo de contrato (obras, bens, serviços), o valor estimado
e o tipo de entidade, e vê lado a lado:

- o procedimento aplicável em cada país e os alternativos;
- os prazos mínimos;
- se há visto prévio ou comunicação ao Tribunal de Contas, em Portugal;
- os artigos de cada lei, com link para o texto.

As regras ficam em arquivos de dados (YAML) revisados à mão e cobertos por testes; o site só lê essas regras.

## Etapa 4: dados reais (feita)

Página "Dados reais" do site, refeita a cada publicação:

- **Portugal:** o verificador de contratação pública baixa os contratos do portal BASE (dados.gov.pt) e publica
  `comparavel.json` (contratos por mês e procedimento; ajustes diretos por valor em faixas do limite).
- **Brasil:** `coleta/pncp_navegador.js` lê a API de consulta do PNCP a partir de uma conexão brasileira e grava só
  agregados em `dados/pncp_agregado.json`: o total de contratações por modalidade e mês (exato, desde janeiro de 2025)
  e, nos meses comparados, uma amostra de até 1.000 registros por modalidade (páginas sorteadas) para as faixas da
  dispensa por valor (art. 75, I e II). A API limita o ritmo de consultas e deixou de responder às máquinas do GitHub
  em dezembro de 2026; por isso a coleta é feita assim, devagar, e o resultado é versionado no repositório.
  `coleta/pncp.py` (coleta completa em Parquet) continua no repositório para quando a API voltar a aceitar esse uso.
- **Cruzamento:** `analise/brasil_portugal.py` junta os dois lados nos meses em comum: composição por tipo de
  procedimento, parte da contratação direta mês a mês e distribuição da compra direta em relação ao limite.
- Unidades diferentes (contratação no PNCP, contrato no BASE) e valores diferentes (estimado × contratual) estão
  avisados na página. O valor do Brasil não é mostrado, porque a estimativa por amostra oscila com poucos processos
  muito grandes.
- Linguagem neutra: indicadores para análise, nunca acusação.

## Ferramentas (as mesmas do Projeto Congresso)

Python + uv, DuckDB e Parquet, pytest, Observable Framework, GitHub Actions e Cloudflare Pages. Textos em português
de Portugal e do Brasil, com versão em inglês.
