# Scroll Switch

**Alt+Tab with your mouse.** Hold the **right mouse button** and **scroll the wheel** to cycle through your open windows — release to switch.

> Windows only.

<img width="800" height="464" alt="scroll switch" src="https://github.com/user-attachments/assets/7a6dfe04-6fb2-4c3d-a9ed-459f16246327" />


## How it works

Scroll Switch installs a low-level Windows mouse hook. While you hold the right button, wheel movements are translated into `Alt+Tab` / `Alt+Shift+Tab`, so the normal window-switcher overlay appears and steps through your windows. Releasing the right button confirms the selection. If you press and release the right button **without** scrolling, you get your normal right-click menu as usual.

## Gestures

| Gesture | Action |
|---|---|
| Right hold + scroll | Navigate through windows |
| Right release (after scrolling) | Confirm & switch to the selected window |
| Right click (no scroll) | Normal right-click menu |
| Left / middle click | Cancel the switcher |
| Tray icon | Pause / Resume, or Quit |

A **system-tray icon** lets you pause the tool or quit at any time. The app runs quietly in the background.

## Download & run (no Python needed)

1. Go to the [**Releases**](../../releases) page and download `ScrollSwitch.exe`.
2. Double-click it. It runs in the background and a tray icon appears (with a brief "Scroll Switch is running" notification).
3. To pause or stop it, right-click the tray icon → **Pause** or **Quit**.

> **Windows SmartScreen warning:** because the app is unsigned and installs a mouse hook, Windows may show a blue *"Windows protected your PC"* screen, and some antivirus tools may flag it. This is expected for this type of utility. To run it anyway, click **More info → Run anyway**. The full source is in this repo if you'd like to review or build it yourself.

## Run from source

```bash
python scroll_switch.py
```

## Build the executable yourself

```bash
pip install pyinstaller
pyinstaller --onefile --name ScrollSwitch scroll_switch.py
```

The standalone executable will be created at `dist/ScrollSwitch.exe`.

## License

[MIT](LICENSE) © 2026 Abdullatif Alshahrani
