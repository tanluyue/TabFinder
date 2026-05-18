import threading
from typing import List

import objc
import AppKit
import Quartz
from Foundation import NSObject, NSMakeRect, NSMutableAttributedString
from AppKit import (
    NSApplication, NSStatusBar, NSVariableStatusItemLength,
    NSImage, NSPanel, NSTextField, NSScrollView, NSTableView,
    NSTableColumn, NSView, NSButton,
    NSFont, NSColor, NSBezierPath,
    NSEvent,
    NSFloatingWindowLevel, NSWindowStyleMaskTitled,
    NSWindowStyleMaskFullSizeContentView,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSBackingStoreBuffered,
    NSApplicationActivationPolicyAccessory,
)

from .models import BrowserTab, SearchItem, DomainGroup
from .sessions import load_sessions, update_sessions
from .tabs import fetch_all_tabs, activate_tab, close_tab, close_tabs, open_url_in_browser
from .search import priority, build_search_items, build_domain_groups


class ColorDotView(NSView):
    _color = None

    def initWithColor_(self, color):
        self = objc.super(ColorDotView, self).initWithFrame_(NSMakeRect(0, 0, 10, 10))
        if self is None:
            return None
        self._color = color
        return self

    def drawRect_(self, rect):
        if self._color:
            self._color.setFill()
            NSBezierPath.bezierPathWithOvalInRect_(self.bounds()).fill()


class SearchFieldDelegate(NSObject):
    _on_change = None
    _on_key = None

    def initWithOnChange_onKey_(self, on_change, on_key):
        self = objc.super(SearchFieldDelegate, self).init()
        if self is None:
            return None
        self._on_change = on_change
        self._on_key = on_key
        return self

    def controlTextDidChange_(self, notification):
        if self._on_change:
            self._on_change(notification.object().stringValue())

    def control_textView_doCommandBySelector_(self, control, tv, sel):
        if self._on_key:
            return self._on_key(str(sel))
        return False


