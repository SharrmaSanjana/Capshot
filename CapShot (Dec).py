import tkinter as tk
import tkinter.filedialog as fd
import tkinter.messagebox as mb
import pyautogui
import pyperclip
import pygetwindow as gw
import json
import datetime
import tempfile
import sys
import os
import re
import time
import shutil
import errno
import hashlib
from urllib.parse import urlparse


try:
    import keyboard
except ImportError:
    keyboard = None

# Hide terminal window if running as exe
if getattr(sys, "frozen", False):
    try:
        import ctypes
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
        sys.stdout = open(os.devnull, "w")
        sys.stderr = open(os.devnull, "w")
    except Exception:
        pass

# Admin detection
try:
    import ctypes
    WIN32_AVAILABLE = True
except (ImportError, AttributeError):
    WIN32_AVAILABLE = False
    ctypes = None

def is_admin():
    if not WIN32_AVAILABLE or sys.platform != "win32":
        return False
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

APP_NAME = "CapShot.py"
ICON_ICO_PATH = None
ICON_PNG_PATH = None

BROWSER_KEYS = ["chrome_widgetwin", "mozillawindowclass", "edge", "chrome", "firefox", "new tab", "new window", "brave", "safari", "opera", "opera mini", "vivaldi", "yandex", "maxthon", "uc browser", "torch", "avant", "seamonkey", "comodo", "slimjet", "palemoon", "waterfox", "midori", "epic", "iron", "dolphin", "qqbrowser", "baidu", "blisk", "k-meleon", "otter", "falkon", "netsurf", "lunascape", "dooble", "qute", "duckduckgo", "tor", "comet", "soul", "samsung", "chromium"]

def init_icon_paths():
    global ICON_ICO_PATH, ICON_PNG_PATH
    if ICON_ICO_PATH is None:
        p = resource_path("icon.ico")
        if os.path.exists(p): ICON_ICO_PATH = p
    if ICON_PNG_PATH is None:
        p = resource_path("icon.png")
        if os.path.exists(p): ICON_PNG_PATH = p

def get_config_path():
    appdata = os.path.join(os.path.expanduser("~"), "AppData", "Local", APP_NAME)
    os.makedirs(appdata, exist_ok=True)
    return os.path.join(appdata, "config.json")

CONFIG_FILE = get_config_path()
save_dir = None

def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def get_desktop_dir():
    try:
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        if os.path.isdir(desktop): return desktop
    except Exception:
        pass
    return get_app_dir()

def load_config():
    global save_dir
    app_dir = get_app_dir()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            save_dir = data.get("save_dir") or None
        except Exception:
            save_dir = None
    else:
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"save_dir": ""}, f)
        except Exception:
            pass
        save_dir = None
    if not save_dir or not os.path.isdir(save_dir):
        save_dir = app_dir

def save_config():
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"save_dir": save_dir}, f)
    except Exception:
        pass

def ensure_save_dir_exists():
    global save_dir
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") and save_dir:
        try:
            if str(save_dir).startswith(sys._MEIPASS):
                save_dir = get_desktop_dir()
                save_config()
                try: update_save_dir_label()
                except Exception: pass
                mb.showwarning("Warning", f"Cannot save inside application bundle. Using: {save_dir}")
        except Exception: pass
    if not save_dir: save_dir = get_app_dir()
    if not os.path.isdir(save_dir):
        try:
            os.makedirs(save_dir, exist_ok=True)
        except Exception:
            save_dir = get_desktop_dir()
            save_config()
            try: update_save_dir_label()
            except Exception: pass
            mb.showwarning("Warning", f"Save folder not found. Using: {save_dir}")

# Long path helpers (Windows)
def _to_extended_path(p):
    if sys.platform != "win32": return p
    p = os.path.abspath(p)
    if p.startswith("\\\\?\\"): return p
    if p.startswith("\\\\"): return "\\\\?\\UNC\\" + p.lstrip("\\")
    return "\\\\?\\" + p

