import subprocess
import threading
from typing import List

from .models import BrowserTab

BROWSERS = ["Google Chrome", "Arc", "ChatGPT Atlas"]
SEP = "␟"


def fetch_tabs_from(browser: str) -> List[BrowserTab]:
    script = f'''
    tell application "System Events"
        if not (exists process "{browser}") then return ""
    end tell
    tell application "{browser}"
        set output to ""
        set wCount to count of windows
        repeat with w from 1 to wCount
            set tCount to count of tabs of window w
            repeat with t from 1 to tCount
                set tabTitle to title of tab t of window w
                set tabURL to URL of tab t of window w
                set output to output & (w as text) & "{SEP}" & (t as text) & "{SEP}" & tabTitle & "{SEP}" & tabURL & linefeed
            end repeat
        end repeat
        return output
    end tell
    '''
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
        out = r.stdout.strip()
        if not out:
            return []
        tabs = []
        for line in out.split("\n"):
            parts = line.split(SEP)
            if len(parts) >= 4:
                try:
                    wi, ti = int(parts[0].strip()), int(parts[1].strip())
                    title, url = parts[2], parts[3].strip()
                    if title or url:
                        tabs.append(BrowserTab(title, url, browser, wi, ti))
                except (ValueError, IndexError):
                    continue
        return tabs
    except Exception:
        return []


def fetch_all_tabs() -> List[BrowserTab]:
    results: List[BrowserTab] = []
    lock = threading.Lock()
    threads = []
    for b in BROWSERS:
        def worker(br=b):
            tabs = fetch_tabs_from(br)
            with lock:
                results.extend(tabs)
        t = threading.Thread(target=worker)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    return results


def activate_tab(tab: BrowserTab):
    if tab.browser == "Arc":
        script = f'''tell application "Arc"
    activate
    tell window {tab.window_index}
        tell tab {tab.tab_index}
            select
        end tell
    end tell
end tell'''
    else:
        script = f'''tell application "{tab.browser}"
    activate
    set active tab index of window {tab.window_index} to {tab.tab_index}
    set index of window {tab.window_index} to 1
end tell'''
    try:
        subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
    except Exception:
        pass


def close_tab(tab: BrowserTab):
    if tab.browser == "Arc":
        script = f'''tell application "Arc"
    tell window {tab.window_index}
        tell tab {tab.tab_index} to close
    end tell
end tell'''
    else:
        script = f'''tell application "{tab.browser}"
    close tab {tab.tab_index} of window {tab.window_index}
end tell'''
    try:
        subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
    except Exception:
        pass


def close_tabs(tabs: List[BrowserTab]):
    for tab in sorted(tabs, key=lambda t: (t.browser, t.window_index, t.tab_index), reverse=True):
        close_tab(tab)


def open_url_in_browser(url: str, browser: str):
    if browser == "Arc":
        script = f'''tell application "Arc"
    activate
    if (count of windows) > 0 then
        tell front window to make new tab with properties {{URL:"{url}"}}
    else
        make new window
        tell front window to make new tab with properties {{URL:"{url}"}}
    end if
end tell'''
    else:
        script = f'''tell application "{browser}"
    activate
    if (count of windows) > 0 then
        tell front window to make new tab with properties {{URL:"{url}"}}
    else
        make new window with properties {{}}
        set URL of active tab of front window to "{url}"
    end if
end tell'''
    try:
        subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
    except Exception:
        pass
