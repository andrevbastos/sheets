"""Exporta uma ficha de Tormenta 20 para a ficha oficial em PDF (T20 - Ficha Editável Jogo do Ano).

O modelo fica em sistemas/tormenta-20/ (fora do git, como os livros). `campos(sheet)` monta o texto de
cada campo do formulário a partir das regras de `src/tormenta.py`; `exportar()` preenche o PDF.

Os campos continuam editáveis no PDF. Caixas de texto grandes (poderes, magias, anotações) diminuem a
fonte quando o texto não cabe; poderes que não cabem nem com a fonte mínima continuam nas Anotações.
"""
import math
import os
import re

from src import tormenta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELO_T20 = os.path.join(RAIZ, "sistemas", "tormenta-20", "T20 - Ficha Editável Jogo do Ano.pdf")

FONTE_PADRAO = 7.0  # tamanho das caixas de texto no modelo
FONTE_MINIMA = 5.0  # abaixo disso fica difícil de ler impresso
_LARGURA_MEDIA = 0.5  # largura média de um caractere da Helvetica, em em (texto em português)
_ENTRELINHA = 1.16  # altura da linha da Helvetica (bbox), em em

MAX_ATAQUES = 5
MAX_ITENS = 17

# Campo de "total" de cada perícia, na ordem de tormenta.PERICIAS (a mesma da ficha do livro).
_TOTAL_PERICIA = {"oficio": "Ofício 1", "oficio2": "Ofício 2"}
_TIPO_OFICIO = {"oficio": "Tipo do Ofício1", "oficio2": "Tipo do Ofício 2"}

CAMPO_RACA_ORIGEM = "Habilidades de raça e origem"
CAMPO_PODERES = "Habilidades de Classe e poderes"
CAMPO_MAGIAS = "Magias"
CAMPO_ANOTACOES = "Anotações"
CAIXAS_DE_TEXTO = (CAMPO_RACA_ORIGEM, CAMPO_PODERES, CAMPO_MAGIAS, CAMPO_ANOTACOES, "Descrição",
                   "Proficiências e outras características")


def _sinal(n: int) -> str:
    return f"+{n}" if n >= 0 else f"–{abs(n)}"


def _paragrafo(texto: str) -> str:
    """Junta as quebras de linha soltas (texto copiado do livro) e mantém as linhas em branco."""
    partes = re.split(r"\n\s*\n", str(texto or "").strip())
    return "\n\n".join(" ".join(p.split()) for p in partes if p.strip())


def _suffix(indice: int) -> str:
    return "" if indice == 0 else f"_{indice + 1}"


# ------------------------------------------------------------------ texto de cada campo
def _ataque(sheet, atk):
    """(bônus, dano) como aparecem na ficha: '+7' e '1d3+1', com perícia e sigla já trocadas por número."""
    texto = atk["ataque"].strip()
    req = tormenta.ataque_request(sheet, texto) if texto not in ("", "-", "—") else None
    bonus = _sinal(req["bonus"]) if req else ("" if texto in ("-", "—") else texto)

    def troca(m):
        valor = tormenta.attr(sheet, tormenta._POR_SIGLA[m.group(2).upper()])
        valor = -valor if m.group(1) in ("-", "−") else valor
        return _sinal(valor).replace("–", "-")
    dano = re.sub(r"([+\-−])\s*(FOR|DES|CON|INT|SAB|CAR)(?![A-Za-zÀ-ÿ])", troca, atk["dano"], flags=re.I)
    dano = re.sub(r"\+0(?!\d)", "", re.sub(r"\+-", "-", dano))
    return bonus, dano


def _bloco_poder(p) -> str:
    origem = f" ({p['origem']})" if p["origem"] else ""
    detalhes = _paragrafo(p["detalhes"])
    return f"{p['nome']}{origem}: {detalhes}" if detalhes else f"{p['nome']}{origem}"


def _e_raca_ou_origem(p) -> bool:
    return tormenta._plain(p["origem"]).startswith(("raca", "origem"))


def _bloco_magia(sheet, m) -> str:
    custo = tormenta.custo_magia(m["circulo"])
    escola = f", {m['escola']}" if m["escola"] else ""
    cabeca = f"{m['nome']} ({m['circulo']}º círculo{escola}, {custo} PM)"
    descricao = _paragrafo(m["descricao"])
    return f"{cabeca}: {descricao}" if descricao else cabeca


def blocos_poderes(sheet):
    """(raça e origem, classe e demais) — listas de parágrafos, um por poder."""
    raca = [_bloco_poder(p) for p in sheet["poderes"] if _e_raca_ou_origem(p)]
    outros = [_bloco_poder(p) for p in sheet["poderes"] if not _e_raca_ou_origem(p)]
    return raca, outros


