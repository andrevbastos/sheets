"""Tela da ficha de Tormenta20 — Jogo do Ano (mesma interface do mestre, do jogador e do modo offline).

A mecânica dos campos editáveis fica em src/ui/sheet_base.py; aqui ficam a disposição da ficha. As regras
do livro (src/tormenta.apply_rules) recalculam perícias, PV, PM, Defesa, carga e CD a cada edição.
"""
import tkinter as tk

import customtkinter as ctk

from src import tormenta
from src.sheet_io import to_int
from src.ui.common import (BUTTON, ERROR, PANEL, PANEL_DARK, TEXT, TEXT_DIM, TEXT_FAINT, TEXT_MUTED, WARN, TabBar,
                           fmt_bonus, small_button, update, update_bar)
from src.ui.sheet_base import BaseSheetView

SYSTEM = tormenta.SYSTEM
RESOURCE_COLORS = {"pv": "#c0392b", "pm": "#2e86c1"}
TABS = ["Perícias", "Ataques", "Habilidades", "Magias", "Inventário", "Descrição"]
NONE = "—"
SIGLAS = tormenta.SIGLAS
SIGLA_PARA_ATTR = {sigla: key for key, sigla in SIGLAS.items()}
CIRCULOS = [f"{c}º" for c in tormenta.CUSTO_CIRCULO]
DESCANSO_LABELS = {key: nome for key, nome, _ in tormenta.DESCANSOS}
DESCANSO_VALUES = {nome: key for key, nome in DESCANSO_LABELS.items()}


