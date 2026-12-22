"""Dinheiro e espaços do inventário aceitam decimais."""
import pytest

from src import ordem, tormenta
from src.numeros import fmt_num, to_num
from src.sheet_io import load_sheet, normalize_sheet, save_sheet


@pytest.mark.parametrize("texto, valor", [
    ("11,50", 11.5), ("11.5", 11.5), ("0,5", 0.5), (",5", 0.5), ("1.234,50", 1234.5), ("1.000", 1000), ("2", 2),
    ("2,0", 2), ("+3", 3), ("0,125", 0.12), (2.0, 2), (None, 7), ("", 7), ("abc", 7), ("nan", 7), ("inf", 7),
])
def test_to_num(texto, valor):
    assert to_num(texto, 7) == valor
    assert type(to_num(texto, 7)) is type(valor)


def test_fmt_num_usa_virgula():
    assert (fmt_num(11.5), fmt_num(3)) == ("11,5", "3")


@pytest.mark.parametrize("modulo", [ordem, tormenta])
def test_espacos_decimais_somam_sem_sobra(modulo):
    itens = [{"nome": "Poção", "espacos": e} for e in ("0,1", 0.2, "0,5")]
    s = normalize_sheet({"sistema": modulo.SYSTEM, "inventario": {"itens": itens}})
    assert modulo.espacos_usados(s) == 0.8


def test_meio_espaco_acima_da_carga_sobrecarrega():
    s = normalize_sheet({"sistema": "tormenta20", "inventario": {"itens": [{"nome": "Baú", "espacos": 10.5}]}})
    assert tormenta.sobrecarregado(s)


def test_dinheiro_decimal_sobrevive_a_salvar_e_abrir(tmp_path):
    path = str(tmp_path / "f.json")
    save_sheet(normalize_sheet({"sistema": "tormenta20", "inventario": {"dinheiro": "11,50"}}), path)
    assert load_sheet(path)["inventario"]["dinheiro"] == 11.5
