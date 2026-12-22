"""Tela da ficha de Tormenta 20 (mesma interface do mestre, do jogador e do modo offline).

Tudo é editável no lugar. As regras do Jogo do Ano (src/tormenta.apply_rules) recalculam PV e PM pela
classe, perícias (metade do nível + atributo + treino), Defesa, carga e CD das magias a cada edição.
A mecânica dos campos fica em src/ui/sheet_base.py.
"""
import tkinter as tk

import customtkinter as ctk

from src import tormenta
from src.numeros import fmt_num, to_num
from src.sheet_io import to_int
from src.ui.common import (BUTTON, ERROR, PANEL, PANEL_DARK, TEXT, TEXT_DIM, TEXT_FAINT, TEXT_MUTED, WARN, TabBar,
                           fmt_bonus, small_button, update, update_bar)
from src.ui.sheet_base import BaseSheetView

SYSTEM = tormenta.SYSTEM
TABS = ["Perícias", "Ataques", "Magias", "Poderes", "Inventário", "Anotações"]
RESOURCE_COLORS = {"pv": "#c0392b", "pm": "#2e86c1"}
NO_ATTR = "—"
CIRCULOS = [f"{n}º círculo" for n in range(1, 6)]
DESCANSO_LABELS = {key: label for key, label, _ in tormenta.DESCANSOS}
DESCANSO_VALUES = {label: key for key, label in DESCANSO_LABELS.items()}
CLASS_NAMES = [nome for nome, *_ in tormenta.CLASSES.values()]


