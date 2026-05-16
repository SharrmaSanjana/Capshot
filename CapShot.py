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

# Admin detection
try:
    import ctypes
    WIN32_AVAILABLE = True
except (ImportError, AttributeError):
    WIN32_AVAILABLE = False
    ctypes = None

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

BROWSER_KEYS = [
    "chrome_widgetwin", "mozillawindowclass", "edge", "chrome", "firefox",
    "new tab", "new window", "brave", "safari", "opera", "opera mini",
    "vivaldi", "yandex", "maxthon", "uc browser", "torch", "avant",
    "seamonkey", "comodo", "slimjet", "palemoon", "waterfox", "midori",
    "epic", "iron", "dolphin", "qqbrowser", "baidu", "blisk", "k-meleon",
    "otter", "falkon", "netsurf", "lunascape", "dooble", "qute",
    "duckduckgo", "tor", "comet", "soul", "samsung", "chromium"
]

def init_icon_paths():
    global ICON_ICO_PATH, ICON_PNG_PATH
    if ICON_ICO_PATH is None:
        p = resource_path("icon.ico")
        if os.path.exists(p):
            ICON_ICO_PATH = p
    if ICON_PNG_PATH is None:
        p = resource_path("icon.png")
        if os.path.exists(p):
            ICON_PNG_PATH = p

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
        if os.path.isdir(desktop):
            return desktop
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

    # Avoid saving inside onefile bundle extraction dir
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") and save_dir:
        try:
            if str(save_dir).startswith(sys._MEIPASS):
                save_dir = get_desktop_dir()
                save_config()
                try:
                    update_save_dir_label()
                except Exception:
                    pass
                mb.showwarning("Warning", f"Cannot save inside application bundle. Using: {save_dir}")
        except Exception:
            pass

    if not save_dir:
        save_dir = get_app_dir()

    if not os.path.isdir(save_dir):
        try:
            os.makedirs(save_dir, exist_ok=True)
        except Exception:
            save_dir = get_desktop_dir()
            save_config()
            try:
                update_save_dir_label()
            except Exception:
                pass
            mb.showwarning("Warning", f"Save folder not found. Using: {save_dir}")

# Long path helpers (Windows)
def _to_extended_path(p):
    if sys.platform != "win32":
        return p
    p = os.path.abspath(p)
    if p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p.lstrip("\\")
    return "\\\\?\\" + p

def _maybe_ext(p):
    if sys.platform == "win32" and len(os.path.abspath(p)) >= 240:
        return _to_extended_path(p)
    return p

# Filename helpers
_RESERVED = {
    "con", "prn", "aux", "nul",
    *{f"com{i}" for i in range(1, 10)},
    *{f"lpt{i}" for i in range(1, 10)}
}

def _collapse_dots(s: str) -> str:
    s = re.sub(r"\.+", ".", s)
    return s.strip(".")

def sanitize_name_base(text: str) -> str:
    if not text:
        return "screenshot"
    
    # 1. Remove scheme (https:// or http://)
    text = re.sub(r"^https?://", "", str(text), flags=re.IGNORECASE)
    # 2. Remove www. prefix
    text = re.sub(r"^www\.", "", text, flags=re.IGNORECASE)    
    # 3. Sanitize: Keep letters, digits, dots, underscores, hyphens. Replace others with dot.
    text = re.sub(r"[^A-Za-z0-9._-]+", ".", text)
    # 4. Clean up multiple dots
    text = _collapse_dots(text)

    if not text:
        text = "screenshot"
    if text.lower() in _RESERVED:
        text = f"_{text}"
    
    return text

def get_timestamp_string(dt: datetime.datetime | None = None) -> str:
    dt = dt or datetime.datetime.now()
    return dt.strftime("-%Y-%m-%d--%H-%M-%S")

def build_filename(url: str, dt: datetime.datetime) -> str:
    dt_str = get_timestamp_string(dt)
    base = sanitize_name_base(url)

    reserved_len = len(dt_str) + 4
    max_component = 255 - reserved_len
    
    if len(base) > max_component:
        base = base[:max_component].rstrip(".")

    return f"{base}{dt_str}.png"

