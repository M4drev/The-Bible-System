"""Dirige apenas o seletor GTK do aplicativo de teste no Fedora/X11."""
import ctypes
import os
from pathlib import Path
import sys
import subprocess
import time

# Verificar título e PID antes de clicar na janela nativa.
def chooser_active():
    active = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], text=True).split()[-1]
    if not active.startswith("0x") or active == "0x0":
        return False
    for _ in range(3):
        props = subprocess.check_output(["xprop", "-id", active, "_NET_WM_NAME", "_NET_WM_PID", "WM_TRANSIENT_FOR"], text=True).splitlines()
        if "Abrir pasta do material" in props[0]:
            pid = int(props[1].split()[-1])
            return Path(f"/proc/{pid}/exe").resolve() == Path(os.environ["TBS_BINARY"]).resolve()
        active = props[-1].split()[-1]
        if not active.startswith("0x") or active == "0x0":
            return False
    return False

for _ in range(100):
    if chooser_active():
        break
    time.sleep(.1)
else:
    raise RuntimeError("O diálogo de seleção de pasta não recebeu foco.")

x11 = ctypes.CDLL("libX11.so.6")
xtst = ctypes.CDLL("libXtst.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
display = ctypes.c_void_p(x11.XOpenDisplay(None))

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

def walk(node):
    yield node
    for i in range(node.get_child_count()):
        child = node.get_child_at_index(i)
        if child:
            yield from walk(child)

def click(widget):
    box = widget.get_extents(Atspi.CoordType.SCREEN)
    if not chooser_active() or box.width <= 0 or box.height <= 0:
        raise RuntimeError("O controle do seletor GTK não está visível.")
    xtst.XTestFakeMotionEvent(display, -1, box.x + box.width // 2, box.y + box.height // 2, 0)
    xtst.XTestFakeButtonEvent(display, 1, True, 0)
    xtst.XTestFakeButtonEvent(display, 1, False, 0)
    x11.XSync(display, 0)

app = next(a for a in Atspi.get_desktop(0) if
           Path(f"/proc/{a.get_process_id()}/exe").resolve() == Path(os.environ["TBS_BINARY"]).resolve())
chooser = next(w for w in app if w.get_name() == "Abrir pasta do material")
bookmark = next(w for w in walk(chooser) if w.get_name() == sys.argv[1] and w.get_state_set().contains(Atspi.StateType.SHOWING))
click(bookmark)
time.sleep(.6)
button = next(w for w in walk(chooser) if w.get_role_name() == "button" and w.get_name() in {"Open","Abrir"} and w.get_state_set().contains(Atspi.StateType.SHOWING))
click(button)