def _maybe_ext(p):
    if sys.platform == "win32" and len(os.path.abspath(p)) >= 240:
        return _to_extended_path(p)
    return p

# Filename helpers
_RESERVED = {"con", "prn", "aux", "nul", *{f"com{i}" for i in range(1, 10)}, *{f"lpt{i}" for i in range(1, 10)}}

def sanitize_filename(name):
    name = re.sub(r"(^\w+:|^)//", "", str(name))
    name = re.sub(r"^www\.", "", name, flags=re.IGNORECASE) # Remove www. prefix
    name = re.sub(r'[\/\\?%*:|"<>]', ".", name)
    name = name.replace("_", ".")
    name = name.strip().strip(".")
    if not name: name = "screenshot"
    if name.lower() in _RESERVED: name = f"_{name}"
    return name

def _short_hash(s, n=10):
    return hashlib.sha1(s.encode("utf-8", errors="ignore")).hexdigest()[:n]

def get_timestamp_string():
    now = datetime.datetime.now()
    return now.strftime("-%Y-%m-%d--%H-%M-%S")

def build_filename_from_url(url, dt_str):
    try:
        p = urlparse(url)
        host = p.netloc or "browser"
        if host.lower().startswith("www."):
            host = host[4:]
        path = (p.path or "").strip("/")
        path = path.replace("/", ".")
        base = f"{host}.{path}" if path else host
        base = sanitize_filename(base)
    except Exception:
        base = str(url)
        base = re.sub(r"^https?://", "", base, flags=re.IGNORECASE)
        base = re.sub(r"^www\.", "", base, flags=re.IGNORECASE)
        base = sanitize_filename(base)

    # Windows limit: 255 chars (reserve space for timestamp + ext)
    reserved_len = len(dt_str) + 4
    max_component = 255 - reserved_len
    if len(base) > max_component:
        base = base[:max_component].rstrip(".")
    return f"{base}{dt_str}.png"

def get_unique_save_path(folder, filename):
    base, ext = os.path.splitext(filename)
    if not ext: ext = ".png"

    # Windows limit 255
    max_base = 255 - len(ext)
    if len(base) > max_base:
        base = base[:max_base].rstrip(".")

    candidate = os.path.join(folder, base + ext)
    if not os.path.exists(candidate): return candidate

    for i in range(1, 2000):
        suffix = f"_{i}"
        b = base
        if len(b) + len(suffix) > max_base:
            b = b[: max(1, max_base - len(suffix))].rstrip(".")
        candidate = os.path.join(folder, b + suffix + ext)
        if not os.path.exists(candidate): return candidate
    return os.path.join(folder, f"{base}_{int(time.time())}{ext}")

# File ops
def cleanup_temp_file(path):
    if path and os.path.exists(path):
        try: os.remove(path)
        except Exception: pass

def create_temp_png(preferred_dir):
    for d in (preferred_dir, None):
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png", dir=d) as tmp: return tmp.name
        except Exception: continue
    raise RuntimeError("Could not create temporary file.")

def safe_put_file(src_path, dst_path):
    dst_dir = os.path.dirname(dst_path)
    os.makedirs(dst_dir, exist_ok=True)
    sp = _maybe_ext(src_path)
    dp = _maybe_ext(dst_path)
    try:
        os.replace(sp, dp)
        return
    except OSError as e:
        winerr = getattr(e, "winerror", None)
        if winerr != 17 and e.errno != errno.EXDEV: raise
    ext = os.path.splitext(dst_path)[1] or ".png"
    fd_tmp, tmp_dst = tempfile.mkstemp(prefix=".scapture_", suffix=ext, dir=dst_dir)
    os.close(fd_tmp)
    try:
        shutil.copy2(sp, _maybe_ext(tmp_dst))
        os.replace(_maybe_ext(tmp_dst), dp)
        cleanup_temp_file(src_path)
    except Exception:
        cleanup_temp_file(tmp_dst)
        raise