def blocos_anotacoes(sheet):
    """Descrição dos ataques (o PDF só tem colunas curtas) e as anotações da ficha."""
    blocos = []
    descritos = [a for a in sheet["ataques"] if a["descricao"].strip()]
    if descritos:
        blocos.append("ATAQUES\n" + "\n".join(f"{a['nome']}: {_paragrafo(a['descricao'])}" for a in descritos))
    extras = sheet["ataques"][MAX_ATAQUES:]
    if extras:
        blocos.append("OUTROS ATAQUES\n" + "\n".join(
            f"{a['nome']}: ataque {b}, dano {d}, crítico {a['critico']}"
            for a in extras for b, d in [_ataque(sheet, a)]))
    if sheet["anotacoes"].strip():
        blocos.append(sheet["anotacoes"].strip())
    return blocos


def campos(sheet) -> dict:
    """Nome do campo do PDF (já decodificado, com acentos) -> texto. A ficha já deve estar normalizada."""
    nivel, metade = sheet["nivel"], tormenta.metade_nivel(sheet)
    c = {
        "Nome do Personagem": sheet["nome"],
        "Nome do Jogador": sheet["jogador"],
        "Raça do Personagem": sheet["raca"],
        "Origem do Personagem": sheet["origem"],
        "Classe(s) do personagem": sheet["classe"],
        "Nível": str(nivel),
        "Divindade que o personagem segue": sheet["divindade"],
        "Pontos de Vida máximos": str(sheet["pv"]["max"]),
        "Pontos de Vida atuais": str(sheet["pv"]["atual"]),
        "Pontos de Mana máximos": str(sheet["pm"]["max"]),
        "Pontos de Mana atuais": str(sheet["pm"]["atual"]),
        "Experiência total do personagem": str(sheet["experiencia"]),
        "Tamanho do personagem": sheet["tamanho"],
        # Tabela 1-21 (p. 106): o modificador de manobras é o de Furtividade com o sinal trocado
        "Bonus de furtividade": _sinal(tormenta.FURTIVIDADE_TAMANHO.get(sheet["tamanho"], 0)),
        "Bônus em manobras de combate pelo tamanho": _sinal(-tormenta.FURTIVIDADE_TAMANHO.get(sheet["tamanho"], 0)),
        "Deslocamento do personagem": f"{tormenta.deslocamento(sheet)}m",
        "Proficiências e outras características": sheet["proficiencias"],
        "Descrição": sheet["aparencia"],
        "Tibares": str(sheet["inventario"]["dinheiro"]),
        "Limite de carga": str(tormenta.carga_max(sheet)),
    }
    for key, _, nome in tormenta.ATRIBUTOS:
        c[nome] = str(tormenta.attr(sheet, key))

    for i, (key, nome, atributo, *_) in enumerate(tormenta.PERICIAS):
        p, s = sheet["pericias"][key], _suffix(i)
        treino = tormenta.bonus_treino(nivel) if p["treinado"] else 0
        outros = tormenta.bonus_pericia(sheet, key) - metade - tormenta.attr(sheet, atributo) - treino
        c[_TOTAL_PERICIA.get(key, nome)] = _sinal(tormenta.bonus_pericia(sheet, key))
        c["1/2 do Nível" + s] = str(metade)
        c["Atributo chave" + s] = str(tormenta.attr(sheet, atributo))
        c["Treinamento" + s] = str(treino) if treino else ""
        c["Outros modificadores" + s] = str(outros) if outros else ""
        if key in _TIPO_OFICIO:
            c[_TIPO_OFICIO[key]] = p.get("nome", "")

    for n, atk in enumerate(sheet["ataques"][:MAX_ATAQUES], 1):
        bonus, dano = _ataque(sheet, atk)
        c[f"Ataque {n}"] = atk["nome"]
        c[f"Bônus do ataque {n}"] = bonus
        c[f"Dano causado pelo ataque {n}"] = dano
        c[f"Margem de crítico e multiplicador {n}"] = atk["critico"]

    d = sheet["defesa"]
    c.update({
        "Defesa total": str(tormenta.defesa(sheet)),
        "Mod. de Des. na defesa": str(tormenta.attr(sheet, "destreza")),
        "Bônus de armadura": str(d["armadura"]) if d["armadura"] else "",
        "Bônus de escudo": str(d["escudo"]) if d["escudo"] else "",
        "Outros modificadores na defesa": str(d["outros"]) if d["outros"] else "",
        "Penalidade de armadura": str(tormenta.penalidade_armadura(sheet)) if tormenta.penalidade_armadura(sheet) else "",
        "Armadura equipada pelo personagem": d["descricao"],
    })

    for n, item in enumerate(sheet["inventario"]["itens"][:MAX_ITENS], 1):
        c[f"Item {n}"] = item["nome"]
        c[f"Slots Item {n}"] = f"{item['espacos']:g}"

    atributo = tormenta.atributo_magia(sheet)
    if atributo:
        c["Atributo Chave"] = tormenta.SIGLAS[atributo]
        c["Modificador"] = _sinal(tormenta.attr(sheet, atributo))
        c["Teste de resistências"] = str(tormenta.cd_magia(sheet))
    c[CAMPO_MAGIAS] = "\n\n".join(_bloco_magia(sheet, m) for m in sheet["magias"]["lista"])
    return c


