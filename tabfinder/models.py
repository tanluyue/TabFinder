from dataclasses import dataclass
from typing import List, Optional
from urllib.parse import urlparse


@dataclass
class BrowserTab:
    title: str
    url: str
    browser: str
    window_index: int
    tab_index: int

    @property
    def domain(self) -> str:
        try:
            host = urlparse(self.url).hostname or self.url
            return host.removeprefix("www.")
        except Exception:
            return self.url


@dataclass
class SearchItem:
    """Unified item shown in the search results list."""
    title: str
    url: str
    domain: str
    browser: str
    logged_in: bool
    is_login_page: bool
    is_open: bool
    is_recommended: bool
    tab: Optional[BrowserTab] = None
    tab_count: int = 1


@dataclass
class DomainGroup:
    """A group of open tabs sharing the same domain."""
    domain: str
    tabs: List[BrowserTab]
    logged_in: bool
