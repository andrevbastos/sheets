from src import tormenta
from src.sheet_io import create_new_sheet, normalize_sheet
from src.ui import systems


def ficha(**kw):
    base = {"sistema": tormenta.SYSTEM, "nome": "Teste", "classe": "Ladino", "nivel": 1,
            "atributos": {"for": 0, "des": 4, "con": 1, "int": 3, "sab": 3, "car": 1}}
    base.update(kw)
    return normalize_sheet(base)


def test_template_cria_ficha_em_branco(tmp_path):
    sheet = create_new_sheet("Kiki", tormenta.SYSTEM, str(tmp_path / "k.json"))
    assert sheet["nome"] == "Kiki" and sheet["sistema"] == "tormenta20"
    assert sheet["defesa"]["total"] == 10
    assert sheet["inventario"]["itens"] == []


def test_bonus_de_treino_por_nivel():
    assert [tormenta.bonus_treino(n) for n in (1, 6, 7, 14, 15, 20)] == [2, 2, 4, 4, 6, 6]


def test_pericia_soma_meio_nivel_atributo_treino_e_outros():
    s = ficha(nivel=7, pericias={"furtividade": {"treinado": True, "outros": 2}})
    # 3 (½ de 7) + 4 DES + 4 treino + 2 outros
    assert tormenta.bonus_pericia(s, "furtividade") == 13
    assert tormenta.bonus_pericia(s, "atletismo") == 3


def test_somente_treinada_sem_treino_nao_rola():
    s = ficha()
    assert tormenta.pericia_request(s, "ladinagem") is None
    s["pericias"]["ladinagem"]["treinado"] = True
    assert tormenta.pericia_request(s, "ladinagem")["bonus"] == 6


def test_penalidade_de_armadura_so_nas_pericias_marcadas():
    s = ficha(defesa={"atributo": "des", "armadura": 5, "armadura_penalidade": 2, "escudo": 1,
                      "escudo_penalidade": 1})
    assert tormenta.bonus_pericia(s, "acrobacia") == 4 - 3
    assert tormenta.bonus_pericia(s, "reflexos") == 4
    assert s["defesa"]["total"] == 10 + 4 + 5 + 1


def test_armadura_pesada_sem_atributo_na_defesa():
    s = ficha(defesa={"atributo": "", "armadura": 10})
    assert s["defesa"]["total"] == 20


def test_pv_e_pm_pela_classe():
    s = ficha(nivel=3, pv={"bonus": 2})
    # Ladino: 12 + CON no 1º, 3 + CON por nível depois; 4 PM por nível
    assert s["pv"]["max"] == 12 + 1 + 2 * (3 + 1) + 2
    assert s["pm"]["max"] == 12
    # conjuradores somam o atributo-chave de magia nos PM
    assert ficha(classe="Arcanista")["pm"]["max"] == 6 + 3
    assert ficha(classe="Arcanista (feiticeiro)")["pm"]["max"] == 6 + 1
    assert ficha(classe="Clérigo")["pm"]["max"] == 5 + 3
    assert ficha(classe="Guerreiro")["pm"]["max"] == 3
    frade = ficha(classe="Frade", nivel=2)  # Deuses de Arton: 12 + CON, 3 + CON por nível, 6 PM + SAB
    assert (frade["pv"]["max"], frade["pm"]["max"]) == (12 + 1 + 3 + 1, 12 + 3)


def test_classe_fora_do_livro_mantem_maximos_digitados():
    s = ficha(classe="Samurai", pv={"max": 30, "atual": 30})
    assert s["pv"]["max"] == 30


def test_carga_e_sobrecarga():
    itens = [{"nome": "Pedras", "quantidade": 1, "espacos": 11}]
    s = ficha(inventario={"itens": itens})
    assert tormenta.limite_carga(s) == 10
    assert tormenta.sobrecarregado(s)
    assert tormenta.bonus_pericia(s, "furtividade") == 4 - 5
    forte = ficha(atributos={"for": 2}, inventario={"itens": itens})
    assert tormenta.limite_carga(forte) == 14 and not tormenta.sobrecarregado(forte)


def test_cd_de_magia_pelo_atributo_chave():
    s = ficha(classe="Arcanista", nivel=5)
    assert tormenta.cd_magia(s) == 10 + 2 + 3
    assert tormenta.cd_magia(ficha()) is None
    s = ficha(magias={"atributo": "car", "lista": [{"nome": "Bola de Fogo", "circulo": 2}]})
    assert tormenta.cd_magia(s) == 11 and s["magias"]["lista"][0]["custo"] == 3


def test_ataque_com_pericia_abreviada_e_dano_com_atributo():
    s = ficha(pericias={"pontaria": {"treinado": True}})
    assert tormenta.ataque_request(s, "Pon +1")["bonus"] == 7
    assert tormenta.ataque_request(s, "Pontaria +1")["bonus"] == 7
    assert tormenta.ataque_request(s, "Luta")["bonus"] == 0
    assert tormenta.ataque_request(s, "+5")["bonus"] == 5
    assert tormenta.ataque_request(s, "") is None
    dano = tormenta.dano_request(s, "1d6+DES")
    assert (dano["qty"], dano["sides"], dano["bonus"]) == (1, 6, 4)


def test_pv_negativos_sangrando_e_morte():
    s = ficha(pv={"atual": 13})
    tormenta.sofrer_dano(s, 15)
    assert s["pv"]["atual"] == -2
    assert systems.states(s) == [("SANGRANDO", True)]
    tormenta.sofrer_dano(s, 50)
    assert s["pv"]["atual"] == -10  # metade de 13 é menos que 10
    assert systems.states(s) == [("MORTO", True)]