# ------------------------------------------------------------------ caber o texto na caixa
def linhas_estimadas(texto: str, largura: float, fonte: float) -> int:
    por_linha = max(1, int(largura / (fonte * _LARGURA_MEDIA)))
    return sum(max(1, math.ceil(len(linha) / por_linha)) for linha in texto.split("\n"))


def cabe(texto: str, largura: float, altura: float, fonte: float) -> bool:
    return linhas_estimadas(texto, largura, fonte) * fonte * _ENTRELINHA <= altura


def dividir(blocos, largura, altura, fonte=FONTE_MINIMA):
    """Quantos blocos (do começo) cabem na caixa com essa fonte: (os que cabem, os que sobram)."""
    for n in range(len(blocos), 0, -1):
        if cabe("\n\n".join(blocos[:n]), largura, altura, fonte):
            return blocos[:n], blocos[n:]
    return [], list(blocos)


# ------------------------------------------------------------------ PDF
def _decodifica(nome: str) -> str:
    """O modelo guarda os nomes com acentos escritos como '#C3#A7' (bytes UTF-8)."""
    return re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]),
                  nome.encode("latin-1", "replace")).decode("utf-8", "replace")


def _caixas(reader):
    """Nome decodificado -> (largura, altura) útil das caixas de texto grandes."""
    tamanhos = {}
    for page in reader.pages:
        for annot in page.get("/Annots") or []:
            a = annot.get_object()
            nome = _decodifica(str(a.get("/T", "")))
            if nome in CAIXAS_DE_TEXTO:
                x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
                tamanhos[nome] = (abs(x1 - x0) - 4, abs(y1 - y0) - 2)  # margens que o pypdf usa
    return tamanhos


def exportar(sheet: dict, saida: str, modelo: str = MODELO_T20) -> str:
    """Preenche o modelo com a ficha (normalizada) e grava em `saida`. Devolve o caminho gravado."""
    if sheet.get("sistema") != tormenta.SYSTEM or tormenta.is_ameaca(sheet):
        raise ValueError("Só fichas de jogador de Tormenta 20 podem ser exportadas para PDF.")
    if not os.path.exists(modelo):
        raise FileNotFoundError(f"Modelo da ficha não encontrado: {modelo}")
    from pypdf import PdfReader, PdfWriter  # tardio: só a exportação precisa do pypdf
    from pypdf.generic import NameObject, TextStringObject
    from pypdf.generic import _appearance_stream as _aparencia

    reader = PdfReader(modelo)
    writer = PdfWriter(clone_from=reader)
    caixas = _caixas(reader)
    valores = campos(sheet)

    # Poderes: o que não cabe em raça e origem vai para a caixa de classe (que costuma ter espaço);
    # o que não cabe nela nem com a fonte mínima continua nas Anotações.
    raca, outros = blocos_poderes(sheet)
    raca, resto = dividir(raca, *caixas[CAMPO_RACA_ORIGEM])
    outros, sobra = dividir(outros + resto, *caixas[CAMPO_PODERES])
    valores[CAMPO_RACA_ORIGEM] = "\n\n".join(raca)
    valores[CAMPO_PODERES] = "\n\n".join(outros)
    anotacoes = blocos_anotacoes(sheet)
    if sobra:
        anotacoes.insert(0, "PODERES (continuação)\n" + "\n\n".join(sobra))
    valores[CAMPO_ANOTACOES] = "\n\n".join(anotacoes)

    # Caixas grandes com fonte 0: o pypdf quebra as linhas e diminui a fonte até caber. Ele começa em
    # 12pt; aqui começa no tamanho do modelo, para caixas com pouco texto não ficarem com letra enorme.
    nomes = {_decodifica(nome): nome for nome in reader.get_fields()}
    for page in writer.pages:
        for annot in page.get("/Annots") or []:
            a = annot.get_object()
            if _decodifica(str(a.get("/T", ""))) in CAIXAS_DE_TEXTO:
                a[NameObject("/DA")] = TextStringObject("0 0 0 rg /He 0 Tf")
    original = getattr(_aparencia, "DEFAULT_FONT_SIZE_IN_MULTILINE", None)
    _aparencia.DEFAULT_FONT_SIZE_IN_MULTILINE = FONTE_PADRAO
    try:
        for page in writer.pages:
            writer.update_page_form_field_values(page, {nomes[k]: v for k, v in valores.items() if k in nomes},
                                                 auto_regenerate=False)
    finally:
        if original is not None:
            _aparencia.DEFAULT_FONT_SIZE_IN_MULTILINE = original
    writer.set_need_appearances_writer(False)

    os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)
    with open(saida, "wb") as arquivo:
        writer.write(arquivo)
    return saida
