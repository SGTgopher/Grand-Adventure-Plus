"""The launcher's Play/Build tab: everything about the game in one scrolling page, in this order: version, voices and the other choices of
the normal program, what is in the game (features_page.py), mods for the PC (mods_page.py).  The memory bar stays in sight below it"""
import tkinter as tk
from tkinter import ttk
import look


class Scroll:
    """a frame that scrolls inside another: .inner is where things go"""
    def __init__(s, page, root, seen):
        page.rowconfigure(0, weight=1)
        for c, w in ((0, 1), (1, 0)): page.columnconfigure(c, weight=w, minsize=0)
        s.box = tk.Canvas(page, bg=look.PANEL, highlightthickness=0, bd=0, yscrollincrement=12); bar = ttk.Scrollbar(page, command=s.box.yview); s.box.configure(yscrollcommand=bar.set)
        s.box.grid(row=0, column=0, sticky='nswe'); bar.grid(row=0, column=1, sticky='ns', padx=(4, 0)); s.inner = ttk.Frame(s.box); at = s.box.create_window(0, 0, window=s.inner, anchor='nw')
        s.inner.bind('<Configure>', lambda e: s.box.configure(scrollregion=s.box.bbox('all'))); s.box.bind('<Configure>', lambda e: s.box.itemconfigure(at, width=e.width))
        root.bind_all('<MouseWheel>', lambda e: seen() and s.inner.winfo_height() > s.box.winfo_height() and s.box.yview_scroll(-e.delta // 30, 'units'), add='+')


def part(inner, row, title, note=''):
    """a headed section; gives back its frame"""
    f = ttk.Frame(inner); f.grid(row=row, column=0, columnspan=2, sticky='we', pady=(14, 0), padx=(0, 6)); f.columnconfigure(0, weight=1)
    tk.Frame(f, bg=look.INK2, height=1).grid(row=0, column=0, sticky='we', pady=(0, 6))
    ttk.Label(f, text=title, font=('Segoe UI', 12, 'bold')).grid(row=1, column=0, sticky='w')
    if note: ttk.Label(f, text=note, style='Small.TLabel', wraplength=650, justify='left').grid(row=2, column=0, sticky='w')
    inside = ttk.Frame(f); inside.grid(row=3, column=0, sticky='we', pady=(6, 0)); inside.columnconfigure(0, weight=1); return inside
