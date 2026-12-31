"""Windows gamepads. Normalize Xbox, PlayStation and adapter input before assigning game ports."""
import ctypes as C
from ctypes import wintypes as W
import threading
import time
from collections import namedtuple

Pad = namedtuple('Pad', 'held sticks left right')
GC = {'A': 0x100, 'B': 0x200, 'X': 0x400, 'Y': 0x800, 'Z': 0x10, 'Start': 0x1000,
      'L': 0x40, 'R': 0x20, 'Up': 8, 'Down': 4, 'Left': 1, 'Right': 2}
DEFAULT = dict(zip(GC, ['A', 'X', 'B', 'Y', 'RB', 'Start', 'LT', 'RT', 'Up', 'Down', 'Left', 'Right']))
LABELS = {'A': 'A / Cross', 'B': 'B / Circle', 'X': 'X / Square', 'Y': 'Y / Triangle',
          'LB': 'LB / L1', 'RB': 'RB / R1', 'LT': 'LT / L2', 'RT': 'RT / R2',
          'Start': 'Start / Options', 'Back': 'Back / Create', 'LS': 'L3', 'RS': 'R3',
          'Up': 'D-pad up', 'Down': 'D-pad down', 'Left': 'D-pad left', 'Right': 'D-pad right'}
XBOX = ['Up', 'Down', 'Left', 'Right', 'Start', 'Back', 'LS', 'RS', 'LB', 'RB', None, None, 'A', 'B', 'X', 'Y']
SONY = {0x05c4: 'DualShock 4', 0x09cc: 'DualShock 4', 0x0ce6: 'DualSense', 0x0df2: 'DualSense Edge'}
HAT = [('Up',), ('Up', 'Right'), ('Right',), ('Right', 'Down'), ('Down',), ('Down', 'Left'),
       ('Left',), ('Left', 'Up')]


def pressed(bits, names):
    return {name for i, name in enumerate(names) if name and bits & (1 << i)}


