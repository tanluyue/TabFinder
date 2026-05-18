import os
import shutil
import sqlite3
import tempfile
import threading
from typing import List
from urllib.parse import urlparse

from .models import BrowserTab
from .detection import is_login_page

HISTORY_DB_PATHS = {
    "Google Chrome": "~/Library/Application Support/Google/Chrome/Default/History",
    "Arc": "~/Library/Application Support/Arc/User Data/Default/History",
    "ChatGPT Atlas": "~/Library/Application Support/Waxiang/Default/History",
}


def _read_history_db(browser: str, limit: int = 2000) -> List[dict]:
    db_path = os.path.expanduser(HISTORY_DB_PATHS.get(browser, ""))
    if not os.path.exists(db_path):
        return []

    tmp = tempfile.mktemp(suffix=".db")
    try:
        shutil.copy2(db_path, tmp)
        conn = sqlite3.connect(tmp, timeout=3)
        cursor = conn.execute(
            "SELECT url, title, last_visit_time FROM urls "
            "ORDER BY last_visit_time DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        conn.close()

        seen_domains: dict = {}
        for url, title, ts in rows:
            try:
                host = urlparse(url).hostname
                if not host or len(host) < 3:
                    continue
                domain = host.removeprefix("www.")
            except Exception:
                continue

            pair = f"{domain}|{browser}"
            tab_like = BrowserTab(title=title or "", url=url, browser=browser,
                                  window_index=0, tab_index=0)
            login = is_login_page(tab_like)
            logged_in = not login

            if pair in seen_domains:
                if logged_in and not seen_domains[pair]["logged_in"]:
                    seen_domains[pair] = {
                        "domain": domain, "browser": browser,
                        "title": title or "", "url": url,
                        "logged_in": True,
                    }
                continue

            seen_domains[pair] = {
                "domain": domain, "browser": browser,
                "title": title or "", "url": url,
                "logged_in": logged_in,
            }

        return list(seen_domains.values())
    except Exception:
        return []
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass


def read_all_browser_history() -> List[dict]:
    results: List[dict] = []
    lock = threading.Lock()
    threads = []
    for browser in HISTORY_DB_PATHS:
        def worker(b=browser):
            recs = _read_history_db(b)
            with lock:
                results.extend(recs)
        t = threading.Thread(target=worker)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    return results