class TabTableDelegate(NSObject):
    _items: List[SearchItem] = []
    _groups: List[DomainGroup] = []
    _selected = 0
    _on_select = None
    _on_tab_select = None
    _on_tab_close = None
    _on_group_close = None
    _table_view = None
    _has_query = False

    TAB_ROW_H = 24
    CARD_HEADER_H = 32
    CARD_PAD = 12

    def initWithOnSelect_onTabSelect_(self, on_select, on_tab_select):
        self = objc.super(TabTableDelegate, self).init()
        if self is None:
            return None
        self._on_select = on_select
        self._on_tab_select = on_tab_select
        self._on_tab_close = None
        self._on_group_close = None
        self._items = []
        self._groups = []
        self._selected = 0
        self._has_query = False
        return self

    def _do_reload(self, table_view):
        self._table_view = table_view
        table_view.reloadData()
        n = len(self._groups) if not self._has_query else len(self._items)
        if n > 0:
            self._selected = 0
            table_view.selectRowIndexes_byExtendingSelection_(
                AppKit.NSIndexSet.indexSetWithIndex_(0), False
            )

    def set_items(self, items, table_view, has_query=False):
        self._items = items
        self._groups = []
        self._has_query = has_query
        self._do_reload(table_view)

    def set_groups(self, groups, table_view):
        self._groups = groups
        self._items = []
        self._has_query = False
        self._do_reload(table_view)

    def set_selected(self, idx):
        n = len(self._groups) if not self._has_query else len(self._items)
        if 0 <= idx < n:
            self._selected = idx
            if self._table_view:
                self._table_view.selectRowIndexes_byExtendingSelection_(
                    AppKit.NSIndexSet.indexSetWithIndex_(idx), False
                )
                self._table_view.scrollRowToVisible_(idx)

    def row_count(self):
        return len(self._groups) if not self._has_query else len(self._items)

    def numberOfRowsInTableView_(self, tv):
        return self.row_count()

    def _card_height(self, group):
        return self.CARD_HEADER_H + self.TAB_ROW_H * len(group.tabs) + self.CARD_PAD

    def tableView_heightOfRow_(self, tv, row):
        if not self._has_query and row < len(self._groups):
            return float(self._card_height(self._groups[row]))
        if self._has_query and row == 0 and len(self._items) > 0:
            return 64.0
        return 44.0

    # ---- Card rendering (home mode) ----

    def _render_card(self, group, rh, row):
        pw = 640
        cell = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, pw, rh))

        bg = NSView.alloc().initWithFrame_(NSMakeRect(10, 4, pw - 20, rh - 8))
        bg.setWantsLayer_(True)
        bg.layer().setBackgroundColor_(
            NSColor.controlBackgroundColor().CGColor()
        )
        bg.layer().setCornerRadius_(10.0)
        bg.layer().setBorderWidth_(0.5)
        bg.layer().setBorderColor_(NSColor.separatorColor().CGColor())
        cell.addSubview_(bg)

        if group.logged_in:
            status_text = "已登录"
            status_color = NSColor.systemGreenColor()
        else:
            status_text = "需登录"
            status_color = NSColor.systemOrangeColor()

        domain_text = group.domain
        tag_text = f"  {status_text}"
        attr = NSMutableAttributedString.alloc().initWithString_(domain_text + tag_text)
        attr.addAttribute_value_range_("NSFont",
            NSFont.systemFontOfSize_weight_(13, 0.4), (0, len(domain_text)))
        attr.addAttribute_value_range_("NSColor",
            NSColor.labelColor(), (0, len(domain_text)))
        attr.addAttribute_value_range_("NSFont",
            NSFont.systemFontOfSize_weight_(10, 0.5),
            (len(domain_text), len(tag_text)))
        attr.addAttribute_value_range_("NSColor", status_color,
            (len(domain_text), len(tag_text)))

        header = NSTextField.labelWithString_("")
        header.setAttributedStringValue_(attr)
        header.setLineBreakMode_(5)
        header.setFrame_(NSMakeRect(24, rh - self.CARD_HEADER_H, pw - 180, 20))
        cell.addSubview_(header)

        close_all_btn = NSButton.alloc().initWithFrame_(
            NSMakeRect(pw - 100, rh - self.CARD_HEADER_H - 2, 60, 20)
        )
        close_all_btn.setBezelStyle_(15)
        close_all_btn.setBordered_(False)
        close_all_btn.setTitle_("全部关闭")
        close_all_btn.setFont_(NSFont.systemFontOfSize_(10))
        close_all_btn.setContentTintColor_(NSColor.systemRedColor())
        close_all_btn.setTarget_(self)
        close_all_btn.setAction_(b"closeAllClicked:")
        close_all_btn.setTag_(row)
        cell.addSubview_(close_all_btn)

        count_label = NSTextField.labelWithString_(f"{len(group.tabs)} 个页面")
        count_label.setFont_(NSFont.systemFontOfSize_(10))
        count_label.setTextColor_(NSColor.tertiaryLabelColor())
        count_label.setAlignment_(2)
        count_label.setFrame_(NSMakeRect(pw - 170, rh - self.CARD_HEADER_H, 60, 16))
        cell.addSubview_(count_label)

        for i, tab in enumerate(group.tabs):
            y = rh - self.CARD_HEADER_H - self.TAB_ROW_H * (i + 1)
            title = tab.title or "(无标题)"
            lbl = NSTextField.labelWithString_(f"  {title}")
            lbl.setFont_(NSFont.systemFontOfSize_(12))
            lbl.setTextColor_(NSColor.secondaryLabelColor())
            lbl.setLineBreakMode_(5)
            lbl.setFrame_(NSMakeRect(24, y, pw - 90, self.TAB_ROW_H - 2))
            cell.addSubview_(lbl)

            close_btn = NSButton.alloc().initWithFrame_(
                NSMakeRect(pw - 52, y, 24, self.TAB_ROW_H - 2)
            )
            close_btn.setBezelStyle_(15)
            close_btn.setBordered_(False)
            close_btn.setTitle_("×")
            close_btn.setFont_(NSFont.systemFontOfSize_(14))
            close_btn.setContentTintColor_(NSColor.tertiaryLabelColor())
            close_btn.setTarget_(self)
            close_btn.setAction_(b"closeTabClicked:")
            close_btn.setTag_(row * 1000 + i)
            cell.addSubview_(close_btn)

        return cell

    @objc.IBAction
    def closeTabClicked_(self, sender):
        tag = sender.tag()
        row = tag // 1000
        tab_idx = tag % 1000
        if row < len(self._groups):
            group = self._groups[row]
            if tab_idx < len(group.tabs) and self._on_tab_close:
                self._on_tab_close(group.tabs[tab_idx])

    @objc.IBAction
    def closeAllClicked_(self, sender):
        row = sender.tag()
        if row < len(self._groups) and self._on_group_close:
            self._on_group_close(self._groups[row])

    # ---- Search item rendering ----

    def _render_search_item(self, item, is_best):
        rh = 64 if is_best else 44
        cell = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 640, rh))

        if is_best:
            bg = NSView.alloc().initWithFrame_(NSMakeRect(8, 2, 624, rh - 4))
            bg.setWantsLayer_(True)
            bg.layer().setBackgroundColor_(
                NSColor.controlAccentColor().colorWithAlphaComponent_(0.08).CGColor()
            )
            bg.layer().setCornerRadius_(8.0)
            cell.addSubview_(bg)

        p = priority(item)
        if p <= 2:
            dot_color = NSColor.systemGreenColor()
            status_text = "已登录"
            status_color = NSColor.systemGreenColor()
        elif p == 3:
            dot_color = NSColor.systemOrangeColor()
            status_text = "需登录"
            status_color = NSColor.systemOrangeColor()
        else:
            dot_color = NSColor.systemGrayColor()
            status_text = "未登录"
            status_color = NSColor.systemGrayColor()

        title_color = NSColor.labelColor() if p <= 2 else NSColor.secondaryLabelColor()
        title_text = item.title or "(无标题)"
        tag_text = f"  {status_text}"

        if is_best:
            dot = ColorDotView.alloc().initWithColor_(dot_color)
            dot.setFrame_(NSMakeRect(20, rh - 24, 10, 10))
            cell.addSubview_(dot)

            attr = NSMutableAttributedString.alloc().initWithString_(title_text + tag_text)
            attr.addAttribute_value_range_("NSFont",
                NSFont.systemFontOfSize_weight_(15, 0.3), (0, len(title_text)))
            attr.addAttribute_value_range_("NSColor", title_color, (0, len(title_text)))
            attr.addAttribute_value_range_("NSFont",
                NSFont.systemFontOfSize_weight_(11, 0.5),
                (len(title_text), len(tag_text)))
            attr.addAttribute_value_range_("NSColor", status_color,
                (len(title_text), len(tag_text)))
            title_label = NSTextField.labelWithString_("")
            title_label.setAttributedStringValue_(attr)
            title_label.setLineBreakMode_(5)
            title_label.setFrame_(NSMakeRect(40, rh - 28, 560, 20))
            cell.addSubview_(title_label)

            domain_label = NSTextField.labelWithString_(item.domain)
            domain_label.setFont_(NSFont.systemFontOfSize_(12))
            domain_label.setTextColor_(NSColor.secondaryLabelColor())
            domain_label.setLineBreakMode_(5)
            domain_label.setFrame_(NSMakeRect(40, rh - 48, 400, 16))
            cell.addSubview_(domain_label)

            best_tag = NSTextField.labelWithString_("最佳")
            best_tag.setFont_(NSFont.systemFontOfSize_weight_(9, 0.5))
            best_tag.setTextColor_(NSColor.controlAccentColor())
            best_tag.setAlignment_(2)
            best_tag.setFrame_(NSMakeRect(580, rh - 48, 30, 14))
            cell.addSubview_(best_tag)
            return cell

        dot = ColorDotView.alloc().initWithColor_(dot_color)
        dot.setFrame_(NSMakeRect(20, 17, 8, 8))
        cell.addSubview_(dot)

        attr = NSMutableAttributedString.alloc().initWithString_(title_text + tag_text)
        attr.addAttribute_value_range_("NSFont",
            NSFont.systemFontOfSize_(13), (0, len(title_text)))
        attr.addAttribute_value_range_("NSColor", title_color, (0, len(title_text)))
        attr.addAttribute_value_range_("NSFont",
            NSFont.systemFontOfSize_weight_(10, 0.5),
            (len(title_text), len(tag_text)))
        attr.addAttribute_value_range_("NSColor", status_color,
            (len(title_text), len(tag_text)))
        title_label = NSTextField.labelWithString_("")
        title_label.setAttributedStringValue_(attr)
        title_label.setLineBreakMode_(5)
        title_label.setFrame_(NSMakeRect(38, 24, 580, 18))
        cell.addSubview_(title_label)

        domain_label = NSTextField.labelWithString_(item.domain)
        domain_label.setFont_(NSFont.systemFontOfSize_(11))
        domain_label.setTextColor_(NSColor.secondaryLabelColor())
        domain_label.setLineBreakMode_(5)
        domain_label.setFrame_(NSMakeRect(38, 5, 580, 16))
        cell.addSubview_(domain_label)
        return cell

    # ---- Delegate methods ----

    def tableView_viewForTableColumn_row_(self, tv, column, row):
        if not self._has_query:
            if row >= len(self._groups):
                return None
            group = self._groups[row]
            return self._render_card(group, self._card_height(group), row)
        else:
            if row >= len(self._items):
                return None
            return self._render_search_item(self._items[row], is_best=(row == 0))

    def tableView_shouldSelectRow_(self, tv, row):
        return True

    def tableViewSelectionDidChange_(self, notification):
        row = notification.object().selectedRow()
        if row >= 0:
            self._selected = row

    def tableView_rowActionsForRow_edge_(self, tv, row, edge):
        return []

    def tab_at_click(self, table_view, click_point):
        row = table_view.rowAtPoint_(click_point)
        if row < 0 or self._has_query or row >= len(self._groups):
            return None
        group = self._groups[row]
        row_rect = table_view.rectOfRow_(row)
        local_y = click_point.y - row_rect.origin.y
        rh = self._card_height(group)
        from_top = rh - local_y
        if from_top < self.CARD_HEADER_H:
            return group.tabs[0] if group.tabs else None
        tab_idx = int((from_top - self.CARD_HEADER_H) / self.TAB_ROW_H)
        if 0 <= tab_idx < len(group.tabs):
            return group.tabs[tab_idx]
        return group.tabs[-1] if group.tabs else None


