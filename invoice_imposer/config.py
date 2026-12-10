# -*- coding: utf-8 -*-
"""全局常量与默认参数。"""

import os
import tempfile

# ---------------------------------------------------------------- 纸张几何
MM = 72.0 / 25.4                     # 1 mm = 2.83465 pt
A4_W = 210 * MM                      # 595.276 pt
A4_H = 297 * MM                      # 841.890 pt
PER_PAGE = 2                         # 每张 A4 放 2 张发票（上下联）

# A5 正好是 A4 对半分：210 × 148.5 mm。
# 所以裁切线固定死在纸张水平正中（148.5mm），沿它裁开就是两张标准 A5。
# 这个位置与「页面留白」无关 —— 留白只决定发票在半张 A5 里占多大，不移动裁切线。
HALF_H = A4_H / 2.0                  # 148.5 mm
CUT_LINE_MM = 148.5                  # 裁切线距纸张上边缘的固定距离

# ---------------------------------------------------------------- 默认版式
# 设计原则：不动发票的任何内容 —— 不裁剪、不拉伸、不放大。
# 发票 PDF 自带的留白也属于它的版面，保持原样。
# 只有「高度超过半页」的发票才会等比缩小到刚好放得下。
DEFAULTS = {
    "margin_mm": 10.0,               # 四周留白，0 = 完全按发票原始尺寸放置
    "cut_line": True,                # 是否绘制裁切虚线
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

# ---------------------------------------------------------------- 路径
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(BASE_DIR, "web")
OUTPUT_DIR = os.path.join(BASE_DIR, "输出")
TMP_ROOT = os.path.join(tempfile.gettempdir(), "invoice_imposer")
TMP_TTL = 24 * 3600                  # 秒：启动时清理超过 24 小时的旧会话目录

APP_TITLE = "发票拼版打印"
APP_VERSION = "v0.1.2"
APP_AUTHOR = "coco"
APP_TAGLINE = ("Two invoices per A4 sheet, exactly as they are. "
               "No cropping, no stretching, fully offline.")
