"""Ficha de Tormenta 20 (edição Jogo do Ano): atributos, perícias, regras automáticas e normalização.

As regras vêm de sistemas/tormenta-20/Tormenta 20 - Jogo do Ano.pdf; as páginas citadas são as
impressas no livro (página do PDF − 6). `apply_rules(sheet)` grava os valores derivados na própria
ficha, então o JSON salvo e o que a rede envia já vêm calculados.

Nesta edição o atributo é usado direto (For 2 soma +2, p. 17). A raça já está somada no valor
digitado: muitas raças deixam o jogador escolher onde vão os +1 (Tabela 1-2, p. 18).
"""
import copy
import re
import unicodedata

SYSTEM = "tormenta20"

# (chave, sigla, nome) — p. 17
ATRIBUTOS = [("forca", "FOR", "Força"), ("destreza", "DES", "Destreza"), ("constituicao", "CON", "Constituição"),
             ("inteligencia", "INT", "Inteligência"), ("sabedoria", "SAB", "Sabedoria"), ("carisma", "CAR", "Carisma")]
NOMES = {attr: nome for attr, _, nome in ATRIBUTOS}
SIGLAS = {attr: sigla for attr, sigla, _ in ATRIBUTOS}
ATRIBUTO_MIN, ATRIBUTO_MAX = -5, 20

# (chave, nome, atributo, somente treinada, penalidade de armadura) — capítulo 2 e ficha oficial.
# Ofício aparece duas vezes, como na ficha do livro (cada um com o nome do ofício).
PERICIAS = [
    ("acrobacia", "Acrobacia", "destreza", False, True),
    ("adestramento", "Adestramento", "carisma", True, False),
    ("atletismo", "Atletismo", "forca", False, False),
    ("atuacao", "Atuação", "carisma", False, False),
    ("cavalgar", "Cavalgar", "destreza", False, False),
    ("conhecimento", "Conhecimento", "inteligencia", True, False),
    ("cura", "Cura", "sabedoria", False, False),
    ("diplomacia", "Diplomacia", "carisma", False, False),
    ("enganacao", "Enganação", "carisma", False, False),
    ("fortitude", "Fortitude", "constituicao", False, False),
    ("furtividade", "Furtividade", "destreza", False, True),
    ("guerra", "Guerra", "inteligencia", True, False),
    ("iniciativa", "Iniciativa", "destreza", False, False),
    ("intimidacao", "Intimidação", "carisma", False, False),
    ("intuicao", "Intuição", "sabedoria", False, False),
    ("investigacao", "Investigação", "inteligencia", False, False),
    ("jogatina", "Jogatina", "carisma", True, False),
    ("ladinagem", "Ladinagem", "destreza", True, True),
    ("luta", "Luta", "forca", False, False),
    ("misticismo", "Misticismo", "inteligencia", True, False),
    ("nobreza", "Nobreza", "inteligencia", True, False),
    ("oficio", "Ofício", "inteligencia", True, False),
    ("oficio2", "Ofício", "inteligencia", True, False),
    ("percepcao", "Percepção", "sabedoria", False, False),
    ("pilotagem", "Pilotagem", "destreza", True, False),
    ("pontaria", "Pontaria", "destreza", False, False),
    ("reflexos", "Reflexos", "destreza", False, False),
    ("religiao", "Religião", "sabedoria", True, False),
    ("sobrevivencia", "Sobrevivência", "sabedoria", False, False),
    ("vontade", "Vontade", "sabedoria", False, False),
]
PERICIA_ATRIBUTO = {key: attr for key, _, attr, *_ in PERICIAS}
PERICIA_NOME = {key: nome for key, nome, *_ in PERICIAS}
PERICIAS_ARMADURA = {key for key, *_, armadura in PERICIAS if armadura}
PERICIAS_TREINADAS = {key for key, _, _, so_treinada, _ in PERICIAS if so_treinada}
OFICIOS = ("oficio", "oficio2")

NIVEL_MAX = 20