class SearchPanel(NSPanel):
    def initWithContentRect_styleMask_backing_defer_(self, rect, style, backing, flag):
        self = objc.super(SearchPanel, self).initWithContentRect_styleMask_backing_defer_(
            rect,
            NSWindowStyleMaskTitled | NSWindowStyleMaskFullSizeContentView,
            NSBackingStoreBuffered,
            False,
        )
        if self is None:
            return None
        self.setFloatingPanel_(True)
        self.setLevel_(NSFloatingWindowLevel)
        self.setTitleVisibility_(1)
        self.setTitlebarAppearsTransparent_(True)
        self.setMovableByWindowBackground_(True)
        self.setBackgroundColor_(NSColor.windowBackgroundColor())
        self.setOpaque_(False)
        self.setHasShadow_(True)
        self.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        self.setAnimationBehavior_(3)
        cv = self.contentView()
        cv.setWantsLayer_(True)
        cv.layer().setCornerRadius_(12.0)
        cv.layer().setMasksToBounds_(True)
        return self

    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


class AppDelegate(NSObject):
    _status_item = None
    _panel = None
    _search_field = None
    _search_delegate = None
    _table_view = None
    _table_delegate = None
    _scroll_view = None
    _empty_label = None
    _click_monitor = None
    _event_tap = None
    _all_tabs: List[BrowserTab] = []
    _search_items: List[SearchItem] = []
    _sessions: dict = {}

    def applicationDidFinishLaunching_(self, notification):
        self._sessions = load_sessions()
        self._setup_status_item()
        self._setup_panel()
        self._setup_hotkey()

    def _setup_status_item(self):
        self._status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(
            NSVariableStatusItemLength
        )
        button = self._status_item.button()
        button.setImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_(
            "magnifyingglass", "TabFinder"
        ))
        button.setAction_(b"statusItemClicked:")
        button.setTarget_(self)

    @objc.IBAction
    def statusItemClicked_(self, sender):
        self._toggle_panel()

    def _setup_panel(self):
        screen = AppKit.NSScreen.mainScreen()
        pw, ph = 640, 500
        if screen:
            sf = screen.visibleFrame()
            x = sf.origin.x + (sf.size.width - pw) / 2
            y = sf.origin.y + (sf.size.height - ph) / 2 + sf.size.height * 0.12
        else:
            x, y = 400, 300

        self._panel = SearchPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(x, y, pw, ph), 0, 0, False
        )
        content = self._panel.contentView()

        icon = NSTextField.labelWithString_("🔍")
        icon.setFont_(NSFont.systemFontOfSize_(16))
        icon.setFrame_(NSMakeRect(14, ph - 50, 24, 28))
        content.addSubview_(icon)

        self._search_field = NSTextField.alloc().initWithFrame_(
            NSMakeRect(40, ph - 50, pw - 56, 28)
        )
        self._search_field.setFont_(NSFont.systemFontOfSize_weight_(20, -0.5))
        self._search_field.setBordered_(False)
        self._search_field.setDrawsBackground_(False)
        self._search_field.setFocusRingType_(1)
        self._search_field.setPlaceholderString_("输入域名、标题或关键词")
        self._search_field.cell().setLineBreakMode_(5)
        self._search_delegate = SearchFieldDelegate.alloc().initWithOnChange_onKey_(
            self._on_query_change, self._on_key_command
        )
        self._search_field.setDelegate_(self._search_delegate)
        content.addSubview_(self._search_field)

        div = NSView.alloc().initWithFrame_(NSMakeRect(0, ph - 58, pw, 1))
        div.setWantsLayer_(True)
        div.layer().setBackgroundColor_(NSColor.separatorColor().CGColor())
        content.addSubview_(div)

        list_h = ph - 66
        self._empty_label = NSTextField.labelWithString_("输入关键词搜索所有浏览器标签页")
        self._empty_label.setFont_(NSFont.systemFontOfSize_(14))
        self._empty_label.setTextColor_(NSColor.secondaryLabelColor())
        self._empty_label.setAlignment_(1)
        self._empty_label.setFrame_(NSMakeRect(0, list_h // 2 - 10, pw, 20))
        content.addSubview_(self._empty_label)

        self._table_delegate = TabTableDelegate.alloc().initWithOnSelect_onTabSelect_(
            self._on_item_select, self._on_tab_select
        )
        self._table_delegate._on_tab_close = self._on_tab_close
        self._table_delegate._on_group_close = self._on_group_close

        col = NSTableColumn.alloc().initWithIdentifier_("col")
        col.setWidth_(pw - 2)

        self._table_view = NSTableView.alloc().initWithFrame_(NSMakeRect(0, 0, pw, list_h))
        self._table_view.addTableColumn_(col)
        self._table_view.setHeaderView_(None)
        self._table_view.setRowSizeStyle_(1)
        self._table_view.setSelectionHighlightStyle_(0)
        self._table_view.setBackgroundColor_(NSColor.clearColor())
        self._table_view.setIntercellSpacing_((0, 0))
        self._table_view.setDataSource_(self._table_delegate)
        self._table_view.setDelegate_(self._table_delegate)
        self._table_view.setTarget_(self)
        self._table_view.setAction_(b"tableClicked:")

        self._scroll_view = NSScrollView.alloc().initWithFrame_(
            NSMakeRect(0, 0, pw, list_h)
        )
        self._scroll_view.setDocumentView_(self._table_view)
        self._scroll_view.setHasVerticalScroller_(True)
        self._scroll_view.setDrawsBackground_(False)
        self._scroll_view.setHidden_(True)
        content.addSubview_(self._scroll_view)

    def _setup_hotkey(self):
        HOTKEY_KEYCODE = 48

        def callback(_proxy, _type, event, _refcon):
            if _type in (Quartz.kCGEventTapDisabledByTimeout, Quartz.kCGEventTapDisabledByUserInput):
                if self._event_tap:
                    Quartz.CGEventTapEnable(self._event_tap, True)
                return event
            if _type == Quartz.kCGEventKeyDown:
                keycode = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
                flags = Quartz.CGEventGetFlags(event)
                if (keycode == HOTKEY_KEYCODE
                        and (flags & Quartz.kCGEventFlagMaskAlternate)
                        and not (flags & (Quartz.kCGEventFlagMaskCommand
                                          | Quartz.kCGEventFlagMaskControl
                                          | Quartz.kCGEventFlagMaskShift))):
                    self.performSelectorOnMainThread_withObject_waitUntilDone_(
                        b"hotkeyPressed:", None, False
                    )
                    return None
            return event

        tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionDefault,
            (Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
             | Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged)),
            callback,
            None,
        )
        if tap is None:
            print("⚠️  无法注册全局热键 ⌥Tab。请授权辅助功能后重启。")
            return

        self._event_tap = tap
        source = Quartz.CFMachPortCreateRunLoopSource(None, tap, 0)
        Quartz.CFRunLoopAddSource(Quartz.CFRunLoopGetMain(), source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(tap, True)
        print("✅ 全局热键 ⌥Tab 已注册")

    @objc.typedSelector(b"v@:@")
    def hotkeyPressed_(self, sender):
        self._toggle_panel()

    def _toggle_panel(self):
        if self._panel.isVisible():
            self._hide_panel()
        else:
            self._show_panel()

    def _show_panel(self):
        self._search_field.setStringValue_("")
        self._all_tabs = []
        self._search_items = []
        self._empty_label.setStringValue_("加载中...")
        self._empty_label.setHidden_(False)
        self._scroll_view.setHidden_(True)

        self._panel.makeKeyAndOrderFront_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        self._panel.makeFirstResponder_(self._search_field)

        self._click_monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            AppKit.NSEventMaskLeftMouseDown | AppKit.NSEventMaskRightMouseDown,
            self._on_global_click,
        )
        threading.Thread(target=self._load_tabs, daemon=True).start()

    def _hide_panel(self):
        self._panel.orderOut_(None)
        if self._click_monitor:
            NSEvent.removeMonitor_(self._click_monitor)
            self._click_monitor = None

    def _load_tabs(self):
        tabs = fetch_all_tabs()
        sessions = update_sessions(tabs)
        payload = {"tabs": tabs, "sessions": sessions}
        self.performSelectorOnMainThread_withObject_waitUntilDone_(
            b"tabsLoaded:", payload, False
        )

    @objc.typedSelector(b"v@:@")
    def tabsLoaded_(self, payload):
        self._all_tabs = list(payload["tabs"])
        self._sessions = payload["sessions"]
        self._apply_filter()

    def _on_global_click(self, event):
        self._hide_panel()

    def _on_query_change(self, query):
        self._apply_filter()

    def _apply_filter(self):
        query = self._search_field.stringValue().strip()

        if query:
            items = build_search_items(self._all_tabs, query, self._sessions)
            self._search_items = items
            if not items:
                self._table_delegate.set_items([], self._table_view)
                self._scroll_view.setHidden_(True)
                self._empty_label.setStringValue_("没有匹配结果")
                self._empty_label.setHidden_(False)
                return
            self._empty_label.setHidden_(True)
            self._scroll_view.setHidden_(False)
            self._table_delegate.set_items(items, self._table_view, has_query=True)
        else:
            self._search_items = []
            if not self._all_tabs:
                self._scroll_view.setHidden_(True)
                self._empty_label.setStringValue_("加载中...")
                self._empty_label.setHidden_(False)
                return
            groups = build_domain_groups(self._all_tabs)
            if not groups:
                self._scroll_view.setHidden_(True)
                self._empty_label.setStringValue_("没有打开的标签页")
                self._empty_label.setHidden_(False)
                return
            self._empty_label.setHidden_(True)
            self._scroll_view.setHidden_(False)
            self._table_delegate.set_groups(groups, self._table_view)

    def _on_key_command(self, selector):
        if selector == "insertNewline:":
            self._select_current()
            return True
        elif selector == "cancelOperation:":
            self._hide_panel()
            return True
        elif selector == "moveUp:":
            idx = self._table_delegate._selected - 1
            if idx >= 0:
                self._table_delegate.set_selected(idx)
            return True
        elif selector == "moveDown:":
            idx = self._table_delegate._selected + 1
            if idx < self._table_delegate.row_count():
                self._table_delegate.set_selected(idx)
            return True
        return False

    def _on_item_select(self, item):
        self._hide_panel()
        if item.is_open and item.tab:
            threading.Thread(target=activate_tab, args=(item.tab,), daemon=True).start()
        else:
            threading.Thread(
                target=open_url_in_browser, args=(item.url, item.browser), daemon=True
            ).start()

    def _on_tab_select(self, tab):
        self._hide_panel()
        threading.Thread(target=activate_tab, args=(tab,), daemon=True).start()

    def _on_tab_close(self, tab):
        self._all_tabs = [
            t for t in self._all_tabs
            if not (t.browser == tab.browser
                    and t.window_index == tab.window_index
                    and t.tab_index == tab.tab_index)
        ]
        self._apply_filter()
        threading.Thread(target=close_tab, args=(tab,), daemon=True).start()

    def _on_group_close(self, group):
        keys = {(t.browser, t.window_index, t.tab_index) for t in group.tabs}
        self._all_tabs = [
            t for t in self._all_tabs
            if (t.browser, t.window_index, t.tab_index) not in keys
        ]
        self._apply_filter()
        threading.Thread(target=close_tabs, args=(list(group.tabs),), daemon=True).start()

    def _select_current(self):
        idx = self._table_delegate._selected
        if self._table_delegate._has_query:
            if 0 <= idx < len(self._search_items):
                self._on_item_select(self._search_items[idx])
        else:
            groups = self._table_delegate._groups
            if 0 <= idx < len(groups):
                self._on_tab_select(groups[idx].tabs[0])

    @objc.IBAction
    def tableClicked_(self, sender):
        if self._table_delegate._has_query:
            row = self._table_view.clickedRow()
            if 0 <= row < len(self._search_items):
                self._on_item_select(self._search_items[row])
        else:
            click_pt = self._table_view.convertPoint_fromView_(
                sender.currentEvent().locationInWindow(), None
            )
            tab = self._table_delegate.tab_at_click(self._table_view, click_pt)
            if tab:
                self._on_tab_select(tab)
