# CLAUDE.md

## Project Overview

TabFinder is a macOS menu-bar app that searches and manages browser tabs across Chrome, Arc, and ChatGPT Atlas. Activated via ⌥Tab global hotkey.

## Tech Stack

- Python 3.10+ with PyObjC for native macOS UI
- AppleScript (via `osascript`) for browser tab access
- SQLite for reading browser history databases
- No web frameworks — pure native Cocoa (NSPanel, NSTableView, NSTextField)

## Running

```bash
python -m tabfinder
```

Kill existing instances first:
```bash
pgrep -f "python.*tabfinder" | xargs kill 2>/dev/null; sleep 1; python -m tabfinder &
```

## Architecture

- `models.py` — dataclasses: BrowserTab, SearchItem, DomainGroup
- `detection.py` — login-page heuristic (keyword matching on title/URL)
- `history.py` — copies browser History SQLite DB to temp file, reads recent URLs
- `sessions.py` — persists login state to `~/.tabfinder_sessions.json`
- `tabs.py` — AppleScript to list/activate/close/open tabs; Arc has different syntax
- `search.py` — priority + relevance scoring, domain grouping for home view
- `ui.py` — all Cocoa UI: search panel, table delegate, card rendering, hotkey via CGEventTap

## Key Behaviors

- Home view (no query): domain-grouped cards, sorted by tab count descending
- Search view (with query): flat list, best result highlighted with "最佳" tag
- Login detection uses title/URL keyword heuristics, not page content
- Session memory merges open-tab state with browser history
- Tab close uses reverse index order to avoid shifting

## Dependencies

Only two PyObjC packages: `pyobjc-framework-Cocoa` and `pyobjc-framework-Quartz`.
