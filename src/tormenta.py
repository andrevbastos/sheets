"""Ficha de Tormenta20 (edição Jogo do Ano): atributos, perícias, regras automáticas e normalização.

As regras vêm do livro básico Tormenta20 — Jogo do Ano (sistemas/Tormenta 20 - Jogo do Ano.pdf;
páginas impressas citadas aqui). `apply_rules(sheet)` grava os valores derivados na própria ficha,
então o JSON salvo e o que a rede envia já vêm calculados.

Na edição Jogo do Ano o atributo é o próprio modificador (FOR 2, DES 4...). Tudo sai dele:
- Perícia = ½ nível + atributo-chave + treino (+2 até o 6º nível, +4 do 7º ao 14º, +6 do 15º) + outros
  (p. 114, Tabela 2-1). Acrobacia, Furtividade e Ladinagem sofrem a penalidade de armadura; o tamanho
  dá bônus ou penalidade em Furtividade (Tabela 1-21, p. 107).
- Raças de suplemento (como o Moreau, de Ameaças de Arton) entram como texto: os bônus delas vão nos
  atributos e nos campos "outros".
- PV = PV iniciais da classe + CON no 1º nível, e (PV por nível + CON) a cada nível depois. PM = PM por
  nível × nível; Arcanista, Bardo, Clérigo, Druida e Frade somam o atributo-chave de magia (capítulo 1).
  Os dois têm um campo de bônus (poderes, raça, itens).
- Defesa = 10 + DES + armadura + escudo (p. 106). Com armadura pesada não se aplica a DES (p. 152);
  o atributo da Defesa pode ser trocado ou tirado.
- Limite de carga = 10 espaços + 2 por ponto de FOR (ou −1 por ponto de FOR negativo). Acima dele fica
  sobrecarregado (penalidade de armadura −5 e deslocamento −3m); não dá para carregar mais que o dobro
  (p. 141).
- CD de magias = 10 + ½ nível + atributo-chave. Custo em PM por círculo: 1, 3, 6, 10, 15 (p. 170).
- Com 0 PV ou menos fica inconsciente e sangrando; morre com −10 PV ou com PV negativos iguais à metade
  dos PV totais, o que for mais baixo (p. 236).
- Uma noite de descanso recupera PV e PM: ½ do nível (ruim), o nível (normal), o dobro (confortável) ou
  o triplo (luxuosa) (p. 106). Divisões arredondam para baixo (p. 226).
"""
import copy
import re
import unicodedata

SYSTEM = "tormenta20"
NIVEL_MAX = 20

# (chave, sigla, nome)
ATRIBUTOS = [("for", "FOR", "Força"), ("des", "DES", "Destreza"), ("con", "CON", "Constituição"),
             ("int", "INT", "Inteligência"), ("sab", "SAB", "Sabedoria"), ("car", "CAR", "Carisma")]
SIGLAS = {key: sigla for key, sigla, _ in ATRIBUTOS}
NOMES_ATRIBUTO = {key: nome for key, _, nome in ATRIBUTOS}
_POR_SIGLA = {sigla: key for key, sigla, _ in ATRIBUTOS}

# (chave, nome, atributo, somente treinada, penalidade de armadura) — a ordem da ficha oficial
PERICIAS = [
    ("acrobacia", "Acrobacia", "des", False, True),
    ("adestramento", "Adestramento", "car", True, False),
    ("atletismo", "Atletismo", "for", False, False),
    ("atuacao", "Atuação", "car", True, False),
    ("cavalgar", "Cavalgar", "des", False, False),
    ("conhecimento", "Conhecimento", "int", True, False),
    ("cura", "Cura", "sab", False, False),
    ("diplomacia", "Diplomacia", "car", False, False),
    ("enganacao", "Enganação", "car", False, False),
    ("fortitude", "Fortitude", "con", False, False),
    ("furtividade", "Furtividade", "des", False, True),
    ("guerra", "Guerra", "int", True, False),
    ("iniciativa", "Iniciativa", "des", False, False),
    ("intimidacao", "Intimidação", "car", False, False),
    ("intuicao", "Intuição", "sab", False, False),
    ("investigacao", "Investigação", "int", False, False),
    ("jogatina", "Jogatina", "car", True, False),
    ("ladinagem", "Ladinagem", "des", True, True),
    ("luta", "Luta", "for", False, False),
    ("misticismo", "Misticismo", "int", True, False),
    ("nobreza", "Nobreza", "int", True, False),
    ("oficio1", "Ofício", "int", True, False),
    ("oficio2", "Ofício", "int", True, False),
    ("percepcao", "Percepção", "sab", False, False),
    ("pilotagem", "Pilotagem", "des", True, False),
    ("pontaria", "Pontaria", "des", False, False),
    ("reflexos", "Reflexos", "des", False, False),
    ("religiao", "Religião", "sab", True, False),
    ("sobrevivencia", "Sobrevivência", "sab", False, False),
    ("vontade", "Vontade", "sab", False, False),
]
PERICIA = {key: (nome, attr, so_treinada, armadura) for key, nome, attr, so_treinada, armadura in PERICIAS}
OFICIOS = ("oficio1", "oficio2")