# Browser helpers
def is_browser_window(win):
    if not win: return False
    title = (win.title or "").lower()
    class_name = (getattr(win, "className", "") or "").lower()
    return any(k in title for k in BROWSER_KEYS) or any(k in class_name for k in BROWSER_KEYS)

class _ClipboardRestore:
    def __enter__(self):
        try: self._old = pyperclip.paste()
        except Exception: self._old = None
        return self
    def __exit__(self, exc_type, exc, tb):
        try:
            if self._old is not None: pyperclip.copy(self._old)
        except Exception: pass
        return False

def get_browser_url_from_window(win):
    if not win: return None
    try:
        with _ClipboardRestore():
            win.activate()
            time.sleep(0.18)
            pyautogui.hotkey("ctrl", "l")
            time.sleep(0.08)
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.08)
            url = pyperclip.paste()
        if isinstance(url, str) and (url.startswith("http://") or url.startswith("https://")):
            return url
        return win.title
    except Exception:
        return win.title

# UI: Custom filename dialog
def ask_custom_filename(temp_img_path):
    try:
        from PIL import Image, ImageTk
    except ImportError:
        mb.showerror("Error", "Pillow library not found. Please install pillow.")
        return None

    popup = tk.Toplevel(root)
    popup.title("Save Screenshot As")
    popup.geometry("520x260")
    popup.resizable(False, False)
    popup.configure(bg="#f4f4f4")
    if ICON_ICO_PATH:
        try: popup.iconbitmap(ICON_ICO_PATH)
        except Exception: pass

    try:
        img = Image.open(temp_img_path)
        img.thumbnail((180, 120))
        img_tk = ImageTk.PhotoImage(img)
        img_label = tk.Label(popup, image=img_tk, bg="#f4f4f4", relief="solid", borderwidth=1)
        img_label.image = img_tk
        img_label.place(x=20, y=20)
    except Exception:
        tk.Label(popup, text="(No Preview)", bg="#f4f4f4").place(x=20, y=20)

    icon_label = None
    for icon_path in (ICON_ICO_PATH, ICON_PNG_PATH):
        if not icon_path: continue
        try:
            icon_img = Image.open(icon_path).resize((36, 36), Image.Resampling.LANCZOS)
            icon_tk = ImageTk.PhotoImage(icon_img)
            icon_label = tk.Label(popup, image=icon_tk, bg="#f4f4f4")
            icon_label.image = icon_tk
            icon_label.place(x=220, y=20)
            break
        except Exception: continue
    if not icon_label:
        tk.Label(popup, text="🖼️", font=("Segoe UI Emoji", 32), bg="#f4f4f4").place(x=220, y=20)

    tk.Label(popup, text=f"Folder: {save_dir}", font=("Segoe UI", 9), bg="#f4f4f4", fg="#888").place(x=260, y=35)
    entry_frame = tk.Frame(popup, bg="#f4f4f4")
    entry_frame.place(x=220, y=70)
    tk.Label(entry_frame, text="File name:", font=("Segoe UI", 10), bg="#f4f4f4").pack(side=tk.LEFT)
    entry = tk.Entry(entry_frame, width=28, font=("Segoe UI", 12), relief="solid", borderwidth=1)
    entry.pack(side=tk.LEFT, padx=(8, 0), ipady=4)
    popup.after(100, entry.focus_force)

    result = {"filename": None}
    def on_ok(event=None):
        val = entry.get().strip()
        if not val:
            mb.showwarning("Warning", "Filename cannot be empty.")
            return
        result["filename"] = val
        popup.destroy()
    def on_cancel(): popup.destroy()

    btn_frame = tk.Frame(popup, bg="#f4f4f4")
    btn_frame.place(x=220, y=120)
    tk.Button(btn_frame, text="Save", command=on_ok, font=("Segoe UI", 10), width=10, bg="#0078D7", fg="white", activebackground="#005A9E", relief="flat").pack(side=tk.LEFT, padx=8)
    tk.Button(btn_frame, text="Cancel", command=on_cancel, font=("Segoe UI", 10), width=10, bg="#e0e0e0", fg="black", activebackground="#cccccc", relief="flat").pack(side=tk.LEFT, padx=8)
    entry.bind("<Return>", on_ok)
    popup.grab_set()
    popup.attributes("-topmost", True)
    popup.focus_force()
    popup.lift()
    root.wait_window(popup)
    return result["filename"]

