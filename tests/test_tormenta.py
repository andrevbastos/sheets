"""Regras automáticas da ficha de Tormenta 20 (Jogo do Ano)."""
import pytest

from src import tormenta
from src.sheet_io import SYSTEMS, create_new_sheet, load_sheet, normalize_sheet


def ficha(**kw):
    base = {"sistema": "tormenta20", "classe": "Guerreiro", "nivel": 1}
    base.update(kw)
    return normalize_sheet(base)


@pytest.mark.parametrize("nivel, treino", [(1, 2), (6, 2), (7, 4), (14, 4), (15, 6), (20, 6)])
def test_bonus_de_treino_por_nivel(nivel, treino):
    assert tormenta.bonus_treino(nivel) == treino


def test_pericia_exemplo_do_livro():
    # p. 114: 3º nível com Força 4 = +5 em Luta; treinado = +7
    s = ficha(nivel=3, atributos={"forca": 4}, pericias={"luta": {"treinado": True}})
    assert s["pericias"]["atletismo"]["bonus"] == 5
    assert s["pericias"]["luta"]["bonus"] == 7


def test_pv_e_pm_pela_classe():
    s = ficha(classe="Arcanista", nivel=5, atributos={"constituicao": 2})
    assert s["pv"]["max"] == 8 + 2 + 4 * (2 + 2)
    assert s["pm"]["max"] == 6 * 5
    s = ficha(classe="bárbara", nivel=1, atributos={"constituicao": -1}, pv={"bonus": 3})
    assert s["pv"]["max"] == 24 - 1 + 3


def test_classe_desconhecida_mantem_maximos_digitados():
    s = ficha(classe="Samurai", pv={"max": 30, "atual": 25}, pm={"max": 8})
    assert (s["pv"]["max"], s["pv"]["atual"], s["pm"]["max"]) == (30, 25, 8)


def test_defesa_e_penalidade_de_armadura():
    s = ficha(atributos={"destreza": 3}, defesa={"armadura": 5, "escudo": 1, "penalidade": 2},
              pericias={"furtividade": {"treinado": True}})
    assert s["defesa"]["total"] == 10 + 3 + 5 + 1
    assert s["defesa"]["penalidade"] == -2
    assert s["pericias"]["furtividade"]["bonus"] == 3 + 2 - 2
    assert s["pericias"]["reflexos"]["bonus"] == 3


def test_carga_e_sobrecarga():
    # p. 141: Força 2 carrega 14 espaços; acima disso −5 de armadura e −3m
    s = ficha(atributos={"forca": 2, "destreza": 1}, inventario={"itens": [{"nome": "Baú", "espacos": 15}]})
    assert tormenta.carga_max(s) == 14
    assert tormenta.sobrecarregado(s)
    assert s["pericias"]["acrobacia"]["bonus"] == 1 - 5
    assert tormenta.deslocamento(s) == 6
    assert tormenta.carga_max(ficha(atributos={"forca": -2})) == 8


def test_cd_de_magia():
    s = ficha(classe="Clérigo", nivel=6, atributos={"sabedoria": 3})
    assert s["magias"]["cd"] == 10 + 3 + 3
    s["magias"]["atributo"] = "carisma"
    assert tormenta.cd_magia(s) == 10 + 3 + 0
    assert ficha(classe="Guerreiro")["magias"]["cd"] is None


def test_dano_temporarios_e_morte():
    s = ficha(classe="Arcanista", nivel=1)  # 8 PV: morre com −10
    s["pv"]["temp"] = 3
    tormenta.sofrer_dano(s, 5)
    assert (s["pv"]["temp"], s["pv"]["atual"]) == (0, 6)
    tormenta.sofrer_dano(s, 9)
    assert s["pv"]["atual"] == -3 and tormenta.estado_pv(s) == "sangrando"
    s["estabilizado"] = True
    assert tormenta.estado_pv(s) == "estavel"
    tormenta.sofrer_dano(s, 50)
    assert s["pv"]["atual"] == -10 and tormenta.estado_pv(s) == "morto"
    # 30 PV: morre com −15 (exemplo da p. 236)
    assert tormenta.limite_morte(ficha(classe="Samurai", pv={"max": 30})) == -15


def test_descanso_por_condicao():
    s = ficha(classe="Guerreiro", nivel=7, pv={"atual": 10}, pm={"atual": 0})
    tormenta.descansar(s, "ruim")
    assert (s["pv"]["atual"], s["pm"]["atual"]) == (13, 3)
    tormenta.descansar(s, "luxuosa")
    assert s["pm"]["atual"] == 21 and s["pv"]["atual"] == 34


def test_rolagens_de_ataque_e_dano():
    s = ficha(nivel=4, atributos={"forca": 3, "destreza": 2}, pericias={"luta": {"treinado": True}})
    assert tormenta.ataque_request(s, "Luta")["bonus"] == 2 + 3 + 2
    assert tormenta.ataque_request(s, "Pontaria +1")["bonus"] == 2 + 2 + 1
    assert tormenta.ataque_request(s, "+6")["bonus"] == 6
    assert tormenta.ataque_request(s, "") is None
    dano = tormenta.dano_request(s, "1d8+FOR")
    assert (dano["qty"], dano["sides"], dano["bonus"]) == (1, 8, 3)


def test_oficio_com_nome_e_iniciativa():
    s = ficha(atributos={"destreza": 2}, pericias={"oficio": {"nome": "Alquimia", "treinado": True}})
    assert tormenta.pericia_request(s, "oficio")["label"] == "Ofício (Alquimia)"
    assert tormenta.iniciativa_request(s)["bonus"] == 2


def test_template_e_exemplo(tmp_path):
    sheet = create_new_sheet("Zaled", tormenta.SYSTEM, str(tmp_path / "z.json"))
    assert sheet["sistema"] == tormenta.SYSTEM and sheet["nome"] == "Zaled"
    assert load_sheet(str(tmp_path / "z.json")) == sheet
    exemplo = load_sheet(SYSTEMS[tormenta.SYSTEM][1].replace("template", "example"))
    assert exemplo["pv"]["max"] == 24 and exemplo["defesa"]["total"] == 16
