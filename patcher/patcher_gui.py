import os, sys, threading, queue, traceback, tkinter as tk
from tkinter import filedialog, messagebox, ttk, font as tkfont
HERE = os.path.dirname(os.path.abspath(sys.argv[0])) if not getattr(sys, 'frozen', False) else os.path.dirname(sys.executable)
if getattr(sys, 'frozen', False): sys.path.insert(0, sys._MEIPASS)
import build, savecvt

NAME = 'Grand Adventure+ Patcher'
INK, INK2 = '#4a2c12', '#7a5230'
CREAM, CREAM2 = '#fbf6e8', '#efe4c8'
RED = '#9c2a1a'
FONT = ('Segoe UI', 10); FONT_B = ('Segoe UI', 10, 'bold'); FONT_S = ('Segoe UI', 9)

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('%s (%s)' % (NAME, build.PATCHER_VERSION)); self.resizable(False, False)
        try:
            import gui_icon
            self.icons = [tk.PhotoImage(data=getattr(gui_icon, 'ICON_%d' % s)) for s in (64, 32, 16)]; self.iconphoto(True, *self.icons)
        except Exception: pass
        self.q = queue.Queue(); self.busy = False
        self.vars = {k: tk.StringVar() for k in ('en', 'jp', 'gb3', 'gb', 'r160', 'out', 'sav', 'sout')}
        self.en, self.jp, self.gb3, self.out = (self.vars[k] for k in ('en', 'jp', 'gb3', 'out'))
        self.mode = tk.StringVar(value='r160'); self.voice = tk.StringVar(value='jp'); self.intro = tk.StringVar(value=build.default_intro('jp')); self.how = tk.StringVar(value='r160.2')
        self.textures = tk.StringVar(value=build.TEXTURES['stock'])
        self.voice.trace_add('write', lambda *_: self.intro.set(build.default_intro(self.voice.get())))
        try:
            import gui_art
            W, H = gui_art.BACK_SIZE
            self.img_back = tk.PhotoImage(data=''.join(gui_art.BACK)); self.img_logo = tk.PhotoImage(data=''.join(gui_art.LOGO))
        except Exception:
            W, H = 780, 842; self.img_back = self.img_logo = None
        c = self.c = tk.Canvas(self, width=W, height=H, highlightthickness=0, bg='#efe3c6'); c.pack()
        if self.img_back: c.create_image(0, 0, image=self.img_back, anchor='nw')
        y = 12
        if self.img_logo:
            c.create_image(W // 2, y, image=self.img_logo, anchor='n'); y += self.img_logo.height() + 2
        c.create_text(W // 2, y, text='Patcher  -  build %s' % build.PATCHER_VERSION, fill=INK2, font=('Segoe UI', 11, 'italic'), anchor='n'); y += 36
        st = ttk.Style(self)
        try: st.theme_use('clam')
        except tk.TclError: pass
        st.configure('GA.Horizontal.TProgressbar', troughcolor=CREAM2, background=RED, bordercolor=INK2, lightcolor=RED, darkcolor=RED)
        st.configure('GA.TCombobox', fieldbackground=CREAM, background=CREAM2, foreground=INK, arrowcolor=INK, bordercolor=INK2, lightcolor=CREAM, darkcolor=CREAM)
        st.map('GA.TCombobox', fieldbackground=[('readonly', CREAM)], foreground=[('readonly', INK)], selectbackground=[('readonly', CREAM)], selectforeground=[('readonly', INK)])
        for o, v in (('background', CREAM), ('foreground', INK), ('selectBackground', RED), ('selectForeground', 'white'), ('font', FONT)): self.option_add('*TCombobox*Listbox.' + o, v)
        y = self.make_tabs(c, W, y)
        y += 4
        self.btn = tk.Button(self, text='Build patched ISO', font=('Segoe UI', 12, 'bold'), bg=RED, fg='white', activebackground='#b8402a',
                             activeforeground='white', disabledforeground='#e8c8b8', relief='raised', bd=2, command=self.start)
        c.create_window(32, y, window=self.btn, anchor='nw', width=W - 64, height=42); y += 52
        self.bar = ttk.Progressbar(self, maximum=900, style='GA.Horizontal.TProgressbar')
        c.create_window(32, y, window=self.bar, anchor='nw', width=W - 64, height=14); y += 24
        fr = tk.Frame(self, bg=INK2, bd=0)
        self.txt = tk.Text(fr, state='disabled', wrap='word', font=FONT_S, bg=CREAM, fg=INK, relief='flat', bd=6, highlightthickness=0)
        sb = tk.Scrollbar(fr, command=self.txt.yview); self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y'); self.txt.pack(side='left', fill='both', expand=True, padx=1, pady=1)
        c.create_window(32, y, window=fr, anchor='nw', width=W - 64, height=H - y - 24)
        self.after(100, self.poll)
        self.say('Pick a tab, choose your unmodified game discs and where to save, then press Build. Needs about 7 GB of free space '
                 'while it works. The log is saved as ga_patch_log.txt next to the new ISO.')
    GBROW = ('gb', 'English One Piece: Grand Battle ISO (NKit ok; only for the Grand Battle intro)')
    PANELS = {'r160': (('en', 'English One Piece: Grand Adventure ISO'), ('jp', 'Japanese Grand Battle! Rush ISO (NKit ok)'), GBROW),
              'r160.2': (('en', 'English One Piece: Grand Adventure ISO'), ('jp', 'Japanese Grand Battle! Rush ISO (NKit ok)'),
                         ('gb3', 'Japanese Grand Battle! 3 ISO (plain ISO, not NKit)'), GBROW),
              'upgrade': (('r160', 'Grand Adventure+ %s ISO made by this patcher' % build.ROUND),
                          ('gb3', 'Japanese Grand Battle! 3 ISO (plain ISO, not NKit)')),
              'save': (('sav', 'Stock Grand Adventure save (.gci) or memory card image (.raw)'),)}
    TABS = (('r160', 'Build %s' % build.ROUND), ('r160.2', build.GB3_TAB), ('save', 'Convert Save'))
    TAB_OF = {'r160': 'r160', 'r160.2': 'r160.2', 'upgrade': 'r160.2', 'save': 'save'}
    OUT_ROW = {'save': ('sout', 'Save the Grand Adventure+ save as')}
    SAVE_HELP = ('Grand Adventure+ keeps its own save (GOXE), apart from the stock game\'s (GOQE). This copies your stock progress '
                 'over; the original file is never changed.\n'
                 '\u2022 Dolphin (GCI folder) / Swiss export: pick GOQE.gci; put the new GOXE.gci next to it.\n'
                 '\u2022 Dolphin card file, Nintendont, GC Loader / Swiss emulated card: pick the .raw card image; the new image '
                 'keeps everything and adds the Grand Adventure+ save (it needs 3 free blocks). Dolphin: set the card path to the new file without the .USA part.')
    PANEL = '#f7f0dc'; TAB_OFF = '#e6d6b0'
    def make_tabs(self, c, W, y):
        x0, x1, th, rh = 32, W - 32, 32, 51
        font = tkfont.Font(family='Segoe UI', size=10, weight='bold')
        widths = [font.measure(t) + 36 for _, t in self.TABS]; spare = (x1 - x0 - 6 * (len(widths) - 1) - sum(widths)) / len(widths)
        widths = [w + spare for w in widths]
        vh, sh = 31, 30
        py0 = y + th; py1 = py0 + 10 + sh + rh * 5 - 4 + 3 * vh
        self.tabs = {}; x = x0
        for (key, text), w in zip(self.TABS, widths):
            poly = c.create_polygon(x, py0, x, y + 6, x + 6, y, x + w - 6, y, x + w, y + 6, x + w, py0, outline=INK2, width=1, tags=('tab_' + key,))
            lab = c.create_text(x + w / 2, y + th / 2 + 1, text=text, font=font, tags=('tab_' + key,))
            c.tag_bind('tab_' + key, '<Button-1>', lambda e, k=key: self.set_mode(k))
            c.tag_bind('tab_' + key, '<Enter>', lambda e: c.configure(cursor='hand2')); c.tag_bind('tab_' + key, '<Leave>', lambda e: c.configure(cursor=''))
            self.tabs[key] = (poly, lab, x, x + w); x += w + 6
        c.create_rectangle(x0, py0, x1, py1, fill=self.PANEL, outline=INK2, width=1)
        self.gap = c.create_line(0, py0, 0, py0, fill=self.PANEL, width=1)
        self.panels = {}; self.gb_rows = []
        for key, rows in self.PANELS.items():
            items = []; ry = py0 + 10
            if self.TAB_OF[key] == 'r160.2': items += self.how_row(c, x0 + 14, ry)
            ry += sh
            for var, text in rows + (self.OUT_ROW.get(key, ('out', 'Save patched ISO as')),):
                lab = c.create_text(x0 + 14, ry, text=text, fill=INK, font=FONT_B, anchor='nw'); items.append(lab); ry += 21
                e = tk.Entry(self, textvariable=self.vars[var], font=FONT, bg=CREAM, fg=INK, relief='solid', bd=1, insertbackground=INK,
                             disabledbackground=CREAM2, disabledforeground=INK2)
                items.append(c.create_window(x0 + 14, ry, window=e, anchor='nw', width=x1 - x0 - 28 - 98, height=26))
                bt = tk.Button(self, text='Browse...', font=FONT, bg=CREAM2, fg=INK, activebackground=CREAM, relief='groove', bd=2,
                               command=lambda v=self.vars[var], k=var: self.browse(v, k))
                items.append(c.create_window(x1 - 14, ry, window=bt, anchor='ne', width=88, height=26)); ry += rh - 21
                if var == 'gb': self.gb_rows.append((lab, e, bt))
            if key == 'save':
                items.append(c.create_text(x0 + 14, ry + 14, text=self.SAVE_HELP, fill=INK2, font=FONT_S, anchor='nw', width=x1 - x0 - 28))
            else:
                items += self.voice_row(c, x0 + 14, py1 - 3 * vh, key)
                items += self.intro_row(c, x0 + 14, py1 - 2 * vh, key)
                items += self.texture_row(c, x0 + 14, py1 - vh)
            self.panels[key] = items
        self.intro.trace_add('write', lambda *_: self.grey_gb()); self.grey_gb()
        self.set_mode('r160')
        return py1 + 14
    def how_row(self, c, x, y):
        """Saving Ace Expansion: build from scratch or upgrade an existing r160 / r160b ISO (one shared choice)"""
        its = []
        for val, text, w in (('r160.2', 'Build from scratch', 190), ('upgrade', 'Upgrade existing %s ISO' % build.ROUND, 240)):
            rb = tk.Radiobutton(self, text=text, variable=self.how, value=val, font=FONT_B, bg=self.PANEL, fg=INK, activebackground=self.PANEL,
                                selectcolor=CREAM, highlightthickness=0, bd=0, command=lambda: self.set_mode('r160.2'))
            its.append(c.create_window(x, y, window=rb, anchor='nw')); x += w
        return its
    def grey_gb(self):
        """the Grand Battle disc row is only active while its intro is chosen"""
        on = self.intro.get() == 'gb'
        for lab, e, bt in self.gb_rows:
            self.c.itemconfigure(lab, fill=INK if on else '#b8a888'); e.configure(state='normal' if on else 'disabled')
            bt.configure(state='normal' if on else 'disabled')
    VOICE_TEXT = {'r160': 'Voices of the characters both games share:', 'r160.2': 'Voices of the characters both games share:',
                  'upgrade': 'Voices:'}
    def voice_row(self, c, x, y, key):
        """Japanese / English radio buttons (one shared choice, shown in every tab)"""
        its = [c.create_text(x, y + 5, text=self.VOICE_TEXT[key], fill=INK, font=FONT_B, anchor='nw')]
        if key == 'upgrade':
            its.append(c.create_text(x + 110, y + 6, text='kept from the %s image' % build.ROUND, fill=INK2, font=FONT_S, anchor='nw')); return its
        x += tkfont.Font(family='Segoe UI', size=10, weight='bold').measure(self.VOICE_TEXT[key]) + 14
        for val, text in (('jp', 'Japanese'), ('en', 'English')):
            rb = tk.Radiobutton(self, text=text, variable=self.voice, value=val, font=FONT, bg=self.PANEL, fg=INK, activebackground=self.PANEL,
                                selectcolor=CREAM, highlightthickness=0, bd=0)
            its.append(c.create_window(x, y + 2, window=rb, anchor='nw')); x += 100
        its.append(c.create_text(x + 6, y + 6, text='(Aokiji, Foxy: always Japanese)', fill=INK2, font=FONT_S, anchor='nw'))
        return its
    def intro_row(self, c, x, y, key):
        """Grand Battle Rush / Grand Battle / Original / None radio buttons in the build tabs; the upgrade keeps the image's intro"""
        its = [c.create_text(x, y + 5, text='Intro movie:', fill=INK, font=FONT_B, anchor='nw')]
        if key == 'upgrade':
            its.append(c.create_text(x + 110, y + 6, text='kept from the %s image' % build.ROUND, fill=INK2, font=FONT_S, anchor='nw')); return its
        x += 110
        for val, text, w in (('gbr', 'Grand Battle Rush', 145), ('gb', 'Grand Battle', 110), ('ga', 'Original', 85), ('none', 'None', 68)):
            rb = tk.Radiobutton(self, text=text, variable=self.intro, value=val, font=FONT, bg=self.PANEL, fg=INK, activebackground=self.PANEL,
                                selectcolor=CREAM, highlightthickness=0, bd=0)
            its.append(c.create_window(x, y + 2, window=rb, anchor='nw')); x += w
        its.append(c.create_text(x + 6, y + 6, text='(Grand Battle needs its disc)', fill=INK2, font=FONT_S, anchor='nw'))
        return its
    def texture_row(self, c, x, y):
        """the textures drop-down (one shared choice, in every build tab, the upgrade too)"""
        cb = ttk.Combobox(self, textvariable=self.textures, values=list(build.TEXTURES.values()), state='readonly', font=FONT, style='GA.TCombobox')
        cb.bind('<<ComboboxSelected>>', lambda e: cb.selection_clear())
        return [c.create_text(x, y + 5, text='Textures:', fill=INK, font=FONT_B, anchor='nw'), c.create_window(x + 110, y + 1, window=cb, anchor='nw', width=320, height=25)]
    def set_mode(self, key):
        """key = a tab ('r160', 'r160.2') or 'upgrade'; the Saving Ace tab shows the scratch or the upgrade panel per self.how"""
        if self.busy: return
        if key == 'upgrade': self.how.set('upgrade')
        if key == 'r160.2': key = self.how.get()
        self.mode.set(key); c = self.c
        for k, (poly, lab, xa, xb) in self.tabs.items():
            on = k == self.TAB_OF[key]
            c.itemconfigure(poly, fill=self.PANEL if on else self.TAB_OFF); c.itemconfigure(lab, fill=INK if on else INK2)
            if on: c.coords(self.gap, xa + 1, c.coords(poly)[1], xb, c.coords(poly)[1]); c.tag_raise(self.gap)
        for k, items in self.panels.items():
            for it in items: c.itemconfigure(it, state='normal' if k == key else 'hidden')
        if hasattr(self, 'btn'): self.btn.configure(text='Convert save' if key == 'save' else 'Build patched ISO')
    SAVE_TYPES = [('GameCube saves and memory cards', '*.gci *.raw *.mcd *.mci *.bin'), ('All files', '*.*')]
    def browse(self, var, kind):
        """kind = the row's variable name: 'out' / 'sout' ask for a file to write, the rest for a file to open"""
        if kind in ('sav', 'sout'):
            if kind == 'sav': p = filedialog.askopenfilename(filetypes=self.SAVE_TYPES)
            else:
                cur = self.vars['sav'].get().strip(); ext = os.path.splitext(cur)[1] or '.gci'
                p = filedialog.asksaveasfilename(filetypes=self.SAVE_TYPES, defaultextension=ext,
                                                 initialfile=os.path.basename(savecvt.suggest_out(cur)) if cur else 'GOXE.gci')
            if p:
                var.set(p)
                if kind == 'sav': self.vars['sout'].set(savecvt.suggest_out(p))
            return
        p = (filedialog.askopenfilename if kind != 'out' else filedialog.asksaveasfilename)(filetypes=[('GameCube disc images', '*.iso *.gcm'), ('All files', '*.*')], defaultextension='.iso')
        if p: var.set(p)
    def convert_save(self):
        """the Convert Save tab: quick, so it runs on the GUI thread"""
        src, out = self.vars['sav'].get().strip(), self.vars['sout'].get().strip()
        if os.path.isfile(out) and not messagebox.askyesno('Replace file?', '%s already exists. Replace it?' % out): return
        self.say('Converting %s ...' % src)
        try:
            try: lines = savecvt.convert(src, out, replace=False)
            except savecvt.HasPlus as e:
                if not messagebox.askyesno('Grand Adventure+ save found', '%s\n\nReplace it with the converted stock save? Its progress is lost in the new image '
                                           '(the original card file is not changed).' % e): return self.say('Cancelled.')
                lines = savecvt.convert(src, out, replace=True)
        except savecvt.SaveError as e:
            self.say('ERROR: %s' % e); return messagebox.showerror('Not converted', str(e))
        except Exception:
            err = traceback.format_exc(); self.say(err); return messagebox.showerror('Not converted', err)
        for s in lines: self.say(s)
        messagebox.showinfo('Finished', 'The Grand Adventure+ save was written:\n%s' % lines[-1].split(' -> ')[-1].replace('Wrote ', ''))
    def say(self, s):
        self.txt.configure(state='normal'); self.txt.insert('end', s + '\n'); self.txt.see('end'); self.txt.configure(state='disabled')
    def poll(self):
        try:
            while True:
                k, v = self.q.get_nowait()
                if k == 'log': self.say(v)
                elif k == 'prog': self.bar['value'] = v
                elif k == 'done':
                    self.busy = False; self.btn.configure(state='normal')
                    if v is None: self.bar['value'] = 900; messagebox.showinfo('Finished', 'The patched ISO was written.')
                    else: messagebox.showerror('Build failed', v)
        except queue.Empty: pass
        self.after(100, self.poll)
    def start(self):
        if self.busy: return
        if self.mode.get() == 'save': return self.convert_save()
        m = self.mode.get(); en, jp, g3, out = self.en.get().strip(), self.jp.get().strip(), self.gb3.get().strip(), self.out.get().strip()
        intro = self.intro.get(); gb = self.vars['gb'].get().strip() if m != 'upgrade' and intro == 'gb' else None
        if m == 'upgrade': en = self.vars['r160'].get().strip()
        need = {'r160': (en, jp), 'r160.2': (en, jp, g3), 'upgrade': (en, g3)}[m] + ((gb,) if gb is not None else ())
        if gb is not None and not os.path.isfile(gb):
            return messagebox.showwarning('Missing', 'The Grand Battle intro needs your English One Piece: Grand Battle disc. Pick it, or choose another intro.')
        if not (all(os.path.isfile(p) for p in need) and out): return messagebox.showwarning('Missing', 'Pick the %d discs this build needs and an output file.' % len(need))
        work = os.path.join(os.path.dirname(os.path.abspath(out)), 'ga_patch_work')
        self.busy = True; self.btn.configure(state='disabled'); self.bar['value'] = 0
        threading.Thread(target=self.work, args=(m, en, jp, g3, out, work, None if m == 'upgrade' else self.voice.get(), None if m == 'upgrade' else intro, gb,
                                                 next(k for k, v in build.TEXTURES.items() if v == self.textures.get())), daemon=True).start()
    def work(self, m, en, jp, g3, out, work, voice, intro=None, gb=None, textures='stock'):
        err = run(en, jp, out, work, lambda s: self.q.put(('log', s)), lambda a, b: self.q.put(('prog', 900 * a / b)),
                  gb3=g3 if m != 'r160' else None, upgrade=m == 'upgrade', voice=voice, intro=intro, gb=gb, textures=textures)
        self.q.put(('done', err))

def run(en, jp, out, work, log, progress=None, gb3=None, upgrade=False, voice='jp', intro=None, gb=None, textures='stock'):
    """en = the English disc, or the r160 ISO when upgrading (jp unused then); gb3 = the Grand Battle! 3 disc for r160.2."""
    """one build; every log line also goes to ga_patch_log.txt next to the output. Returns None or the error text."""
    import shutil
    lf = open(os.path.join(os.path.dirname(os.path.abspath(out)), 'ga_patch_log.txt'), 'w', encoding='utf-8')
    def L(s): lf.write(s + '\n'); lf.flush(); log(s)
    err = None
    try:
        L('%s %s - building %s%s' % (NAME, build.PATCHER_VERSION, build.GB3_ROUND if gb3 else build.ROUND,
                                     ' (upgrade of a %s ISO; voices and intro kept)' % build.ROUND if upgrade else
                                     ', %s voices, %s intro' % (build.VOICES[voice], build.INTROS[intro or build.default_intro(voice)])) + ', %s textures' % build.TEXTURES.get(textures, textures))
        direct = os.environ.get('GA_INSTALL_FILES') == '1' and sys.argv[1:2] in (['--cli'], ['--upgrade'])
        if upgrade: build.run_upgrade(en, gb3, out, work, log=L, progress=progress, voice=voice, textures=textures, direct=direct)
        else: build.run_build(en, jp, out, work, log=L, progress=progress, gb3_iso=gb3, voice=voice, intro=intro, gb_iso=gb, textures=textures, direct=direct)
    except build.BuildError as e: err = str(e); L('ERROR: ' + err)
    except Exception: err = traceback.format_exc(); L(err)
    finally: shutil.rmtree(work, ignore_errors=True)
    if err and os.path.exists(out):
        try: os.remove(out)
        except OSError: pass
    lf.close(); return err

if __name__ == '__main__':
    import multiprocessing; multiprocessing.freeze_support()
    try:
        import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('GrandAdventurePlus.Patcher')
    except Exception: pass
    a, v, intro, gbi, tex = build.cli_options(sys.argv[1:])
    if a[:1] == ['--cli'] and len(a) in (4, 5):
        out = a[-1]; e = run(a[1], a[2], out, os.path.join(os.path.dirname(os.path.abspath(out)), 'ga_patch_work'), lambda s: None, gb3=a[3] if len(a) == 5 else None, voice=v, intro=intro, gb=gbi, textures=tex)
        sys.exit(1 if e else 0)
    if a[:1] == ['--upgrade'] and len(a) == 4:
        out = a[3]; e = run(a[1], None, out, os.path.join(os.path.dirname(os.path.abspath(out)), 'ga_patch_work'), lambda s: None, gb3=a[2], upgrade=True, voice=v if '--english' in sys.argv else None, textures=tex)
        sys.exit(1 if e else 0)
    if a[:1] == ['--retexture'] and len(a) == 3:
        with open(os.path.join(os.path.dirname(os.path.abspath(a[1])), 'ga_patch_log.txt'), 'w', encoding='utf-8') as lf:
            L = build.Logger(lambda s: (lf.write(s + '\n'), lf.flush()))
            try:
                dol = build.texture_layer(a[1], open(a[2], 'rb').read(), L)
                open(a[2], 'wb').write(dol); sys.exit(0)
            except Exception: L.log(traceback.format_exc()); sys.exit(1)
    if len(sys.argv) in (3, 4) and sys.argv[1] == '--screenshot':
        app = App(); app.set_mode(sys.argv[3] if len(sys.argv) == 4 else 'r160'); app.textures.set(build.TEXTURES['anime']); app.en.set('One Piece - Grand Adventure (USA).iso')
        def shot():
            from PIL import ImageGrab
            app.update(); x, y = app.winfo_rootx(), app.winfo_rooty()
            ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(sys.argv[2]); app.destroy()
        app.after(1200, shot); app.mainloop(); sys.exit(0)
    App().mainloop()
