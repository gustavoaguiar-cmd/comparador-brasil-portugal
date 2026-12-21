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
