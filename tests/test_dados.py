from analise.brasil_portugal import familia_pt, inciso_dispensa
from coleta.pncp import meses, periodo


def test_familias_portugal():
    assert familia_pt("Ajuste Direto Regime Geral") == "direta"
    assert familia_pt("Consulta Prévia Simplificada") == "direta"
    assert familia_pt("Ao abrigo de acordo-quadro (art.º 259.º)") == "acordo_quadro"
    assert familia_pt("Contratação excluída II") == "fora"
    assert familia_pt("Setores especiais – isenção parte II") == "fora"
    assert familia_pt("Concurso público") == "concorrencial"
    assert familia_pt("Concurso limitado por prévia qualificação") == "concorrencial"


def test_inciso_da_dispensa():
    assert inciso_dispensa("Lei 14.133/2021, Art. 75, I") == "I"
    assert inciso_dispensa("Lei 14.133/2021, Art. 75, II") == "II"
    assert inciso_dispensa("Lei 14.133/2021, Art. 75, III") is None
    assert inciso_dispensa("Lei 14.133/2021, Art. 75, VIII") is None
    assert inciso_dispensa("Lei 14.133/2021, Art. 74, I") is None
    assert inciso_dispensa(None) is None


def test_meses_e_periodo():
    assert meses("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
    assert periodo("2026-02") == ("20260201", "20260228")


def test_pncp_mensal_meses_e_faixas():
    from datetime import date

    from coleta.pncp_mensal import faixa, limite, mes_anterior, meses_entre, periodo

    assert meses_entre("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
    assert mes_anterior(date(2026, 1, 4), 1) == "2025-12"
    assert mes_anterior(date(2026, 1, 4), 3) == "2025-10"
    assert periodo("2026-02") == ("20260201", "20260228")
    assert limite("2026-11", "II") == 65492.11
    assert limite("2025-03", "I") == 125451.15
    assert limite("2027-01", "II") == 65492.11  # ano sem decreto ainda: usa o mais recente
    assert faixa(65492.11 * 0.95, 65492.11) == 9
    assert faixa(65492.11, 65492.11) == 10
    assert faixa(0.01, 65492.11) == 0


def test_pncp_mensal_processar():
    from coleta.pncp_mensal import processar

    r = {"amparos_dispensa": {}, "dispensa_sem_inciso": 0}
    faixas = [0] * 11
    vistos: set = set()
    lista = [
        {"numeroControlePNCP": "a", "valorTotalEstimado": 60000, "amparoLegal": {"nome": "Lei 14.133/2021, Art. 75, II"}},
        {"numeroControlePNCP": "a", "valorTotalEstimado": 60000, "amparoLegal": {"nome": "Lei 14.133/2021, Art. 75, II"}},
        {"numeroControlePNCP": "b", "valorTotalEstimado": 10000, "amparoLegal": {"nome": "Lei 14.133/2021, Art. 75, III, a"}},
        {"numeroControlePNCP": "c", "valorTotalEstimado": 13098.42, "amparoLegal": {"nome": "Lei 14.133/2021, Art. 75, I"}},
    ]
    assert processar(lista, 8, "2026-11", vistos, r, faixas) == 60000 + 10000 + 13098.42
    assert faixas[9] == 1 and faixas[1] == 1 and sum(faixas) == 2
    assert r["dispensa_sem_inciso"] == 1
    assert processar(lista, 6, "2026-11", set(), r, faixas) == 60000 + 10000 + 13098.42
    assert sum(faixas) == 2
