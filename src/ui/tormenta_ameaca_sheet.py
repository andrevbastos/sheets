"""Ficha de ameaça de Tormenta 20 (só do mestre), no formato das criaturas do capítulo 7.

Fichas de ameaça guardam só os valores finais (p. 322). O ND mostra a linha da Tabela 7-2 (p. 323) e
"Aplicar tabela" preenche Defesa, PV, CD, resistências, Iniciativa e Percepção; tudo fica editável.
Cada número de teste tem o botão de rolar ao lado.
"""
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from src import tormenta
from src.sheet_io import to_int
from src.ui.common import (BUTTON, ERROR, OK, PANEL, PANEL_DARK, TEXT_DIM, TEXT_FAINT, TEXT_MUTED, TabBar, dice_icon,
                           fmt_bonus, small_button, update, update_bar)
from src.ui.sheet_base import BaseSheetView
from src.ui.tormenta_sheet import RESOURCE_COLORS

TABS = ["Ataques", "Habilidades", "Descrição"]


class SheetView(BaseSheetView):
    DEFAULT_COLOR = "#8e2c2c"
    apply_rules = staticmethod(tormenta.apply_rules)

    def set_sheet(self, new_sheet: dict):
        if not new_sheet or new_sheet == self.sheet:
            return
        old, self.sheet = self.sheet, new_sheet
        if old.get("cor") != new_sheet.get("cor"):
            self._rebuild()
            return
        if [a["tipo"] for a in old["ataques"]] != [a["tipo"] for a in new_sheet["ataques"]]:
            self._populate_attacks()
        if len(old["habilidades"]) != len(new_sheet["habilidades"]):
            self._populate_abilities()
        self._sync_fields()
        self._refresh_computed()

    # ================================================================= construção
    def _build(self, active_tab=None):
        self.fields = []
        self.computed = []

        header = self._card(self, fill=tk.X, padx=10, pady=(5, 10))
        top = ctk.CTkFrame(header, fg_color="transparent")
        top.pack(fill=tk.X, padx=14, pady=(8, 0))
        self._field(top, ("nome",), width=300, size=20, bold=True, transparent=True, text_color=self.color,
                    placeholder="Nome da ameaça", height=36).pack(side=tk.LEFT)
        right = ctk.CTkFrame(top, fg_color="transparent")
        right.pack(side=tk.RIGHT)
        self._color_button(right).pack(side=tk.RIGHT, padx=(12, 0))
        self._caption(right, "ND").pack(side=tk.LEFT, padx=(0, 4))
        self._option(right, ("nd",), tormenta.NDS, width=62).pack(side=tk.LEFT)
        tier = ctk.CTkLabel(right, text="", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_DIM)
        tier.pack(side=tk.LEFT, padx=(10, 0))
        self._computed(lambda: update(tier, text=self.sheet["patamar"]))

        line = ctk.CTkFrame(header, fg_color="transparent")
        line.pack(fill=tk.X, padx=14, pady=(2, 4))
        self._option(line, ("tamanho",), tormenta.TAMANHOS, width=92).pack(side=tk.LEFT)
        self._field(line, ("criatura",), width=200, placeholder="Humanoide (orc), Monstro, Morto-vivo...").pack(
            side=tk.LEFT, padx=6, fill=tk.X, expand=True)

        table = ctk.CTkFrame(header, fg_color=PANEL_DARK, corner_radius=6)
        table.pack(fill=tk.X, padx=14, pady=(2, 10))
        info = ctk.CTkLabel(table, text="", font=ctk.CTkFont(size=11), text_color=TEXT_DIM)
        info.pack(side=tk.LEFT, padx=10, pady=4)
        self._computed(lambda: update(info, text=self._table_text()))
        small_button(table, "Aplicar tabela", self._apply_table, width=96).pack(side=tk.RIGHT, padx=6, pady=4)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        left = ctk.CTkScrollableFrame(body, fg_color="transparent", width=380)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self._build_combat(left)
        self._build_attributes(left)
        self._build_skills(left)
        self._build_tabs(right_col, active_tab)

    def _table_text(self):
        t = tormenta.tabela_nd(self.sheet["nd"])
        if t is None:
            return "Tabela 7-2 (p. 323): ND 1/4 não está na tabela, use os valores do livro."
        vezes = f", x{t['ataques']}" if t["ataques"] > 1 else ""
        return (f"Tabela 7-2 · Ataque +{t['ataque']}{vezes}  ·  Dano {t['dano']}  ·  Defesa {t['defesa']}  ·  "
                f"PV {t['pv']}  ·  Perícias +{t['pericias_foco']}/+{t['pericias_outras']}  ·  CD {t['cd']}")

    def _apply_table(self):
        if tormenta.tabela_nd(self.sheet["nd"]) is None:
            return
        if not messagebox.askyesno("Aplicar tabela", "Trocar Defesa, PV, CD, resistências, Iniciativa e Percepção "
                                   "pelos valores do ND? (cria um ataque se não houver nenhum)",
                                   parent=self.winfo_toplevel()):
            return
        tormenta.aplicar_tabela(self.sheet)
        self._populate_attacks()
        self._changed()

    # ----------------------------------------------------------------- coluna esquerda
    def _roll_stat(self, parent, label, path, roll_label, width=40):
        """Número editável com o botão de rolar 1d20 + número ao lado."""
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        self._caption(cell, label).pack(side=tk.LEFT, padx=(0, 4))
        self._field(cell, path, kind="int", width=width, height=22, justify="center").pack(side=tk.LEFT)
        self._roll_button(cell, lambda: tormenta.teste_request(self._get(path), roll_label)).pack(
            side=tk.LEFT, padx=2)
        return cell

    def _build_combat(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill=tk.X, padx=12, pady=(10, 4))
        for idx in range(3):
            top.grid_columnconfigure(idx, weight=1, uniform="combate")
        for idx, (label, key) in enumerate((("DEFESA", "defesa"), ("CD", "cd"))):
            frame = ctk.CTkFrame(top, fg_color=PANEL_DARK, corner_radius=6)
            frame.grid(row=0, column=idx, padx=2, sticky="nsew")
            self._caption(frame, label).pack(pady=(5, 0))
            self._field(frame, (key,), kind="int", width=44, size=18, bold=True, justify="center",
                        transparent=True).pack(pady=(0, 6))
        desl = ctk.CTkFrame(top, fg_color=PANEL_DARK, corner_radius=6)
        desl.grid(row=0, column=2, padx=2, sticky="nsew")
        self._caption(desl, "DESLOC.").pack(pady=(5, 0))
        self._field(desl, ("deslocamento",), width=100, size=12, bold=True, justify="center", transparent=True,
                    placeholder="9m (6q)").pack(pady=(4, 6), padx=4)

        tests = ctk.CTkFrame(card, fg_color="transparent")
        tests.pack(fill=tk.X, padx=12, pady=(4, 0))
        self._roll_stat(tests, "INICIATIVA", ("iniciativa",), "Iniciativa").pack(side=tk.LEFT)
        self._roll_stat(tests, "PERCEPÇÃO", ("percepcao",), "Percepção").pack(side=tk.RIGHT)
        saves = ctk.CTkFrame(card, fg_color="transparent")
        saves.pack(fill=tk.X, padx=12, pady=(6, 0))
        for key, sigla in tormenta.RESISTENCIAS:
            self._roll_stat(saves, sigla.upper(), ("resistencias", key), tormenta.PERICIA_NOME[key], width=36).pack(
                side=tk.LEFT, expand=True)

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(8, 2))
        grid.grid_columnconfigure(1, weight=1)
        for r, (label, key, hint) in enumerate((("SENTIDOS", "sentidos", "ex.: faro, visão no escuro"),
                                                ("IMUNIDADES", "imunidades", "ex.: imunidade a ácido, RD 5"))):
            self._caption(grid, label).grid(row=r, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
            self._textbox(grid, (key,), framed=True, placeholder=hint).grid(row=r, column=1, sticky="ew", pady=2)

        self._hp(card)
        pm = ctk.CTkFrame(card, fg_color="transparent")
        pm.pack(fill=tk.X, padx=12, pady=(0, 10))
        self._caption(pm, "PM").pack(side=tk.LEFT)
        self._field(pm, ("pm", "atual"), kind="int", width=40, height=22, justify="center",
                    clamp=lambda v: max(0, min(v, self.sheet["pm"]["max"]))).pack(side=tk.LEFT, padx=(6, 2))
        ctk.CTkLabel(pm, text="/", text_color=TEXT_MUTED).pack(side=tk.LEFT)
        self._field(pm, ("pm", "max"), kind="int", width=40, height=22, justify="center",
                    clamp=lambda v: max(0, v)).pack(side=tk.LEFT, padx=2)
        ctk.CTkLabel(pm, text="opcional: o livro sugere evitar PM (3 a 6 por ND)", font=ctk.CTkFont(size=9),
                     text_color=TEXT_FAINT).pack(side=tk.LEFT, padx=6)

    def _hp(self, card):
        frame = ctk.CTkFrame(card, fg_color=PANEL_DARK, corner_radius=8)
        frame.pack(fill=tk.X, padx=12, pady=(8, 8))
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.pack(fill=tk.X, padx=10, pady=(6, 0))
        ctk.CTkLabel(head, text="PV", font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=RESOURCE_COLORS["pv"]).pack(side=tk.LEFT)
        state = ctk.CTkLabel(head, text="", font=ctk.CTkFont(size=10, weight="bold"), text_color=ERROR)
        state.pack(side=tk.LEFT, padx=8)
        self._computed(lambda: update(state, text="DERROTADO" if tormenta.estados_ameaca(self.sheet) else ""))
        vals = ctk.CTkFrame(head, fg_color="transparent")
        vals.pack(side=tk.RIGHT)
        self._caption(vals, "TEMP").pack(side=tk.LEFT, padx=(0, 4))
        self._field(vals, ("pv", "temp"), kind="int", width=32, justify="center",
                    clamp=lambda v: max(0, v)).pack(side=tk.LEFT, padx=(0, 10))
        self._field(vals, ("pv", "atual"), kind="int", width=52, size=16, bold=True, justify="center",
                    clamp=lambda v: max(0, min(v, self.sheet["pv"]["max"]))).pack(side=tk.LEFT)
        ctk.CTkLabel(vals, text="/", font=ctk.CTkFont(size=16), text_color=TEXT_MUTED).pack(side=tk.LEFT, padx=4)
        self._field(vals, ("pv", "max"), kind="int", width=52, size=16, justify="center",
                    clamp=lambda v: max(0, v)).pack(side=tk.LEFT)
        bar = ctk.CTkProgressBar(frame, fg_color=BUTTON, height=8)
        bar.pack(fill=tk.X, padx=10, pady=6)

        def show_hp():
            pv = self.sheet["pv"]
            ratio = pv["atual"] / max(1, pv["max"])
            update_bar(bar, ratio)
            update(bar, progress_color=OK if ratio > 0.5 else ERROR)
        self._computed(show_hp)

        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.pack(fill=tk.X, padx=10, pady=(0, 8))
        for delta in (-5, -1, 1, 5):
            small_button(buttons, fmt_bonus(delta) if delta > 0 else str(delta),
                         lambda d=delta: self._hp_change(d)).pack(side=tk.LEFT, padx=2)
        amount = ctk.CTkEntry(buttons, width=44, height=22, justify="center", placeholder_text="valor",
                              font=ctk.CTkFont(size=10))
        amount.pack(side=tk.LEFT, padx=(8, 2))
        for text, sign in (("Dano", -1), ("Cura", 1)):
            small_button(buttons, text, lambda s=sign: self._hp_from_entry(amount, s), width=44).pack(
                side=tk.LEFT, padx=2)
        amount.bind("<Return>", lambda *_: self._hp_from_entry(amount, -1))

    def _hp_change(self, delta):
        pv = self.sheet["pv"]
        if delta < 0:  # temporários saem primeiro (p. 106)
            absorvido = min(pv["temp"], -delta)
            pv["temp"] -= absorvido
            pv["atual"] = max(0, pv["atual"] + delta + absorvido)
        else:
            pv["atual"] = min(pv["max"], pv["atual"] + delta)
        self._changed()

    def _hp_from_entry(self, entry, sign):
        valor = max(0, to_int(entry.get(), 0))
        entry.delete(0, tk.END)
        self.winfo_toplevel().focus()
        if valor:
            self._hp_change(sign * valor)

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
        hint = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT)
        hint.pack(anchor=tk.W, padx=12, pady=(0, 8))
        self._computed(lambda: update(hint, text=f"Pacote {self.sheet['patamar'].lower()}: "
                                                 f"{tormenta.PACOTES[self.sheet['patamar']]} (p. 322)."))

    def _build_skills(self, parent):
        card = self._card(parent, None, fill=tk.X, pady=(0, 10))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill=tk.X, padx=12, pady=(10, 10))
        grid.grid_columnconfigure(1, weight=1)
        self._caption(grid, "PERÍCIAS").grid(row=0, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
        self._textbox(grid, ("pericias",), framed=True, placeholder="ex.: Furtividade +8, Enganação +8").grid(
            row=0, column=1, sticky="ew", pady=2)
        chips = ctk.CTkFrame(grid, fg_color="transparent")
        chips.grid(row=1, column=1, sticky="ew")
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
            for n, (nome, bonus) in enumerate(pericias):
                button = small_button(chips, f"{nome} {fmt_bonus(bonus)}", None, width=40, height=22,
                                      image=dice_icon(dim=self.on_roll is None), compound="left")
                self._rollable(button, lambda nm=nome, b=bonus: tormenta.teste_request(b, nm))
                button.grid(row=n // 2, column=n % 2, padx=(0, 4), pady=2, sticky="w")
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
        self.attacks_view = views["Ataques"]
        self._populate_attacks()
        self.abilities_view = views["Habilidades"]
        self._populate_abilities()
        self._build_description(views["Descrição"])
        self.tabs.switch(active_tab if active_tab in views else None)

    ATTACK_ADD_COLS = [(150, True), (70, False), (110, False), (60, False)]

    def _populate_attacks(self):
        """Corpo a corpo antes de à distância, como no livro. Mudar o tipo reordena a lista."""
        view = self.attacks_view
        for child in view.winfo_children():
            child.destroy()
        path = ("ataques",)

        def add(es):
            nome, ataque, dano, critico = (e.get().strip() for e in es)
            self._append(path, {"tipo": tormenta.TIPOS_ATAQUE[0], "nome": nome, "ataque": ataque, "vezes": 1,
                                "dano": dano, "critico": critico, "descricao": ""}, es, self._populate_attacks)

        scroll = self._list_section(view, self.ATTACK_ADD_COLS, ("Ataque (ex.: Machado)", "+9", "1d12+6", "x3"), add)
        ataques = self.sheet["ataques"]

        def item(idx):
            return ataques[idx] if idx < len(ataques) else {}

        for idx in sorted(range(len(ataques)), key=lambda i: tormenta.TIPOS_ATAQUE.index(ataques[i]["tipo"])):
            base = path + (idx,)
            row = ctk.CTkFrame(scroll, fg_color=PANEL)
            row.pack(fill=tk.X, pady=3, padx=4)
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill=tk.X)
            small_button(line, "X", lambda i=idx: self._remove(path, i, self._populate_attacks), width=24,
                         danger=True, height=20).pack(side=tk.RIGHT, padx=8)
            menu = self._option(line, base + ("tipo",), tormenta.TIPOS_ATAQUE, width=110)
            menu.configure(command=lambda label, b=base: (self._commit(b + ("tipo",), label),
                                                          self.after_idle(self._populate_attacks)))
            menu.pack(side=tk.LEFT, padx=(6, 3), pady=3)
            self._field(line, base + ("nome",), width=80, transparent=True, bold=True, size=12,
                        text_color=self.color).pack(side=tk.LEFT, padx=3, fill=tk.X, expand=True)

            rolls = ctk.CTkFrame(row, fg_color="transparent")
            rolls.pack(fill=tk.X, padx=(6, 0))
            self._roll_button(rolls, lambda i=idx: tormenta.ataque_ameaca_request(self.sheet, i), text="Ataque",
                              width=70).pack(side=tk.LEFT, padx=(4, 0))
            self._field(rolls, base + ("ataque",), width=56, height=22, placeholder="+9").pack(side=tk.LEFT, padx=4)
            ctk.CTkLabel(rolls, text="x", text_color=TEXT_MUTED).pack(side=tk.LEFT)
            self._field(rolls, base + ("vezes",), kind="int", width=28, height=22, justify="center",
                        clamp=lambda v: max(1, v)).pack(side=tk.LEFT, padx=(2, 12))
            self._roll_button(rolls, lambda i=idx: tormenta.dano_request(
                self.sheet, item(i).get("dano"), f"{item(i).get('nome') or 'Ataque'} (dano)"), text="Dano",
                width=64).pack(side=tk.LEFT)
            self._field(rolls, base + ("dano",), width=110, height=22, placeholder="1d12+6").pack(
                side=tk.LEFT, padx=4, fill=tk.X, expand=True)
            self._caption(rolls, "CRÍT.").pack(side=tk.LEFT, padx=(6, 2))
            self._field(rolls, base + ("critico",), width=50, height=22, placeholder="19/x3").pack(
                side=tk.LEFT, padx=(0, 8))
            self._textbox(row, base + ("descricao",), auto_height=True, text_color=TEXT_DIM,
                          placeholder="Alcance, tipo de dano, efeito ao acertar...").pack(fill=tk.X, padx=6, pady=(0, 6))
        ctk.CTkLabel(view, text="O número do ataque já é o bônus final (p. 322). x2 = ataques por rodada, cada um com "
                                "o dano indicado. Dano: 1d8+FOR soma a Força.",
                     font=ctk.CTkFont(size=9, slant="italic"), text_color=TEXT_FAINT, wraplength=560,
                     justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

    HABILIDADE_COLS = [(200, True), (200, True)]

    def _populate_abilities(self):
        view = self.abilities_view
        for child in view.winfo_children():
            child.destroy()
        keys, path = ("nome", "descricao"), ("habilidades",)
        scroll = self._list_section(
            view, self.HABILIDADE_COLS, ("Habilidade (ex.: Sensibilidade a Luz)", "O que faz"),
            lambda es: self._append(path, {k: e.get().strip() for k, e in zip(keys, es)}, es,
                                    self._populate_abilities))
        self._list_rows(scroll, path, self.sheet["habilidades"], self.HABILIDADE_COLS, keys[:1],
                        lambda i: self._remove(path, i, self._populate_abilities), wrap_key="descricao",
                        placeholder="O que a habilidade faz, CD, uso por cena...")

    def _build_description(self, view):
        grid = ctk.CTkFrame(view, fg_color="transparent")
        grid.pack(fill=tk.X, pady=(0, 8))
        grid.grid_columnconfigure(1, weight=1)
        for r, (label, key, hint) in enumerate((("EQUIPAMENTO", "equipamento", "ex.: machado de batalha, gibão"),
                                                ("TESOURO", "tesouro", "ex.: padrão, metade, nenhum"))):
            self._caption(grid, label).grid(row=r, column=0, sticky="nw", pady=(6, 2), padx=(0, 8))
            self._textbox(grid, (key,), framed=True, placeholder=hint).grid(row=r, column=1, sticky="ew", pady=2)
        self._textbox(view, ("descricao",), placeholder="Aparência, comportamento, táticas, onde vive...").pack(
            fill=tk.BOTH, expand=True)
