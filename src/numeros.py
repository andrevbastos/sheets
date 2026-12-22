"""Números que aceitam decimais (dinheiro e espaços de inventário), no formato brasileiro."""
import math
import re

CASAS = 2
_MILHAR = re.compile(r"[+-]?[1-9]\d{0,2}(\.\d{3})+")


def arredondar(value):
    """Até 2 casas, sem sobra de ponto flutuante; valores inteiros voltam como int (2.0 -> 2)."""
    value = round(value, CASAS)
    return int(value) if value == int(value) else value


def to_num(value, default=0):
    """Como to_int, mas mantém os decimais: "11,50" e "11.5" -> 11.5; "1.234,50" -> 1234.5; "1.000" -> 1000."""
    if isinstance(value, str):
        text = value.strip().replace("–", "-").replace("−", "-")
        if "," in text or _MILHAR.fullmatch(text):
            text = text.replace(".", "").replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            return default
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return arredondar(value)


def fmt_num(value) -> str:
    """Texto para mostrar, com vírgula decimal: 11.5 -> "11,5"."""
    return str(value).replace(".", ",")
