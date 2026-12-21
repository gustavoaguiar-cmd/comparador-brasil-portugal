// Regras do simulador: funções puras, sem acesso à página, testadas em tests/simulador.test.mjs.
// Os números vêm de regras/regras.json; os textos citam o artigo de cada lei.

export const OBJETOS = {
  obras: "Obra (empreitada / obra de engenharia)",
  bens: "Compra de bens",
  servicos: "Serviços",
  servicos_intelectuais: "Serviços intelectuais (consultoria, projetos, estudos)",
};

export function converter(valor, moeda, cambio) {
  const v = Number(valor) || 0;
  const c = Number(cambio) > 0 ? Number(cambio) : 1;
  return moeda === "BRL" ? { eur: v / c, brl: v } : { eur: v, brl: v * c };
}

function portugal(e, eur, R) {
  const P = R.portugal;
  const obra = e.objeto === "obras";
  const chave = obra ? "obras" : "bens_servicos";
  const limiar = obra
    ? P.limiares_ue.obras
    : e.entidadePT === "estado"
      ? P.limiares_ue.bens_servicos_estado
      : P.limiares_ue.bens_servicos_outras;
  const acimaUE = eur >= limiar;
  const caminhos = [];
  const alertas = [];

  if (eur <= P.ajuste_direto_simplificado[chave]) {
    caminhos.push({
      tipo: "principal",
      nome: "Ajuste direto simplificado",
      texto: "Adjudicação direta sobre a fatura, sem plataforma eletrónica. Contrato de até 3 anos, sem prorrogação e sem revisão de preço.",
      artigo: `CCP, ${P.ajuste_direto_simplificado.artigo}, e art. 129.º`,
    });
  }
  if (eur < P.ajuste_direto[chave]) {
    caminhos.push({
      tipo: caminhos.length ? "alternativa" : "principal",
      nome: "Ajuste direto",
      texto: "A entidade convida uma única entidade à sua escolha.",
      artigo: `CCP, ${P.ajuste_direto.artigos[chave]}, e art. 112.º, n.º 2`,
    });
  }
  if (eur < P.consulta_previa[chave]) {
    caminhos.push({
      tipo: caminhos.length ? "alternativa" : "principal",
      nome: "Consulta prévia",
      texto: `Convite a pelo menos ${P.consulta_previa.convidados} entidades sem relação especial entre si; pode haver negociação.`,
      artigo: `CCP, ${P.consulta_previa.artigos[chave]}, e arts. 112.º, n.º 1, e 114.º`,
    });
  }
  const especial = ["fundos_europeus", "digital", "habitacao", "saude_social"].includes(e.enquadramentoPT);
  if (especial && !acimaUE && eur < P.consulta_previa_especial.teto) {
    caminhos.push({
      tipo: caminhos.length ? "alternativa" : "principal",
      nome: "Consulta prévia especial",
      texto: `Convite a pelo menos ${P.consulta_previa_especial.convidados} entidades. Cabe por causa do enquadramento escolhido e do valor (abaixo do limiar europeu e de 2 000 000 €).`,
      artigo: `CCP, ${P.consulta_previa_especial.artigo}`,
    });
  }
  caminhos.push({
    tipo: caminhos.length ? "alternativa" : "principal",
    nome: acimaUE ? "Concurso público com anúncio no Jornal Oficial da UE" : "Concurso público",
    texto: acimaUE
      ? "Obrigatório publicar no JOUE, porque o valor atinge o limiar europeu. Também cabe o concurso limitado por prévia qualificação."
      : "Sempre disponível. Também cabe o concurso limitado por prévia qualificação, que avalia a capacidade dos candidatos antes das propostas.",
    artigo: `CCP, ${obra ? "art. 19.º" : "art. 20.º, n.º 1"}, a) e b); limiar: ${P.limiares_ue.artigo}`,
  });

  if (e.objeto === "servicos_intelectuais") {
    caminhos.push({
      tipo: "excecao",
      nome: "Ajuste direto por natureza do serviço (qualquer valor)",
      texto: "Possível se a natureza intelectual do serviço impedir especificar o contrato com precisão suficiente para fixar o critério de adjudicação.",
      artigo: "CCP, art. 27.º, n.º 1, b)",
    });
  }
  const excecoesPT = {
    urgencia: {
      nome: "Ajuste direto por urgência imperiosa (qualquer valor)",
      texto: "Só o estritamente necessário, por acontecimento imprevisível e não imputável à entidade.",
      artigo: "CCP, art. 24.º, n.º 1, c)",
    },
    exclusivo: {
      nome: "Ajuste direto por falta de concorrência ou direitos exclusivos (qualquer valor)",
      texto: "Só se não houver alternativa razoável e a exclusividade não resultar de exigência desnecessária da própria entidade.",
      artigo: "CCP, art. 24.º, n.º 1, e), ii) e iii), e n.º 7",
    },
    deserta: {
      nome: "Ajuste direto após concurso sem propostas (qualquer valor)",
      texto: "Sem alterar substancialmente as peças, e decidido em até 6 meses depois do concurso.",
      artigo: "CCP, art. 24.º, n.º 1, a) e b), e n.º 2",
    },
  };
  if (excecoesPT[e.situacao]) caminhos.push({ tipo: "excecao", ...excecoesPT[e.situacao] });

  const D = P.prazos_dias_corridos;
  const prazo = acimaUE
    ? { texto: `${D.concurso_com_joue} dias corridos no concurso público (${D.concurso_com_joue_reduzido} com anúncio de pré-informação ou urgência fundamentada).`, artigo: "CCP, art. 136.º" }
    : {
        texto: obra
          ? `${D.concurso_sem_joue_obras} dias corridos no concurso público (${D.concurso_sem_joue_obras_simples} se a obra for manifestamente simples). Na consulta prévia e no ajuste direto, o prazo é o do convite.`
          : `${D.concurso_sem_joue_bens_servicos} dias corridos no concurso público. Na consulta prévia e no ajuste direto, o prazo é o do convite.`,
        artigo: "CCP, arts. 135.º, 115.º, n.º 1, g), e 470.º, n.º 3",
      };

  const T = P.tribunal_de_contas;
  const controle = [];
  if (eur >= T.visto_previo && e.enquadramentoPT === "fundos_europeus") {
    controle.push({
      texto: "Projeto com fundos europeus: o contrato é comunicado ao Tribunal de Contas e não fica sem efeitos à espera da decisão (não se aplica a suspensão de efeitos do art. 58.º).",
      artigo: "Lei 71/2026, art. 55.º, n.º 3",
    });
  } else if (eur >= T.visto_previo) {
    controle.push({
      texto: `Visto prévio do Tribunal de Contas: o contrato não produz efeitos, nem financeiros, até a decisão. Sem decisão, pode produzir efeitos ${T.dias_sem_decisao} dias úteis após a entrada no Tribunal.`,
      artigo: "Lei 71/2026, arts. 55.º, n.º 1, 58.º e 91.º",
    });
  } else if (eur > T.comunicacao && e.enquadramentoPT !== "fundos_europeus") {
    controle.push({
      texto: "Sem visto prévio, mas o contrato tem de ser comunicado ao Tribunal de Contas antes da execução, para acompanhamento e eventual auditoria.",
      artigo: "Lei 71/2026, art. 55.º, n.º 2",
    });
  } else {
    controle.push({
      texto: "Sem visto prévio nem comunicação obrigatória ao Tribunal de Contas; continua sujeito a auditoria e a responsabilidade financeira (dolo ou culpa grave).",
      artigo: "Lei 71/2026, arts. 55.º e 75.º",
    });
  }

  alertas.push({
    texto: "Não se pode fracionar o objeto nem calcular o valor para fugir às regras; prestações do mesmo tipo somam-se.",
    artigo: "CCP, art. 17.º-B",
  });
  if (caminhos.some((c) => /Ajuste direto$|Consulta prévia$/.test(c.nome))) {
    alertas.push({
      texto: "Limite por fornecedor: não pode ser convidado quem já recebeu, no ano e nos dois anteriores, ajustes diretos ou consultas prévias por valor que somem o limite do procedimento.",
      artigo: "CCP, art. 113.º, n.º 2",
    });
  }

  return {
    caminhos,
    prazo,
    controle,
    publicacao: {
      texto: "Ficha no portal dos contratos públicos (BASE). Em consulta prévia e ajuste direto, a publicação é condição para pagar.",
      artigo: "CCP, arts. 465.º e 127.º, n.º 3",
    },
    alertas,
    limiar,
  };
}

