"""Reusable widgets for the control panel."""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

from ui import theme as T


def _bind_tree(widget, sequence: str, func) -> None:
    """Bind an event on a widget and all of its children."""
    widget.bind(sequence, func, add="+")
    for child in widget.winfo_children():
        _bind_tree(child, sequence, func)


class BotCard(ctk.CTkFrame):
    """One row in the sidebar: status dot, bot name and a sub-line."""

    def __init__(self, master, name: str, on_click: Callable[[str], None]):
        super().__init__(master, fg_color=T.CARD, corner_radius=10, border_width=1, border_color=T.BORDER)
        self.name = name
        self._selected = False
        self._hover = False
        self.columnconfigure(1, weight=1)

        self.dot = ctk.CTkLabel(self, text="●", width=18, font=T.font(16), text_color=T.GREY)
        self.dot.grid(row=0, column=0, rowspan=2, padx=(12, 6), pady=10)
        self.title = ctk.CTkLabel(self, text=name, font=T.font(14, "bold"), text_color=T.TEXT, anchor="w")
        self.title.grid(row=0, column=1, sticky="we", pady=(9, 0), padx=(0, 12))
        self.sub = ctk.CTkLabel(self, text="stopped", font=T.font(12), text_color=T.MUTED, anchor="w", height=16)
        self.sub.grid(row=1, column=1, sticky="we", pady=(0, 9), padx=(0, 12))

        _bind_tree(self, "<Button-1>", lambda e: on_click(self.name))
        _bind_tree(self, "<Enter>", lambda e: self._set_hover(True))
        _bind_tree(self, "<Leave>", lambda e: self._set_hover(False))
        for w in (self, self.dot, self.title, self.sub):
            w.configure(cursor="hand2")

        self._last: Tuple = ()

    def _set_hover(self, value: bool) -> None:
        self._hover = value
        self._paint()

    def set_selected(self, value: bool) -> None:
        if value != self._selected:
            self._selected = value
            self._paint()

    def _paint(self) -> None:
        if self._selected:
            self.configure(fg_color=T.CARD_SELECTED, border_color=T.ACCENT)
        else:
            self.configure(fg_color=T.CARD_HOVER if self._hover else T.CARD, border_color=T.BORDER)

    def update_state(self, state: str, subtitle: str) -> None:
        key = (state, subtitle)
        if key == self._last:  # avoid needless redraws (flicker)
            return
        self._last = key
        self.dot.configure(text_color=T.STATE_STYLE.get(state, T.STATE_STYLE["unknown"])[0])
        self.sub.configure(text=subtitle)


class StatusPill(ctk.CTkLabel):
    def __init__(self, master):
        super().__init__(master, text="", corner_radius=12, height=26, font=T.font(12, "bold"), padx=12)
        self._state = None

    def set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        dot, bg = T.STATE_STYLE.get(state, T.STATE_STYLE["unknown"])
        self.configure(text=f"●  {state.upper()}", fg_color=bg, text_color=dot)


class StatCard(ctk.CTkFrame):
    """Small tile: caption on top, big value below."""

    def __init__(self, master, caption: str):
        super().__init__(master, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        ctk.CTkLabel(self, text=caption.upper(), font=T.font(11, "bold"), text_color=T.MUTED, anchor="w",
                     height=14).pack(fill="x", padx=14, pady=(10, 0))
        self.value = ctk.CTkLabel(self, text="—", font=T.font(20, "bold"), text_color=T.TEXT, anchor="w")
        self.value.pack(fill="x", padx=14, pady=(0, 10))
        self._text = "—"

    def set(self, text: str, color=None) -> None:
        if text != self._text:
            self._text = text
            self.value.configure(text=text)
        self.value.configure(text_color=color or T.TEXT)


def flatten(data: object, prefix: str = "") -> List[Tuple[str, object]]:
    """{"rag": {"state": "ready"}} -> [("rag.state", "ready")]"""
    if isinstance(data, dict):
        out: List[Tuple[str, object]] = []
        for k, v in data.items():
            out += flatten(v, f"{prefix}{k}.")
        return out
    return [(prefix.rstrip("."), data)]


class HealthRow(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=T.CARD, corner_radius=10, border_width=1, border_color=T.BORDER, height=40)
        self.columnconfigure(1, weight=1)
        self.dot = ctk.CTkLabel(self, text="●", width=18, font=T.font(15))
        self.dot.grid(row=0, column=0, padx=(12, 4), pady=6)
        self.key = ctk.CTkLabel(self, text="", font=T.font(13), text_color=T.MUTED, anchor="w")
        self.key.grid(row=0, column=1, sticky="w", pady=6)
        self.val = ctk.CTkLabel(self, text="", font=T.mono(13), text_color=T.TEXT, anchor="e")
        self.val.grid(row=0, column=2, sticky="e", padx=14, pady=6)
        self._last: Tuple = ()

    def set(self, key: str, value: object) -> None:
        color = T.health_color(key, value)
        shown = "null" if value is None else (str(value).lower() if isinstance(value, bool) else str(value))
        if len(shown) > 80:
            shown = shown[:77] + "…"
        if (key, shown, color) == self._last:
            return
        self._last = (key, shown, color)
        self.key.configure(text=key.replace("_", " ").replace(".", "  ›  "))
        self.val.configure(text=shown, text_color=T.RED if color == T.RED and "error" in key.lower() else T.TEXT)
        self.dot.configure(text_color=color or T.MUTED, text="●" if color else "○")


class HealthPanel(ctk.CTkScrollableFrame):
    """Renders a bot's status.json as a list of status lights. Rows are reused, not rebuilt."""

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.columnconfigure(0, weight=1)
        self.rows: Dict[str, HealthRow] = {}
        self.empty = ctk.CTkLabel(self, text="", font=T.font(13), text_color=T.MUTED, justify="center")

    def show(self, data: Optional[dict], empty_text: str) -> None:
        items = flatten(data) if isinstance(data, dict) else []
        if not items:
            for r in self.rows.values():
                r.destroy()
            self.rows.clear()
            self.empty.configure(text=empty_text)
            self.empty.grid(row=0, column=0, pady=40)
            return
        self.empty.grid_forget()

        keys = [k for k, _ in items]
        for k in list(self.rows):
            if k not in keys:
                self.rows.pop(k).destroy()
        for i, (k, v) in enumerate(items):
            row = self.rows.get(k)
            if row is None:
                row = self.rows[k] = HealthRow(self)
            row.grid(row=i, column=0, sticky="we", pady=(0, 6), padx=(0, 6))
            row.set(k, v)