# Classes do livro básico e do Deuses de Arton (Frade): (nome, PV iniciais, PV por nível, PM por nível, atributo-chave de magia ou None).
# A CON soma nos PV iniciais e em cada nível; o atributo-chave de magia soma no total de PM. O Arcanista
# usa INT (bruxo e mago) ou CAR (feiticeiro): escreva "Arcanista (feiticeiro)" ou escolha na aba Magias.
CLASSES = {
    "arcanista": ("Arcanista", 8, 2, 6, "int"),
    "barbaro": ("Bárbaro", 24, 6, 3, None),
    "bardo": ("Bardo", 12, 3, 4, "car"),
    "bucaneiro": ("Bucaneiro", 16, 4, 3, None),
    "cacador": ("Caçador", 16, 4, 4, None),
    "cavaleiro": ("Cavaleiro", 20, 5, 3, None),
    "clerigo": ("Clérigo", 16, 4, 5, "sab"),
    "druida": ("Druida", 16, 4, 4, "sab"),
    "frade": ("Frade", 12, 3, 6, "sab"),  # Deuses de Arton, p. 38-40
    "guerreiro": ("Guerreiro", 20, 5, 3, None),
    "inventor": ("Inventor", 12, 3, 4, None),
    "ladino": ("Ladino", 12, 3, 4, None),
    "lutador": ("Lutador", 20, 5, 3, None),
    "nobre": ("Nobre", 16, 4, 4, None),
    "paladino": ("Paladino", 20, 5, 3, None),
}
CLASS_NAMES = [c[0] for c in CLASSES.values()]

TAMANHOS = ["Minúsculo", "Pequeno", "Médio", "Grande", "Enorme", "Colossal"]
FURTIVIDADE_TAMANHO = dict(zip(TAMANHOS, (5, 2, 0, -2, -5, -10)))  # Tabela 1-21
CUSTO_CIRCULO = {1: 1, 2: 3, 3: 6, 4: 10, 5: 15}
ESCOLAS = ["Abjuração", "Adivinhação", "Convocação", "Encantamento", "Evocação", "Ilusão", "Necromancia",
           "Transmutação"]
# Descanso: quanto de PV e PM volta por nível, conforme as condições
DESCANSOS = [("ruim", "Ruim", 0.5), ("normal", "Normal", 1), ("confortavel", "Confortável", 2),
             ("luxuosa", "Luxuosa", 3)]
DESCANSO = {key: (nome, mult) for key, nome, mult in DESCANSOS}
SOBRECARGA_PENALIDADE = 5
TIPOS_HABILIDADE = ["Raça", "Origem", "Classe", "Poder", "Divindade", "Outro"]
DESCRICAO = [("aparencia", "Descrição"), ("anotacoes", "Anotações (histórico, aliados, tesouros)")]


def _plain(text) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return text.strip().lower()


# ------------------------------------------------------------------ regras
def meio_nivel(sheet) -> int:
    return sheet.get("nivel", 1) // 2


def bonus_treino(nivel: int) -> int:
    """Bônus de perícia treinada: +2 (níveis 1-6), +4 (7-14), +6 (15+)."""
    return 2 if nivel <= 6 else 4 if nivel <= 14 else 6


def attr(sheet, key) -> int:
    """Valor do atributo; um atributo nulo de criatura ("–") conta como 0 nas contas."""
    return sheet["atributos"][key] or 0


def class_key(sheet):
    """Primeira classe do livro que aparece no texto da classe ("Ladino 3 / Guerreiro 1" -> ladino)."""
    texto = _plain(sheet.get("classe"))
    for palavra in re.findall(r"[a-z]+", texto):
        if palavra in CLASSES:
            return palavra
    return None