class SheetView(BaseSheetView):
    DEFAULT_COLOR = "#c0392b"
    apply_rules = staticmethod(tormenta.apply_rules)

    def _needs_rebuild(self):
        # classe do livro troca PV/PM digitados por calculados (ou o contrário)
        return tormenta.class_key(self.sheet) != self._built_class

    @staticmethod
    def _display(value, kind):
        if kind == "atributo":
            return SIGLAS.get(value, NONE)
        return BaseSheetView._display(value, kind)

    # ================================================================= API
    def set_sheet(self, new_sheet: dict):
        if not new_sheet or new_sheet == self.sheet:
            return
        old, self.sheet = self.sheet, new_sheet
        if old.get("cor") != new_sheet.get("cor") or tormenta.class_key(old) != tormenta.class_key(new_sheet):
            self._rebuild()
            return
        for key, populate in (("ataques", self._populate_attacks), ("habilidades", self._populate_abilities)):
            if len(old.get(key, [])) != len(new_sheet.get(key, [])):
                populate()
        if [m["circulo"] for m in old["magias"]["lista"]] != [m["circulo"] for m in new_sheet["magias"]["lista"]]:
            self._populate_spells()
        if len(old["inventario"]["itens"]) != len(new_sheet["inventario"]["itens"]):
            self._populate_items()
        self._sync_fields()
        self._refresh_computed()

    # ================================================================= construção
    def _build(self, active_tab=None):
        self.fields = []
        self.computed = []
        self._built_class = tormenta.class_key(self.sheet)

        header = self._card(self, fill=tk.X, padx=10, pady=(5, 10))
        self._field(header, ("nome",), width=380, size=20, bold=True, transparent=True, text_color=self.color,
                    placeholder="Nome do personagem", height=36).pack(side=tk.LEFT, padx=14, pady=8)
        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side=tk.RIGHT, padx=14)
        self._caption(right, "JOGADOR").pack(side=tk.LEFT, padx=(0, 6))
        self._field(right, ("jogador",), width=160).pack(side=tk.LEFT)
        title = ctk.CTkLabel(right, text="", font=ctk.CTkFont(size=12), text_color=TEXT_DIM)
        title.pack(side=tk.LEFT, padx=(16, 0))
        self._computed(lambda: update(title, text=f"{self.sheet['classe'] or 'Sem classe'}  |  "
                                                  f"Nível {self.sheet['nivel']}"))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        left = ctk.CTkScrollableFrame(body, fg_color="transparent", width=380)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self._build_attributes(left)
        self._build_identity(left)
        self._build_status(left)
        self._build_defense(left)
        self._build_tabs(right_col, active_tab)

    # ----------------------------------------------------------------- coluna esquerda
    def _build_attributes(self, parent):
        card = self._card(parent, "ATRIBUTOS", fill=tk.X, pady=(0, 10))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill=tk.X, padx=8, pady=(0, 10))
        for idx, (key, sigla, nome) in enumerate(tormenta.ATRIBUTOS):
            row.grid_columnconfigure(idx, weight=1)
            box = ctk.CTkFrame(row, fg_color=PANEL_DARK, corner_radius=6)
            box.grid(row=0, column=idx, padx=2, sticky="nsew")
            self._caption(box, sigla).pack(pady=(5, 0))
            self._field(box, ("atributos", key), kind="int", width=42, size=20, bold=True, justify="center",
                        transparent=True, clamp=lambda v: max(-5, min(v, 20)), height=30).pack()
            self._roll_button(box, lambda k=key: tormenta.atributo_request(self.sheet, k), width=30).pack(pady=(0, 6))

    def _build_identity(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(10, 4))
        for col in (1, 3):
            grid.grid_columnconfigure(col, weight=1)
        for n, (label, key, hint) in enumerate((("RAÇA", "raca", "Humano"), ("ORIGEM", "origem", "Batedor"),
                                                ("CLASSE", "classe", None), ("DIVINDADE", "divindade", "Valkaria"))):
            r, c = divmod(n, 2)
            self._caption(grid, label).grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else 8, 6), pady=3)
            widget = (self._combo(grid, (key,), tormenta.CLASS_NAMES, width=100) if hint is None
                      else self._field(grid, (key,), width=100, placeholder=hint))
            widget.grid(row=r, column=c * 2 + 1, sticky="ew", pady=3)

        small = ctk.CTkFrame(card, fg_color="transparent")
        small.pack(fill=tk.X, padx=12, pady=(4, 10))
        for idx in range(4):
            small.grid_columnconfigure(idx, weight=1, uniform="ident")

        def box(idx, label):
            frame = ctk.CTkFrame(small, fg_color=PANEL_DARK, corner_radius=6)
            frame.grid(row=0, column=idx, padx=2, sticky="nsew")
            self._caption(frame, label).pack(pady=(5, 0))
            return frame

        self._field(box(0, "NÍVEL"), ("nivel",), kind="int", width=40, size=15, bold=True, justify="center",
                    transparent=True, clamp=lambda v: max(1, min(v, tormenta.NIVEL_MAX))).pack(pady=(0, 4))
        self._field(box(1, "XP"), ("experiencia",), kind="int", width=64, size=13, justify="center",
                    transparent=True, clamp=lambda v: max(0, v)).pack(pady=(0, 4))
        self._option(box(2, "TAMANHO"), ("tamanho",), tormenta.TAMANHOS, width=80).pack(pady=(2, 6))
        self._field(box(3, "DESLOC."), ("deslocamento",), width=56, size=15, bold=True, justify="center",
                    transparent=True).pack(pady=(0, 4))

    def _build_status(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        if self._built_class is None:
            ctk.CTkLabel(card, text="Escolha uma classe do livro para calcular PV e PM (ou digite os máximos).",
                         font=ctk.CTkFont(size=10, slant="italic"), text_color=TEXT_FAINT,
                         wraplength=330).pack(padx=12, pady=(8, 0))
        self._resource(card, "pv", "PV", "Pontos de vida")
        self._resource(card, "pm", "PM", "Pontos de mana")

        rest = ctk.CTkFrame(card, fg_color="transparent")
        rest.pack(fill=tk.X, padx=12, pady=(0, 10))
        self._caption(rest, "DESCANSO").pack(side=tk.LEFT)
        quality = ctk.CTkOptionMenu(rest, values=list(DESCANSO_VALUES), width=110, height=22, fg_color=BUTTON,
                                    button_color=BUTTON, font=ctk.CTkFont(size=10), dropdown_font=ctk.CTkFont(size=11))
        quality.set(DESCANSO_LABELS["normal"])
        quality.pack(side=tk.LEFT, padx=6)
        small_button(rest, "Descansar", lambda: self._rest(DESCANSO_VALUES[quality.get()]), width=74).pack(
            side=tk.LEFT)
        note = ctk.CTkLabel(rest, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT)
        note.pack(side=tk.LEFT, padx=6)
        self._computed(lambda: update(note, text=f"+{self.sheet['nivel']} PV e PM (normal)"))

    def _resource(self, parent, key, sigla, nome):
        color = RESOURCE_COLORS[key]
        auto = self._built_class is not None
        frame = ctk.CTkFrame(parent, fg_color=PANEL_DARK, corner_radius=8)
        frame.pack(fill=tk.X, padx=12, pady=6)
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill=tk.X, padx=10, pady=(6, 0))
        ctk.CTkLabel(top, text=sigla, font=ctk.CTkFont(size=16, weight="bold"), text_color=color).pack(side=tk.LEFT)
        if key == "pv":
            state = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=10, weight="bold"), text_color=ERROR)
            state.pack(side=tk.LEFT, padx=8)
            self._computed(lambda: update(state, text=" ".join(t for t, _ in tormenta.estados(self.sheet))))
        else:
            ctk.CTkLabel(top, text=nome.upper(), font=ctk.CTkFont(size=9, weight="bold"),
                         text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=8)
        self._caption(top, "TEMP").pack(side=tk.LEFT, padx=(4, 4))
        self._field(top, (key, "temp"), kind="int", width=34, justify="center", clamp=lambda v: max(0, v)).pack(
            side=tk.LEFT)

        vals = ctk.CTkFrame(top, fg_color="transparent")
        vals.pack(side=tk.RIGHT)
        minimo = (lambda: -tormenta.limite_morte(self.sheet)) if key == "pv" else (lambda: 0)
        self._field(vals, (key, "atual"), kind="int", width=48, size=16, bold=True, justify="center",
                    clamp=lambda v, k=key, lo=minimo: max(lo(), min(v, self.sheet[k]["max"]))).pack(side=tk.LEFT)
        ctk.CTkLabel(vals, text="/", font=ctk.CTkFont(size=16), text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=4)
        if auto:
            self._value_label(vals, lambda k=key: self.sheet[k]["max"], size=16, width=40).pack(side=tk.LEFT)
        else:
            self._field(vals, (key, "max"), kind="int", width=48, size=16, justify="center",
                        clamp=lambda v: max(0, v)).pack(side=tk.LEFT)

        bar = ctk.CTkProgressBar(frame, fg_color=BUTTON, progress_color=color, height=8)
        bar.pack(fill=tk.X, padx=10, pady=6)
        self._computed(lambda k=key, b=bar: update_bar(b, self.sheet[k]["atual"] / max(1, self.sheet[k]["max"])))

        ctrl = ctk.CTkFrame(frame, fg_color="transparent")
        ctrl.pack(fill=tk.X, padx=10, pady=(0, 8))
        for delta in (-5, -1, 1, 5):
            small_button(ctrl, fmt_bonus(delta) if delta > 0 else str(delta),
                         lambda d=delta, k=key: self._adjust(k, d), width=30).pack(side=tk.LEFT, padx=2)
        amount = ctk.CTkEntry(ctrl, width=40, height=22, justify="center", placeholder_text="valor",
                              font=ctk.CTkFont(size=10))
        amount.pack(side=tk.LEFT, padx=(8, 2))
        actions = (("Dano", -1), ("Cura", 1)) if key == "pv" else (("Gastar", -1), ("Rec.", 1))
        for text, sign in actions:
            small_button(ctrl, text, lambda s=sign, k=key: self._from_entry(k, amount, s), width=44).pack(
                side=tk.LEFT, padx=2)
        amount.bind("<Return>", lambda *_, k=key: self._from_entry(k, amount, -1))
        if auto:
            bonus = ctk.CTkFrame(ctrl, fg_color="transparent")
            bonus.pack(side=tk.RIGHT)
            ctk.CTkLabel(bonus, text="bônus", font=ctk.CTkFont(size=9), text_color=TEXT_FAINT).pack(side=tk.LEFT,
                                                                                                    padx=4)
            self._field(bonus, (key, "bonus"), kind="int", width=36, height=22, justify="center").pack(side=tk.LEFT)
        if key == "pv":
            hint = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT,
                                wraplength=330, justify="left")
            hint.pack(anchor=tk.W, padx=10, pady=(0, 6))
            self._computed(lambda: update(hint, text=self._pv_hint()))

    def _pv_hint(self):
        pv = self.sheet["pv"]
        if pv["max"] and pv["atual"] <= 0:
            return (f"Inconsciente e sangrando: no início de cada turno, teste de CON (CD 15) para estabilizar; "
                    f"se falhar, perde 1d6 PV. Cura (CD 15) ou qualquer cura também estabiliza. "
                    f"Morre com {-tormenta.limite_morte(self.sheet)} PV.")
        if self._built_class is not None:
            _, inicial, por_nivel, _, _ = tormenta.CLASSES[self._built_class]
            return f"{inicial} + CON no 1º nível, {por_nivel} + CON por nível depois."
        return ""

    def _adjust(self, key, delta):
        if key == "pv":
            (tormenta.sofrer_dano if delta < 0 else tormenta.curar)(self.sheet, abs(delta))
        else:
            tormenta.gastar_pm(self.sheet, -delta)
        self._changed()

    def _from_entry(self, key, entry, sign):
        valor = max(0, to_int(entry.get(), 0))
        entry.delete(0, tk.END)
        self.winfo_toplevel().focus()
        if valor:
            self._adjust(key, sign * valor)

    def _rest(self, qualidade):
        tormenta.descansar(self.sheet, qualidade)
        self._changed()

    def _build_defense(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill=tk.X, padx=12, pady=(10, 4))
        shield = ctk.CTkFrame(top, fg_color=PANEL_DARK, corner_radius=8, width=74, height=64)
        shield.pack(side=tk.LEFT)
        shield.pack_propagate(False)
        self._caption(shield, "DEFESA").pack(pady=(5, 0))
        self._value_label(shield, lambda: tormenta.defesa_total(self.sheet), size=22).pack()

        formula = ctk.CTkFrame(top, fg_color="transparent")
        formula.pack(side=tk.LEFT, padx=8)
        ctk.CTkLabel(formula, text="= 10 +", font=ctk.CTkFont(size=12), text_color=TEXT_DIM).pack(side=tk.LEFT)
        col = ctk.CTkFrame(formula, fg_color="transparent")
        col.pack(side=tk.LEFT, padx=3)
        self._option(col, ("defesa", "atributo"), [NONE] + list(SIGLAS.values()), width=58, kind="atributo",
                     parse=lambda label: SIGLA_PARA_ATTR.get(label, "")).pack()
        attr_value = ctk.CTkLabel(col, text="", font=ctk.CTkFont(size=8), text_color=TEXT_FAINT)
        attr_value.pack()

        def show_attr():
            a = self.sheet["defesa"]["atributo"]
            update(attr_value, text=f"atributo ({fmt_bonus(self.sheet['atributos'][a])})" if a else "sem atributo")
        self._computed(show_attr)
        for label, key in (("Armadura", "armadura"), ("Escudo", "escudo"), ("Outros", "outros")):
            ctk.CTkLabel(formula, text="+", text_color=TEXT_DIM).pack(side=tk.LEFT)
            col = ctk.CTkFrame(formula, fg_color="transparent")
            col.pack(side=tk.LEFT, padx=3)
            self._field(col, ("defesa", key), kind="int", width=36, justify="center").pack()
            ctk.CTkLabel(col, text=label, font=ctk.CTkFont(size=8), text_color=TEXT_FAINT).pack()

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(4, 2))
        grid.grid_columnconfigure(1, weight=1)
        self._caption(grid, "PENALIDADE").grid(row=0, column=2, padx=(6, 0))
        for r, (label, key, hint) in enumerate((("ARMADURA", "armadura", "Armadura de couro"),
                                                ("ESCUDO", "escudo", "Escudo leve")), start=1):
            self._caption(grid, label).grid(row=r, column=0, sticky="w", padx=(0, 8), pady=2)
            self._field(grid, ("defesa", f"{key}_nome"), width=150, placeholder=hint).grid(row=r, column=1, sticky="ew",
                                                                                          pady=2)
            line = ctk.CTkFrame(grid, fg_color="transparent")
            line.grid(row=r, column=2, padx=(6, 0))
            ctk.CTkLabel(line, text="−", text_color=TEXT_MUTED).pack(side=tk.LEFT)
            self._field(line, ("defesa", f"{key}_penalidade"), kind="int", width=32, justify="center",
                        clamp=abs).pack(side=tk.LEFT)

        info = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=10, weight="bold"), wraplength=340, justify="left")
        info.pack(anchor=tk.W, padx=12, pady=(2, 10))

        def show_penalty():
            lines = []
            total = tormenta.penalidade_armadura(self.sheet)
            if total:
                lines.append(f"Penalidade de armadura: −{total} em Acrobacia, Furtividade e Ladinagem")
            if tormenta.sobrecarregado(self.sheet):
                lines.append("Sobrecarregado: penalidade de armadura −5 e deslocamento −3m")
            update(info, text="\n".join(lines),
                   text_color=ERROR if tormenta.sobrecarregado(self.sheet) else TEXT_DIM)
        self._computed(show_penalty)

    # ----------------------------------------------------------------- abas
    def _build_tabs(self, parent, active_tab):
        container = self._card(parent, None, fill=tk.BOTH, expand=True)
        content = ctk.CTkFrame(container, fg_color="transparent")
        self.tabs = TabBar(container, content, self._get_color, main=True)
        self.tabs.header.pack(fill=tk.X, side=tk.TOP)
        content.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        views = {name: ctk.CTkFrame(content, fg_color="transparent") for name in TABS}
        for name in TABS:
            self.tabs.add(name, views[name])
        self._build_skills(views["Perícias"])
        self.attacks_view = views["Ataques"]
        self._populate_attacks()
        self.abilities_view = views["Habilidades"]
        self._populate_abilities()
        self._build_spells(views["Magias"])
        self._build_inventory(views["Inventário"])
        self._build_description(views["Descrição"])
        self.tabs.switch(active_tab if active_tab in views else None)

    def _build_skills(self, view):
        head = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=5)
        head.pack(fill=tk.X, pady=(0, 6))
        scroll = ctk.CTkScrollableFrame(view, fg_color=PANEL_DARK)
        scroll.pack(fill=tk.BOTH, expand=True)
        widths = (28, 210, 62, 56, 56, 56, 62)
        for col, (text, w) in enumerate(zip(("TR.", "PERÍCIA", "ATRIB.", "½ NÍV.", "TREINO", "OUTROS", "TOTAL"),
                                            widths)):
            for frame in (head, scroll):
                frame.grid_columnconfigure(col, minsize=w, weight=1 if col == 1 else 0)
            self._caption(head, text).grid(row=0, column=col, sticky="w" if col == 1 else "", pady=5)

        for r, (key, nome, _, so_treinada, armadura) in enumerate(tormenta.PERICIAS):
            path = ("pericias", key, "treinado")
            dot = ctk.CTkButton(scroll, text="", width=20, height=20, fg_color="transparent", hover_color=PANEL,
                                font=ctk.CTkFont(size=14), command=lambda p=path: self._commit(p, not self._get(p)))
            dot.grid(row=r, column=0, pady=1)
            self._computed(lambda d=dot, p=path: update(d, text="●" if self._get(p) else "○",
                                                         text_color=self.color if self._get(p) else "#555555"))
            marks = ("★" if so_treinada else "") + ("✠" if armadura else "")
            name_cell = ctk.CTkFrame(scroll, fg_color="transparent")
            name_cell.grid(row=r, column=1, sticky="w")
            ctk.CTkLabel(name_cell, text=f"{nome.upper()} {marks}".strip(), font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=TEXT).pack(side=tk.LEFT)
            if key in tormenta.OFICIOS:
                self._field(name_cell, ("pericias", key, "nome"), width=90, placeholder="qual?", height=22).pack(
                    side=tk.LEFT, padx=6)
            # atributo trocável (poderes que usam outro atributo)
            self._option(scroll, ("pericias", key, "atributo"), list(SIGLAS.values()), width=58, kind="atributo",
                         parse=SIGLA_PARA_ATTR.get).grid(row=r, column=2, pady=1)
            half = ctk.CTkLabel(scroll, text="", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED)
            half.grid(row=r, column=3)
            self._computed(lambda h=half: update(h, text=fmt_bonus(tormenta.meio_nivel(self.sheet))))
            treino = ctk.CTkLabel(scroll, text="", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED)
            treino.grid(row=r, column=4)
            self._computed(lambda t=treino, p=path: update(t, text=(
                fmt_bonus(tormenta.bonus_treino(self.sheet["nivel"])) if self._get(p) else "—")))
            self._field(scroll, ("pericias", key, "outros"), kind="int", width=40, justify="center",
                        height=22).grid(row=r, column=5, pady=1)
            self._bonus_button(
                scroll, lambda k=key: tormenta.pericia_request(self.sheet, k),
                lambda k=key: fmt_bonus(tormenta.bonus_pericia(self.sheet, k)) if tormenta.pode_usar(self.sheet, k)
                else NONE,
                lambda k=key: (ERROR if tormenta.PERICIA[k][3] and tormenta.sobrecarregado(self.sheet) else TEXT),
            ).grid(row=r, column=6, pady=1)

        legenda = ctk.CTkLabel(view, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT,
                               wraplength=600, justify="left")
        legenda.pack(anchor=tk.W, pady=(4, 0))
        self._computed(lambda: update(legenda, text=(
            f"Total = ½ nível + atributo + treino (+{tormenta.bonus_treino(self.sheet['nivel'])} neste nível, "
            f"● = treinada) + outros.   ★ Somente treinada.   ✠ Penalidade de armadura.   "
            f"Clique no total para rolar.")))

    # Ataques
    ATTACK_COLS = [(120, True), (80, False), (70, False), (60, False), (34, False), (60, False)]

    def _populate_attacks(self):
        view = self.attacks_view
        for child in view.winfo_children():
            child.destroy()
        keys = ("nome", "teste", "dano", "critico", "tipo", "alcance")
        path = ("ataques",)
        scroll = self._list_section(
            view, self.ATTACK_COLS, ("Arma", "Luta +1", "1d6+DES", "19/x3", "Tipo", "Alcance"),
            lambda es: self._append(path, {**{k: e.get().strip() for k, e in zip(keys, es)}, "descricao": ""}, es,
                                    self._populate_attacks))

        def item(idx):
            lista = self.sheet["ataques"]
            return lista[idx] if idx < len(lista) else {}

        rolls = {"teste": lambda i: tormenta.ataque_request(self.sheet, item(i).get("teste"),
                                                            item(i).get("nome") or "Ataque"),
                 "dano": lambda i: tormenta.dano_request(self.sheet, item(i).get("dano"),
                                                         f"{item(i).get('nome') or 'Ataque'} (dano)")}
        self._list_rows(scroll, path, self.sheet["ataques"], self.ATTACK_COLS, keys + ("descricao",),
                        lambda i: self._remove(path, i, self._populate_attacks), wrap_key="descricao",
                        placeholder="Propriedades, efeito ao acertar...", rolls=rolls,
                        affixes={"teste": ("Teste", None), "dano": ("Dano", None), "critico": ("Crít.", None)})
        ctk.CTkLabel(view, text="Teste: a perícia e o extra (Luta +1, Pon +1), um número (+7) ou o dado (1d20+7). "
                                "Dano: 1d6+DES soma o atributo. Crítico: margem/multiplicador (19/x3).",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT, wraplength=600,
                     justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

    # Habilidades e poderes
    ABILITY_COLS = [(160, True), (40, False), (200, True)]

    def _populate_abilities(self):
        view = self.abilities_view
        for child in view.winfo_children():
            child.destroy()
        path = ("habilidades",)

        def add(es):
            nome, custo, descricao = (e.get().strip() for e in es)
            self._append(path, {"nome": nome, "tipo": "Poder", "custo": custo, "descricao": descricao}, es,
                         self._populate_abilities)

        scroll = self._list_section(view, self.ABILITY_COLS, ("Habilidade ou poder", "PM", "Descrição"), add)
        for idx in range(len(self.sheet["habilidades"])):
            base = path + (idx,)
            row = ctk.CTkFrame(scroll, fg_color=PANEL)
            row.pack(fill=tk.X, pady=3, padx=4)
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill=tk.X)
            small_button(line, "X", lambda i=idx: self._remove(path, i, self._populate_abilities), width=24,
                         danger=True, height=20).pack(side=tk.RIGHT, padx=8)
            ctk.CTkLabel(line, text="PM", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED).pack(side=tk.RIGHT,
                                                                                                padx=(0, 6))
            self._field(line, base + ("custo",), width=34, transparent=True, justify="right").pack(side=tk.RIGHT)
            self._option(line, base + ("tipo",), tormenta.TIPOS_HABILIDADE, width=90).pack(side=tk.RIGHT, padx=4)
            self._field(line, base + ("nome",), width=150, transparent=True, bold=True, size=12,
                        text_color=self.color).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3, pady=3)
            self._textbox(row, base + ("descricao",), auto_height=True, text_color=TEXT_DIM,
                          placeholder="O que a habilidade faz...").pack(fill=tk.X, padx=6, pady=(0, 6))

    # Magias
    SPELL_ADD_COLS = [(160, True), (50, False), (110, False)]
    SPELL_DETAILS = (("execucao", "Execução"), ("alcance", "Alcance"), ("area", "Alvo/Área"), ("duracao", "Duração"),
                     ("resistencia", "Resistência"))

    def _build_spells(self, view):
        top = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
        top.pack(fill=tk.X, pady=(0, 8))
        line = ctk.CTkFrame(top, fg_color="transparent")
        line.pack(fill=tk.X, padx=8, pady=8)
        self._caption(line, "ATRIBUTO-CHAVE").pack(side=tk.LEFT)
        self._option(line, ("magias", "atributo"), [NONE] + list(SIGLAS.values()), width=64, kind="atributo",
                     parse=lambda label: SIGLA_PARA_ATTR.get(label, "")).pack(side=tk.LEFT, padx=6)
        self._caption(line, "CD").pack(side=tk.LEFT, padx=(10, 4))
        self._value_label(line, lambda: tormenta.cd_magia(self.sheet) or NONE, size=15).pack(side=tk.LEFT)
        hint = ctk.CTkLabel(line, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT)
        hint.pack(side=tk.LEFT, padx=10)

        def show_hint():
            key = tormenta.atributo_magia(self.sheet)
            if key is None:
                update(hint, text="Escolha o atributo-chave para calcular a CD.")
            else:
                update(hint, text=f"= 10 + ½ nível ({tormenta.meio_nivel(self.sheet)}) + {SIGLAS[key]} "
                                  f"({self.sheet['atributos'][key]})" +
                                  ("" if self.sheet["magias"]["atributo"] else " (da classe)"))
        self._computed(show_hint)

        self.spell_list_view = ctk.CTkFrame(view, fg_color="transparent")
        self.spell_list_view.pack(fill=tk.BOTH, expand=True)
        self._populate_spells()

    def _populate_spells(self):
        view = self.spell_list_view
        for child in view.winfo_children():
            child.destroy()
        path = ("magias", "lista")

        def add(es):
            nome, circulo, escola = (e.get().strip() for e in es)
            escola = next((e for e in tormenta.ESCOLAS if e.lower().startswith(escola.lower()) and escola), escola)
            self._append(path, {"nome": nome, "circulo": max(1, min(to_int(circulo, 1), 5)), "escola": escola,
                                **{k: "" for k, _ in self.SPELL_DETAILS}, "descricao": ""}, es, self._populate_spells)

        scroll = self._list_section(view, self.SPELL_ADD_COLS, ("Magia", "Círculo", "Escola"), add)
        lista = self.sheet["magias"]["lista"]
        for idx in sorted(range(len(lista)), key=lambda i: (lista[i]["circulo"], lista[i]["nome"].lower())):
            base = path + (idx,)
            row = ctk.CTkFrame(scroll, fg_color=PANEL)
            row.pack(fill=tk.X, pady=3, padx=4)
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill=tk.X)
            small_button(line, "X", lambda i=idx: self._remove(path, i, self._populate_spells), width=24,
                         danger=True, height=20).pack(side=tk.RIGHT, padx=8)
            cost = ctk.CTkLabel(line, text="", width=44, font=ctk.CTkFont(size=11, weight="bold"), text_color=TEXT)
            cost.pack(side=tk.RIGHT)
            self._computed(lambda i=idx, c=cost: self._spell_cost(i, c))
            menu = self._option(line, base + ("circulo",), CIRCULOS, width=56, kind="circulo",
                                parse=lambda label: int(label[0]))
            menu.configure(command=lambda label, b=base: (self._commit(b + ("circulo",), int(label[0])),
                                                          self.after_idle(self._populate_spells)))
            menu.pack(side=tk.RIGHT, padx=3)
            self._combo(line, base + ("escola",), tormenta.ESCOLAS, width=120).pack(side=tk.RIGHT, padx=3)
            self._field(line, base + ("nome",), width=150, transparent=True, bold=True, size=12,
                        text_color=self.color).pack(side=tk.LEFT, padx=3, pady=3, fill=tk.X, expand=True)
            details = ctk.CTkFrame(row, fg_color="transparent")
            details.pack(fill=tk.X, padx=3)
            for col in range(5):
                details.grid_columnconfigure(col, weight=1, uniform="magia")
            for n, (key, label) in enumerate(self.SPELL_DETAILS):
                self._field(details, base + (key,), width=80, placeholder=label, size=10, height=22).grid(
                    row=0, column=n, sticky="ew", padx=2, pady=1)
            self._textbox(row, base + ("descricao",), auto_height=True, text_color=TEXT_DIM,
                          placeholder="Efeito e aprimoramentos...").pack(fill=tk.X, padx=6, pady=(0, 6))

    def _spell_cost(self, idx, label):
        lista = self.sheet["magias"]["lista"]
        if idx >= len(lista) or not label.winfo_exists():
            raise tk.TclError("magia removida")
        update(label, text=f"{tormenta.custo_magia(lista[idx])} PM")

    # Inventário
    ITEM_COLS = [(180, True), (50, False), (60, False), (160, True)]

    def _build_inventory(self, view):
        top = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
        top.pack(fill=tk.X, pady=(0, 8))
        line = ctk.CTkFrame(top, fg_color="transparent")
        line.pack(fill=tk.X, padx=8, pady=8)
        self._caption(line, "T$").pack(side=tk.LEFT)
        self._field(line, ("inventario", "tibares"), width=80, justify="center", placeholder="0").pack(
            side=tk.LEFT, padx=(6, 16))
        self._caption(line, "CARGA").pack(side=tk.LEFT, padx=(0, 4))
        load = ctk.CTkLabel(line, text="", font=ctk.CTkFont(size=12, weight="bold"))
        load.pack(side=tk.LEFT)
        self._computed(lambda: update(
            load, text=f"{tormenta.espacos_usados(self.sheet)} / {tormenta.limite_carga(self.sheet)}"
                       f"  (máx. {tormenta.carga_absoluta(self.sheet)})",
            text_color=ERROR if tormenta.sobrecarregado(self.sheet) else TEXT))
        self._caption(line, "BÔNUS DE CARGA").pack(side=tk.LEFT, padx=(16, 4))
        self._field(line, ("inventario", "carga_outros"), kind="int", width=36, justify="center").pack(side=tk.LEFT)
        ctk.CTkLabel(top, text="Limite de carga = 10 + 2 por ponto de FOR (−1 por ponto negativo) + bônus. Acima "
                               "dele: sobrecarregado. O dobro é o máximo (p. 141).",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT).pack(anchor=tk.W, padx=8,
                                                                                          pady=(0, 2))
        self.inv_msg = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=10, weight="bold"), text_color=WARN, height=0)
        self.inv_msg.pack(anchor=tk.W, padx=8, pady=(0, 4))
        prof = ctk.CTkFrame(view, fg_color="transparent")
        prof.pack(fill=tk.X, pady=(0, 8))
        prof.grid_columnconfigure(1, weight=1)
        self._caption(prof, "PROFICIÊNCIAS").grid(row=0, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(prof, ("proficiencias",), framed=True,
                      placeholder="ex.: armas simples, armaduras leves").grid(row=0, column=1, sticky="ew")
        self.items_view = ctk.CTkFrame(view, fg_color="transparent")
        self.items_view.pack(fill=tk.BOTH, expand=True)
        self._populate_items()

    def _populate_items(self):
        view = self.items_view
        for child in view.winfo_children():
            child.destroy()
        keys = ("nome", "quantidade", "espacos", "descricao")
        path = ("inventario", "itens")

        def add(es):
            item = {"nome": es[0].get().strip(), "quantidade": max(0, to_int(es[1].get(), 1)),
                    "espacos": max(0, to_int(es[2].get(), 1)), "descricao": es[3].get().strip()}
            livre = tormenta.carga_absoluta(self.sheet) - tormenta.espacos_usados(self.sheet)
            if item["nome"] and item["espacos"] > livre:
                self._inventory_warning(f"{item['nome']} não cabe: ocupa {item['espacos']} e só restam {max(0, livre)} "
                                        f"espaços até o dobro da carga.")
                return
            self._inventory_warning("")
            self._append(path, item, es, self._populate_items)

        scroll = self._list_section(view, self.ITEM_COLS, ("Item", "Qtd.", "Espaços", "Descrição"), add)
        self._list_rows(scroll, path, self.sheet["inventario"]["itens"], self.ITEM_COLS, keys,
                        lambda i: self._remove(path, i, self._populate_items), first_bold=False,
                        wrap_key="descricao", placeholder="Descrição do item...",
                        affixes={"quantidade": ("×", None), "espacos": (None, "esp.")},
                        clamps={"quantidade": lambda i, v: max(0, v)})

    def _inventory_warning(self, text):
        try:
            update(self.inv_msg, text=text, height=18 if text else 0)
        except tk.TclError:
            pass

    # Descrição
    def _build_description(self, view):
        for idx, (key, label) in enumerate(tormenta.DESCRICAO):
            view.grid_columnconfigure(idx, weight=1)
            view.grid_rowconfigure(0, weight=1)
            cell = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
            cell.grid(row=0, column=idx, padx=4, pady=4, sticky="nsew")
            self._caption(cell, label.upper()).pack(anchor=tk.W, padx=8, pady=(6, 2))
            self._textbox(cell, ("descricao", key)).pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