def get_unique_save_path_no_suffix(folder: str, url: str, dt: datetime.datetime, tries: int = 30) -> tuple[str, datetime.datetime]:
    for _ in range(max(1, tries)):
        filename = build_filename(url, dt)
        candidate = os.path.join(folder, filename)
        if not os.path.exists(candidate):
            return candidate, dt
        # Increment time by 1 second to make it unique
        dt = dt + datetime.timedelta(seconds=1)

    # Fallback (should rarely happen)
    filename = build_filename(url, dt)
    return os.path.join(folder, filename), dt

# File ops
def cleanup_temp_file(path):
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except Exception:
            pass

def create_temp_png(preferred_dir):
    for d in (preferred_dir, None):
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png", dir=d) as tmp:
                return tmp.name
        except Exception:
            continue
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
        if winerr != 17 and e.errno != errno.EXDEV:
            raise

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
    if not win:
        return False
    title = (win.title or "").lower()
    class_name = (getattr(win, "className", "") or "").lower()
    return any(k in title for k in BROWSER_KEYS) or any(k in class_name for k in BROWSER_KEYS)

class _ClipboardRestore:
    def __enter__(self):
        try:
            self._old = pyperclip.paste()
        except Exception:
            self._old = None
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if self._old is not None:
                pyperclip.copy(self._old)
        except Exception:
            pass
        return False

def copy_to_clipboard(text: str) -> bool:
    if not text:
        return False
    text = str(text).strip()
    if not text:
        return False

    # 1) pyperclip
    try:
        pyperclip.copy(text)
        return True
    except Exception:
        pass

    # 2) tkinter fallback (EXE me often more stable)
    try:
        if "root" not in globals() or root is None:
            return False
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()  # clipboard stays after focus changes
        return True
    except Exception:
        return False

def get_browser_url_from_window(win):
    if not win:
        return None

    try:
        with _ClipboardRestore():
            win.activate()
            time.sleep(0.25)

            pyautogui.hotkey("ctrl", "l")
            time.sleep(0.12)

            pyautogui.hotkey("ctrl", "c")

            # poll clipboard up to 0.9s
            deadline = time.time() + 0.9
            url = ""
            while time.time() < deadline:
                time.sleep(0.05)
                try:
                    url = (pyperclip.paste() or "").strip()
                except Exception:
                    url = ""
                if url.startswith("http://") or url.startswith("https://"):
                    return url

        return (win.title or "").strip() or None
    except Exception:
        return (win.title or "").strip() or None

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
        try:
            popup.iconbitmap(ICON_ICO_PATH)
        except Exception:
            pass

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
        if not icon_path:
            continue
        try:
            icon_img = Image.open(icon_path).resize((36, 36), Image.Resampling.LANCZOS)
            icon_tk = ImageTk.PhotoImage(icon_img)
            icon_label = tk.Label(popup, image=icon_tk, bg="#f4f4f4")
            icon_label.image = icon_tk
            icon_label.place(x=220, y=20)
            break
        except Exception:
            continue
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

    def on_cancel():
        popup.destroy()

    btn_frame = tk.Frame(popup, bg="#f4f4f4")
    btn_frame.place(x=220, y=120)
    tk.Button(
        btn_frame, text="Save", command=on_ok, font=("Segoe UI", 10), width=10,
        bg="#0078D7", fg="white", activebackground="#005A9E", relief="flat"
    ).pack(side=tk.LEFT, padx=8)
    tk.Button(
        btn_frame, text="Cancel", command=on_cancel, font=("Segoe UI", 10), width=10,
        bg="#e0e0e0", fg="black", activebackground="#cccccc", relief="flat"
    ).pack(side=tk.LEFT, padx=8)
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

    try:
        ensure_save_dir_exists()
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
    except Exception:
        pass

    if require_browser and not browser_active:
        status_var.set("Alt+PrtScr only works in browsers!")
        return

    try:
        temp_img_path = create_temp_png(save_dir)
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

    try:
        url = None
        if browser_active and not force_custom_name:
            url = get_browser_url_from_window(active_win)

        if isinstance(url, str) and (url.startswith("http://") or url.startswith("https://")):
            dt = datetime.datetime.now()
            save_path, used_dt = get_unique_save_path_no_suffix(save_dir, url, dt, tries=30)
            safe_put_file(temp_img_path, save_path)

            # Copy URL reliably (EXE safe)
            copy_to_clipboard(url)

            status_var.set(f"Saved: {os.path.basename(save_path)}")
            return

        # Not a valid browser URL => custom name dialog
        custom = ask_custom_filename(temp_img_path)
        if not custom:
            cleanup_temp_file(temp_img_path)
            status_var.set("Screenshot cancelled!")
            return

        # Use the common sanitizer for manual names too!
        base = sanitize_name_base(custom)
        if len(base) > 220:
            base = base[:220].rstrip(".")

        dt = datetime.datetime.now()
        dt_str = get_timestamp_string(dt)
        filename = f"{base}{dt_str}.png"

        # If exists, move timestamp forward (no _1)
        candidate = os.path.join(save_dir, filename)
        tries = 30
        while os.path.exists(candidate) and tries > 0:
            dt = dt + datetime.timedelta(seconds=1)
            dt_str = get_timestamp_string(dt)
            candidate = os.path.join(save_dir, f"{base}{dt_str}.png")
            tries -= 1

        safe_put_file(temp_img_path, candidate)
        status_var.set(f"Saved: {os.path.basename(candidate)}")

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
    mb.showinfo(
        "About",
        "SCapture - Screenshot App\n\nShortcuts:\n• Print Screen - Auto URL (browser) / Custom name\n• Alt + Print Screen - Custom filename\n\nCreated by Sanjana Sharma\n2025"
    )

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
        try:
            _ = keyboard.is_pressed("print screen")
        except Exception as test_e:
            msg = f"Hotkeys disabled:\n{test_e}\n\n"
            if not admin_status:
                msg += "Tip: Running as Administrator may help.\n"
            msg += "Hotkeys may also be blocked by antivirus."
            mb.showwarning("Hotkeys Disabled", msg)
            status_var.set("Hotkeys disabled")
            return

        state = {"t": 0.0, "action": None}

        def handle_print_screen(event):
            if getattr(event, "event_type", "down") != "down":
                return

            now = time.time()
            mods = set()
            if getattr(event, "modifiers", None):
                mods = {str(m).lower() for m in event.modifiers}

            alt_pressed = "alt" in mods
            if not alt_pressed:
                try:
                    alt_pressed = keyboard.is_pressed("alt")
                except Exception:
                    pass

            action = "alt" if alt_pressed else "plain"
            dt = now - state["t"]

            # Debounce
            if dt < 0.35:
                return
            if state["action"] == action and dt < 0.85:
                return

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
        try:
            keyboard.unhook_all()
        except Exception:
            pass