def penalidade_armadura(sheet) -> int:
    """Penalidade de armadura e escudo, mais −5 se sobrecarregado. Valor positivo (é subtraído)."""
    d = sheet["defesa"]
    total = d["armadura_penalidade"] + d["escudo_penalidade"]
    return total + (SOBRECARGA_PENALIDADE if sobrecarregado(sheet) else 0)


def atributo_pericia(sheet, key) -> str:
    return sheet["pericias"][key]["atributo"]


def pode_usar(sheet, key) -> bool:
    """Perícias "somente treinado" não podem ser usadas sem treino."""
    return sheet["pericias"][key]["treinado"] or not PERICIA[key][2]


def bonus_pericia(sheet, key) -> int:
    p = sheet["pericias"][key]
    total = meio_nivel(sheet) + attr(sheet, atributo_pericia(sheet, key)) + p["outros"]
    if p["treinado"]:
        total += bonus_treino(sheet.get("nivel", 1))
    if PERICIA[key][3]:
        total -= penalidade_armadura(sheet)
    if key == "furtividade":
        total += FURTIVIDADE_TAMANHO.get(sheet.get("tamanho"), 0)
    return total


def nome_pericia(sheet, key) -> str:
    nome = PERICIA[key][0]
    if key in OFICIOS and sheet["pericias"][key].get("nome"):
        return f"{nome} ({sheet['pericias'][key]['nome']})"
    return nome


def pv_max_classe(sheet):
    """PV máximos pela classe e CON (sem o bônus). None se a classe não for do livro."""
    key = class_key(sheet)
    if key is None:
        return None
    _, inicial, por_nivel, _, _ = CLASSES[key]
    con, nivel = attr(sheet, "con"), sheet.get("nivel", 1)
    return max(1, inicial + con + (nivel - 1) * (por_nivel + con))


def pm_max_classe(sheet):
    """PM por nível × nível; conjuradores somam o atributo-chave de magia. None fora do livro."""
    key = class_key(sheet)
    if key is None:
        return None
    pm = CLASSES[key][3] * sheet.get("nivel", 1)
    if CLASSES[key][4]:  # classe conjuradora
        pm += attr(sheet, atributo_magia(sheet))
    return pm


