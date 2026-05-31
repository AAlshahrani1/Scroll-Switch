"""
Scroll Switch — Alt+Tab with your mouse.

Hold the right mouse button and scroll the wheel to cycle through open
windows (like Alt+Tab); release the right button to confirm and switch.
A system-tray icon lets you pause/resume or quit at any time.

Windows only.
"""

import ctypes
import ctypes.wintypes
import sys
import time
import threading
import signal

import pystray
from PIL import Image, ImageDraw


def log(msg):
    """Print only when a console is attached (no-op in the windowed .exe)."""
    if sys.stdout:
        try:
            print(msg)
        except Exception:
            pass

WH_MOUSE_LL    = 14
WM_MOUSEWHEEL  = 0x020A
WM_MBUTTONDOWN = 0x0207
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP   = 0x0205
WM_LBUTTONDOWN = 0x0201
HC_ACTION = 0

last_scroll_time = 0
COOLDOWN = 0.05
NO_OVERLAY = False  # if True, switch windows directly without showing the Alt+Tab overlay

alt_held = False
right_held = False
scrolled_while_right_held = False
paused = False  # toggled from the tray icon; when True the hook passes everything through

tray_icon = None

user32 = ctypes.windll.user32

user32.CallNextHookEx.restype = ctypes.c_long
user32.CallNextHookEx.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.wintypes.WPARAM,
    ctypes.wintypes.LPARAM
]

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx",          ctypes.c_long),
        ("dy",          ctypes.c_long),
        ("mouseData",   ctypes.c_ulong),
        ("dwFlags",     ctypes.c_ulong),
        ("time",        ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]

class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]
    _anonymous_ = ("_input",)
    _fields_ = [("type", ctypes.c_ulong), ("_input", _INPUT)]

MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP   = 0x0010
LLMHF_INJECTED        = 0x1

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt",          POINT),
        ("mouseData",   ctypes.wintypes.DWORD),
        ("flags",       ctypes.wintypes.DWORD),
        ("time",        ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]

hook_id = None

VK_MENU         = 0x12
VK_TAB          = 0x09
VK_SHIFT        = 0x10
KEYEVENTF_KEYUP = 0x0002

def key_down(vk):
    user32.keybd_event(vk, 0, 0, 0)

def key_up(vk):
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)

def confirm_selection():
    global alt_held
    if alt_held:
        key_up(VK_MENU)
        key_up(VK_SHIFT)
        alt_held = False

def switch_window(reverse=False):
    """Either show overlay and step, or switch directly without overlay."""
    global alt_held
    if NO_OVERLAY:
        # Press and immediately release Alt+Tab — no overlay, direct switch
        key_down(VK_MENU)
        if reverse:
            key_down(VK_SHIFT)
            key_down(VK_TAB)
            key_up(VK_TAB)
            key_up(VK_SHIFT)
        else:
            key_down(VK_TAB)
            key_up(VK_TAB)
        key_up(VK_MENU)
    else:
        # Hold Alt open to show overlay, step through with Tab
        if not alt_held:
            key_down(VK_MENU)
            alt_held = True
        if reverse:
            key_down(VK_SHIFT)
            key_down(VK_TAB)
            key_up(VK_TAB)
            key_up(VK_SHIFT)
        else:
            key_down(VK_TAB)
            key_up(VK_TAB)

def inject_right_click():
    inputs = (INPUT * 2)()
    inputs[0].type = 0
    inputs[0].mi.dwFlags = MOUSEEVENTF_RIGHTDOWN
    inputs[1].type = 0
    inputs[1].mi.dwFlags = MOUSEEVENTF_RIGHTUP
    user32.SendInput(2, inputs, ctypes.sizeof(INPUT))

