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


# ------------------------------------------------------------------ ameaças
def test_ameaca_nova_nasce_com_a_tabela_do_nd(tmp_path):
    from src.sheet_io import create_new_threat
    s = create_new_threat("Orc", str(tmp_path / "orc.json"), tormenta.SYSTEM)
    assert tormenta.is_ameaca(s) and s["nd"] == "1" and s["patamar"] == "Iniciante"
    assert (s["defesa"], s["pv"]["max"], s["pv"]["atual"], s["cd"]) == (16, 20, 20, 15)
    assert s["ataques"][0]["ataque"] == "+9" and s["ataques"][0]["dano"] == "1d8+6"
    assert load_sheet(str(tmp_path / "orc.json")) == s


@pytest.mark.parametrize("nd, patamar", [("1/4", "Iniciante"), ("4", "Iniciante"), ("5", "Veterano"),
                                         ("10", "Veterano"), ("11", "Campeão"), ("17", "Lenda")])
def test_patamar_por_nd(nd, patamar):
    assert tormenta.patamar(nd) == patamar


def test_aplicar_tabela_nao_troca_ataques_existentes():
    s = normalize_sheet({"sistema": "tormenta20", "tipo": "ameaca", "nome": "X", "nd": "7", "defesa": 1,
                         "ataques": [{"nome": "Garra", "ataque": "+20", "dano": "2d6"}]})
    assert s["defesa"] == 1  # ficha existente não é recalculada ao abrir
    assert tormenta.aplicar_tabela(s)
    assert (s["defesa"], s["pv"]["max"], s["cd"], s["resistencias"]["vontade"]) == (34, 230, 24, 7)
    assert [a["nome"] for a in s["ataques"]] == ["Garra"]
    s["nd"] = "1/4"
    assert not tormenta.aplicar_tabela(s)


def test_rolagens_da_ameaca():
    s = normalize_sheet({"sistema": "tormenta20", "tipo": "ameaca", "nome": "X", "iniciativa": 6,
                         "pericias": "Furtividade +8, Enganação −1, Atletismo",
                         "ataques": [{"nome": "Mordida", "ataque": "+7", "dano": "1d4+3"}, {"nome": "Rugido"}]})
    assert tormenta.iniciativa_request(s)["bonus"] == 6
    assert tormenta.pericias_ameaca(s) == [("Furtividade", 8), ("Enganação", -1)]
    assert tormenta.ataque_ameaca_request(s, 0)["bonus"] == 7
    assert tormenta.ataque_ameaca_request(s, 1) is None


def test_ameacas_de_ordem_e_tormenta_nao_se_confundem():
    from src import ordem
    from src.ui import systems
    t20 = normalize_sheet({"sistema": "tormenta20", "tipo": "ameaca", "nome": "X", "pv": {"max": 20}})
    op = normalize_sheet({"sistema": "ordem", "tipo": "ameaca", "nome": "Y"})
    assert tormenta.is_ameaca(t20) and not ordem.is_ameaca(t20)
    assert ordem.is_ameaca(op) and not tormenta.is_ameaca(op)
    assert systems.is_dm_only(t20) and systems.is_dm_only(op)
    assert systems.resources(t20) == [("PV", 20, 20, "#c0392b")]
    t20["pv"]["atual"] = 0
    assert systems.states(t20) == [("DERROTADO", True)]


# ------------------------------------------------------------------ revisão contra o Jogo do Ano
def test_somente_treinadas_pela_tabela_2_1():
    # Tabela 2-1 (p. 115): Atuação também é somente treinada
    assert tormenta.PERICIAS_TREINADAS == {"adestramento", "atuacao", "conhecimento", "guerra", "jogatina",
                                           "ladinagem", "misticismo", "nobreza", "oficio", "oficio2", "pilotagem",
                                           "religiao"}
    assert tormenta.PERICIAS_ARMADURA == {"acrobacia", "furtividade", "ladinagem"}


def test_pericia_somente_treinada_sem_treino_nao_rola():
    s = ficha(pericias={"misticismo": {"treinado": True}})
    assert tormenta.pericia_request(s, "atuacao") is None
    assert tormenta.pericia_request(s, "misticismo")["label"] == "Misticismo"
    assert tormenta.pericia_request(s, "diplomacia") is not None


@pytest.mark.parametrize("classe, attrs, magia, pm", [
    ("Arcanista", {"inteligencia": 4}, "", 6 * 3 + 4),          # bruxo/mago: Int (p. 37)
    ("Arcanista", {"inteligencia": 4, "carisma": 2}, "carisma", 6 * 3 + 2),  # feiticeiro: Car
    ("Bardo", {"carisma": 3}, "", 4 * 3 + 3),                     # p. 44
    ("Clérigo", {"sabedoria": 2}, "", 5 * 3 + 2),                 # p. 57
    ("Druida", {"sabedoria": 1}, "", 4 * 3 + 1),                  # p. 61
    ("Guerreiro", {"sabedoria": 5}, "sabedoria", 3 * 3),          # não conjurador: não soma
])
def test_conjuradores_somam_o_atributo_chave_no_pm(classe, attrs, magia, pm):
    s = ficha(classe=classe, nivel=3, atributos=attrs, magias={"atributo": magia})
    assert s["pm"]["max"] == pm


@pytest.mark.parametrize("tamanho, mod", [("Minúsculo", 5), ("Pequeno", 2), ("Médio", 0), ("Grande", -2),
                                          ("Enorme", -5), ("Colossal", -10)])
def test_tamanho_muda_furtividade(tamanho, mod):
    s = ficha(tamanho=tamanho, atributos={"destreza": 2})
    assert s["pericias"]["furtividade"]["bonus"] == 2 + mod
    assert s["pericias"]["acrobacia"]["bonus"] == 2


def test_descanso_arredonda_para_baixo_sem_minimo():
    # p. 106 e 221: Helior (7º nível) recupera 3 ao relento; no 1º nível, 0
    assert tormenta.recuperacao(ficha(nivel=7), "ruim") == 3
    assert tormenta.recuperacao(ficha(nivel=1), "ruim") == 0
    assert tormenta.recuperacao(ficha(nivel=7), "normal") == 7


def test_cd_exemplo_do_livro():
    # p. 173: feiticeira de 8º nível com Carisma 5 -> CD 19
    s = ficha(classe="Arcanista", nivel=8, atributos={"carisma": 5}, magias={"atributo": "carisma"})
    assert s["magias"]["cd"] == 19
