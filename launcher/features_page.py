r"""What of Grand Adventure+ is in the game, for playing and for the disc image, and how much of a console's memory it takes: a part of the
Play/Build tab (play_page.py).  There are no editions to choose: the discs that are
installed decide what can be switched on.  What is off is kept in launcher.json with the other settings"""
import os, tkinter as tk
from tkinter import filedialog, ttk
import features as F
import library, look, switchlib

BLUE, AMBER, RED, TROUGH = '#26a0da', '#e0a020', '#da2626', '#e6e6e6'                     # a drive's bar in Windows
BAR = 18
ANIME = 'Anime Colors'


class Page:
    def __init__(s, app, page, foot, top):
        """page: for the switches; foot: for the bar, always in sight; top: for Vanilla, above the other choices"""
        s.app, s.page, s.boxes, s.shown, s.over = app, page, {}, None, False
        was, off = app.saved, app.saved.get('off')
        s.kept = {'off': [x for x in off if isinstance(x, str) and x.removeprefix(F.ON) in F.BY] if isinstance(off, list) else [],
                  'vanilla': was.get('vanilla', was.get('build') == 'stock' and s.more() is not None) is True}        # settings of 1.0: Vanilla was one of three versions to choose
        s.plain = look.row(top, 0, 'Vanilla', 'The original Grand Adventure, untouched. The choices below are kept for when it is off.', pick=s.vanilla, explain=app.say)
        foot.columnconfigure(0, weight=1); s.text = tk.Label(foot, bg=look.PANEL, font=look.FONT_S, anchor='w'); s.text.grid(row=0, column=0, sticky='we')
        s.bar = tk.Canvas(foot, height=BAR, bg=look.PANEL, highlightthickness=0); s.bar.grid(row=1, column=0, sticky='we'); s.bar.bind('<Configure>', lambda e: s.meter())
        s.list = ttk.Frame(page); s.list.grid(row=0, column=0, sticky='nwe'); s.list.columnconfigure(0, weight=1, uniform='c'); s.list.columnconfigure(1, weight=1, uniform='c')
        foot = ttk.Frame(page); foot.grid(row=1, column=0, sticky='we', pady=(4, 0))
        ttk.Button(foot, text='All on', command=lambda: s.put(set())).pack(side='left')
        ttk.Button(foot, text='All off', command=lambda: s.put({f.key for f in F.offered(s.key())} if s.key() else set())).pack(side='left', padx=6)
        s.vanilla(s.kept['vanilla'], False)

    def more(s): return next((b for b in ('ace', 'two') if library.have_game(b)), None)      # the fullest game there is beside the original
    def vanilla(s, on, keep=True):
        """the original game instead of Grand Adventure+"""
        if s.locked(): return
        s.kept['vanilla'] = on; s.app.games.wanted['build'] = 'stock' if on else 'ace'; s.app.games.refresh(); keep and s.app.save(); s.show()

    def key(s):
        """the fullest game the discs allow (games_ui.py), or None: Vanilla, or only the original is installed: nothing to switch"""
        k = s.installed(); return k if k and F.known(k) else None
    def installed(s):
        b, v = s.app.games.vars['build'].get(), s.app.games.vars['voice'].get(); return library.game_key(b, v) if b in ('two', 'ace') and library.have_game(b, v) else None
    def old(s): k = s.installed(); return bool(k) and not F.known(k)
    def off(s): k = s.key(); return F.settle(k, s.kept['off']) if k else set()
    def locked(s): return bool(s.app.proc or s.app.busy)

    def missing(s, f):
        """why this switch cannot be used now, or ''"""
        if s.old(): return 'needs an update'
        k = s.key() or s.more(); return '' if k and f in F.offered(k) else 'needs ' + (f.needs if f.needs == F.GB3 else F.RUSH)

    def show(s):
        """everything anew: another edition, or the game started or ended"""
        for w in s.list.winfo_children(): w.destroy()
        more, k = s.more(), s.key(); s.plain.show([(False, 'Off', '' if more else 'needs Grand Battle! Rush'), (True, 'On', '')], not s.installed(), s.locked())
        s.boxes, off, place = {}, F.settle(more, s.kept['off']) if more else set(), [0, 0]; s.shown = k, s.app.games.vars['build'].get(), s.locked()
        now = F.memory(k, off) if k else 0
        for group in dict.fromkeys(f.group for f in F.FEATURES):
            col = group == 'Stages'; box = ttk.Frame(s.list); box.grid(row=place[col], column=int(col), rowspan=3 if col else 1, sticky='nwe', padx=(14 if col else 0, 0 if col else 14), pady=(0, 6)); place[col] += 1; box.columnconfigure(0, weight=1)
            ttk.Label(box, text=group, style='Bold.TLabel').grid(row=0, column=0, sticky='w')
            for r, f in enumerate([f for f in F.FEATURES if f.group == group and (f.key != 'secret' or F.secret_packs())], 1):
                no = s.missing(f); v = tk.BooleanVar(value=not no and F.is_on(f, off)); lack = [F.BY[w].name for w in f.wants if w in off]
                c = look.tick(tk.Checkbutton, box, text=f.name, variable=v, command=lambda f=f, v=v: s.flip(f.key, v.get()), state='disabled' if no or lack or not k or s.locked() else 'normal'); c.grid(row=2 * r, column=0, sticky='w'); s.boxes[f.key] = c, v
                takes = '' if no or not k else '%.2f MB' % (abs(now - F.memory(k, F.flipped(f, off, not F.is_on(f, off)))) / 1e6)
                ttk.Label(box, text=no or (lack and 'needs ' + lack[0]) or (takes if takes != '0.00 MB' else ''), style='Small.TLabel').grid(row=2 * r, column=1, sticky='e')
                if f.about and not col: ttk.Label(box, text=f.about, style='Small.TLabel', wraplength=285, justify='left').grid(row=2 * r + 1, column=0, columnspan=2, sticky='w', padx=(22, 0))
        s.meter()

    def meter(s):
        k = s.key(); w = s.bar.winfo_width(); s.bar.delete('all'); s.over = False; s.bar.create_rectangle(0, 0, w - 1, BAR - 1, fill=TROUGH, outline='#bcbcbc')
        if s.old(): s.text.configure(text='What is installed is from an older version. Press Install on the Discs tab to update it; then you can switch things on and off.', fg=look.BAD); return
        if not k: s.text.configure(text='Console memory: Vanilla, nothing added', fg=look.INK); return
        used = F.memory(k, s.off()); part = used / F.ROOM; s.over = part > 1
        s.bar.create_rectangle(1, 1, max(2, (w - 1) * min(part, 1)), BAR - 1, fill=RED if s.over else AMBER if part > .9 else BLUE, outline='')
        s.text.configure(text=f'Console memory: {(used - F.ROOM) / 1e6:.2f} MB too much for a GameCube or Wii. Switch something off to build a disc image.' if s.over
                         else f'Console memory: {(F.ROOM - used) / 1e6:.2f} MB free of {F.ROOM / 1e6:.2f} MB', fg=look.BAD if s.over else look.INK)

    def flip(s, key, on):
        s.put(F.settle(s.key(), F.flipped(F.BY[key], s.off(), on)))
    def put(s, off):
        if not s.key() or s.locked(): return
        s.kept['off'] = sorted({*off, *(x for x in s.kept['off'] if F.BY[x.removeprefix(F.ON)] not in F.offered(s.key()))});      # what needs a disc that is not here keeps its setting
        s.app.save(); s.show()
    def tick(s):
        if s.shown != (s.key(), s.app.games.vars['build'].get(), s.locked()): s.show()

    def ready(s):
        """is the code for what is off there?  games_ui.play has it made otherwise"""
        return not s.key() or F.plain(s.key(), s.off()) or switchlib.ready()

    # ---- for the PC
    def begin(s, intro):
        """(main.dol, disc list, libraries) of the choice, or None: everything is on, so the game goes as installed"""
        k, off = s.key(), s.off()
        if k and F.memory(k, off) > F.FREE: raise ValueError('this selection does not fit in the game\'s memory, which is the same here as on a console. Switch something off.')
        if not k or F.plain(k, off): return None
        if not switchlib.ready(): raise ValueError('the switches could not be made on this PC (the log says why). With everything switched on the game can be played.')
        m = F.compose(k, off, pc=True); disc = F.disc(m, intro); code = library.index()['games'][k]['code']
        return os.path.join(F.MIX, 'main.dol'), disc, [switchlib.dll(code, x) for x in switchlib.NAMES if x == 'board' or x in m.off]

    # ---- for a console: the Build button's "Disc image (.iso)"
    def build(s):
        k, off, app = s.key(), s.off(), s.app
        if not k or s.locked() or s.over: return
        out = filedialog.asksaveasfilename(parent=app.root, title='Save the disc image as', defaultextension='.iso', filetypes=[('GameCube disc image', '*.iso')],
                                           initialfile=f'Grand Adventure+{" (my mix)" if off else ""}.iso')
        if not out: return
        out, intro, credits, chosen, say = os.path.normpath(out), app.games.vars['intro'].get(), app.vars['logos'].get(), app.vars['textures'].get(), app.lines.put
        extra = [f.name for f in F.FEATURES if f.asked and F.is_on(f, off)]; say('Without: ' + (', '.join(F.BY[x].name for x in F.BY if x in off) or 'nothing') + (f'. With: {", ".join(extra)}' if extra else '') + f'. Textures: {ANIME if chosen != "Stock" else "original"}.')
        if 'sharp' in chosen: say('The disc gets the Anime Colors textures at their original size; the sharp ones work only here on the PC.')
        app.busy_with(lambda: F.iso(k, off, out, intro, credits, chosen != 'Stock', say, app.helper), 'Building the disc image...')