class SheetView(BaseSheetView):
    DEFAULT_COLOR = "#c0392b"
    apply_rules = staticmethod(tormenta.apply_rules)

    def _needs_rebuild(self):
        # classe reconhecida ou não troca PV/PM máximos calculados por digitados
        return (tormenta.class_key(self.sheet) is None) != self._built_manual

    @staticmethod
    def _display(value, kind):
        if kind == "atributo":
            return tormenta.SIGLAS.get(value, NO_ATTR)
        if kind == "circulo":
            return CIRCULOS[value - 1] if isinstance(value, int) and 1 <= value <= 5 else CIRCULOS[0]
        return BaseSheetView._display(value, kind)

    # ================================================================= API
    def set_sheet(self, new_sheet: dict):
        if not new_sheet or new_sheet == self.sheet:
            return
        old, self.sheet = self.sheet, new_sheet
        if (old.get("cor") != new_sheet.get("cor")
                or (tormenta.class_key(old) is None) != (tormenta.class_key(new_sheet) is None)):
            self._rebuild()
            return
        for get, populate in ((lambda s: s["ataques"], self._populate_attacks),
                              (lambda s: s["poderes"], self._populate_powers),
                              (lambda s: s["inventario"]["itens"], self._populate_items)):
            if len(get(old)) != len(get(new_sheet)):
                populate()
        if [m["circulo"] for m in old["magias"]["lista"]] != [m["circulo"] for m in new_sheet["magias"]["lista"]]:
            self._populate_spells()
        self._sync_fields()
        self._refresh_computed()

    # ================================================================= construção
    def _build(self, active_tab=None):
        self.fields = []
        self.computed = []
        self._built_manual = tormenta.class_key(self.sheet) is None

        header = self._card(self, fill=tk.X, padx=10, pady=(5, 10))
        self._field(header, ("nome",), width=380, size=20, bold=True, transparent=True, text_color=self.color,
                    placeholder="Nome do personagem", height=36).pack(side=tk.LEFT, padx=14, pady=8)
        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side=tk.RIGHT, padx=14)
        self._color_button(right).pack(side=tk.RIGHT, padx=(12, 0))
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
        row.pack(fill=tk.X, padx=8, pady=(0, 4))
        for idx, (attr, sigla, _nome) in enumerate(tormenta.ATRIBUTOS):
            row.grid_columnconfigure(idx, weight=1)
            box = ctk.CTkFrame(row, fg_color=PANEL_DARK, corner_radius=6)
            box.grid(row=0, column=idx, padx=2, sticky="nsew")
            self._caption(box, sigla).pack(pady=(5, 0))
            self._bonus_button(box, lambda a=attr: tormenta.atributo_request(self.sheet, a),
                               lambda a=attr: fmt_bonus(tormenta.attr(self.sheet, a)), width=50, size=15).pack(pady=2)
            self._field(box, ("atributos", attr, "valor"), kind="int", width=38, height=22, justify="center",
                        clamp=lambda v: max(tormenta.ATRIBUTO_MIN, min(v, tormenta.ATRIBUTO_MAX))).pack(pady=(0, 6))
        ctk.CTkLabel(card, text="O valor já soma a raça (p. 18). Clique no número para rolar o teste.",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT).pack(anchor=tk.W, padx=12,
                                                                                         pady=(0, 8))

    def _build_identity(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(10, 4))
        for col in (1, 3):
            grid.grid_columnconfigure(col, weight=1)
        self._caption(grid, "RAÇA").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=3)
        self._combo(grid, ("raca",), tormenta.RACAS, width=110).grid(row=0, column=1, sticky="ew", pady=3)
        self._caption(grid, "CLASSE").grid(row=0, column=2, sticky="w", padx=(8, 6), pady=3)
        self._combo(grid, ("classe",), CLASS_NAMES, width=110).grid(row=0, column=3, sticky="ew", pady=3)
        self._caption(grid, "ORIGEM").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
        self._field(grid, ("origem",), width=100, placeholder="Batedor").grid(row=1, column=1, sticky="ew", pady=3)
        self._caption(grid, "DIVINDADE").grid(row=1, column=2, sticky="w", padx=(8, 6), pady=3)
        self._field(grid, ("divindade",), width=100, placeholder="—").grid(row=1, column=3, sticky="ew", pady=3)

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
        self._option(box(2, "TAMANHO"), ("tamanho",), tormenta.TAMANHOS, width=84).pack(pady=(2, 6))
        desl = box(3, "DESLOC.")
        line = ctk.CTkFrame(desl, fg_color="transparent")
        line.pack(pady=(0, 4))
        self._field(line, ("deslocamento",), kind="int", width=34, size=14, bold=True, justify="center",
                    transparent=True, clamp=lambda v: max(0, v)).pack(side=tk.LEFT)
        meters = ctk.CTkLabel(line, text="", font=ctk.CTkFont(size=11), text_color=TEXT_DIM)
        meters.pack(side=tk.LEFT)
        self._computed(lambda: update(meters, text="m" if not tormenta.sobrecarregado(self.sheet)
                                      else f"m → {tormenta.deslocamento(self.sheet)}m",
                                      text_color=ERROR if tormenta.sobrecarregado(self.sheet) else TEXT_DIM))

    # ----------------------------------------------------------------- PV e PM (p. 106 e 236)
    def _build_status(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        if self._built_manual:
            ctk.CTkLabel(card, text="Escolha uma classe do livro para calcular PV e PM (ou digite os máximos).",
                         font=ctk.CTkFont(size=10, slant="italic"), text_color=TEXT_FAINT,
                         wraplength=330).pack(padx=12, pady=(8, 0))
        self._resource(card, "pv", "PV", "Pontos de vida")
        self._resource(card, "pm", "PM", "Pontos de mana")

        rest = ctk.CTkFrame(card, fg_color="transparent")
        rest.pack(fill=tk.X, padx=12, pady=(0, 10))
        self._caption(rest, "DESCANSO").pack(side=tk.LEFT)
        choice = ctk.CTkOptionMenu(rest, values=list(DESCANSO_VALUES), width=110, height=22, fg_color=BUTTON,
                                   button_color=BUTTON, font=ctk.CTkFont(size=10))
        choice.set(DESCANSO_LABELS["normal"])
        choice.pack(side=tk.LEFT, padx=6)
        gain = ctk.CTkLabel(rest, text="", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED)
        small_button(rest, "Descansar", lambda: self._rest(DESCANSO_VALUES[choice.get()]), width=74).pack(
            side=tk.LEFT)
        gain.pack(side=tk.LEFT, padx=6)

        def show_gain(*_):
            update(gain, text=f"+{tormenta.recuperacao(self.sheet, DESCANSO_VALUES[choice.get()])} PV e PM")
        choice.configure(command=show_gain)
        self._computed(show_gain)

    def _resource(self, parent, key, sigla, nome):
        color = RESOURCE_COLORS[key]
        frame = ctk.CTkFrame(parent, fg_color=PANEL_DARK, corner_radius=8)
        frame.pack(fill=tk.X, padx=12, pady=6)
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill=tk.X, padx=10, pady=(6, 0))
        ctk.CTkLabel(top, text=sigla, font=ctk.CTkFont(size=16, weight="bold"), text_color=color).pack(side=tk.LEFT)
        ctk.CTkLabel(top, text=nome.upper(), font=ctk.CTkFont(size=9, weight="bold"),
                     text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=8)
        if key == "pv":
            state = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=10, weight="bold"))
            state.pack(side=tk.LEFT)
            self._computed(lambda: update(state, **self._pv_state_text()))

        vals = ctk.CTkFrame(top, fg_color="transparent")
        vals.pack(side=tk.RIGHT)
        low = (lambda: tormenta.limite_morte(self.sheet)) if key == "pv" else (lambda: 0)
        self._field(vals, (key, "atual"), kind="int", width=48, size=16, bold=True, justify="center",
                    clamp=lambda v: max(low(), min(v, self.sheet[key]["max"]))).pack(side=tk.LEFT)
        ctk.CTkLabel(vals, text="/", font=ctk.CTkFont(size=16), text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=4)
        if self._built_manual:
            self._field(vals, (key, "max"), kind="int", width=48, size=16, justify="center",
                        clamp=lambda v: max(0, v)).pack(side=tk.LEFT)
        else:
            self._value_label(vals, lambda: self.sheet[key]["max"], size=16, width=40).pack(side=tk.LEFT)

        bar = ctk.CTkProgressBar(frame, fg_color=BUTTON, progress_color=color, height=8)
        bar.pack(fill=tk.X, padx=10, pady=6)
        self._computed(lambda: update_bar(bar, max(0, self.sheet[key]["atual"]) / max(1, self.sheet[key]["max"])))

        ctrl = ctk.CTkFrame(frame, fg_color="transparent")
        ctrl.pack(fill=tk.X, padx=10, pady=(0, 8))
        for delta in (-5, -1, 1, 5):
            small_button(ctrl, fmt_bonus(delta) if delta > 0 else str(delta),
                         lambda d=delta: self._adjust(key, d)).pack(side=tk.LEFT, padx=2)
        amount = ctk.CTkEntry(ctrl, width=40, height=22, justify="center", placeholder_text="valor",
                              font=ctk.CTkFont(size=10))
        amount.pack(side=tk.LEFT, padx=(8, 2))
        minus, plus = ("Dano", "Cura") if key == "pv" else ("Gastar", "Ganhar")
        for text, sign in ((minus, -1), (plus, 1)):
            small_button(ctrl, text, lambda s=sign: self._from_entry(key, amount, s), width=46).pack(
                side=tk.LEFT, padx=2)
        amount.bind("<Return>", lambda *_: self._from_entry(key, amount, -1))

        extra = ctk.CTkFrame(frame, fg_color="transparent")
        extra.pack(fill=tk.X, padx=10, pady=(0, 8))
        self._caption(extra, "TEMP.").pack(side=tk.LEFT)
        self._field(extra, (key, "temp"), kind="int", width=36, height=22, justify="center",
                    clamp=lambda v: max(0, v)).pack(side=tk.LEFT, padx=4)
        if not self._built_manual:
            self._field(extra, (key, "bonus"), kind="int", width=36, height=22, justify="center").pack(side=tk.RIGHT)
            ctk.CTkLabel(extra, text="bônus no máximo", font=ctk.CTkFont(size=9),
                         text_color=TEXT_FAINT).pack(side=tk.RIGHT, padx=4)
        if key == "pv":
            self._bleeding_row(frame)

    def _pv_state_text(self):
        estado = tormenta.estado_pv(self.sheet)
        if estado == "morto":
            return {"text": "MORTO", "text_color": ERROR}
        if estado == "sangrando":
            return {"text": "SANGRANDO", "text_color": ERROR}
        if estado == "estavel":
            return {"text": "ESTÁVEL (inconsciente)", "text_color": WARN}
        return {"text": ""}

    def _bleeding_row(self, frame):
        """Sangrando (p. 236): Constituição CD 15 no início do turno; falhou, perde 1d6 PV."""
        row = ctk.CTkFrame(frame, fg_color=PANEL, corner_radius=6)
        self._roll_button(row, lambda: tormenta.sangrando_request(self.sheet), text="CON CD 15", width=90).pack(
            side=tk.LEFT, padx=6, pady=6)
        self._roll_button(row, lambda: {"sides": 6, "qty": 1, "mode": "normal", "extra": 0, "bonus": 0,
                                        "label": "Perda por sangramento"}, text="Falhou: 1d6", width=96).pack(
            side=tk.LEFT, padx=2)
        small_button(row, "Estabilizou", lambda: self._commit(("estabilizado",), True), width=80).pack(
            side=tk.LEFT, padx=6)
        hint = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT,
                            wraplength=330, justify="left")
        state = {"shown": None}

        def show():
            estado = tormenta.estado_pv(self.sheet)
            visible = estado == "sangrando"
            update(hint, text=f"Morre com {tormenta.limite_morte(self.sheet)} PV. Cura (CD 15) ou qualquer cura "
                              f"também estabiliza." if estado in ("sangrando", "estavel") else "")
            if visible != state["shown"]:
                state["shown"] = visible
                if visible:
                    row.pack(fill=tk.X, padx=10, pady=(0, 4))
                    hint.pack(anchor=tk.W, padx=12, pady=(0, 6))
                else:
                    row.pack_forget()
                    hint.pack_forget()
        self._computed(show)

    def _adjust(self, key, delta):
        if key == "pv":
            (tormenta.sofrer_dano if delta < 0 else tormenta.curar)(self.sheet, abs(delta))
        elif delta < 0:
            tormenta.gastar_pm(self.sheet, -delta)
        else:
            pm = self.sheet["pm"]
            pm["atual"] = min(pm["max"], pm["atual"] + delta)
        self._changed()

    def _from_entry(self, key, entry, sign):
        valor = max(0, to_int(entry.get(), 0))
        entry.delete(0, tk.END)
        self.winfo_toplevel().focus()
        if valor:
            self._adjust(key, sign * valor)

    def _rest(self, condicao):
        tormenta.descansar(self.sheet, condicao)
        self._changed()

    # ----------------------------------------------------------------- Defesa (p. 106)
    def _build_defense(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill=tk.X, padx=12, pady=(10, 4))
        shield = ctk.CTkFrame(top, fg_color=PANEL_DARK, corner_radius=8, width=74, height=64)
        shield.pack(side=tk.LEFT)
        shield.pack_propagate(False)
        self._caption(shield, "DEFESA").pack(pady=(5, 0))
        self._value_label(shield, lambda: tormenta.defesa(self.sheet), size=22).pack()

        formula = ctk.CTkFrame(top, fg_color="transparent")
        formula.pack(side=tk.LEFT, padx=8)
        des = ctk.CTkLabel(formula, text="", font=ctk.CTkFont(size=12), text_color=TEXT_DIM)
        des.pack(side=tk.LEFT)
        self._computed(lambda: update(des, text=f"= 10 + DES ({tormenta.attr(self.sheet, 'destreza')}) +"))
        for idx, (label, key) in enumerate((("Armad.", "armadura"), ("Escudo", "escudo"), ("Outros", "outros"))):
            col = ctk.CTkFrame(formula, fg_color="transparent")
            col.pack(side=tk.LEFT, padx=2)
            self._field(col, ("defesa", key), kind="int", width=36, justify="center").pack()
            ctk.CTkLabel(col, text=label, font=ctk.CTkFont(size=8), text_color=TEXT_FAINT).pack()
            if idx < 2:
                ctk.CTkLabel(formula, text="+", text_color=TEXT_DIM).pack(side=tk.LEFT)

        pen = ctk.CTkFrame(card, fg_color="transparent")
        pen.pack(fill=tk.X, padx=12, pady=(4, 2))
        self._caption(pen, "PENALIDADE DE ARMADURA").pack(side=tk.LEFT)
        self._field(pen, ("defesa", "penalidade"), kind="int", width=36, justify="center",
                    clamp=lambda v: -abs(v)).pack(side=tk.LEFT, padx=6)
        total = ctk.CTkLabel(pen, text="", font=ctk.CTkFont(size=10, weight="bold"), text_color=ERROR)
        total.pack(side=tk.LEFT)
        self._computed(lambda: update(total, text="−5 sobrecarregado" if tormenta.sobrecarregado(self.sheet) else ""))
        self._textbox(card, ("defesa", "descricao"), framed=True,
                      placeholder="Armadura e escudo (ex.: couro batido +2, escudo leve +1)").pack(
            fill=tk.X, padx=12, pady=(4, 10))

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
        self._build_spells(views["Magias"])
        self.powers_view = views["Poderes"]
        self._populate_powers()
        self._build_inventory(views["Inventário"])
        self._build_notes(views["Anotações"])
        self.tabs.switch(active_tab if active_tab in views else None)

    def _build_skills(self, view):
        head = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=5)
        head.pack(fill=tk.X, pady=(0, 6))
        scroll = ctk.CTkScrollableFrame(view, fg_color=PANEL_DARK)
        scroll.pack(fill=tk.BOTH, expand=True)
        widths = (30, 200, 46, 56, 62)
        for col, (text, w) in enumerate(zip(("", "PERÍCIA", "ATRIB.", "OUTROS", "BÔNUS"), widths)):
            for frame in (head, scroll):
                frame.grid_columnconfigure(col, minsize=w, weight=1 if col == 1 else 0)
            self._caption(head, text).grid(row=0, column=col, sticky="w" if col == 1 else "", pady=5)

        for r, (key, nome, attr, so_treinada, armadura) in enumerate(tormenta.PERICIAS):
            path = ("pericias", key, "treinado")
            dot = ctk.CTkButton(scroll, text="", width=22, height=20, fg_color="transparent", hover_color=PANEL,
                                font=ctk.CTkFont(size=14), command=lambda p=path: self._commit(p, not self._get(p)))
            dot.grid(row=r, column=0, pady=1)
            self._computed(lambda d=dot, p=path: update(d, text="●" if self._get(p) else "○",
                                                         text_color=self.color if self._get(p) else "#555555"))
            marks = ("*" if so_treinada else "") + ("+" if armadura else "")
            name_cell = ctk.CTkFrame(scroll, fg_color="transparent")
            name_cell.grid(row=r, column=1, sticky="w")
            label = ctk.CTkLabel(name_cell, text=f"{nome.upper()}{marks}", font=ctk.CTkFont(size=11, weight="bold"))
            label.pack(side=tk.LEFT)
            # perícia "somente treinada" sem treino fica apagada: o teste não pode ser feito (p. 114)
            self._computed(lambda k=key, lb=label: update(lb, text_color=TEXT_FAINT if k in tormenta.PERICIAS_TREINADAS
                                                          and not self.sheet["pericias"][k]["treinado"] else TEXT))
            if key in tormenta.OFICIOS:
                self._field(name_cell, ("pericias", key, "nome"), width=100, placeholder="qual?",
                            height=22).pack(side=tk.LEFT, padx=6)
            ctk.CTkLabel(scroll, text=tormenta.SIGLAS[attr], font=ctk.CTkFont(size=10), text_color=TEXT_MUTED).grid(
                row=r, column=2)
            self._field(scroll, ("pericias", key, "outros"), kind="int", width=40, justify="center",
                        height=22).grid(row=r, column=3, pady=1)
            self._bonus_button(
                scroll, lambda k=key: tormenta.pericia_request(self.sheet, k),
                lambda k=key: fmt_bonus(tormenta.bonus_pericia(self.sheet, k)),
                lambda k=key: self._skill_color(k),
            ).grid(row=r, column=4, pady=1)
        self._stripe_rows(scroll)

        hint = ctk.CTkLabel(view, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT)
        hint.pack(anchor=tk.W, pady=(4, 0))
        self._computed(lambda: update(hint, text=(
            f"Bônus = metade do nível ({tormenta.metade_nivel(self.sheet)}) + atributo + treino "
            f"(+{tormenta.bonus_treino(self.sheet['nivel'])}) + outros.   * Somente treinada (sem treino, "
            "não rola).   + Penalidade de armadura.   Furtividade inclui o tamanho.")))

    def _skill_color(self, key):
        if not tormenta.pode_usar_pericia(self.sheet, key):
            return TEXT_FAINT
        if key in tormenta.PERICIAS_ARMADURA and tormenta.penalidade_armadura(self.sheet):
            return ERROR
        return TEXT

    # Ataques (p. 230)
    ATTACK_COLS = [(130, True), (90, False), (90, False), (50, False), (120, True)]

    def _populate_attacks(self):
        view = self.attacks_view
        for child in view.winfo_children():
            child.destroy()
        keys, path = ("nome", "ataque", "dano", "critico", "descricao"), ("ataques",)
        scroll = self._list_section(
            view, self.ATTACK_COLS[:4] + [(160, True)],
            ("Arma ou ataque", "Luta ou +5", "1d8+FOR", "19/x3", "Tipo, alcance..."),
            lambda es: self._append(path, {k: e.get().strip() for k, e in zip(keys, es)}, es,
                                    self._populate_attacks))

        def item(idx):
            lista = self.sheet["ataques"]
            return lista[idx] if idx < len(lista) else {}

        rolls = {"ataque": lambda i: tormenta.ataque_request(self.sheet, item(i).get("ataque"),
                                                             item(i).get("nome") or "Ataque"),
                 "dano": lambda i: tormenta.dano_request(self.sheet, item(i).get("dano"),
                                                         f"{item(i).get('nome') or 'Ataque'} (dano)")}
        self._list_rows(scroll, path, self.sheet["ataques"], self.ATTACK_COLS[:4], keys[:4],
                        lambda i: self._remove(path, i, self._populate_attacks), wrap_key="descricao",
                        placeholder="Tipo de dano, alcance, efeito...", rolls=rolls,
                        affixes={"ataque": ("Ataque", None), "dano": ("Dano", None), "critico": ("Crít.", None)})
        ctk.CTkLabel(view, text="Ataque: a perícia (Luta, Pontaria +1 = perícia + 1) ou um número. "
                                "Dano: 1d8+FOR soma a Força. Crítico só anotado (ex.: 19/x3).",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT, wraplength=560,
                     justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

    # Magias (p. 170 e 227)
    SPELL_COLS = [(160, True), (90, False), (240, True)]

    def _build_spells(self, view):
        top = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
        top.pack(fill=tk.X, pady=(0, 8))
        line = ctk.CTkFrame(top, fg_color="transparent")
        line.pack(fill=tk.X, padx=8, pady=(8, 4))
        self._caption(line, "ATRIBUTO-CHAVE").pack(side=tk.LEFT)
        siglas = list(tormenta.SIGLAS.values())
        self._option(line, ("magias", "atributo"), [NO_ATTR] + siglas, width=70, kind="atributo",
                     parse=lambda label: next((a for a, s in tormenta.SIGLAS.items() if s == label), "")).pack(
            side=tk.LEFT, padx=6)
        self._caption(line, "CD").pack(side=tk.LEFT, padx=(12, 4))
        self._value_label(line, lambda: tormenta.cd_magia(self.sheet) or NO_ATTR, size=15).pack(side=tk.LEFT)
        self._caption(line, "OUTROS").pack(side=tk.LEFT, padx=(12, 4))
        self._field(line, ("magias", "cd_outros"), kind="int", width=36, justify="center").pack(side=tk.LEFT)
        hint = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT)
        hint.pack(anchor=tk.W, padx=8, pady=(0, 8))
        self._computed(lambda: update(hint, text=(
            "Sem atributo: escolha um (ou uma classe conjuradora) para calcular a CD."
            if tormenta.atributo_magia(self.sheet) is None else
            "CD = 10 + metade do nível + atributo-chave (p. 227).  Custo: 1º 1 PM, 2º 3, 3º 6, 4º 10, 5º 15 "
            "(p. 170).")))
        self.spells_view = ctk.CTkFrame(view, fg_color="transparent")
        self.spells_view.pack(fill=tk.BOTH, expand=True)
        self._populate_spells()

    def _populate_spells(self):
        view = self.spells_view
        for child in view.winfo_children():
            child.destroy()
        path = ("magias", "lista")

        def add(entries):
            nome, circulo, descricao = (e.get().strip() for e in entries)
            self._append(path, {"nome": nome, "circulo": max(1, min(to_int(circulo, 1), 5)), "escola": "",
                                "descricao": descricao}, entries, self._populate_spells)

        scroll = self._list_section(view, self.SPELL_COLS, ("Magia", "Círculo (1-5)", "Execução, alcance, efeito..."),
                                    add)
        lista = self.sheet["magias"]["lista"]
        for idx in sorted(range(len(lista)), key=lambda i: (lista[i]["circulo"], lista[i]["nome"].lower())):
            base = path + (idx,)
            row = ctk.CTkFrame(scroll, fg_color=PANEL)
            row.pack(fill=tk.X, pady=3, padx=4)
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill=tk.X)
            small_button(line, "X", lambda i=idx: self._remove(path, i, self._populate_spells), width=24,
                         danger=True, height=20).pack(side=tk.RIGHT, padx=8)
            cast = small_button(line, "", lambda i=idx: self._cast(i), width=70, height=20)
            cast.pack(side=tk.RIGHT, padx=2)
            self._computed(lambda b=cast, i=idx: update(
                b, text=f"Lançar −{tormenta.custo_magia(self.sheet['magias']['lista'][i]['circulo'])} PM",
                state="normal" if self.sheet["pm"]["atual"] + self.sheet["pm"]["temp"]
                >= tormenta.custo_magia(self.sheet["magias"]["lista"][i]["circulo"]) else "disabled"))
            menu = self._option(line, base + ("circulo",), CIRCULOS, width=92, kind="circulo",
                                parse=lambda label: CIRCULOS.index(label) + 1)
            menu.configure(command=lambda label, b=base: (self._commit(b + ("circulo",), CIRCULOS.index(label) + 1),
                                                          self.after_idle(self._populate_spells)))
            menu.pack(side=tk.LEFT, padx=(6, 3), pady=3)
            self._field(line, base + ("nome",), width=120, transparent=True, bold=True, size=12,
                        text_color=self.color).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
            self._textbox(row, base + ("descricao",), auto_height=True, text_color=TEXT_DIM,
                          placeholder="Escola, execução, alcance, alvo, duração, resistência, efeito...").pack(
                fill=tk.X, padx=6, pady=(0, 6))

    def _cast(self, idx):
        """Lançar a magia desconta o custo do círculo (aprimoramentos: use o campo de PM)."""
        custo = tormenta.custo_magia(self.sheet["magias"]["lista"][idx]["circulo"])
        if self.sheet["pm"]["atual"] + self.sheet["pm"]["temp"] >= custo:
            tormenta.gastar_pm(self.sheet, custo)
            self._changed()

    # Poderes e habilidades (raça, origem, classe, gerais)
    POWER_COLS = [(160, True), (90, False)]

    def _populate_powers(self):
        view = self.powers_view
        for child in view.winfo_children():
            child.destroy()
        keys, path = ("nome", "origem", "detalhes"), ("poderes",)
        top = ctk.CTkFrame(view, fg_color="transparent")
        top.pack(fill=tk.X, pady=(0, 8))
        top.grid_columnconfigure(1, weight=1)
        self._caption(top, "PROFICIÊNCIAS").grid(row=0, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(top, ("proficiencias",), framed=True,
                      placeholder="ex.: armas marciais, armaduras pesadas, escudos").grid(row=0, column=1, sticky="ew")
        scroll = self._list_section(
            view, self.POWER_COLS + [(200, True)], ("Poder ou habilidade", "Raça, classe...", "O que faz"),
            lambda es: self._append(path, {k: e.get().strip() for k, e in zip(keys, es)}, es,
                                    self._populate_powers))
        self._list_rows(scroll, path, self.sheet["poderes"], self.POWER_COLS, keys[:2],
                        lambda i: self._remove(path, i, self._populate_powers), wrap_key="detalhes",
                        placeholder="O que o poder faz, custo em PM...")

    # Inventário (p. 141)
    ITEM_COLS = [(220, True), (60, False)]

    def _build_inventory(self, view):
        top = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
        top.pack(fill=tk.X, pady=(0, 8))
        line = ctk.CTkFrame(top, fg_color="transparent")
        line.pack(fill=tk.X, padx=8, pady=8)
        self._caption(line, "TIBARES (T$)").pack(side=tk.LEFT)
        self._field(line, ("inventario", "dinheiro"), kind="num", width=70, justify="center",
                    clamp=lambda v: max(0, v)).pack(side=tk.LEFT, padx=(6, 16))
        self._caption(line, "CARGA").pack(side=tk.LEFT, padx=(0, 4))
        load = ctk.CTkLabel(line, text="", font=ctk.CTkFont(size=12, weight="bold"))
        load.pack(side=tk.LEFT)
        self._computed(lambda: update(
            load, text=f"{fmt_num(tormenta.espacos_usados(self.sheet))} / {tormenta.carga_max(self.sheet)} espaços"
                       f"  (máx. {2 * tormenta.carga_max(self.sheet)})"
                       + ("  SOBRECARREGADO: −5 de penalidade de armadura e −3m" if tormenta.sobrecarregado(self.sheet)
                          else ""),
            text_color=ERROR if tormenta.sobrecarregado(self.sheet) else TEXT))
        self.items_view = ctk.CTkFrame(view, fg_color="transparent")
        self.items_view.pack(fill=tk.BOTH, expand=True)
        self._populate_items()

    def _populate_items(self):
        view = self.items_view
        for child in view.winfo_children():
            child.destroy()
        keys, path = ("nome", "espacos", "descricao"), ("inventario", "itens")

        def add(es):
            item = {"nome": es[0].get().strip(), "espacos": max(0, to_num(es[1].get(), 1)),
                    "descricao": es[2].get().strip()}
            self._append(path, item, es, self._populate_items)

        scroll = self._list_section(view, self.ITEM_COLS + [(200, True)], ("Item", "Espaços", "Descrição"), add)
        self._list_rows(scroll, path, self.sheet["inventario"]["itens"], self.ITEM_COLS, keys[:2],
                        lambda i: self._remove(path, i, self._populate_items), first_bold=False,
                        wrap_key="descricao", placeholder="Descrição do item",
                        clamps={"espacos": lambda _i, v: max(0, v)})

    # Anotações
    def _build_notes(self, view):
        for idx, (key, label) in enumerate((("aparencia", "Aparência e personalidade"),
                                            ("anotacoes", "Histórico, aliados, tesouros..."))):
            view.grid_columnconfigure(idx, weight=1)
            view.grid_rowconfigure(0, weight=1)
            cell = ctk.CTkFrame(view, fg_color=PANEL_DARK, corner_radius=6)
            cell.grid(row=0, column=idx, padx=4, pady=4, sticky="nsew")
            self._caption(cell, label.upper()).pack(anchor=tk.W, padx=8, pady=(6, 2))
            self._textbox(cell, (key,)).pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