def stick(value):
    return 0 if abs(value) < 6000 else max(-100, min(100, value * 100 // 32000))


def pad(held, axes, lt, rt):
    if lt > 180:
        held.add('LT')
    if rt > 180:
        held.add('RT')
    return Pad(held, tuple(map(stick, axes)), lt * 200 // 255, rt * 200 // 255)


def sony_report(model, report):
    """USB, Bluetooth extended, or the compact Bluetooth gamepad report."""
    if not report or report[0] not in (1, 0x11, 0x31):
        return
    data = report[{1: 1, 0x11: 3, 0x31: 2}[report[0]]:]
    if len(data) < 9:
        return
    x, y, rx, ry = data[:4]
    if model.startswith('DualSense') and (report[0] == 0x31 or len(report) == 64):
        lt, rt, _, face, buttons = data[4:9]
    else:
        face, buttons, _, lt, rt = data[4:9]
    held = pressed(face >> 4, ('X', 'A', 'B', 'Y'))
    held.update(pressed(buttons, ('LB', 'RB', None, None, 'Back', 'Start', 'LS', 'RS')))
    # Some virtual pads report a digital trigger without the analog byte.
    if not lt and buttons & 4:
        lt = 255
    if not rt and buttons & 8:
        rt = 255
    if (face & 15) < 8:
        held.update(HAT[face & 15])
    return pad(held, ((x-128)*256, (128-y)*256, (rx-128)*256, (128-ry)*256), lt, rt)


def adapter_pad(state):
    buttons, *axes, lt, rt = state
    return Pad({DEFAULT[k] for k, bit in GC.items() if buttons & bit}, tuple(axes), lt, rt)


def mapped(state, bindings):
    buttons = sum(bit for key, bit in GC.items() if bindings[key] in state.held)
    def pressure(source):
        if source == 'LT':
            return state.left
        if source == 'RT':
            return state.right
        return 200 if source in state.held else 0
    return buttons, *state.sticks, pressure(bindings['L']), pressure(bindings['R'])


def pad_lines(states):
    one = states[0] or (0,) * 7
    lines = ['P %x %d %d %d %d %d %d\n' % one]
    for port, state in enumerate(states[1:], 1):
        lines.append(f'C {port} -\n' if state is None else 'C %d %x %d %d %d %d %d %d\n' % (port, *state))
    return lines


class XState(C.Structure):
    _fields_ = [('packet', C.c_uint32), ('buttons', C.c_uint16), ('lt', C.c_uint8), ('rt', C.c_uint8),
                ('lx', C.c_int16), ('ly', C.c_int16), ('rx', C.c_int16), ('ry', C.c_int16)]


def load_xinput():
    for name in ('xinput1_4', 'xinput9_1_0'):
        try:
            return C.WinDLL(name)
        except OSError:
            pass


class RawDevice(C.Structure):
    _fields_ = [('page', W.WORD), ('usage', W.WORD), ('flags', W.DWORD), ('target', W.HWND)]


class RawHeader(C.Structure):
    _fields_ = [('kind', W.DWORD), ('size', W.DWORD), ('device', W.HANDLE), ('param', W.WPARAM)]


class PlayStation:
    """Receive only gamepad reports, including when the game window has focus."""
    def __init__(self):
        self.states = {}
        self.error = ''
        self.window = None
        self.stopping = False
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()

    def listen(self):
        user = C.WinDLL('user32')
        user.CreateWindowExW.restype = W.HWND
        # A message-only window on its own thread keeps Tk from consuming WM_INPUT.
        hwnd = user.CreateWindowExW(0, 'STATIC', '', 0, 0, 0, 0, 0, W.HWND(-3), None, None, None)
        if not hwnd:
            self.error = 'PlayStation input unavailable'
            return
        self.window = W.HWND(hwnd)
        device = RawDevice(1, 5, 0x2100, hwnd)  # INPUTSINK | DEVNOTIFY
        try:
            if not user.RegisterRawInputDevices(C.byref(device), 1, C.sizeof(device)):
                self.error = 'PlayStation input unavailable'
                return
            msg = W.MSG()
            pads = {}
            size = W.UINT()
            header = C.sizeof(RawHeader)
            buffer = C.create_string_buffer(4096)
            while not self.stopping and user.GetMessageW(C.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x10:  # WM_CLOSE
                    break
                if msg.message == 0xfe and msg.wParam == 2:  # device removed
                    key = pads.pop(msg.lParam, None)
                    if key:
                        self.states.pop(key, None)
                if msg.message == 0xff:
                    size.value = len(buffer)
                    got = user.GetRawInputData(W.HANDLE(msg.lParam), 0x10000003, buffer, C.byref(size), header)
                    if header + 8 < got <= len(buffer):
                        handle = RawHeader.from_buffer(buffer).device
                        if handle not in pads:
                            info = (W.DWORD * 8)(32)
                            length = W.UINT(32)
                            if user.GetRawInputDeviceInfoW(W.HANDLE(handle), 0x2000000b, info, C.byref(length)) < 0:
                                user.DispatchMessageW(C.byref(msg))
                                continue
                            model = SONY.get(info[3]) if info[2] == 0x054c else None
                            pads[handle] = None
                            if model:
                                number = next(n for n in range(1, len(pads)+2) if f'{model} {n}' not in pads.values())
                                pads[handle] = f'{model} {number}'
                        key = pads[handle]
                        if key:
                            width, count = (W.DWORD * 2).from_buffer(buffer, header)
                            end = header + 8 + width * count
                            if width and count and end <= got:
                                state = sony_report(key, buffer[end-width:end])
                                if state:
                                    self.states[key] = state
                user.DispatchMessageW(C.byref(msg))
        finally:
            user.DestroyWindow(self.window)
            self.window = None

    def close(self):
        self.stopping = True
        if self.window:
            C.windll.user32.PostMessageW(self.window, 0x10, 0, 0)
        self.thread.join(0.5)


class Controllers:
    def __init__(self, saved):
        self.xinput = load_xinput()
        self.sony = PlayStation()
        self.retry = [0] * 4
        self.players = ['Auto', 'Auto']
        self.bindings = [DEFAULT.copy(), DEFAULT.copy()]
        self.active = [None, None]
        self.devices = {}
        for i, entry in enumerate(saved[:2] if isinstance(saved, list) else []):
            if not isinstance(entry, dict):
                continue
            device = entry.get('device')
            if isinstance(device, str) and device and (device in ('Auto', 'Off') or device not in self.players):
                self.players[i] = device
            mapping = entry.get('buttons')
            if isinstance(mapping, dict) and all(isinstance(mapping.get(k), str) and mapping[k] in LABELS for k in GC):
                self.bindings[i] = {k: mapping[k] for k in GC}

    def settings(self):
        return [dict(device=d, buttons=b.copy()) for d, b in zip(self.players, self.bindings)]

    def assign(self, player, device):
        other = 1-player
        if device not in ('Auto', 'Off') and self.players[other] == device:
            self.players[other] = self.players[player]
        self.players[player] = device
        self.resolve()

    def resolve(self):
        # Reserve explicit choices even if P1 is automatic. Keep other pads on
        # their current player through disconnects instead of shifting mid-fight.
        free = [k for k in self.devices if k not in self.players]
        for i, chosen in enumerate(self.players):
            if chosen != 'Auto':
                self.active[i] = chosen if chosen in self.devices else None
            elif self.active[i] in free:
                free.remove(self.active[i])
            else:
                self.active[i] = None
        for i, chosen in enumerate(self.players):
            if chosen == 'Auto' and not self.active[i] and free:
                preferred = f'GameCube {i+1}'
                match = next((k for k in free if not k.startswith('GameCube') or k == preferred), None)
                if match:
                    self.active[i] = match
                    free.remove(match)

    def poll(self, ports):
        devices = {}
        now = time.monotonic()
        if self.xinput:
            for i in range(4):
                if now < self.retry[i]:
                    continue
                s = XState()
                if self.xinput.XInputGetState(i, C.byref(s)):
                    self.retry[i] = now + 0.75
                    continue
                devices[f'Xbox / Moonlight {i+1}'] = pad(pressed(s.buttons, XBOX), (s.lx, s.ly, s.rx, s.ry), s.lt, s.rt)
        devices.update(self.sony.states.copy())
        for i, state in enumerate(ports[:2]):
            if state is not None:
                devices[f'GameCube {i+1}'] = adapter_pad(state)
        self.devices = devices
        self.resolve()

    def lines(self, ports, muted=()):
        states = []
        for i, device in enumerate(self.active):
            state = self.devices.get(device)
            if state and device in muted:
                states.append((0,) * 7)
            else:
                states.append(mapped(state, self.bindings[i]) if state else None)
        return pad_lines(states + ports[2:])

    def motor_port(self, player):
        if not 0 <= player < 4:
            return None
        if player >= 2:
            return player
        if self.active[player] in ('GameCube 1', 'GameCube 2'):
            return int(self.active[player][-1])-1