def limite_morte(sheet) -> int:
    """Morre com −10 PV ou com PV negativos iguais à metade dos PV totais, o que for mais baixo (p. 236)."""
    return max(10, sheet["pv"]["max"] // 2)


def defesa_total(sheet) -> int:
    d = sheet["defesa"]
    base = attr(sheet, d["atributo"]) if d["atributo"] in SIGLAS else 0
    return 10 + base + d["armadura"] + d["escudo"] + d["outros"]


def espacos_usados(sheet) -> int:
    return sum(item["quantidade"] and item["espacos"] for item in sheet["inventario"]["itens"])


def limite_carga(sheet) -> int:
    """10 espaços + 2 por ponto de FOR, ou −1 por ponto de FOR negativo (p. 141)."""
    forca = attr(sheet, "for")
    return max(0, 10 + (2 * forca if forca >= 0 else forca) + sheet["inventario"]["carga_outros"])


def carga_absoluta(sheet) -> int:
    return 2 * limite_carga(sheet)


def sobrecarregado(sheet) -> bool:
    return espacos_usados(sheet) > limite_carga(sheet)


def atributo_magia(sheet):
    """Atributo-chave escolhido ou, se vazio, o da classe conjuradora. None se não há."""
    escolhido = sheet["magias"]["atributo"]
    if escolhido in SIGLAS:
        return escolhido
    key = class_key(sheet)
    if key == "arcanista" and "feiticeiro" in _plain(sheet.get("classe")):
        return "car"  # o caminho do feiticeiro usa Carisma
    return CLASSES[key][4] if key else None


def cd_magia(sheet):
    """CD para resistir às magias: 10 + ½ nível + atributo-chave. None sem atributo-chave."""
    key = atributo_magia(sheet)
    return None if key is None else 10 + meio_nivel(sheet) + attr(sheet, key)


def custo_magia(magia) -> int:
    return CUSTO_CIRCULO.get(magia.get("circulo"), 1)


def estados(sheet):
    """[(texto, grave)] para a ficha e a barra lateral do mestre."""
    pv = sheet["pv"]
    if not pv["max"]:
        return []
    if pv["atual"] <= -limite_morte(sheet):
        return [("MORTO", True)]
    if pv["atual"] <= 0:
        return [("SANGRANDO", True)]
    return []


# ------------------------------------------------------------------ rolagens
_NUM_RE = re.compile(r"([+\-−–]?)\s*(\d+)")  # o livro escreve negativos com "–"
_SIGLA_RE = re.compile(r"(?<![A-Za-zÀ-ÿ])(FOR|DES|CON|INT|SAB|CAR)(?![A-Za-zÀ-ÿ])", re.I)
# "Luta", "Lut", "Pontaria", "Pon"... qualquer perícia pelo começo do nome (3 letras ou mais)
_PALAVRA_RE = re.compile(r"[A-Za-zÀ-ÿ]{3,}")


def teste_request(bonus: int, label: str) -> dict:
    return {"sides": 20, "qty": 1, "mode": "normal", "extra": 0, "bonus": bonus, "label": label}


def pericia_request(sheet, key):
    if not pode_usar(sheet, key):
        return None
    return teste_request(bonus_pericia(sheet, key), nome_pericia(sheet, key))


def atributo_request(sheet, key) -> dict:
    return teste_request(attr(sheet, key), f"Teste de {NOMES_ATRIBUTO[key]}")


def iniciativa_request(sheet, label=None) -> dict:
    if is_ameaca(sheet):
        return teste_request(sheet["testes"]["iniciativa"], label or f"{sheet.get('nome', '')} · Iniciativa")
    return teste_request(bonus_pericia(sheet, "iniciativa"), label or f"{sheet.get('nome', '')} · Iniciativa")


def _pericia_no_texto(text):
    for palavra in _PALAVRA_RE.findall(text):
        chave = _plain(palavra)
        for key, nome, *_ in PERICIAS:
            if _plain(nome).startswith(chave):
                return key
    return None


def ataque_request(sheet, text, label="Ataque"):
    """Teste de ataque: 'Luta +1' / 'Lut +1' (perícia + extra), '+7' ou '1d20+7'. None se vazio."""
    from src import dice  # tardio: dice não depende das regras

    text = str(text or "").strip()
    if not text:
        return None
    req = dice.parse_dice(text)
    if req and req["sides"] == 20:
        return {**req, "label": label}
    key = _pericia_no_texto(text)
    numeros = [int(n) * (-1 if s in ("-", "−", "–") else 1) for s, n in _NUM_RE.findall(text)]
    if key:
        return teste_request(bonus_pericia(sheet, key) + sum(numeros), label)
    if numeros:
        return teste_request(sum(numeros), label)
    return None


def dano_request(sheet, text, label="Dano"):
    """Dano: '1d6+4', '1d6+DES' (a sigla vira o valor do atributo). None sem dados."""
    from src import dice

    def troca(match):
        valor = attr(sheet, _POR_SIGLA[match.group(2).upper()])
        if match.group(1) in ("-", "−", "–"):
            valor = -valor
        return f"{'+' if valor >= 0 else '-'}{abs(valor)}"

    texto = re.sub(r"([+\-−–])\s*(FOR|DES|CON|INT|SAB|CAR)(?![A-Za-zÀ-ÿ])", troca, str(text or ""), flags=re.I)
    req = dice.parse_dice(texto)
    return {**req, "label": label} if req else None


# ------------------------------------------------------------------ vida e descanso
def sofrer_dano(sheet, valor: int):
    """Dano tira primeiro os PV temporários. Os PV podem ficar negativos até o limite de morte."""
    pv = sheet["pv"]
    absorvido = min(pv["temp"], valor)
    pv["temp"] -= absorvido
    pv["atual"] = max(-limite_morte(sheet), pv["atual"] - (valor - absorvido))


def curar(sheet, valor: int):
    pv = sheet["pv"]
    pv["atual"] = min(pv["max"], pv["atual"] + valor)


def gastar_pm(sheet, valor: int):
    pm = sheet["pm"]
    pm["atual"] = max(0, min(pm["max"], pm["atual"] - valor))


def descansar(sheet, qualidade="normal"):
    """Uma noite de descanso: recupera PV e PM iguais ao nível × multiplicador das condições."""
    mult = DESCANSO.get(qualidade, DESCANSO["normal"])[1]
    valor = int(sheet["nivel"] * mult)  # arredonda para baixo: descanso ruim no 1º nível não recupera nada
    for key in ("pv", "pm"):
        sheet[key]["atual"] = min(sheet[key]["max"], sheet[key]["atual"] + valor)
    return valor


def apply_rules(sheet: dict) -> dict:
    """Grava na ficha (no lugar) tudo o que as regras definem. Devolve a própria ficha."""
    if is_ameaca(sheet):
        return apply_rules_ameaca(sheet)
    sheet["nivel"] = max(1, min(sheet.get("nivel", 1), NIVEL_MAX))
    for key in ("pv", "pm"):
        calculado = pv_max_classe(sheet) if key == "pv" else pm_max_classe(sheet)
        if calculado is not None:
            sheet[key]["max"] = max(0, calculado + sheet[key]["bonus"])
        sheet[key]["max"] = max(0, sheet[key]["max"])
        sheet[key]["temp"] = max(0, sheet[key]["temp"])
    sheet["pv"]["atual"] = max(-limite_morte(sheet), min(sheet["pv"]["atual"], sheet["pv"]["max"]))
    sheet["pm"]["atual"] = max(0, min(sheet["pm"]["atual"], sheet["pm"]["max"]))
    for key, *_ in PERICIAS:
        sheet["pericias"][key]["total"] = bonus_pericia(sheet, key)
    d = sheet["defesa"]
    d["total"] = defesa_total(sheet)
    d["penalidade_total"] = penalidade_armadura(sheet)
    inv = sheet["inventario"]
    inv["espacos_usados"] = espacos_usados(sheet)
    inv["limite_carga"] = limite_carga(sheet)
    magias = sheet["magias"]
    magias["cd"] = cd_magia(sheet)
    for magia in magias["lista"]:
        magia["custo"] = custo_magia(magia)
    return sheet


# ------------------------------------------------------------------ normalização
def _str(value) -> str:
    return str(value if value is not None else "").strip() if not isinstance(value, str) else value


def normalize(sheet: dict, to_int, to_bool, clean_list) -> dict:
    if is_ameaca(sheet):
        return normalize_ameaca(sheet, to_int, clean_list)
    s = copy.deepcopy(sheet) if isinstance(sheet, dict) else {}
    s["sistema"] = SYSTEM
    s["nome"] = str(s.get("nome") or "Sem Nome")
    cor = str(s.get("cor") or "").strip()
    s["cor"] = cor if cor.startswith("#") and len(cor) in (4, 7) else "#c0392b"
    for key in ("jogador", "raca", "origem", "classe", "divindade", "deslocamento", "proficiencias"):
        s[key] = _str(s.get(key))
    s["deslocamento"] = s["deslocamento"] or "9m"
    s["tamanho"] = next((t for t in TAMANHOS if _plain(t) == _plain(s.get("tamanho"))), "Médio")
    s["nivel"] = max(1, min(to_int(s.get("nivel"), 1), NIVEL_MAX))
    s["experiencia"] = max(0, to_int(s.get("experiencia"), 0))

    attrs = s.get("atributos") if isinstance(s.get("atributos"), dict) else {}
    s["atributos"] = {key: max(-5, min(to_int(attrs.get(key), 0), 20)) for key, *_ in ATRIBUTOS}

    for key in ("pv", "pm"):
        r = s.get(key) if isinstance(s.get(key), dict) else {}
        maximo = max(0, to_int(r.get("max"), 0))
        s[key] = {"max": maximo, "atual": to_int(r.get("atual"), maximo), "temp": max(0, to_int(r.get("temp"), 0)),
                  "bonus": to_int(r.get("bonus"), 0)}

    d = s.get("defesa") if isinstance(s.get("defesa"), dict) else {}
    atributo = d.get("atributo", "des")
    s["defesa"] = {"atributo": atributo if atributo in SIGLAS else "",
                   "armadura_nome": _str(d.get("armadura_nome")), "armadura": to_int(d.get("armadura"), 0),
                   "armadura_penalidade": abs(to_int(d.get("armadura_penalidade"), 0)),
                   "escudo_nome": _str(d.get("escudo_nome")), "escudo": to_int(d.get("escudo"), 0),
                   "escudo_penalidade": abs(to_int(d.get("escudo_penalidade"), 0)),
                   "outros": to_int(d.get("outros"), 0)}

    per = s.get("pericias") if isinstance(s.get("pericias"), dict) else {}
    s["pericias"] = {}
    for key, _, padrao, *_ in PERICIAS:
        p = per.get(key) if isinstance(per.get(key), dict) else {}
        atributo = p.get("atributo") if p.get("atributo") in SIGLAS else padrao  # poderes trocam o atributo
        s["pericias"][key] = {"treinado": to_bool(p.get("treinado")), "outros": to_int(p.get("outros"), 0),
                              "atributo": atributo}
        if key in OFICIOS:
            s["pericias"][key]["nome"] = _str(p.get("nome"))

    s["ataques"] = [{k: _str(a.get(k)) for k in ("nome", "teste", "dano", "critico", "tipo", "alcance", "descricao")}
                    for a in clean_list(s.get("ataques")) if isinstance(a, dict)]
    s["habilidades"] = [{"nome": _str(h.get("nome")),
                         "tipo": h.get("tipo") if h.get("tipo") in TIPOS_HABILIDADE else "Outro",
                         "custo": _str(h.get("custo")), "descricao": _str(h.get("descricao"))}
                        for h in clean_list(s.get("habilidades")) if isinstance(h, dict)]

    m = s.get("magias") if isinstance(s.get("magias"), dict) else {}
    s["magias"] = {
        "atributo": m.get("atributo") if m.get("atributo") in SIGLAS else "",
        "lista": [{"nome": _str(x.get("nome")), "circulo": max(1, min(to_int(x.get("circulo"), 1), 5)),
                   **{k: _str(x.get(k)) for k in ("escola", "execucao", "alcance", "area", "duracao", "resistencia",
                                                  "descricao")}}
                  for x in clean_list(m.get("lista")) if isinstance(x, dict)],
    }

    inv = s.get("inventario") if isinstance(s.get("inventario"), dict) else {}
    s["inventario"] = {
        "itens": [{"nome": _str(i.get("nome")), "quantidade": max(0, to_int(i.get("quantidade"), 1)),
                   "espacos": max(0, to_int(i.get("espacos"), 1)), "descricao": _str(i.get("descricao"))}
                  for i in clean_list(inv.get("itens")) if isinstance(i, dict)],
        "tibares": _str(inv.get("tibares")),
        "carga_outros": to_int(inv.get("carga_outros"), 0),
    }
    desc = s.get("descricao") if isinstance(s.get("descricao"), dict) else {}
    s["descricao"] = {key: _str(desc.get(key)) for key, _ in DESCRICAO}
    return apply_rules(s)


# ------------------------------------------------------------------ ameaças (só do mestre)
# Ficha de criatura no formato do livro (Jogo do Ano, p. 282-284; Ameaças de Arton): os números vêm
# prontos, como nos blocos de estatística. A XP do desafio é ND × 1.000 (p. 326). Não há regra própria de
# morte para criaturas: valem as dos personagens (sangrando com 0 PV, morre com −10 ou metade dos PV).
TIPO_AMEACA = "ameaca"
NDS = ["1/4", "1/2"] + [str(n) for n in range(1, 21)] + ["S", "S+"]
PAPEIS = ["Solo", "Lacaio", "Especial"]
EXECUCOES = ["Padrão", "Movimento", "Completa", "Reação", "Livre", "Passiva"]
TESOUROS = ["Nenhum", "Metade", "Padrão", "Dobro"]
RESISTENCIAS = [("fort", "Fortitude"), ("ref", "Reflexos"), ("von", "Vontade")]


def is_ameaca(sheet) -> bool:
    return isinstance(sheet, dict) and sheet.get("sistema") == SYSTEM and sheet.get("tipo") == TIPO_AMEACA


def xp_nd(nd):
    """XP do desafio: ND × 1.000 (p. 326). None para ND S e S+, que o livro não converte."""
    a, _, b = str(nd).partition("/")
    if not a.isdigit() or (b and not b.isdigit()):
        return None
    return int(a) * 1000 // (int(b) if b else 1)


def pericias_ameaca(sheet):
    """Perícias escritas na ficha ('Conhecimento +20, Intimidação +19') -> [(nome, bônus)]."""
    out = []
    for parte in re.split(r"[,;\n]", sheet.get("pericias", "")):
        numero = _NUM_RE.search(parte)
        nome = _NUM_RE.sub("", parte).strip(" .:")
        if nome and numero:
            out.append((nome, int(numero.group(2)) * (-1 if numero.group(1) in ("-", "−", "–") else 1)))
    return out


def ameaca_teste_request(sheet, key):
    """Iniciativa, Percepção ou resistência (fort/ref/von) da criatura."""
    nomes = {"iniciativa": "Iniciativa", "percepcao": "Percepção", **dict(RESISTENCIAS)}
    return teste_request(sheet["testes"][key], nomes[key])


def ameaca_ataque_request(text, label="Ataque"):
    """Ataque da criatura como no livro: '+17' ou '1d20+17'. None se não houver número."""
    from src import dice

    text = str(text or "").strip()
    req = dice.parse_dice(text)
    if req and req["sides"] == 20:
        return {**req, "label": label}
    numeros = [int(n) * (-1 if s in ("-", "−", "–") else 1) for s, n in _NUM_RE.findall(text)]
    return teste_request(sum(numeros), label) if numeros else None


def apply_rules_ameaca(sheet: dict) -> dict:
    pv, pm = sheet["pv"], sheet["pm"]
    pv["max"], pm["max"] = max(0, pv["max"]), max(0, pm["max"])
    pv["temp"] = max(0, pv["temp"])
    pv["atual"] = max(-limite_morte(sheet), min(pv["atual"], pv["max"]))
    pm["atual"] = max(0, min(pm["atual"], pm["max"]))
    sheet["xp"] = xp_nd(sheet["nd"])
    return sheet


def _numero(value, to_int, default=0):
    """Número escrito como no livro: '+6', '–5' (travessão) ou '−5'."""
    if isinstance(value, str):
        value = value.replace("–", "-").replace("−", "-")
    return to_int(value, default)


def _atributo_nulo(value, to_int):
    """Atributo de criatura: número ou nulo ('–', p. 284), guardado como None."""
    if value is None or str(value).strip() in ("–", "-", "—", "−"):
        return None
    return max(-5, min(_numero(value, to_int), 30))


def normalize_ameaca(sheet: dict, to_int, clean_list) -> dict:
    s = copy.deepcopy(sheet)
    s["sistema"], s["tipo"] = SYSTEM, TIPO_AMEACA
    s["nome"] = str(s.get("nome") or "Sem Nome")
    cor = str(s.get("cor") or "").strip()
    s["cor"] = cor if cor.startswith("#") and len(cor) in (4, 7) else "#8b1e1e"
    nd = str(s.get("nd") or "").replace(" ", "").upper()
    s["nd"] = nd if nd in NDS else "1"
    s["tamanho"] = next((t for t in TAMANHOS if _plain(t) == _plain(s.get("tamanho"))), "Médio")
    s["papel"] = s.get("papel") if s.get("papel") in PAPEIS else ""
    s["tesouro"] = s.get("tesouro") if s.get("tesouro") in TESOUROS else "Nenhum"
    for key in ("criatura", "sentidos", "resistencias", "deslocamento", "pericias", "equipamento", "descricao"):
        s[key] = _str(s.get(key))
    s["deslocamento"] = s["deslocamento"] or "9m (6q)"
    testes = s.get("testes") if isinstance(s.get("testes"), dict) else {}
    s["testes"] = {key: _numero(testes.get(key), to_int) for key in ("iniciativa", "percepcao", "fort", "ref", "von")}
    s["defesa"] = _numero(s.get("defesa"), to_int, 10)
    attrs = s.get("atributos") if isinstance(s.get("atributos"), dict) else {}
    s["atributos"] = {key: _atributo_nulo(attrs.get(key, 0), to_int) for key, *_ in ATRIBUTOS}
    pv = s.get("pv") if isinstance(s.get("pv"), dict) else {}
    maximo = max(0, to_int(pv.get("max"), 0))
    s["pv"] = {"max": maximo, "atual": to_int(pv.get("atual"), maximo), "temp": max(0, to_int(pv.get("temp"), 0))}
    pm = s.get("pm") if isinstance(s.get("pm"), dict) else {}
    maximo = max(0, to_int(pm.get("max"), 0))
    s["pm"] = {"max": maximo, "atual": to_int(pm.get("atual"), maximo)}
    s["acoes"] = [{"nome": _str(a.get("nome")),
                   "execucao": a.get("execucao") if a.get("execucao") in EXECUCOES else "Padrão",
                   **{k: _str(a.get(k)) for k in ("custo", "teste", "dano", "critico", "descricao")}}
                  for a in clean_list(s.get("acoes")) if isinstance(a, dict)]
    return apply_rules_ameaca(s)