function brasil(e, brl, R) {
  const B = R.brasil;
  const obra = e.objeto === "obras";
  const intelectual = e.objeto === "servicos_intelectuais";
  const comum = e.complexidade !== "especial";
  const limite = obra ? B.dispensa_valor.obras : B.dispensa_valor.outros;
  const caminhos = [];
  const alertas = [];

  if (!obra && brl <= B.contrato_verbal.teto) {
    caminhos.push({
      tipo: "principal",
      nome: "Contrato verbal (pronto pagamento)",
      texto: "Admitido para pequenas compras e serviços de pronto pagamento; a contratação continua sendo uma dispensa por valor.",
      artigo: `Lei 14.133, ${B.contrato_verbal.artigo}, e art. 75, II`,
    });
  }
  if (brl < limite) {
    caminhos.push({
      tipo: caminhos.length ? "alternativa" : "principal",
      nome: "Dispensa de licitação por valor",
      texto: "Contratação direta, com processo instruído (justificativa de preço, razão da escolha). Preferencialmente com aviso eletrônico de pelo menos 3 dias úteis para receber outras propostas.",
      artigo: `Lei 14.133, ${obra ? B.dispensa_valor.artigos.obras : B.dispensa_valor.artigos.outros}, §§ 1º e 3º, e art. 72`,
    });
  }

  let modalidade;
  if (obra) {
    modalidade = {
      nome: "Concorrência",
      texto: "Obras não podem ir a pregão. Critério de julgamento conforme o edital (menor preço, técnica e preço, entre outros).",
      artigo: "Lei 14.133, arts. 6º, XXXVIII, e 29, parágrafo único",
    };
  } else if (intelectual) {
    modalidade = {
      nome: "Concorrência, de preferência por técnica e preço",
      texto: "Serviços técnicos de natureza intelectual não vão a pregão; a técnica pode pesar até 70%.",
      artigo: "Lei 14.133, arts. 29, parágrafo único, e 36",
    };
  } else if (comum) {
    modalidade = {
      nome: "Pregão (obrigatório)",
      texto: "Bens e serviços comuns, com padrões definidos por especificações usuais de mercado; julgamento por menor preço ou maior desconto.",
      artigo: "Lei 14.133, arts. 6º, XLI, e 29",
    };
  } else {
    modalidade = {
      nome: "Concorrência",
      texto: "Bens e serviços especiais, que não podem ser descritos por especificações usuais de mercado.",
      artigo: "Lei 14.133, art. 6º, XXXVIII",
    };
  }
  caminhos.push({ tipo: caminhos.length ? "alternativa" : "principal", ...modalidade });

  if (intelectual) {
    caminhos.push({
      tipo: "excecao",
      nome: "Inexigibilidade por notória especialização (qualquer valor)",
      texto: "Para os serviços técnicos especializados da lista legal, com profissional ou empresa de notória especialização; vedada para publicidade.",
      artigo: "Lei 14.133, art. 74, III, e § 3º",
    });
  }
  const excecoesBR = {
    urgencia: {
      nome: "Dispensa por emergência ou calamidade (qualquer valor)",
      texto: "Só o necessário para a situação e o que puder ser concluído em 1 ano; proibidas a prorrogação e a recontratação da mesma empresa.",
      artigo: "Lei 14.133, art. 75, VIII",
    },
    exclusivo: {
      nome: "Inexigibilidade por fornecedor exclusivo (qualquer valor)",
      texto: "Com prova da exclusividade; vedada a preferência por marca.",
      artigo: "Lei 14.133, art. 74, I, e § 1º",
    },
    deserta: {
      nome: "Dispensa após licitação deserta ou fracassada (qualquer valor)",
      texto: "Mantidas todas as condições do edital, se a licitação foi há menos de 1 ano.",
      artigo: "Lei 14.133, art. 75, III",
    },
  };
  if (excecoesBR[e.situacao]) caminhos.push({ tipo: "excecao", ...excecoesBR[e.situacao] });

  const P = B.prazos_dias_uteis;
  let dias;
  let regra;
  if (intelectual) {
    dias = P.tecnica_e_preco;
    regra = "técnica e preço";
  } else if (e.objeto === "bens") {
    dias = P.bens_menor_preco;
    regra = `bens, menor preço ou maior desconto; ${P.bens_outros_criterios} com outros critérios`;
  } else if (obra) {
    dias = comum ? P.obras_comuns_menor_preco : P.obras_especiais_menor_preco;
    regra = comum ? "obras e serviços comuns de engenharia, menor preço" : "obras e serviços especiais de engenharia, menor preço";
  } else {
    dias = comum ? P.servicos_comuns_menor_preco : P.servicos_especiais_menor_preco;
    regra = comum ? "serviços comuns, menor preço" : "serviços especiais, menor preço";
  }
  const prazo = {
    texto: `${dias} dias úteis na licitação (${regra}), contados da divulgação do edital. Na dispensa por valor, aviso preferencial de 3 dias úteis.`,
    artigo: `Lei 14.133, ${P.artigo} e art. 75, § 3º`,
  };

  const controle = [
    {
      texto: "Não há visto prévio. O tribunal de contas atua depois ou por cautelar: se suspender a licitação, tem 25 dias úteis (prorrogáveis uma vez) para decidir o mérito. A sustação de contrato cabe ao Congresso.",
      artigo: "Lei 14.133, art. 171, § 1º; Constituição, art. 71, § 1º",
    },
  ];

  alertas.push({
    texto: "Para o limite da dispensa soma-se o gasto da unidade gestora no exercício com objetos do mesmo ramo de atividade.",
    artigo: "Lei 14.133, art. 75, § 1º",
  });

  const direta = caminhos[0].nome.startsWith("Dispensa") || caminhos[0].nome.startsWith("Contrato verbal");
  return {
    caminhos,
    prazo,
    controle,
    publicacao: {
      texto: `Divulgação no PNCP como condição de eficácia: ${direta ? B.pncp_dias_uteis.contratacao_direta : B.pncp_dias_uteis.licitacao} dias úteis após a assinatura.`,
      artigo: `Lei 14.133, ${B.pncp_dias_uteis.artigo}`,
    },
    alertas,
    limite,
  };
}

export function simular(entrada, regras) {
  const e = {
    objeto: "bens",
    complexidade: "comum",
    moeda: "EUR",
    entidadePT: "outra",
    enquadramentoPT: "nenhum",
    situacao: "nenhuma",
    ...entrada,
  };
  if (!OBJETOS[e.objeto]) throw new Error(`objeto desconhecido: ${e.objeto}`);
  const { eur, brl } = converter(e.valor, e.moeda, e.cambio ?? regras.cambio_referencia.brl_por_eur);
  return { eur, brl, portugal: portugal(e, eur, regras), brasil: brasil(e, brl, regras) };
}