# Capture pipeline
def _capture_screenshot(force_custom_name=False, require_browser=False):
    global save_dir
    try: ensure_save_dir_exists()
    except Exception as e:
        mb.showerror("Error", f"Could not ensure save directory: {e}")
        status_var.set("Save directory error!")
        return

    if not save_dir:
        if not select_save_dir():
            status_var.set("No folder selected!")
            return

    active_win = None
    browser_active = False
    try:
        active_win = gw.getActiveWindow()
        browser_active = is_browser_window(active_win)
    except Exception: pass

    if require_browser and not browser_active:
        status_var.set("Alt+PrtScr only works in browsers!")
        return

    try: temp_img_path = create_temp_png(save_dir)
    except Exception as e:
        mb.showerror("Error", f"Could not create temp file: {e}")
        status_var.set("Temp file error!")
        return

    try:
        pyautogui.screenshot().save(temp_img_path)
    except Exception as e:
        mb.showerror("Error", f"Screenshot failed: {e}")
        status_var.set("Screenshot failed!")
        cleanup_temp_file(temp_img_path)
        return

    dt_str = get_timestamp_string()
    try:
        url = None
        if browser_active and not force_custom_name:
             url = get_browser_url_from_window(active_win)

        if isinstance(url, str) and (url.startswith("http://") or url.startswith("https://")):
            filename = build_filename_from_url(url, dt_str)
        else:
            custom = ask_custom_filename(temp_img_path)
            if not custom:
                cleanup_temp_file(temp_img_path)
                status_var.set("Screenshot cancelled!")
                return
            base = sanitize_filename(custom)
            if len(base) > 220: base = base[:220].rstrip(".")
            filename = f"{base}{dt_str}.png"

        save_path = get_unique_save_path(save_dir, filename)
        safe_put_file(temp_img_path, save_path)
        
        if url and isinstance(url, str) and (url.startswith("http://") or url.startswith("https://")):
            try: pyperclip.copy(url)
            except Exception: pass
        
        status_var.set(f"Saved: {os.path.basename(save_path)}")
    except PermissionError:
        mb.showerror("Error", f"No write permission to folder: {save_dir}")
        status_var.set("Permission denied!")
        cleanup_temp_file(temp_img_path)
    except Exception as e:
        mb.showerror("Error", f"Failed to save screenshot: {e}")
        status_var.set("Save failed!")
        cleanup_temp_file(temp_img_path)

def take_screenshot():
    _capture_screenshot(force_custom_name=False, require_browser=False)

def take_screenshot_custom():
    _capture_screenshot(force_custom_name=True, require_browser=True)

def show_about():
    mb.showinfo("About", "SCapture - Screenshot App\n\nShortcuts:\n• Print Screen - Auto URL (browser) / Custom name\n• Alt + Print Screen - Custom filename\n\nCreated by Sanjana Sharma\n2025")

def select_save_dir():
    global save_dir
    try:
        new_dir = fd.askdirectory(title="Select folder to save screenshots")
        if new_dir and new_dir != save_dir:
            save_dir = new_dir
            save_config()
            return True
        return False
    except Exception as e:
        mb.showerror("Error", f"Could not select folder: {e}")
        return False