# GUI
load_config()
root = tk.Tk()
root.title("SCapture - Screenshot App")
root.geometry("420x210")
root.resizable(False, False)
root.configure(bg="#f4f4f4")

init_icon_paths()
if ICON_ICO_PATH:
    try:
        root.iconbitmap(ICON_ICO_PATH)
    except Exception:
        pass

folder_frame = tk.Frame(root, bg="#f4f4f4")
folder_frame.pack(padx=10, pady=(10, 0), fill="x")
tk.Label(folder_frame, text="Save Folder:", font=("Segoe UI", 9, "bold",), bg="#f4f4f4", fg="#555").pack(side=tk.LEFT)
save_dir_var = tk.StringVar(value=save_dir)
folder_label = tk.Label(folder_frame, textvariable=save_dir_var, font=("Segoe UI", 9), bg="#f4f4f4", fg="#888", anchor="w")
folder_label.pack(side=tk.LEFT, padx=(6, 0), fill="x", expand=True)

status_var = tk.StringVar()
status_frame = tk.Frame(root, bg="#eaeaea", height=24)
status_frame.pack(side=tk.BOTTOM, fill="x")
status_label = tk.Label(status_frame, textvariable=status_var, font=("Segoe UI", 10), bg="#eaeaea", fg="#333", anchor="w")
status_label.pack(side=tk.LEFT, padx=10, pady=2, fill="x", expand=True)

def update_save_dir_label():
    save_dir_var.set(save_dir)

def select_save_dir_and_update():
    old_dir = save_dir
    if select_save_dir():
        update_save_dir_label()
        status_var.set("Save folder changed!")
    else:
        status_var.set("No folder selected!" if save_dir == old_dir else "Save folder unchanged!")

capture_btn = tk.Button(
    root,
    text="Capture Screenshot (URL as filename)",
    command=take_screenshot,
    font=("Segoe UI", 11),
    bg="#0078D7",
    fg="white",
    activebackground="#005A9E",
    relief="flat",
    width=32,
    height=2
)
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