def mouse_callback(nCode, wParam, lParam):
    global last_scroll_time, right_held, scrolled_while_right_held

    if nCode == HC_ACTION:
        # When paused, behave like the hook isn't there at all
        if paused:
            return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)

        hook_struct = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents

        if hook_struct.flags & LLMHF_INJECTED:
            return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)

        if wParam == WM_RBUTTONDOWN:
            right_held = True
            scrolled_while_right_held = False
            confirm_selection()
            return 1

        elif wParam == WM_RBUTTONUP:
            right_held = False
            if not scrolled_while_right_held:
                # No scroll happened — pass through as normal right click
                threading.Thread(target=inject_right_click, daemon=True).start()
            else:
                # Scrolled while held — confirm/close overlay on release
                confirm_selection()
            scrolled_while_right_held = False
            return 1

        elif wParam == WM_LBUTTONDOWN:
            confirm_selection()

        elif wParam == WM_MBUTTONDOWN:
            confirm_selection()
            return 1

        elif wParam == WM_MOUSEWHEEL:
            delta = ctypes.c_short(hook_struct.mouseData >> 16).value
            now = time.time()

            if right_held:
                scrolled_while_right_held = True
                if now - last_scroll_time >= COOLDOWN:
                    switch_window(reverse=(delta > 0))
                    last_scroll_time = now
                return 1

            # Plain scroll — pass through as normal scrolling
            return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)

    return user32.CallNextHookEx(hook_id, nCode, wParam, lParam)

HOOKPROC = ctypes.CFUNCTYPE(
    ctypes.c_long,
    ctypes.c_int,
    ctypes.wintypes.WPARAM,
    ctypes.wintypes.LPARAM
)
callback = HOOKPROC(mouse_callback)

def shutdown(sig=None, frame=None):
    log("\nExiting...")
    confirm_selection()
    if tray_icon is not None:
        tray_icon.stop()
    if hook_id:
        user32.UnhookWindowsHookEx(hook_id)
    user32.PostThreadMessageW(threading.main_thread().ident, 0x0012, 0, 0)

signal.signal(signal.SIGINT, shutdown)

# ---- System tray icon ----------------------------------------------------

def make_tray_image():
    """Draw a simple mouse-with-scroll-arrows icon (no asset file needed)."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Mouse body
    d.rounded_rectangle((18, 8, 46, 56), radius=14, fill=(240, 240, 240), outline=(40, 40, 40), width=3)
    # Scroll wheel
    d.rounded_rectangle((30, 16, 34, 28), radius=2, fill=(40, 40, 40))
    # Up / down arrows around the wheel
    d.polygon([(32, 4), (27, 12), (37, 12)], fill=(0, 120, 215))
    d.polygon([(32, 60), (27, 52), (37, 52)], fill=(0, 120, 215))
    return img

def toggle_pause(icon, item):
    global paused
    paused = not paused
    if paused:
        confirm_selection()  # release Alt if an overlay was open
    icon.update_menu()

def on_quit(icon, item):
    shutdown()

def build_tray():
    menu = pystray.Menu(
        pystray.MenuItem(
            "Paused",
            toggle_pause,
            checked=lambda item: paused
        ),
        pystray.MenuItem("Quit", on_quit),
    )
    return pystray.Icon("ScrollSwitch", make_tray_image(), "Scroll Switch", menu)

def tray_setup(icon):
    """Called by pystray once the icon is live; announce that we're running."""
    icon.visible = True
    try:
        icon.notify("Right-hold + scroll to switch windows.", "Scroll Switch is running")
    except Exception:
        pass

# ---- Start ----------------------------------------------------------------

hook_id = user32.SetWindowsHookExW(WH_MOUSE_LL, callback, None, 0)

if not hook_id:
    raise RuntimeError("Failed to install mouse hook")

tray_icon = build_tray()
threading.Thread(target=lambda: tray_icon.run(setup=tray_setup), daemon=True).start()

log("Hook installed. Press Ctrl+C to exit (or use the tray icon).")
log("  Right hold + scroll     → navigate windows")
log("  Right release           → confirm & switch")
log("  Right click (no scroll) → normal right-click menu")
log("  Left/middle click       → cancel overlay")
log("  Tray icon               → pause/resume or quit")
log(f"  NO_OVERLAY = {NO_OVERLAY}")

msg = ctypes.wintypes.MSG()
while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
    user32.TranslateMessage(ctypes.byref(msg))
    user32.DispatchMessageW(ctypes.byref(msg))

confirm_selection()
user32.UnhookWindowsHookEx(hook_id)
log("Done.")