# Classe: (nome, PV iniciais, PV por nível, PM por nível, atributo das magias ou None) — capítulo 1
CLASSES = {
    "arcanista": ("Arcanista", 8, 2, 6, "inteligencia"),   # p. 37 (feiticeiro usa Carisma: escolha na aba)
    "barbaro": ("Bárbaro", 24, 6, 3, None),                # p. 41
    "bardo": ("Bardo", 12, 3, 4, "carisma"),               # p. 44
    "bucaneiro": ("Bucaneiro", 16, 4, 3, None),            # p. 47
    "cacador": ("Caçador", 16, 4, 4, None),                # p. 50
    "cavaleiro": ("Cavaleiro", 20, 5, 3, None),            # p. 53
    "clerigo": ("Clérigo", 16, 4, 5, "sabedoria"),         # p. 57
    "druida": ("Druida", 16, 4, 4, "sabedoria"),           # p. 61
    "guerreiro": ("Guerreiro", 20, 5, 3, None),            # p. 65
    "inventor": ("Inventor", 12, 3, 4, None),              # p. 68
    "ladino": ("Ladino", 12, 3, 4, None),                  # p. 73
    "lutador": ("Lutador", 20, 5, 3, None),                # p. 76
    "nobre": ("Nobre", 16, 4, 4, None),                    # p. 79
    "paladino": ("Paladino", 20, 5, 3, None),              # p. 82
}

# Tabela 1-2 (p. 18): nomes para a lista; os modificadores ficam no texto de ajuda
RACAS = ["Humano", "Anão", "Dahllan", "Elfo", "Goblin", "Lefou", "Minotauro", "Qareen", "Golem", "Hynne", "Kliren",
         "Medusa", "Osteon", "Sereia/Tritão", "Sílfide", "Suraggel (aggelus)", "Suraggel (sulfure)", "Trog"]
TAMANHOS = ["Minúsculo", "Pequeno", "Médio", "Grande", "Enorme", "Colossal"]  # p. 106

# Custo em PM de cada círculo (Tabela 4-1, p. 170)
CUSTO_CIRCULO = {1: 1, 2: 3, 3: 6, 4: 10, 5: 15}

# Condições de descanso (p. 106): multiplicador do nível recuperado em PV e PM
DESCANSOS = [("ruim", "Ruim", 0.5), ("normal", "Normal", 1), ("confortavel", "Confortável", 2),
             ("luxuosa", "Luxuosa", 3)]


def _plain(text) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return text.strip().lower()


# ------------------------------------------------------------------ regras
def attr(sheet, key) -> int:
    return sheet["atributos"][key]["valor"]


def class_key(sheet):
    """Chave da classe reconhecida no texto ("Guerreiro", "guerreira 3"...) ou None."""
    for palavra in re.findall(r"[a-z]+", _plain(sheet.get("classe"))):
        if palavra in CLASSES:
            return palavra
        if palavra.endswith("a") and palavra[:-1] + "o" in CLASSES:  # guerreira, clériga...
            return palavra[:-1] + "o"
        if palavra.endswith("a") and palavra[:-1] in CLASSES:  # caçadora, inventora
            return palavra[:-1]
    return None


def metade_nivel(sheet) -> int:
    return sheet["nivel"] // 2


def bonus_treino(nivel: int) -> int:
    """Bônus de perícia treinada: +2 do 1º ao 6º nível, +4 do 7º ao 14º, +6 do 15º em diante (p. 114)."""
    return 6 if nivel >= 15 else 4 if nivel >= 7 else 2


def carga_max(sheet) -> int:
    """10 espaços +2 por ponto de Força (–1 por ponto negativo) (p. 141)."""
    forca = attr(sheet, "forca")
    return max(0, 10 + (2 * forca if forca >= 0 else forca))


def espacos_usados(sheet) -> int:
    return sum(item["espacos"] for item in sheet["inventario"]["itens"])


def sobrecarregado(sheet) -> bool:
    return espacos_usados(sheet) > carga_max(sheet)


def penalidade_armadura(sheet) -> int:
    """Penalidade da armadura/escudo digitada (número ≤ 0) e –5 se sobrecarregado (p. 141)."""
    return -abs(sheet["defesa"]["penalidade"]) + (-5 if sobrecarregado(sheet) else 0)


def bonus_pericia(sheet, key) -> int:
    """Metade do nível + atributo-chave + treino (se treinado) + outros (p. 114) + penalidade de armadura."""
    p = sheet["pericias"][key]
    bonus = metade_nivel(sheet) + attr(sheet, PERICIA_ATRIBUTO[key]) + p["outros"]
    if p["treinado"]:
        bonus += bonus_treino(sheet["nivel"])
    if key in PERICIAS_ARMADURA:
        bonus += penalidade_armadura(sheet)
    return bonus


def defesa(sheet) -> int:
    """10 + Destreza + armadura + escudo (p. 106) + outros."""
    d = sheet["defesa"]
    return 10 + attr(sheet, "destreza") + d["armadura"] + d["escudo"] + d["outros"]


def deslocamento(sheet) -> int:
    """Deslocamento em metros; sobrecarregado perde 3m (p. 141)."""
    return max(0, sheet["deslocamento"] - (3 if sobrecarregado(sheet) else 0))


