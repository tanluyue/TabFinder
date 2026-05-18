from typing import List

from .models import BrowserTab, SearchItem, DomainGroup
from .detection import is_login_page


def priority(item: SearchItem) -> int:
    """Lower number = higher priority.
    1: open + logged in
    2: not open + logged in (from history/memory)
    3: open + login page
    4: not open + not logged in
    """
    if item.is_open and item.logged_in:
        return 1
    if not item.is_open and item.logged_in:
        return 2
    if item.is_open and not item.logged_in:
        return 3
    return 4


def relevance(item: SearchItem, query: str) -> int:
    """Lower = more relevant. Domain-prefix >> domain-contains >> title >> URL."""
    q = query.lower()
    d = item.domain.lower()
    if d.startswith(q):
        return 0
    if q in d:
        return 1
    if q in item.title.lower():
        return 2
    return 3


def _session_items_for_query(query: str, open_pairs: set, sessions: dict) -> List[SearchItem]:
    if not query:
        return []
    q = query.lower()
    results = []
    seen = set()
    for rec in sessions.values():
        d = rec.get("domain", "")
        browser = rec.get("browser", "")
        title = rec.get("title", "")
        url = rec.get("url", "")
        logged_in = rec.get("logged_in", False)
        pair = f"{d}|{browser}"
        if pair in seen or pair in open_pairs:
            continue
        if q in d.lower() or q in title.lower() or q in url.lower() or q in browser.lower():
            seen.add(pair)
            results.append(SearchItem(
                title=title, url=url, domain=d, browser=browser,
                logged_in=logged_in,
                is_login_page=not logged_in,
                is_open=False,
                is_recommended=True,
            ))
    return results


def build_search_items(tabs: List[BrowserTab], query: str, sessions: dict) -> List[SearchItem]:
    q = query.strip().lower()

    open_pairs: set = set()
    all_candidates: List[SearchItem] = []

    for tab in tabs:
        open_pairs.add(f"{tab.domain}|{tab.browser}")
        login = is_login_page(tab)
        item = SearchItem(
            title=tab.title, url=tab.url, domain=tab.domain,
            browser=tab.browser, logged_in=not login, is_login_page=login,
            is_open=True, is_recommended=False, tab=tab,
        )
        if q:
            if not (q in tab.title.lower() or q in tab.url.lower()
                    or q in tab.domain.lower() or q in tab.browser.lower()):
                continue
        all_candidates.append(item)

    if q:
        all_candidates.extend(_session_items_for_query(q, open_pairs, sessions))

    best_per_domain: dict[str, SearchItem] = {}
    domain_tab_count: dict[str, int] = {}
    for item in all_candidates:
        d = item.domain
        if item.is_open:
            domain_tab_count[d] = domain_tab_count.get(d, 0) + 1
        new_score = (priority(item), relevance(item, query) if q else 0)
        if d in best_per_domain:
            old = best_per_domain[d]
            old_score = (priority(old), relevance(old, query) if q else 0)
            if new_score < old_score:
                best_per_domain[d] = item
        else:
            best_per_domain[d] = item

    for d, item in best_per_domain.items():
        item.tab_count = domain_tab_count.get(d, 0)

    result = list(best_per_domain.values())
    result.sort(key=lambda x: (priority(x), relevance(x, query) if q else 0, x.domain))
    return result


def build_domain_groups(tabs: List[BrowserTab]) -> List[DomainGroup]:
    """Group open tabs by domain for the home view."""
    groups: dict[str, list[BrowserTab]] = {}
    for tab in tabs:
        d = tab.domain
        if d not in groups:
            groups[d] = []
        groups[d].append(tab)

    result = []
    for domain, tab_list in groups.items():
        logged_in = any(not is_login_page(t) for t in tab_list)
        result.append(DomainGroup(domain=domain, tabs=tab_list, logged_in=logged_in))
    result.sort(key=lambda g: (-len(g.tabs), 0 if g.logged_in else 1, g.domain))
    return result
