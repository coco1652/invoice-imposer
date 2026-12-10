# -*- coding: utf-8 -*-
"""全局常量与默认参数。"""

import os
import sys
import tempfile

# ---------------------------------------------------------------- 运行形态
# PyInstaller 单文件打包后，资源被解到 sys._MEIPASS；源码运行则用工程根目录。
FROZEN = getattr(sys, "frozen", False)


def _base_dir():
    if FROZEN:
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = _base_dir()
WEB_DIR = os.path.join(BASE_DIR, "web")


def _output_dir():
    """成品另存目录。

    绿色版优先放在 exe 同目录的 输出\\ —— 用户一眼能找到；
    若该目录不可写（比如放在 Program Files），退回「文档\\发票拼版」。
    """
    if not FROZEN:
        return os.path.join(BASE_DIR, "输出")

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidate = os.path.join(exe_dir, "输出")
    try:
        os.makedirs(candidate, exist_ok=True)
        probe = os.path.join(candidate, ".write-test")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        return candidate
    except OSError:
        fallback = os.path.join(os.path.expanduser("~"), "Documents", "发票拼版")
        try:
            os.makedirs(fallback, exist_ok=True)
        except OSError:
            pass
        return fallback


# ---------------------------------------------------------------- 纸张几何
MM = 72.0 / 25.4                     # 1 mm = 2.83465 pt
A4_W = 210 * MM                      # 595.276 pt
A4_H = 297 * MM                      # 841.890 pt
PER_PAGE = 2                         # 每张 A4 放 2 张发票（上下联）

# A5 正好是 A4 对半分：210 × 148.5 mm。
# 打印后对折一下，沿折痕裁开就是两张标准 A5。
HALF_H = A4_H / 2.0                  # 148.5 mm

# ---------------------------------------------------------------- 默认版式
# 设计原则：不动发票的任何内容 —— 不裁剪、不拉伸、不放大。
# 发票 PDF 自带的留白也属于它的版面，保持原样。
# 只有「高度超过半页」的发票才会等比缩小到刚好放得下。
DEFAULTS = {
    "margin_mm": 10.0,               # 四周留白，0 = 完全按发票原始尺寸放置
}

MARGIN_RANGE = (0.0, 15.0)

# ---------------------------------------------------------------- 限制
MAX_FILE_BYTES = 30 * 1024 * 1024    # 单文件 30 MB
MAX_TOTAL_BYTES = 150 * 1024 * 1024  # 单次合计 150 MB
MAX_FILES = 100
MAX_OUT_PAGES = 500                  # 输出 A4 页数上限

# ---------------------------------------------------------------- 服务
HOST = "127.0.0.1"
PORT_START = 8765
PORT_END = 8799
IDLE_TIMEOUT = 90                    # 秒：无心跳即自动退出
STARTUP_GRACE = 90                   # 秒：浏览器始终没连上时的兜底退出时间
SHUTDOWN_DELAY = 6.0                 # 秒：收到 shutdown 后延迟，容忍刷新页面/多标签页

# ---------------------------------------------------------------- 窗口
# 绿色版用系统 Edge 的 --app 模式开独立窗口（无地址栏、无标签页）。
WINDOW_SIZE = (1120, 880)
EDGE_PROFILE = "edge-profile"        # %TEMP%\invoice_imposer\edge-profile，复用以加快二次启动
EDGE_HANDOFF_GRACE = 5.0             # 秒：进程这么快就退出，说明窗口交给了已有实例，改用心跳判定

# ---------------------------------------------------------------- 路径
OUTPUT_DIR = _output_dir()
TMP_ROOT = os.path.join(tempfile.gettempdir(), "invoice_imposer")
TMP_TTL = 24 * 3600                  # 秒：启动时清理超过 24 小时的旧会话目录

APP_TITLE = "发票拼版打印"
APP_VERSION = "v0.2.2"
APP_AUTHOR = "coco"
APP_TAGLINE = ("Two invoices per A4 sheet, exactly as they are. "
               "No cropping, no stretching, fully offline.")

# ---------------------------------------------------------------- 更新检测
# 只查 github.com 的重定向（不吃 api.github.com 的限流，国内也更容易通）。
# 仅当用户主动点「检查更新」时才会发起请求，程序不会后台联网。
REPO_SLUG = "coco1652/invoice-imposer"
REPO_URL = "https://github.com/%s" % REPO_SLUG
RELEASES_LATEST_URL = "%s/releases/latest" % REPO_URL
UPDATE_TIMEOUT = 6.0