def pv_max_classe(sheet):
    """PV iniciais + Con, e PV por nível + Con a cada nível depois do 1º (capítulo 1). None sem classe."""
    key = class_key(sheet)
    if key is None:
        return None
    _, inicial, por_nivel, _, _ = CLASSES[key]
    con = attr(sheet, "constituicao")
    return inicial + con + (sheet["nivel"] - 1) * (por_nivel + con)


def pm_max_classe(sheet):
    """PM por nível × nível (capítulo 1). None sem classe."""
    key = class_key(sheet)
    return None if key is None else CLASSES[key][3] * sheet["nivel"]


def limite_morte(sheet) -> int:
    """Morre com –10 PV ou com um negativo igual à metade dos PV totais, o que for mais baixo (p. 236)."""
    return -max(10, sheet["pv"]["max"] // 2)


def atributo_magia(sheet):
    """Atributo escolhido na aba Magias ou, se vazio, o da classe conjuradora. None se não há."""
    escolhido = sheet["magias"]["atributo"]
    if escolhido in NOMES:
        return escolhido
    key = class_key(sheet)
    return CLASSES[key][4] if key else None


def cd_magia(sheet):
    """CD para resistir: 10 + metade do nível + atributo (p. 227). None sem atributo."""
    a = atributo_magia(sheet)
    return None if a is None else 10 + metade_nivel(sheet) + attr(sheet, a) + sheet["magias"]["cd_outros"]


def custo_magia(circulo) -> int:
    return CUSTO_CIRCULO.get(circulo, 0)


def recuperacao(sheet, condicao) -> int:
    """PV e PM recuperados numa noite de descanso (p. 106): ½, 1, 2 ou 3 × nível (mínimo 1)."""
    mult = next(m for key, _, m in DESCANSOS if key == condicao)
    return max(1, int(sheet["nivel"] * mult))


def descansar(sheet, condicao):
    """Noite de descanso: recupera PV e PM sem passar do máximo (p. 106)."""
    valor = recuperacao(sheet, condicao)
    for key in ("pv", "pm"):
        r = sheet[key]
        r["atual"] = max(r["atual"], min(r["max"], r["atual"] + valor))
    if sheet["pv"]["atual"] > 0:
        sheet["estabilizado"] = False


# ------------------------------------------------------------------ vida
def sofrer_dano(sheet, valor: int):
    """Pontos temporários são os primeiros a serem gastos (p. 106). PV podem ficar negativos (p. 236)."""
    pv = sheet["pv"]
    absorvido = min(pv["temp"], valor)
    pv["temp"] -= absorvido
    pv["atual"] = max(limite_morte(sheet), pv["atual"] - (valor - absorvido))
    if valor > absorvido:
        sheet["estabilizado"] = False  # perder PV de novo volta a sangrar (p. 236)


def curar(sheet, valor: int):
    pv = sheet["pv"]
    pv["atual"] = min(pv["max"], pv["atual"] + valor)
    if pv["atual"] > 0:
        sheet["estabilizado"] = False


def gastar_pm(sheet, valor: int):
    """PM temporários saem primeiro; não dá para ficar negativo (p. 106)."""
    pm = sheet["pm"]
    absorvido = min(pm["temp"], valor)
    pm["temp"] -= absorvido
    pm["atual"] = max(0, pm["atual"] - (valor - absorvido))


def estado_pv(sheet):
    """'morto', 'sangrando', 'estavel' ou None (p. 236)."""
    pv = sheet["pv"]
    if pv["max"] <= 0 or pv["atual"] > 0:
        return None
    if pv["atual"] <= limite_morte(sheet):
        return "morto"
    return "estavel" if sheet["estabilizado"] else "sangrando"


def estados_texto(sheet):
    """[(texto, grave)] para a barra lateral do mestre."""
    estado = estado_pv(sheet)
    if estado == "morto":
        return [("MORTO", True)]
    if estado == "sangrando":
        return [("SANGRANDO", True)]
    if estado == "estavel":
        return [("ESTÁVEL", False)]
    return []


# ------------------------------------------------------------------ rolagens
_POR_SIGLA = {sigla: a for a, sigla in SIGLAS.items()}
_POR_PERICIA = {_plain(nome): key for key, nome, *_ in PERICIAS if key != "oficio2"}
_SIGLA_RE = re.compile(r"(?<![A-Za-zÀ-ÿ])(FOR|DES|CON|INT|SAB|CAR)(?![A-Za-zÀ-ÿ])", re.I)
_PALAVRA_RE = re.compile(r"[A-Za-zÀ-ÿ]+")
_NUM_RE = re.compile(r"([+\-−]?)\s*(\d+)")


def teste_request(bonus: int, label: str) -> dict:
    return {"sides": 20, "qty": 1, "mode": "normal", "extra": 0, "bonus": bonus, "label": label}


def nome_pericia(sheet, key) -> str:
    if key in OFICIOS and sheet["pericias"][key]["nome"]:
        return f"Ofício ({sheet['pericias'][key]['nome']})"
    return PERICIA_NOME[key]


def pericia_request(sheet, key) -> dict:
    return teste_request(bonus_pericia(sheet, key), nome_pericia(sheet, key))


def atributo_request(sheet, key) -> dict:
    return teste_request(attr(sheet, key), f"Teste de {NOMES[key]}")


def iniciativa_request(sheet, label=None) -> dict:
    return teste_request(bonus_pericia(sheet, "iniciativa"), label or f"{sheet.get('nome', '')} · Iniciativa")


def sangrando_request(sheet) -> dict:
    """No início do turno, sangrando: teste de Constituição CD 15 (p. 236)."""
    return teste_request(attr(sheet, "constituicao"), "Constituição CD 15 (sangrando)")


def _numeros(texto) -> int:
    return sum(int(n) * (-1 if s in ("-", "−") else 1) for s, n in _NUM_RE.findall(texto))


def ataque_request(sheet, text, label="Ataque"):
    """Teste de ataque escrito à mão: '+7', 'Luta', 'Pontaria +1' (perícia + extra) (p. 230).

    None se o texto não tiver número nem perícia."""
    text = str(text or "").strip()
    pericia = next((_POR_PERICIA[_plain(p)] for p in _PALAVRA_RE.findall(text) if _plain(p) in _POR_PERICIA), None)
    resto = _PALAVRA_RE.sub("", text)
    if pericia:
        return teste_request(bonus_pericia(sheet, pericia) + _numeros(resto), label)
    if _NUM_RE.search(resto):
        return teste_request(_numeros(resto), label)
    return None


def dano_request(sheet, text, label="Dano"):
    """Dano: '1d8+FOR', '2d6+3 corte' (a sigla vira o valor do atributo). None sem dados."""
    from src import dice  # tardio: dice não precisa das regras

    def troca(match):
        valor = attr(sheet, _POR_SIGLA[match.group(2).upper()])
        if match.group(1) in ("-", "−"):
            valor = -valor
        return f"{'+' if valor >= 0 else '-'}{abs(valor)}"

    texto = re.sub(r"([+\-−])\s*(FOR|DES|CON|INT|SAB|CAR)(?![A-Za-zÀ-ÿ])", troca, str(text or ""), flags=re.I)
    req = dice.parse_dice(texto)
    return {**req, "label": label} if req else None


# ------------------------------------------------------------------ aplicar regras
def apply_rules(sheet: dict) -> dict:
    """Grava na ficha (no lugar) tudo o que as regras definem. Devolve a própria ficha."""
    sheet["nivel"] = max(1, min(sheet.get("nivel", 1), NIVEL_MAX))
    for key in ("pv", "pm"):
        maximo = (pv_max_classe if key == "pv" else pm_max_classe)(sheet)
        r = sheet[key]
        if maximo is not None:
            r["max"] = max(0, maximo + r["bonus"])
        r["temp"] = max(0, r["temp"])
    sheet["pv"]["atual"] = max(limite_morte(sheet), min(sheet["pv"]["atual"], sheet["pv"]["max"]))
    sheet["pm"]["atual"] = max(0, min(sheet["pm"]["atual"], sheet["pm"]["max"]))
    if sheet["pv"]["atual"] > 0:
        sheet["estabilizado"] = False
    for key, *_ in PERICIAS:
        sheet["pericias"][key]["bonus"] = bonus_pericia(sheet, key)
    sheet["defesa"]["total"] = defesa(sheet)
    inv = sheet["inventario"]
    inv["carga_max"], inv["espacos_usados"] = carga_max(sheet), espacos_usados(sheet)
    magias = sheet["magias"]
    magias["cd"] = cd_magia(sheet)
    for m in magias["lista"]:
        m["custo"] = custo_magia(m["circulo"])
    return sheet


# ------------------------------------------------------------------ normalização
def _texto(value) -> str:
    return str(value or "")


def _recurso(value, to_int) -> dict:
    r = value if isinstance(value, dict) else {}
    maximo = max(0, to_int(r.get("max"), 0))
    return {"atual": to_int(r.get("atual"), maximo), "max": maximo, "bonus": to_int(r.get("bonus"), 0),
            "temp": max(0, to_int(r.get("temp"), 0))}


def normalize(sheet: dict, to_int, to_bool, clean_list) -> dict:
    s = copy.deepcopy(sheet) if isinstance(sheet, dict) else {}
    s["sistema"] = SYSTEM
    s["nome"] = _texto(s.get("nome")) or "Sem Nome"
    cor = _texto(s.get("cor")).strip()
    s["cor"] = cor if cor.startswith("#") and len(cor) in (4, 7) else "#c0392b"
    for key in ("jogador", "raca", "origem", "classe", "divindade", "proficiencias", "anotacoes", "aparencia"):
        s[key] = _texto(s.get(key))
    s["nivel"] = max(1, min(to_int(s.get("nivel"), 1), NIVEL_MAX))
    s["experiencia"] = max(0, to_int(s.get("experiencia"), 0))
    s["tamanho"] = s.get("tamanho") if s.get("tamanho") in TAMANHOS else "Médio"
    s["deslocamento"] = max(0, to_int(s.get("deslocamento"), 9))

    attrs = s.get("atributos") if isinstance(s.get("atributos"), dict) else {}
    s["atributos"] = {}
    for a, *_ in ATRIBUTOS:
        v = attrs.get(a)
        v = v.get("valor") if isinstance(v, dict) else v
        s["atributos"][a] = {"valor": max(ATRIBUTO_MIN, min(to_int(v, 0), ATRIBUTO_MAX))}

    per = s.get("pericias") if isinstance(s.get("pericias"), dict) else {}
    s["pericias"] = {}
    for key, *_ in PERICIAS:
        p = per.get(key) if isinstance(per.get(key), dict) else {}
        s["pericias"][key] = {"treinado": to_bool(p.get("treinado")), "outros": to_int(p.get("outros"), 0)}
        if key in OFICIOS:
            s["pericias"][key]["nome"] = _texto(p.get("nome"))

    # sem "atual" (ficha nova): começa cheio, mas o máximo da classe só sai no apply_rules
    cheios = [k for k in ("pv", "pm") if not isinstance(s.get(k), dict) or "atual" not in s[k]]
    s["pv"], s["pm"] = _recurso(s.get("pv"), to_int), _recurso(s.get("pm"), to_int)
    s["estabilizado"] = to_bool(s.get("estabilizado"))

    d = s.get("defesa") if isinstance(s.get("defesa"), dict) else {}
    s["defesa"] = {k: to_int(d.get(k), 0) for k in ("armadura", "escudo", "outros", "penalidade")}
    s["defesa"]["penalidade"] = -abs(s["defesa"]["penalidade"])
    s["defesa"]["descricao"] = _texto(d.get("descricao"))

    s["ataques"] = [{"nome": _texto(a.get("nome")), "ataque": _texto(a.get("ataque")), "dano": _texto(a.get("dano")),
                     "critico": _texto(a.get("critico")), "descricao": _texto(a.get("descricao"))}
                    for a in clean_list(s.get("ataques")) if isinstance(a, dict)]

    magias = s.get("magias") if isinstance(s.get("magias"), dict) else {}
    s["magias"] = {
        "atributo": magias.get("atributo") if magias.get("atributo") in NOMES else "",
        "cd_outros": to_int(magias.get("cd_outros"), 0),
        "lista": [{"nome": _texto(m.get("nome")), "circulo": max(1, min(to_int(m.get("circulo"), 1), 5)),
                   "escola": _texto(m.get("escola")), "descricao": _texto(m.get("descricao"))}
                  for m in clean_list(magias.get("lista")) if isinstance(m, dict)],
    }
    s["poderes"] = [{"nome": _texto(p.get("nome")), "origem": _texto(p.get("origem")),
                     "detalhes": _texto(p.get("detalhes"))}
                    for p in clean_list(s.get("poderes")) if isinstance(p, dict)]

    inv = s.get("inventario") if isinstance(s.get("inventario"), dict) else {}
    s["inventario"] = {
        "dinheiro": max(0, to_int(inv.get("dinheiro"), 0)),
        "itens": [{"nome": _texto(i.get("nome")), "espacos": max(0, to_int(i.get("espacos"), 1)),
                   "descricao": _texto(i.get("descricao"))}
                  for i in clean_list(inv.get("itens")) if isinstance(i, dict)],
    }
    apply_rules(s)
    for k in cheios:
        s[k]["atual"] = s[k]["max"]
    return s
