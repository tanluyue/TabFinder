# TabFinder

macOS 跨浏览器标签页搜索与管理工具。支持 Google Chrome、Arc、ChatGPT Atlas。

## 功能

- **全局快捷键** `⌥Tab` 唤起搜索面板
- **跨浏览器搜索** 搜索所有浏览器打开的标签页，支持标题、URL、域名匹配
- **智能推荐** 结合浏览器历史记录和会话记忆，推荐最佳跳转目标
- **登录状态检测** 自动识别页面登录状态，优先推荐已登录页面
- **首页聚合视图** 无搜索词时按域名分组展示所有打开页面，支持单击跳转、关闭单个页面或一键关闭同域名所有页面
- **键盘导航** 上下键选择，回车跳转

## 安装

```bash
pip install -r requirements.txt
```

需要 Python 3.10+ 和 macOS。首次运行需授予「辅助功能」权限。

## 运行

```bash
python -m tabfinder
```

## 项目结构

```
tabfinder/
├── __init__.py     # 包初始化
├── __main__.py     # 入口
├── models.py       # 数据模型 (BrowserTab, SearchItem, DomainGroup)
├── detection.py    # 登录状态检测
├── history.py      # 浏览器历史记录读取
├── sessions.py     # 会话记忆持久化
├── tabs.py         # AppleScript 标签页操作
├── search.py       # 搜索与排序逻辑
└── ui.py           # PyObjC 界面 (NSPanel, NSTableView)
```

## 优先级排序

| 优先级 | 条件 |
|--------|------|
| 1 (最高) | 已打开 + 已登录 |
| 2 | 未打开 + 已登录（来自历史/记忆） |
| 3 | 已打开 + 登录页 |
| 4 (最低) | 未打开 + 未登录 |

## 许可证

MIT
