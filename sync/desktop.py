"""Family School Hub as a desktop app: one program that does four jobs.

(no option)   show the dashboard in its own window, starting the background part if it isn't running
--serve       the background part, started when this person signs in to the computer
--update      one update, started by the background part
--check       try each part of this copy and say what works, for whoever builds or supports it
--stop        close the window and the background part, before the Windows installer replaces or removes the app
"""

import json
import os
import sys
import time

import appdir

if appdir.PACKAGED:  # before Playwright is loaded: use the browser that came with the app
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(appdir.ROOT / "vendor" / "browser")

MESSAGE = """<body style="font: 17px system-ui; margin: 15vh auto; max-width: 30em; padding: 0 1.5em; line-height: 1.5">
<h1 style="font-size: 1.4em">{title}</h1><p>{text}</p></body>"""
MOVE = (
    "Move the app first",
    "Drag Family School Hub into your Applications folder, then open it from there. "
    "It needs a permanent place so it can keep your dashboard up to date.",
)
STARTING = ("Starting…", "The first time can take a minute or two.")
STUCK = ("Family School Hub didn’t start", "Restart the computer, then open the app again.")


def temporary() -> bool:
    """Opened from the disk image, or from a hidden copy macOS makes of a downloaded app. Neither will be there tomorrow."""
    return sys.executable.startswith("/Volumes/") or "/AppTranslocation/" in sys.executable


def ready() -> bool:
    """Make sure this copy's background part is running, replacing an older or moved copy."""
    import app
    import autostart

    if app.running(appdir.VERSION) and autostart.current():
        return True
    appdir.prepare()
    if appdir.WINDOWS:
        app.stop_old()
    try:
        autostart.start()
    except SystemExit:
        return False
    for _ in range(360):  # the first start is slow, while the computer checks a new app
        if app.running(appdir.VERSION):
            return True
        time.sleep(0.5)
    return False


def quit_all(window) -> None:
    """Close the window and stop scheduled updates, until the app is opened again or the computer restarts."""
    import app

    app.stop_old()
    window.destroy()


def already_open() -> bool:
    """On Windows, bring the open window to the front instead of making a second one. A Mac does this by itself."""
    import ctypes

    kernel, user = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    already_open.mark = kernel.CreateMutexW(
        None, False, "Local\\FamilySchoolHubWindow"
    )  # Windows drops it when this program ends
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    window = user.FindWindowW(None, "Family School Hub")
    if window:
        user.ShowWindow(window, 9)  # SW_RESTORE
        user.SetForegroundWindow(window)
    return True


def close_window() -> None:
    """Ask the open window to close, and wait a little, so its files can be replaced."""
    import ctypes

    user = ctypes.windll.user32
    for _ in range(20):
        window = user.FindWindowW(None, "Family School Hub")
        if not window:
            return
        user.PostMessageW(window, 0x0010, 0, 0)  # WM_CLOSE
        time.sleep(0.5)


def has_edge_view() -> bool:
    """Whether Windows has the part of Edge that shows the page. Windows 11 always does, and nearly every Windows 10."""
    import winreg

    path = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, start in (
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\"),
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\"),
        (winreg.HKEY_CURRENT_USER, "Software\\"),
    ):
        try:
            with winreg.OpenKey(root, start + path) as key:
                if winreg.QueryValueEx(key, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


def show() -> None:
    if appdir.WINDOWS:
        if already_open():
            return
        if not has_edge_view():  # the page works in any browser too
            import webbrowser

            import app

            ready()
            webbrowser.open(app.ADDRESS)
            return
    import webview
    from webview.menu import Menu, MenuAction

    import app

    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    page = lambda title, text: MESSAGE.format(title=title, text=text)
    window = webview.create_window(
        "Family School Hub",
        html=page(*(MOVE if temporary() else STARTING)),
        width=1200,
        height=860,
        min_size=(375, 600),
        text_select=True,
    )

    def load() -> None:
        """Runs beside the window, so it appears at once."""
        if not temporary():
            if ready():
                window.load_url(app.ADDRESS)
            else:
                window.load_html(page(*STUCK))

    menu = [Menu("Updates", [MenuAction("Quit and Stop Updates", lambda: quit_all(window))])]
    webview.start(load, menu=menu, private_mode=False, storage_path=str(appdir.HOME / "window"))


def check() -> int:
    """Uses no family data and changes nothing."""
    from playwright.sync_api import sync_playwright

    from llm import builtin, runner
    from sources import skyward

    def ai():
        with builtin.Engine() as engine:
            answer = runner._ask_sort(
                runner.Ai(engine.key, "", {}, engine.url, 0, ("builtin",), True),
                "Picture day",
                "1: Picture day is Friday.",
            )
            return answer["private"] is False

    def browser():
        with sync_playwright() as p:
            if not appdir.WINDOWS:  # Windows always has Edge
                p.chromium.launch().close()  # the one that came with the app, not the computer's own
            skyward._browser(p).close()
        return True

    results = {}
    for name, part in {"page": (appdir.ROOT / "web" / "index.html").is_file, "ai": ai, "browser": browser}.items():
        try:
            results[name] = part()
        except Exception as problem:
            results[name] = f"{type(problem).__name__}: {str(problem)[:300]}"
    text = json.dumps({"version": appdir.VERSION, **results})
    if sys.stdout is None:  # a Windows app has nowhere to print
        appdir.prepare()
        (appdir.HOME / "check.json").write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0 if all(r is True for r in results.values()) else 1


def main() -> int:
    if "--update" in sys.argv:
        sys.argv.remove("--update")
        import main as update

        return update.main() or 0
    if "--check" in sys.argv:
        return check()
    if "--stop" in sys.argv:
        import app

        if appdir.WINDOWS:
            close_window()
        app.stop_old()
    elif "--serve" in sys.argv:
        import app

        app.serve()
    else:
        show()
    return 0


if __name__ == "__main__":
    sys.exit(main())
