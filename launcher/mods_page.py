"""Mods for the PC, a part of the Play/Build tab (play_page.py): every folder in mods\\ that has a mod.json, each with a switch.
What is on is kept in launcher.json; the first mod ever switched on asks first.  Text of a mod.json is shown, never carried out."""
import json, os, re, threading, tkinter as tk
from tkinter import messagebox, ttk
import look
import mod

HERE = mod.HERE
EDITIONS = {'stock': 'Vanilla', 'two': 'Grand Adventure+', 'ace': 'Grand Adventure+ with Grand Battle! 3'}
WARNING = ('A mod is a program. It can do everything on this PC that you can do, not only change the game.\n\n'
           'Switch on only mods you wrote yourself or whose author you trust. This program never downloads mods.\n\nSwitch it on?')


def read(folder):
    """what mod.json says, or ValueError in words"""
    path = f'{HERE}\\mods\\{folder}\\mod.json'
    try:
        with open(path, encoding='utf-8') as f: d = json.load(f)
    except (OSError, ValueError) as e: raise ValueError(f'mod.json cannot be read: {e}')
    if not isinstance(d, dict): raise ValueError('mod.json is not a list of properties')
    out = {k: ' '.join(str(d.get(k, '')).split())[:n] for k, n in (('name', 40), ('author', 40), ('version', 12), ('about', 200))}
    out['name'] = out['name'] or folder
    ed = d.get('editions'); out['editions'] = [e for e in EDITIONS if isinstance(ed, list) and e in ed]
    if not out['editions']: raise ValueError('mod.json names no edition ("editions": stock, two, ace)')
    out['own_save'] = d.get('own_save') is True
    if not os.path.exists(f'{HERE}\\mods\\{folder}\\mod.c'): raise ValueError('mod.c is missing')
    return out


def folders():
    d = HERE + r'\mods'
    return sorted(n for n in os.listdir(d) if re.fullmatch(r'[\w-]{1,56}', n) and os.path.isfile(f'{d}\\{n}\\mod.json')) if os.path.isdir(d) else []


class Page:
    def __init__(s, app, page):
        s.app, s.page, s.found, s.wrong, s.running = app, page, {}, {}, None
        on = app.saved.get('mods'); s.on = [n for n in on if isinstance(n, str)] if isinstance(on, list) else []; s.warned = app.saved.get('mods_warned') is True
        s.list = ttk.Frame(page); s.list.grid(row=1, column=0, sticky='nwe'); s.list.columnconfigure(0, weight=1)
        foot = ttk.Frame(page); foot.grid(row=2, column=0, sticky='we', pady=(0, 8))
        ttk.Button(foot, text='Open mods folder', command=lambda: os.startfile(HERE + r'\mods')).pack(side='left')
        ttk.Button(foot, text='Look again', command=s.look).pack(side='left', padx=6)
        ttk.Button(foot, text='All off', command=s.all_off).pack(side='left')
        s.look()

    def look(s):
        """read the folders anew"""
        s.found, s.wrong = {}, {}
        for n in folders():
            try: s.found[n] = read(n)
            except ValueError as e: s.found[n], s.wrong[n] = None, str(e)
        s.on = [n for n in s.on if s.found.get(n)]
        s.show()

    def edition(s): return s.app.games.vars['build'].get()
    def unfit(s, n): return s.edition() not in s.found[n]['editions']
    def active(s): return [n for n in s.found if n in s.on and s.found[n] and not s.unfit(n)]

    def show(s):
        for w in s.list.winfo_children(): w.destroy()
        if not s.found: ttk.Label(s.list, text='No mods here yet. Each one is a folder with a mod.json and a mod.c.').grid(sticky='w')
        for k, (n, m) in enumerate(s.found.items()):
            row = ttk.Frame(s.list); row.grid(row=k, column=0, sticky='we', pady=(0, 9)); row.columnconfigure(0, weight=1)
            ttk.Label(row, text=m['name'] if m else n, style='Bold.TLabel').grid(row=0, column=0, sticky='w')
            about = '' if not m else m['about'] + '\n' + ', '.join(x for x in (m['author'] and 'by ' + m['author'], m['version'] and 'version ' + m['version'], m['own_save'] and 'keeps a save of its own') if x)
            ttk.Label(row, text=about.strip(), style='Small.TLabel', wraplength=500, justify='left').grid(row=1, column=0, sticky='w')
            why = s.wrong.get(n) or ('' if s.running is None or n in s.running else 'added after the game was started: from its next start on') or (m and s.unfit(n) and ('not made for Vanilla' if s.edition() == 'stock' else 'not made for what is installed')) or ''
            if why: tk.Label(row, text=why[:400], bg=look.PANEL, fg=look.BAD, font=look.FONT_S, wraplength=500, justify='left').grid(row=2, column=0, sticky='w')
            if m:
                c = look.Choice(row, pick=lambda v, n=n: s.pick(n, v), explain=s.app.say); c.grid(row=0, column=1, rowspan=2, sticky='ne', padx=(10, 8))
                c.show([(False, 'Off', ''), (True, 'On', '')], n in s.on)

    def pick(s, n, on):
        if on and not s.warned:
            if not messagebox.askokcancel('Mods', WARNING, icon='warning', default='cancel', parent=s.app.root): return
            s.warned = True
        s.on = sorted({*s.on, n} if on else {*s.on} - {n})
        s.app.save(); s.wrong.pop(n, None); s.show()
        if s.app.proc and s.running is not None:
            if n not in s.running or s.unfit(n): return
            if s.found[n]['own_save']: s.app.say(f'{s.found[n]["name"]} has a save of its own: it changes with the next start of the game.'); return
            if not on: s.app.send(f'M-{n}\n'); return
            threading.Thread(target=s.switch_on, args=(n,), daemon=True).start()

    def switch_on(s, n):
        wrong = mod.fresh(n); s.app.lines.put(('mod', n, wrong))
        if not wrong: s.app.send(f'M+{n}\n')

    def all_off(s):
        for n in list(s.on): s.pick(n, False)

    def compiled(s, n, wrong):
        """from the launcher's own thread: what the compiler said"""
        if wrong: s.wrong[n] = 'This mod has a mistake, so it is not running:\n' + wrong; s.app.say(f'{n}: {wrong}')
        else: s.wrong.pop(n, None)
        s.show()

    def begin(s):
        """before the game starts: (MODS for the loader, the active mods that want a save of their own)"""
        s.look(); s.running = set(); active, parts = s.active(), []
        for n, m in s.found.items():
            if not m or s.unfit(n): continue
            wrong = mod.fresh(n) if n in active else ''
            if wrong: s.compiled(n, wrong)
            s.running.add(n); parts.append(('' if n in active and not wrong else '-') + mod.dll(n))
        s.show()
        return ';'.join(parts), [n for n in active if s.found[n]['own_save'] and n not in s.wrong]

    def speaks(s, line):
        """worth showing in the log: what a mod or the loader says, not the switches' own libraries"""
        word = line.split(']')[0][1:]; return line[:1] == '[' and (word in s.found or word == 'mods' and not re.match(r'\[mods\] \d+-', line))

    def ended(s): s.running = None; s.show()
