"""Normalisation des montants, dates et noms pour comparer des écritures différentes."""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

CURRENCIES = {"€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR", "$": "USD", "usd": "USD",
              "£": "GBP", "gbp": "GBP", "tnd": "TND", "dt": "TND", "chf": "CHF"}
_CUR = r"(?:€|\$|£|(?:EUR|euros?|USD|GBP|TND|DT|CHF)(?![A-Za-z]))"
_NUM = r"\d{1,3}(?:[   .,']\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d)"
AMOUNT_RE = re.compile(
    rf"(?<![\w])(?:(?P<pre>{_CUR})\s?(?P<num1>{_NUM})|(?P<num2>{_NUM})\s?(?P<post>{_CUR}))",
    re.IGNORECASE)

MONTHS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_MONTH = (r"(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|"
          r"d[ée]cembre|january|february|march|april|may|june|july|august|september|october|"
          r"november|december)")
DATE_RE = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{4}}|"
    rf"\d{{1,2}}(?:er)?\s+{_MONTH}\s+\d{{4}}|{_MONTH}\s+\d{{1,2}},?\s+\d{{4}})\b",
    re.IGNORECASE)


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def parse_number(raw: str) -> Decimal | None:
    s = re.sub(r"[   ']", "", raw)
    decimals = re.search(r"[.,](\d{1,2})$", s)
    if decimals:
        integer, fraction = s[:decimals.start()], decimals.group(1)
    else:
        integer, fraction = s, ""
    integer = integer.replace(".", "").replace(",", "")
    try:
        return Decimal(f"{integer}.{fraction}" if fraction else integer)
    except InvalidOperation:
        return None


def normalize_amount(text: str) -> str | None:
    """'50 000 €', '50.000,00 EUR', '€50,000' -> '50000.00 EUR'."""
    match = AMOUNT_RE.search(text)
    if match:
        number = parse_number(match["num1"] or match["num2"])
        currency = CURRENCIES[(match["pre"] or match["post"]).lower()]
    else:
        bare = re.fullmatch(rf"\s*({_NUM})\s*(?:HT|TTC)?\s*", text, re.IGNORECASE)
        if not bare:
            return None
        number, currency = parse_number(bare.group(1)), "?"
    return None if number is None else f"{number:.2f} {currency}"


def normalize_date(text: str) -> str | None:
    """Renvoie une date ISO. Les dates numériques sont lues au format jour/mois/année."""
    match = DATE_RE.search(text)
    if not match:
        return None
    s = strip_accents(match.group(0).lower()).replace(",", "")
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            return date.fromisoformat(s).isoformat()
        numeric = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", s)
        if numeric:
            day, month, year = map(int, numeric.groups())
        else:
            parts = s.split()
            if parts[0] in MONTHS:
                month, day, year = MONTHS[parts[0]], int(parts[1]), int(parts[2])
            else:
                day = int(parts[0].removesuffix("er"))
                month, year = MONTHS[parts[1]], int(parts[2])
        return date(year, month, day).isoformat()
    except (ValueError, KeyError):
        return None


def normalize_name(text: str) -> str:
    """'ACME Solutions S.A.R.L.' et 'Acme Solutions SARL' sont équivalents."""
    s = strip_accents(text).lower().replace(".", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\b(sarl|sas|sasu|sa|suarl|eurl|ltd|llc|inc|gmbh)\b", " ", s)
    return " ".join(s.split())


def normalize_reference(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", strip_accents(text).upper())


def format_value(kind: str, normalized: str, raw: str) -> str:
    if kind == "amount":
        number, currency = normalized.split()
        value = Decimal(number)
        text = f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.2f}"
        text = text.replace(",", " ").replace(".", ",")
        symbol = {"EUR": "€", "USD": "$", "GBP": "£", "?": "(devise non précisée)"}
        return f"{text} {symbol.get(currency, currency)}"
    if kind == "date":
        return date.fromisoformat(normalized).strftime("%d/%m/%Y")
    return raw
