import pytest

from src.extraction.normalizers import normalize_amount, normalize_date, normalize_name


@pytest.mark.parametrize("text", ["50 000 €", "50 000€", "50.000,00 EUR", "€50,000",
                                  "50,000.00 euros"])
def test_equivalent_amounts(text):
    assert normalize_amount(text) == "50000.00 EUR"


def test_amount_edge_cases():
    assert normalize_amount("1 250,50 €") == "1250.50 EUR"
    assert normalize_amount("50 000 TND") == "50000.00 TND"
    assert normalize_amount("50000") == "50000.00 ?"
    assert normalize_amount("à définir") is None


@pytest.mark.parametrize("text", ["15 juin 2027", "15/06/2027", "2027-06-15", "June 15, 2027",
                                  "15 June 2027", "15.06.2027"])
def test_equivalent_dates(text):
    assert normalize_date(text) == "2027-06-15"


def test_invalid_and_accented_dates():
    assert normalize_date("31/02/2027") is None
    assert normalize_date("1er août 2027") == "2027-08-01"


def test_company_names():
    assert normalize_name("NOVA Digital Démo S.A.R.L.") == normalize_name(
        "Nova Digital Demo SARL")