# Hotkeys
def start_hotkey_listener():
    if not keyboard:
        mb.showwarning("Warning", "Global hotkeys require the 'keyboard' module.\nInstall with: pip install keyboard")
        return
    admin_status = is_admin()
    if not admin_status and sys.platform == "win32":
        status_var.set("Hotkeys active (non-admin mode - may be limited)")
    try:
        try: _ = keyboard.is_pressed("print screen")
        except Exception as test_e:
            msg = f"Hotkeys disabled:\n{test_e}\n\n"
            if not admin_status: msg += "Tip: Running as Administrator may help.\n"
            msg += "Hotkeys may also be blocked by antivirus."
            mb.showwarning("Hotkeys Disabled", msg)
            status_var.set("Hotkeys disabled")
            return

        state = {"t": 0.0, "action": None}
        def handle_print_screen(event):
            if getattr(event, "event_type", "down") != "down": return
            now = time.time()
            mods = set()
            if getattr(event, "modifiers", None):
                mods = {str(m).lower() for m in event.modifiers}
            alt_pressed = "alt" in mods
            if not alt_pressed:
                try: alt_pressed = keyboard.is_pressed("alt")
                except Exception: pass
            action = "alt" if alt_pressed else "plain"
            dt = now - state["t"]
            if dt < 0.35: return
            if state["action"] == action and dt < 0.85: return
            state["t"] = now
            state["action"] = action
            root.after(0, take_screenshot_custom if alt_pressed else take_screenshot)

        keyboard.on_press_key("print screen", handle_print_screen, suppress=False)
        status_var.set("Hotkeys active (PrintScreen)")
    except Exception as e:
        mb.showerror("Error", f"Failed to register hotkeys:\n{e}")
        status_var.set("Hotkey registration failed!")

def cleanup_hotkeys():
    if keyboard:
        try: keyboard.unhook_all()
        except Exception: pass

# GUI
load_config()
root = tk.Tk()
root.title("SCapture - Screenshot App")
root.geometry("420x210")
root.resizable(False, False)
root.configure(bg="#f4f4f4")

init_icon_paths()
if ICON_ICO_PATH:
    try: root.iconbitmap(ICON_ICO_PATH)
    except Exception: pass

folder_frame = tk.Frame(root, bg="#f4f4f4")
folder_frame.pack(padx=10, pady=(10, 0), fill="x")
tk.Label(folder_frame, text="Save Folder:", font=("Segoe UI", 9, "bold"), bg="#f4f4f4", fg="#555").pack(side=tk.LEFT)
save_dir_var = tk.StringVar(value=save_dir)
folder_label = tk.Label(folder_frame, textvariable=save_dir_var, font=("Segoe UI", 9), bg="#f4f4f4", fg="#888", anchor="w")
folder_label.pack(side=tk.LEFT, padx=(6, 0), fill="x", expand=True)

status_var = tk.StringVar()
status_frame = tk.Frame(root, bg="#eaeaea", height=24)
status_frame.pack(side=tk.BOTTOM, fill="x")
status_label = tk.Label(status_frame, textvariable=status_var, font=("Segoe UI", 10), bg="#eaeaea", fg="#333", anchor="w")
status_label.pack(side=tk.LEFT, padx=10, pady=2, fill="x", expand=True)

def update_save_dir_label(): save_dir_var.set(save_dir)

def select_save_dir_and_update():
    old_dir = save_dir
    if select_save_dir():
        update_save_dir_label()
        status_var.set("Save folder changed!")
    else:
        status_var.set("No folder selected!" if save_dir == old_dir else "Save folder unchanged!")

capture_btn = tk.Button(root, text="Capture Screenshot (URL as filename)", command=take_screenshot, font=("Segoe UI", 11), bg="#0078D7", fg="white", activebackground="#005A9E", relief="flat", width=32, height=2)
capture_btn.pack(padx=20, pady=(22, 10))

menubar = tk.Menu(root)
file_menu = tk.Menu(menubar, tearoff=0)
file_menu.add_command(label="Change Save Folder...", command=select_save_dir_and_update)
file_menu.add_separator()

def on_closing():
    cleanup_hotkeys()
    root.destroy()

file_menu.add_command(label="Exit", command=on_closing)
menubar.add_cascade(label="File", menu=file_menu)
menubar.add_command(label="About", command=show_about)
root.config(menu=menubar)

start_hotkey_listener()
root.protocol("WM_DELETE_WINDOW", on_closing)
root.mainloop()
