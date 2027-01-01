"""Player assignment, live pad check and per-player button capture."""
import math
import time
from tkinter import ttk
import look
from gamepads import DEFAULT, GC, LABELS


ARROWS = '→↗↑↖←↙↓↘'


class Direction:
    """a stick as an arrow that stands still: a stick at rest wobbles a little, and one held between two directions does too"""
    def __init__(self):
        self.at = None

    def read(self, x, y):
        far = math.hypot(x, y)
        if far < (15 if self.at is not None else 25):
            self.at = None
            return ''
        angle = math.degrees(math.atan2(y, x)) % 360
        if self.at is None or abs((angle - self.at * 45 + 180) % 360 - 180) > 32:    # past the border (22.5) by a good way
            self.at = round(angle / 45) % 8
        return ARROWS[self.at]


class ControllerPage:
    def __init__(self, frame, controllers, save):
        self.pads, self.save = controllers, save
        self.player = 0
        self.capture = None
        self.previous = {}
        self.suppressed = set()
        self.last_devices = None
        self.last_live = [None, None]
        self.sticks = [(Direction(), Direction()) for _ in range(2)]
        self.selectors, self.live, self.keys = [], [], {}
        frame.columnconfigure(0, weight=1)
        players = ttk.Frame(frame)
        players.grid(row=0, column=0, sticky='ew')
        players.columnconfigure(3, weight=1)
        for i in range(2):
            ttk.Label(players, text=f'Player {i+1}', style='Bold.TLabel').grid(row=i, column=0, sticky='w', padx=(0, 10))
            box = ttk.Combobox(players, state='readonly', width=20)
            box.grid(row=i, column=1, pady=3)
            box.bind('<<ComboboxSelected>>', lambda event, i=i: self.select(i, event.widget.get()))
            self.selectors.append(box)
            ttk.Button(players, text='Press to assign', command=lambda i=i: self.listen(i)).grid(row=i, column=2, padx=8)
            status = ttk.Label(players, style='Small.TLabel', width=32, anchor='w')
            status.grid(row=i, column=3, sticky='ew')
            self.live.append(status)

        self.hint = ttk.Label(frame, style='Small.TLabel', wraplength=668)
        self.hint.grid(row=1, column=0, sticky='w', pady=(4, 8))
        bar = ttk.Frame(frame)
        bar.grid(row=2, column=0, sticky='ew')
        bar.columnconfigure(1, weight=1)
        self.tabs = look.Choice(bar, self.edit)
        self.tabs.grid(row=0, column=0, sticky='w')
        self.cancel = ttk.Button(bar, text='Cancel', command=self.stop_capture)
        self.cancel.grid(row=0, column=2, padx=6)
        ttk.Button(bar, text='Reset buttons', command=self.reset).grid(row=0, column=3)
        ttk.Label(players, text='Rumble', style='Bold.TLabel').grid(row=2, column=0, sticky='w', padx=(0, 10))
        self.shake = look.Choice(players, self.rumble)
        self.shake.grid(row=2, column=1, sticky='w', pady=3)
        ttk.Label(players, style='Small.TLabel', text='Also turn on 1P / 2P Rumble Feature in the game\'s Options.').grid(
            row=2, column=2, columnspan=2, sticky='w', padx=8)
        buttons = ttk.Frame(frame)
        buttons.grid(row=3, column=0, sticky='ew', pady=(6, 4))
        for col in (1, 3):
            buttons.columnconfigure(col, weight=1, uniform='inputs')
        for index, key in enumerate(GC):
            col, row = divmod(index, 6)
            ttk.Label(buttons, text=key, style='Bold.TLabel', width=7).grid(
                row=row, column=col*2, sticky='w', padx=(20 if col else 0, 0))
            button = ttk.Button(buttons, command=lambda k=key: self.listen(self.player, k))
            button.grid(row=row, column=col*2+1, sticky='ew', pady=2)
            self.keys[key] = button
        ttk.Label(frame, style='Small.TLabel', text='Left stick moves • Right stick controls the C-stick • Esc cancels mapping or closes the game').grid(
            row=4, column=0, sticky='w')
        ttk.Label(frame, style='Small.TLabel', text='P1 keyboard   WASD moves · Arrows D-pad · J K L I = A B X Y · H = Z · U O = L R · Enter starts').grid(
            row=5, column=0, sticky='w')
        self.adapter = ttk.Label(frame, style='Small.TLabel', wraplength=660)
        self.adapter.grid(row=6, column=0, sticky='w')
        frame.winfo_toplevel().bind('<Escape>', lambda event: self.stop_capture() if self.capture else None, add='+')
        self.edit(0)

    def edit(self, player):
        self.player = player
        self.tabs.show([(0, 'Player 1 buttons', ''), (1, 'Player 2 buttons', '')], player)
        self.stop_capture()

    def rumble(self, on):
        self.pads.set_rumble(on)                             # turned on: the players' pads shake for a moment
        self.refresh()
        self.save()

    def refresh(self):
        self.shake.show([(True, 'On', ''), (False, 'Off', '')], self.pads.rumble_on)
        values = list(dict.fromkeys(['Auto', 'Off', *self.pads.devices, *self.pads.players]))
        for i, box in enumerate(self.selectors):
            box.configure(values=values)
            box.set(self.pads.players[i])
        device = self.pads.active[self.player] or self.pads.players[self.player]
        labels = {v: k for k, v in DEFAULT.items()} if device.startswith('GameCube') else LABELS
        for key, source in self.pads.bindings[self.player].items():
            self.keys[key]['text'] = labels.get(source, LABELS[source])
        if self.capture:
            player, key, _ = self.capture
            if key:
                self.keys[key]['text'] = 'Press a button…'
                self.hint['text'] = f'Press a button on Player {player+1} for {key}. An existing assignment will swap.'
            else:
                self.hint['text'] = f'Press any button on the controller you want for Player {player+1}.'
        elif self.pads.devices:
            self.hint['text'] = 'Click a binding, then press the new button. Changes save automatically.'
        else:
            self.hint['text'] = self.pads.sony.error or 'Waiting for a gamepad. Connect to Moonlight and press a button on your controller.'

    def select(self, player, device):
        self.pads.assign(player, device)
        self.edit(player)
        self.save()

    def reset(self):
        self.pads.bindings[self.player] = DEFAULT.copy()
        self.stop_capture()
        self.save()

    def listen(self, player, key=None):
        self.edit(player)
        self.capture = (player, key, time.monotonic() + 15)
        self.cancel.state(['!disabled'])
        self.refresh()

    def stop_capture(self):
        self.capture = None
        self.cancel.state(['disabled'])
        self.refresh()

    def tick(self, visible, adapter):
        devices = self.pads.devices
        self.suppressed = {k for k in self.suppressed if k in devices and devices[k].held}
        if not visible and self.capture:
            self.stop_capture()
        if self.capture:
            player, key, deadline = self.capture
            if time.monotonic() >= deadline:
                self.stop_capture()
            else:
                for device, state in devices.items():
                    if key and device != self.pads.active[player]:
                        continue
                    if state.held:
                        self.suppressed.add(device)
                    new = state.held - self.previous.get(device, set())
                    if not new:
                        continue
                    if key is None:
                        self.select(player, device)
                    else:
                        source = next(k for k in LABELS if k in new)
                        mapping = self.pads.bindings[player]
                        for other, old in mapping.items():
                            if old == source:
                                mapping[other] = mapping[key]
                                break
                        mapping[key] = source
                        self.stop_capture()
                        self.save()
                    break
        self.previous = {k: v.held for k, v in devices.items()}
        if not visible:
            return self.suppressed
        identity = (tuple(devices), tuple(self.pads.active), self.pads.sony.error)
        if identity != self.last_devices:
            self.last_devices = identity
            self.refresh()
        note = f'GameCube adapter: {adapter}. Ports 3 and 4 stay assigned to players 3 and 4.'
        if self.adapter['text'] != note:
            self.adapter['text'] = note
        for i, name in enumerate(self.pads.active):
            state = devices.get(name)
            if state:
                labels = {v: k for k, v in DEFAULT.items()} if name.startswith('GameCube') else LABELS
                parts = [labels[k] for k in LABELS if k in state.held]
                for stick, what, at in zip(self.sticks[i], ('Stick', 'C-stick'), (0, 2)):
                    arrow = stick.read(*state.sticks[at:at + 2])
                    if arrow:
                        parts.append(f'{what} {arrow}')
                text = f'{name}:  {" + ".join(parts)}' if parts else name      # the name always stays
            elif self.pads.players[i] == 'Off':
                text = 'Keyboard only' if i == 0 else 'Disabled'
            else:
                text = 'Waiting for controller'
            if self.last_live[i] != text:
                self.live[i].configure(text=text, foreground=look.GOOD if state else look.INK2)
                self.last_live[i] = text
        return self.suppressed
