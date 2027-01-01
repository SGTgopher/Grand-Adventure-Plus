"""Windows gamepads. Normalize Xbox, PlayStation and adapter input before assigning game ports."""
import ctypes as C
from ctypes import wintypes as W
import threading
import time
import zlib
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


class XMotors(C.Structure):
    _fields_ = [('low', C.c_uint16), ('high', C.c_uint16)]


STRENGTH = 0.7                                               # of the pad's full force: a GameCube pad's small motor is milder


def sony_rumble(model, wireless, on):
    """the report that starts or stops a PlayStation pad's motors; nothing else about the pad (its light) is touched"""
    force = int(255 * STRENGTH) if on else 0
    sense = model.startswith('DualSense')
    if not wireless:
        return bytes([2, 3, 0, force, force]).ljust(48, b'\0') if sense else bytes([5, 1, 0, 0, force, force]).ljust(32, b'\0')
    body = bytes([0x31, 2, 3, 0, force, force] if sense else [0x11, 0xc0, 0, 1, 0, 0, force, force]).ljust(74, b'\0')
    return body + zlib.crc32(b'\xa2' + body).to_bytes(4, 'little')


class Shaker:
    """Starts and stops the motors on a thread of its own: a wireless pad can take a while to accept that."""
    def __init__(self, xinput, sony):
        self.xinput, self.sony = xinput, sony
        self.wanted, self.done, self.files = {}, {}, {}
        self.wake, self.stopping = threading.Event(), False
        k, h = C.WinDLL('kernel32', use_last_error=True), C.WinDLL('hid')
        k.CreateFileW.restype = W.HANDLE
        k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
        k.WriteFile.argtypes = [W.HANDLE, C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p]
        k.CloseHandle.argtypes = [W.HANDLE]
        h.HidD_GetPreparsedData.argtypes = [W.HANDLE, C.POINTER(C.c_void_p)]
        h.HidD_FreePreparsedData.argtypes = [C.c_void_p]
        h.HidP_GetCaps.argtypes = [C.c_void_p, C.c_void_p]
        self.k, self.h = k, h
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def set(self, wanted):
        """wanted: the pads whose motors should run"""
        wanted = dict.fromkeys(wanted, True)
        if wanted != self.wanted:
            self.wanted = wanted
            self.wake.set()

    def run(self):
        while not self.stopping:
            self.wake.wait()
            self.wake.clear()
            wanted = {} if self.stopping else self.wanted
            for device in {*self.done, *wanted}:
                on = device in wanted
                if on != self.done.get(device, False):
                    self.send(device, on)
                    self.done[device] = on
        for file, _ in self.files.values():
            self.k.CloseHandle(file)

    def send(self, device, on):
        if device.startswith('Xbox'):
            force = int(65535 * STRENGTH) if on else 0
            self.xinput.XInputSetState(int(device[-1]) - 1, C.byref(XMotors(force, force)))
            return
        path, wireless = self.sony.paths.get(device), self.sony.wireless.get(device, False)
        if not path:
            return
        for again in range(2):                               # a pad that was plugged in again needs a new handle
            file, size = self.files.get(path) or self.open(path)
            if not file:
                return
            self.files[path] = file, size
            data = sony_rumble(device, wireless, on)
            data = data.ljust(size, b'\0')                   # Windows wants the length of the pad's longest report
            done = W.DWORD()
            if self.k.WriteFile(file, data, len(data), C.byref(done), None):
                return
            self.k.CloseHandle(self.files.pop(path)[0])

    def open(self, path):
        file = self.k.CreateFileW(path, 0x40000000, 3, None, 3, 0, None)
        if file in (None, W.HANDLE(-1).value):
            return None, 0
        size, parsed, caps = 0, C.c_void_p(), (C.c_uint16 * 32)()
        if self.h.HidD_GetPreparsedData(file, C.byref(parsed)):
            self.h.HidP_GetCaps(parsed, caps)
            self.h.HidD_FreePreparsedData(parsed)
            size = caps[3]                                   # OutputReportByteLength
        return file, size

    def close(self):
        self.stopping = True
        self.wake.set()
        self.thread.join(1)


class RawDevice(C.Structure):
    _fields_ = [('page', W.WORD), ('usage', W.WORD), ('flags', W.DWORD), ('target', W.HWND)]


class RawHeader(C.Structure):
    _fields_ = [('kind', W.DWORD), ('size', W.DWORD), ('device', W.HANDLE), ('param', W.WPARAM)]


class PlayStation:
    """Receive only gamepad reports, including when the game window has focus."""
    def __init__(self):
        self.states = {}
        self.paths, self.wireless = {}, {}                  # of each pad, for its motors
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
                                length = W.UINT(0)
                                user.GetRawInputDeviceInfoW(W.HANDLE(handle), 0x20000007, None, C.byref(length))
                                name = C.create_unicode_buffer(length.value + 1)
                                user.GetRawInputDeviceInfoW(W.HANDLE(handle), 0x20000007, name, C.byref(length))
                                self.paths[pads[handle]] = name.value
                        key = pads[handle]
                        if key:
                            width, count = (W.DWORD * 2).from_buffer(buffer, header)
                            end = header + 8 + width * count
                            if width and count and end <= got:
                                state = sony_report(key, buffer[end-width:end])
                                if state:
                                    # by radio: a long report of its own, or the short form of report 1
                                    self.wireless[key] = buffer[end-width] != b'\x01' or width < 64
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
    def __init__(self, saved, rumble=True):
        self.xinput = load_xinput()
        self.sony = PlayStation()
        self.shaker = Shaker(self.xinput, self.sony)
        self.rumble_on = rumble
        self.motors = [False] * 4                            # what the game wants of each player's pad
        self.sample = {}                                     # device: until when it shakes to show that it can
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

    def rumble(self, player, on):
        """from the game; shake() passes it on"""
        if 0 <= player < 4:
            self.motors[player] = on

    def stop_rumble(self):
        self.motors = [False] * 4

    def set_rumble(self, on):
        self.rumble_on = on
        self.sample = dict.fromkeys(filter(None, self.active), time.monotonic() + 0.4) if on else {}

    def shake(self, adapter, muted=()):
        """give the motors what they should do now"""
        now = time.monotonic()
        self.sample = {k: t for k, t in self.sample.items() if t > now}
        wanted, ports = set(self.sample), set()
        for player, on in enumerate(self.motors):
            if on and self.rumble_on:
                if player < 2 and self.active[player] and self.active[player] not in muted:
                    wanted.add(self.active[player])
                elif player >= 2:
                    ports.add(player)
        ports.update(int(k[-1]) - 1 for k in wanted if k.startswith('GameCube'))
        for port in range(4):
            adapter.rumble(port, port in ports)
        self.shaker.set({k for k in wanted if not k.startswith('GameCube')})

    def close(self):
        self.shaker.close()
        self.sony.close()
