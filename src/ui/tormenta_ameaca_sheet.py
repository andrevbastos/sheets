"""Ficha de ameaça de Tormenta20 (só do mestre), no formato dos blocos de criatura do livro
(Jogo do Ano, p. 282-284; Ameaças de Arton).

Os números são digitados como no livro (Defesa 27, Fort +6, "Garras +17", "1d8+6") e cada teste, perícia e
ação tem um botão que rola. O ND dá a XP do desafio (ND × 1.000).
"""
import tkinter as tk

import customtkinter as ctk

from src import tormenta
from src.ui.common import (BUTTON, ERROR, PANEL, PANEL_DARK, TEXT, TEXT_DIM, TEXT_FAINT, TEXT_MUTED, TabBar,
                           dice_icon, fmt_bonus, small_button, update, update_bar)
from src.ui.sheet_base import BaseSheetView
from src.ui.tormenta_sheet import RESOURCE_COLORS

TABS = ["Ações", "Descrição"]
NONE = "—"


class SheetView(BaseSheetView):
    DEFAULT_COLOR = "#8b1e1e"
    apply_rules = staticmethod(tormenta.apply_rules)

    @staticmethod
    def _display(value, kind):
        if kind == "nulo":
            return "–" if value is None else str(value)
        if kind == "papel":
            return value or NONE
        return BaseSheetView._display(value, kind)

    # ================================================================= API
    def set_sheet(self, new_sheet: dict):
        if not new_sheet or new_sheet == self.sheet:
            return
        old, self.sheet = self.sheet, new_sheet
        if old.get("cor") != new_sheet.get("cor"):
            self._rebuild()
            return
        if len(old.get("acoes", [])) != len(new_sheet.get("acoes", [])):
            self._populate_actions()
        self._sync_fields()
        self._refresh_computed()

    # ================================================================= construção
    def _build(self, active_tab=None):
        self.fields = []
        self.computed = []

        header = self._card(self, fill=tk.X, padx=10, pady=(5, 10))
        top = ctk.CTkFrame(header, fg_color="transparent")
        top.pack(fill=tk.X)
        self._field(top, ("nome",), width=340, size=20, bold=True, transparent=True, text_color=self.color,
                    placeholder="Nome da ameaça", height=36).pack(side=tk.LEFT, padx=14, pady=(8, 0))
        right = ctk.CTkFrame(top, fg_color="transparent")
        right.pack(side=tk.RIGHT, padx=14, pady=(8, 0))
        self._caption(right, "ND").pack(side=tk.LEFT, padx=(0, 6))
        self._option(right, ("nd",), tormenta.NDS, width=64).pack(side=tk.LEFT)
        xp = ctk.CTkLabel(right, text="", font=ctk.CTkFont(size=11), text_color=TEXT_DIM)
        xp.pack(side=tk.LEFT, padx=(10, 0))
        self._computed(lambda: update(xp, text=f"{self.sheet['xp']:,} XP".replace(",", ".")
                                      if self.sheet["xp"] is not None else ""))
        line = ctk.CTkFrame(header, fg_color="transparent")
        line.pack(fill=tk.X, padx=14, pady=(2, 8))
        self._field(line, ("criatura",), width=220, placeholder="Humanoide (humano)").pack(side=tk.LEFT)
        self._option(line, ("tamanho",), tormenta.TAMANHOS, width=100).pack(side=tk.LEFT, padx=6)
        self._caption(line, "PAPEL").pack(side=tk.LEFT, padx=(10, 4))
        self._option(line, ("papel",), [NONE] + tormenta.PAPEIS, width=96, kind="papel",
                     parse=lambda label: "" if label == NONE else label).pack(side=tk.LEFT)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        left = ctk.CTkScrollableFrame(body, fg_color="transparent", width=380)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self._build_senses(left)
        self._build_life(left)
        self._build_defenses(left)
        self._build_attributes(left)
        self._build_other(left)
        self._build_tabs(right_col, active_tab)

    # ----------------------------------------------------------------- coluna esquerda
    def _test_cell(self, parent, key, caption):
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        self._caption(cell, caption).pack(side=tk.LEFT)
        self._field(cell, ("testes", key), kind="int", width=40, justify="center", height=22).pack(side=tk.LEFT,
                                                                                                    padx=3)
        self._roll_button(cell, lambda: tormenta.ameaca_teste_request(self.sheet, key)).pack(side=tk.LEFT)
        return cell

    def _build_senses(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        line = ctk.CTkFrame(card, fg_color="transparent")
        line.pack(fill=tk.X, padx=12, pady=(10, 4))
        self._test_cell(line, "iniciativa", "INICIATIVA").pack(side=tk.LEFT, padx=(0, 12))
        self._test_cell(line, "percepcao", "PERCEPÇÃO").pack(side=tk.LEFT)
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(0, 10))
        grid.grid_columnconfigure(1, weight=1)
        self._caption(grid, "SENTIDOS").grid(row=0, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(grid, ("sentidos",), framed=True, placeholder="ex.: visão no escuro, faro").grid(
            row=0, column=1, sticky="ew")

    def _build_life(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        for key, sigla in (("pv", "PV"), ("pm", "PM")):
            color = RESOURCE_COLORS[key]
            frame = ctk.CTkFrame(card, fg_color=PANEL_DARK, corner_radius=8)
            frame.pack(fill=tk.X, padx=12, pady=(10 if key == "pv" else 0, 10))
            top = ctk.CTkFrame(frame, fg_color="transparent")
            top.pack(fill=tk.X, padx=10, pady=(6, 0))
            ctk.CTkLabel(top, text=sigla, font=ctk.CTkFont(size=16, weight="bold"), text_color=color).pack(
                side=tk.LEFT)
            if key == "pv":
                state = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=10, weight="bold"), text_color=ERROR)
                state.pack(side=tk.LEFT, padx=8)
                self._computed(lambda s=state: update(s, text=" ".join(t for t, _ in tormenta.estados(self.sheet))))
                self._caption(top, "TEMP").pack(side=tk.LEFT, padx=(4, 4))
                self._field(top, ("pv", "temp"), kind="int", width=34, justify="center",
                            clamp=lambda v: max(0, v)).pack(side=tk.LEFT)
            vals = ctk.CTkFrame(top, fg_color="transparent")
            vals.pack(side=tk.RIGHT)
            low = (lambda: -tormenta.limite_morte(self.sheet)) if key == "pv" else (lambda: 0)
            self._field(vals, (key, "atual"), kind="int", width=52, size=16, bold=True, justify="center",
                        clamp=lambda v, k=key, lo=low: max(lo(), min(v, self.sheet[k]["max"]))).pack(side=tk.LEFT)
            ctk.CTkLabel(vals, text="/", font=ctk.CTkFont(size=16), text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=4)
            self._field(vals, (key, "max"), kind="int", width=52, size=16, justify="center",
                        clamp=lambda v: max(0, v)).pack(side=tk.LEFT)
            bar = ctk.CTkProgressBar(frame, fg_color=BUTTON, progress_color=color, height=8)
            bar.pack(fill=tk.X, padx=10, pady=6)
            self._computed(lambda k=key, b=bar: update_bar(b, self.sheet[k]["atual"] / max(1, self.sheet[k]["max"])))
            buttons = ctk.CTkFrame(frame, fg_color="transparent")
            buttons.pack(fill=tk.X, padx=10, pady=(0, 8))
            for delta in (-10, -5, -1, 1, 5, 10):
                small_button(buttons, fmt_bonus(delta) if delta > 0 else str(delta),
                             lambda d=delta, k=key: self._adjust(k, d), width=32).pack(side=tk.LEFT, padx=2)

    def _adjust(self, key, delta):
        if key == "pv":
            (tormenta.sofrer_dano if delta < 0 else tormenta.curar)(self.sheet, abs(delta))
        else:
            tormenta.gastar_pm(self.sheet, -delta)
        self._changed()

    def _build_defenses(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill=tk.X, padx=12, pady=(10, 4))
        shield = ctk.CTkFrame(top, fg_color=PANEL_DARK, corner_radius=8, width=74, height=64)
        shield.pack(side=tk.LEFT, padx=(0, 10))
        shield.pack_propagate(False)
        self._caption(shield, "DEFESA").pack(pady=(5, 0))
        self._field(shield, ("defesa",), kind="int", width=50, size=20, bold=True, justify="center",
                    transparent=True, height=30).pack()
        tests = ctk.CTkFrame(top, fg_color="transparent")
        tests.pack(side=tk.LEFT, fill=tk.X)
        for key, nome in tormenta.RESISTENCIAS:
            self._test_cell(tests, key, nome[:4].upper() + ".").pack(anchor=tk.W, pady=1)
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(4, 10))
        grid.grid_columnconfigure(1, weight=1)
        self._caption(grid, "RESISTÊNCIAS").grid(row=0, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(grid, ("resistencias",), framed=True,
                      placeholder="ex.: RD 5, imunidade a veneno, resistência a magia +2").grid(row=0, column=1,
                                                                                               sticky="ew")

    def _build_attributes(self, parent):
        card = self._card(parent, "ATRIBUTOS", fill=tk.X, pady=(0, 10))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill=tk.X, padx=8, pady=(0, 4))
        for idx, (key, sigla, _nome) in enumerate(tormenta.ATRIBUTOS):
            row.grid_columnconfigure(idx, weight=1)
            box = ctk.CTkFrame(row, fg_color=PANEL_DARK, corner_radius=6)
            box.grid(row=0, column=idx, padx=2, sticky="nsew")
            self._caption(box, sigla).pack(pady=(5, 0))
            self._field(box, ("atributos", key), kind="nulo", width=42, size=18, bold=True, justify="center",
                        transparent=True, height=28).pack()
            self._roll_button(box, lambda k=key: None if self.sheet["atributos"][k] is None
                              else tormenta.atributo_request(self.sheet, k), width=30).pack(pady=(0, 6))
        ctk.CTkLabel(card, text="Escreva – para um atributo nulo (a criatura não o possui, p. 284).",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT).pack(anchor=tk.W, padx=12,
                                                                                          pady=(0, 8))

    def _commit(self, path, value):
        if path[0] == "atributos":  # número ou nulo ("–")
            value = tormenta._atributo_nulo(value, lambda v, d: int(str(v).replace("+", "")) if
                                            str(v).replace("+", "").lstrip("-").isdigit() else d)
        super()._commit(path, value)

    def _build_other(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(10, 2))
        grid.grid_columnconfigure(1, weight=1)
        self._caption(grid, "DESLOC.").grid(row=0, column=0, sticky="w", pady=2, padx=(0, 8))
        self._field(grid, ("deslocamento",), width=200, placeholder="9m (6q), voo 12m (8q)").grid(
            row=0, column=1, sticky="ew", pady=2)
        self._caption(grid, "PERÍCIAS").grid(row=1, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(grid, ("pericias",), framed=True, placeholder="ex.: Furtividade +9, Sobrevivência +6").grid(
            row=1, column=1, sticky="ew", pady=2)
        self._caption(grid, "EQUIPAM.").grid(row=2, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(grid, ("equipamento",), framed=True, placeholder="ex.: couro batido, maça").grid(
            row=2, column=1, sticky="ew", pady=2)
        self._caption(grid, "TESOURO").grid(row=3, column=0, sticky="w", pady=2, padx=(0, 8))
        self._option(grid, ("tesouro",), tormenta.TESOUROS, width=100).grid(row=3, column=1, sticky="w", pady=2)

        chips = ctk.CTkFrame(card, fg_color="transparent")
        chips.pack(fill=tk.X, padx=12, pady=(2, 10))
        state = {"shown": None}

        def refresh():
            if not chips.winfo_exists():
                raise tk.TclError("ficha refeita")
            pericias = tormenta.pericias_ameaca(self.sheet)
            if pericias == state["shown"]:
                return
            state["shown"] = pericias
            for child in chips.winfo_children():
                child.destroy()
            for nome, bonus in pericias:
                req = tormenta.teste_request(bonus, nome)
                button = small_button(chips, f"{nome} {fmt_bonus(bonus)}", None, width=40, height=22,
                                      image=dice_icon(dim=self.on_roll is None), compound="left")
                self._rollable(button, lambda r=req: r)
                button.pack(side=tk.LEFT, padx=(0, 4), pady=2)
                if self.on_roll is None:
                    button.configure(state="disabled")

        self._computed(refresh)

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
        self.actions_view = views["Ações"]
        self._populate_actions()
        cell = ctk.CTkFrame(views["Descrição"], fg_color=PANEL_DARK, corner_radius=6)
        cell.pack(fill=tk.BOTH, expand=True)
        self._caption(cell, "DESCRIÇÃO E TÁTICAS").pack(anchor=tk.W, padx=8, pady=(6, 2))
        self._textbox(cell, ("descricao",)).pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.tabs.switch(active_tab if active_tab in views else None)

    ACTION_ADD_COLS = [(150, True), (70, False), (90, False)]

    def _populate_actions(self):
        view = self.actions_view
        for child in view.winfo_children():
            child.destroy()
        path = ("acoes",)

        def add(es):
            nome, teste, dano = (e.get().strip() for e in es)
            self._append(path, {"nome": nome, "execucao": "Padrão", "custo": "", "teste": teste, "dano": dano,
                                "critico": "", "descricao": ""}, es, self._populate_actions)

        def item(idx):
            lista = self.sheet["acoes"]
            return lista[idx] if idx < len(lista) else {}

        def teste(idx):
            return tormenta.ameaca_ataque_request(item(idx).get("teste"), item(idx).get("nome") or "Ataque")

        def dano(idx):
            return tormenta.dano_request(self.sheet, item(idx).get("dano"), f"{item(idx).get('nome') or 'Ataque'} (dano)")

        scroll = self._list_section(view, self.ACTION_ADD_COLS, ("Ação ou ataque", "+17", "1d8+6 corte"), add)
        for idx in range(len(self.sheet["acoes"])):
            base = path + (idx,)
            row = ctk.CTkFrame(scroll, fg_color=PANEL)
            row.pack(fill=tk.X, pady=3, padx=4)
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill=tk.X)
            small_button(line, "X", lambda i=idx: self._remove(path, i, self._populate_actions), width=24,
                         danger=True, height=20).pack(side=tk.RIGHT, padx=8)
            ctk.CTkLabel(line, text="PM", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED).pack(side=tk.RIGHT,
                                                                                                padx=(0, 6))
            self._field(line, base + ("custo",), width=30, justify="right", height=22).pack(side=tk.RIGHT)
            self._option(line, base + ("execucao",), tormenta.EXECUCOES, width=96).pack(side=tk.RIGHT, padx=4)
            # nome em branco: as cores das ameaças costumam ser escuras demais para ler
            self._field(line, base + ("nome",), width=80, transparent=True, bold=True, size=12,
                        text_color=TEXT).pack(side=tk.LEFT, padx=3, fill=tk.X, expand=True)
            rolls_line = ctk.CTkFrame(row, fg_color="transparent")
            rolls_line.pack(fill=tk.X, padx=(6, 0))
            for key, label, width, fn in (("teste", "Ataque", 70, teste), ("dano", "Dano", 120, dano)):
                self._roll_button(rolls_line, lambda f=fn, i=idx: f(i), text=label, width=70).pack(
                    side=tk.LEFT, padx=(4, 0))
                self._field(rolls_line, base + (key,), width=width, height=22, placeholder=NONE).pack(
                    side=tk.LEFT, padx=(4, 10))
            ctk.CTkLabel(rolls_line, text="Crít.", font=ctk.CTkFont(size=10), text_color=TEXT_MUTED).pack(
                side=tk.LEFT)
            self._field(rolls_line, base + ("critico",), width=60, height=22, placeholder="19/x3").pack(
                side=tk.LEFT, padx=4)
            self._textbox(row, base + ("descricao",), auto_height=True, text_color=TEXT_DIM,
                          placeholder="Alcance, efeito, resistência (Ref CD 24 reduz à metade)...").pack(
                fill=tk.X, padx=6, pady=(0, 6))
        ctk.CTkLabel(view, text="Ataque: o bônus do livro (+17). Execução Passiva = habilidade sempre ativa. "
                                "Magias também entram aqui, com o custo em PM.",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT, wraplength=600,
                     justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))