def test_pv_temporarios_absorvem_primeiro_e_descanso():
    s = ficha(pv={"atual": 5, "temp": 3}, pm={"atual": 0}, nivel=2)
    tormenta.sofrer_dano(s, 4)
    assert (s["pv"]["temp"], s["pv"]["atual"]) == (0, 4)
    tormenta.descansar(s, "confortavel")
    assert s["pv"]["atual"] == 8 and s["pm"]["atual"] == 4


def test_iniciativa_e_recursos_para_o_mestre():
    s = ficha(pericias={"iniciativa": {"treinado": True}})
    assert systems.iniciativa_request(s)["bonus"] == 6
    assert [r[0] for r in systems.resources(s)] == ["PV", "PM"]
    assert not systems.is_dm_only(s)


def test_atuacao_e_somente_treinada():
    assert tormenta.pericia_request(ficha(), "atuacao") is None


def test_carga_com_forca_negativa_perde_um_por_ponto():
    assert tormenta.limite_carga(ficha(atributos={"for": -2})) == 8
    assert tormenta.limite_carga(ficha(atributos={"for": 2})) == 14


def test_tamanho_muda_furtividade():
    assert tormenta.bonus_pericia(ficha(tamanho="Pequeno"), "furtividade") == 4 + 2
    assert tormenta.bonus_pericia(ficha(tamanho="Grande"), "furtividade") == 4 - 2


def test_descanso_ruim_arredonda_para_baixo():
    s = ficha(pv={"atual": 1}, pm={"atual": 0})
    assert tormenta.descansar(s, "ruim") == 0
    s["nivel"] = 7
    assert tormenta.descansar(s, "ruim") == 3


def test_limite_de_morte_com_muitos_pv():
    s = ficha(classe="Samurai", pv={"max": 30, "atual": 30})
    tormenta.sofrer_dano(s, 100)
    assert s["pv"]["atual"] == -15


# ------------------------------------------------------------------ ameaças
def glop():
    """Glop (Jogo do Ano, ND 1/4): atributo nulo e resistência negativa."""
    return normalize_sheet({
        "sistema": "tormenta20", "tipo": "ameaca", "nome": "Glop", "nd": "1/4", "criatura": "Monstro",
        "tamanho": "Pequeno", "testes": {"iniciativa": 0, "percepcao": 0, "fort": 0, "ref": 2, "von": "–5"},
        "defesa": 10, "pv": {"max": 10}, "atributos": {"for": 0, "des": 0, "con": 0, "int": "—", "sab": -5,
                                                       "car": -5},
        "acoes": [{"nome": "Pancada", "execucao": "Padrão", "teste": "+7", "dano": "1d4 mais 1d4 ácido"}],
        "tesouro": "Nenhum"})


def test_ameaca_normaliza_como_no_livro():
    s = glop()
    assert tormenta.is_ameaca(s) and systems.is_dm_only(s)
    assert s["atributos"]["int"] is None and s["atributos"]["sab"] == -5
    assert s["testes"]["von"] == -5
    assert s["pv"] == {"max": 10, "atual": 10, "temp": 0}
    assert s["xp"] == 250  # ND 1/4 × 1.000


def test_xp_por_nd():
    assert [tormenta.xp_nd(nd) for nd in ("1/2", "1", "5", "20", "S")] == [500, 1000, 5000, 20000, None]


def test_ameaca_rola_ataque_dano_testes_e_iniciativa():
    s = glop()
    assert tormenta.ameaca_ataque_request(s["acoes"][0]["teste"])["bonus"] == 7
    dano = tormenta.dano_request(s, s["acoes"][0]["dano"])
    assert (dano["qty"], dano["sides"]) == (1, 4)
    assert tormenta.ameaca_teste_request(s, "von")["bonus"] == -5
    assert systems.iniciativa_request(s)["bonus"] == 0
    assert [r[0] for r in systems.resources(s)] == ["PV", "PM"]


def test_ameaca_pericias_escritas():
    s = normalize_sheet({"sistema": "tormenta20", "tipo": "ameaca",
                         "pericias": "Conhecimento +20, Intimidação +19; Furtividade –2"})
    assert tormenta.pericias_ameaca(s) == [("Conhecimento", 20), ("Intimidação", 19), ("Furtividade", -2)]


def test_ameaca_sangra_e_morre_como_personagem():
    s = glop()
    tormenta.sofrer_dano(s, 12)
    assert systems.states(s) == [("SANGRANDO", True)]
    tormenta.sofrer_dano(s, 50)
    assert s["pv"]["atual"] == -10 and systems.states(s) == [("MORTO", True)]


def test_ameaca_de_ordem_e_de_tormenta_nao_se_confundem(tmp_path):
    from src import ordem
    from src.sheet_io import create_new_threat
    t20 = create_new_threat("Orc", str(tmp_path / "orc.json"), tormenta.SYSTEM)
    assert tormenta.is_ameaca(t20) and not ordem.is_ameaca(t20)
    op = create_new_threat("Zumbi", str(tmp_path / "z.json"), ordem.SYSTEM)
    assert ordem.is_ameaca(op) and not tormenta.is_ameaca(op)


def test_numeros_com_travessao_do_livro():
    from src.sheet_io import to_int
    assert to_int("–5") == -5 and to_int("−3") == -3 and to_int("+4") == 4
