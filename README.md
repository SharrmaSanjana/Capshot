# Capshot

A small Windows app that takes a screenshot when you press **Print Screen** and names the file after the web page you were looking at.

When the active window is a browser, Capshot reads the page address and saves the screenshot as `<address>-<date>--<time>.png`. A folder full of screenshots then sorts and searches easily, and nothing has to be renamed by hand.

Example: a screenshot of `https://example.com/docs/page` taken on 8 Nov 2025 at 14:30:05 is saved as

```
example.com.docs.page-2025-11-08--14-30-05.png
```

## Shortcuts

| Shortcut | What happens |
|---|---|
| `Print Screen` | In a browser: saves the screenshot named after the page address. In any other window: asks you for a file name. |
| `Alt` + `Print Screen` | Always asks for a file name, and shows a preview of the screenshot. |

You can also click **Capture Screenshot (URL as filename)** in the app window.

## Good to know

- The page address is read from the browser's address bar with `Ctrl+L` and `Ctrl+C`, so the clipboard is used for a moment.
- Pick the save folder with **File > Change Save Folder**. The choice is remembered in a small settings file next to the app.
- If a file with the same name already exists, the time moves on by one second, so nothing is overwritten.
- It recognises Chrome, Edge, Firefox, Vivaldi and many other browsers.
- Hotkeys work best when the app runs as administrator. The status bar tells you when they may be limited.
- Windows only.

## Run it

```
pip install -r requirements.txt
python CapShot.py
```

Keep the window open (you can minimise it) while you work.

## Build an EXE

```
pyinstaller CapShot.spec
```

## Files

| File | What it is |
|---|---|
| `CapShot.py` | The app |
| `CapShot (Dec).py` | A second version of the script, kept for reference |
| `CapShot.spec`, `icon.ico`, `icon.png` | Build settings and icon |
| `requirements.txt` | Python packages |

Built with Python, Tkinter, pyautogui, pyperclip, PyGetWindow, keyboard and Pillow.
