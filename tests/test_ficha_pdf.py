"""Exportação da ficha de Tormenta 20 para a ficha oficial em PDF."""
import os

import pytest

from main import fichas_para_exportar
from src import ficha_pdf
from src.sheet_io import normalize_sheet


def ficha(**kw):
    base = {"sistema": "tormenta20", "nome": "Raskol", "classe": "Bucaneiro", "nivel": 2,
            "atributos": {"forca": 2, "destreza": 4, "carisma": 4},
            "pericias": {"pontaria": {"treinado": True}, "diplomacia": {"outros": 2},
                         "oficio": {"treinado": True, "nome": "Armas"}},
            "defesa": {"outros": 2},
            "ataques": [{"nome": "Desarmado", "ataque": "Luta", "dano": "1d3+FOR", "critico": "20"},
                        {"nome": "Pistola", "ataque": "Pontaria +1", "dano": "2d6+6", "critico": "19/x3",
                         "descricao": "Recarregar: ação padrão."},
                        {"nome": "Cura", "ataque": "-", "dano": "1d8+1", "critico": "-"}],
            "poderes": [{"nome": "Sortudo", "origem": "Origem", "detalhes": "Rola de\nnovo."},
                        {"nome": "Evasão", "origem": "Classe", "detalhes": "Sem dano."}]}
    base.update(kw)
    return normalize_sheet(base)


def test_cabecalho_atributos_e_recursos():
    c = ficha_pdf.campos(ficha())
    assert c["Nome do Personagem"] == "Raskol"
    assert c["Nível"] == "2"
    assert c["Força"] == "2" and c["Destreza"] == "4"
    assert c["Pontos de Vida máximos"] == "20"  # 16 + 4 (Con 0)
    assert c["Pontos de Mana máximos"] == "6"
    assert c["Defesa total"] == "16" and c["Mod. de Des. na defesa"] == "4"
    assert c["Deslocamento do personagem"] == "9m"


def test_pericias_separadas_nas_colunas_da_ficha():
    c = ficha_pdf.campos(ficha())
    # Pontaria é a 26ª perícia da ficha: total = ½ nível + atributo + treino
    assert (c["Pontaria"], c["1/2 do Nível_26"], c["Atributo chave_26"], c["Treinamento_26"]) == ("+7", "1", "4", "2")
    assert c["Outros modificadores_26"] == ""
    assert (c["Diplomacia"], c["Outros modificadores_8"], c["Treinamento_8"]) == ("+7", "2", "")
    assert c["Acrobacia"] == "+5" and c["1/2 do Nível"] == "1"  # a primeira não tem sufixo
    assert c["Tipo do Ofício1"] == "Armas" and c["Ofício 1"] == "+3"


def test_ataques_com_pericia_e_atributo_trocados_por_numero():
    c = ficha_pdf.campos(ficha())
    assert (c["Bônus do ataque 1"], c["Dano causado pelo ataque 1"]) == ("+3", "1d3+2")
    assert (c["Bônus do ataque 2"], c["Dano causado pelo ataque 2"]) == ("+8", "2d6+6")
    assert c["Margem de crítico e multiplicador 2"] == "19/x3"
    assert c["Bônus do ataque 3"] == ""  # habilidade sem teste de ataque


def test_dano_sem_bonus_nao_fica_com_mais_zero():
    s = ficha(atributos={"forca": 0})
    assert ficha_pdf.campos(s)["Dano causado pelo ataque 1"] == "1d3"


def test_poderes_divididos_e_descricoes_nas_anotacoes():
    s = ficha()
    raca, outros = ficha_pdf.blocos_poderes(s)
    assert raca == ["Sortudo (Origem): Rola de novo."]  # quebra de linha solta vira espaço
    assert outros == ["Evasão (Classe): Sem dano."]
    assert ficha_pdf.blocos_anotacoes(s) == ["ATAQUES\nPistola: Recarregar: ação padrão."]


def test_magias_com_atributo_cd_e_custo():
    s = ficha(magias={"atributo": "sabedoria", "lista": [{"nome": "Controlar Plantas", "circulo": 1,
                                                          "descricao": "Enreda."}]},
              atributos={"sabedoria": 2})
    c = ficha_pdf.campos(s)
    assert (c["Atributo Chave"], c["Modificador"], c["Teste de resistências"]) == ("SAB", "+2", "13")
    assert c["Magias"] == "Controlar Plantas (1º círculo, 1 PM): Enreda."


def test_dividir_manda_para_frente_o_que_nao_cabe():
    blocos = ["a" * 100] * 10
    cabem, sobram = ficha_pdf.dividir(blocos, largura=100, altura=60, fonte=5)
    assert cabem and sobram and cabem + sobram == blocos
    assert ficha_pdf.dividir(["curto"], 100, 60) == (["curto"], [])


def test_so_exporta_ficha_de_jogador_de_tormenta(tmp_path):
    with pytest.raises(ValueError):
        ficha_pdf.exportar(normalize_sheet({"sistema": "ordem"}), str(tmp_path / "x.pdf"))


def test_pasta_vira_os_json_dentro_dela(tmp_path):
    for nome in ("b.json", "a.json", "notas.txt"):
        (tmp_path / nome).write_text("{}", encoding="utf-8")
    assert fichas_para_exportar([str(tmp_path)]) == [str(tmp_path / "a.json"), str(tmp_path / "b.json")]


@pytest.mark.skipif(not os.path.exists(ficha_pdf.MODELO_T20), reason="modelo da ficha fora do git")
def test_exporta_pdf_preenchido(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    saida = ficha_pdf.exportar(ficha(), str(tmp_path / "Raskol.pdf"))
    lidos = {ficha_pdf._decodifica(k): v.get("/V") for k, v in pypdf.PdfReader(saida).get_fields().items()}
    assert lidos["Nome do Personagem"] == "Raskol"
    assert lidos["Pontaria"] == "+7"
    assert "Evasão" in lidos["Habilidades de Classe e poderes"]
