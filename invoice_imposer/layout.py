# -*- coding: utf-8 -*-
"""A4 双联版式几何计算。

本模块只做数学，不依赖 PyMuPDF，可单独测试。

坐标系统与 PyMuPDF 的 Page 一致：**原点在左上角，y 轴向下**。
（注意：这与 PDF 文件内部的左下原点不同，混用会导致上下联顺序颠倒。）

核心原则：**不改动发票的尺寸和比例**。
- 不裁剪：源页面的可见区域整块搬过去，自带的留白原样保留。
- 不放大：缩放比永远 <= 1.0。
- 不拉伸：宽高用同一个缩放比。
- 只有高度超过半页（148.5mm）的发票，才会等比缩小到刚好放得下。
"""

from . import config


def slot_rects(opts):
    """返回 [上半联矩形, 下半联矩形]，每个矩形为 (x0, y0, x1, y1)。

    margin_mm = 0 时，上下联就是纸的上半张和下半张，各 210×148.5mm。
    """
    m = opts["margin_mm"] * config.MM
    w = config.A4_W - 2 * m
    h = config.A4_H / 2.0 - 2 * m
    if w <= 0 or h <= 0:
        raise ValueError("边距过大，槽位尺寸为负，请调小参数")
    mid = config.A4_H / 2.0
    top = (m, m, m + w, mid - m)
    bottom = (m, mid + m, m + w, config.A4_H - m)
    return [top, bottom]


def cut_line_y(page_h=None):
    """裁切线所在的 y 坐标：纸张水平正中，固定不动。

    A5 正好是 A4 对半分，所以这条线永远在 148.5mm 处，
    **不接受任何参数来移动它** —— 留白再大也不会把线带走。
    沿它裁开，得到的就是两张标准 A5。
    """
    h = config.A4_H if page_h is None else float(page_h)
    return h / 2.0


def cut_line_mm(page_h=None):
    """裁切线距纸张上边缘的毫米数（恒为 148.5）。"""
    return cut_line_y(page_h) / config.MM


def half_rects():
    """两张 A5 半张的范围（不含留白），用来解释「对半分」是什么。

    返回 [(上 A5), (下 A5)]，各为 (x0, y0, x1, y1)。
    """
    mid = cut_line_y()
    return [
        (0.0, 0.0, config.A4_W, mid),
        (0.0, mid, config.A4_W, config.A4_H),
    ]


def plan_slot(src_w, src_h, slot):
    """把一个发票页原样放进槽位，返回目标矩形。

    缩放比 = min(1.0, 槽宽/源宽, 槽高/源高)，即「只在放不下时等比缩小，绝不放大」。
    缩小后水平、垂直都居中，发票在槽位里对称留白。

    返回 {"rect": (x0, y0, x1, y1), "scale": float, "scaled": bool}
    """
    if src_w <= 0 or src_h <= 0:
        raise ValueError("源页面尺寸非法")

    sx0, sy0, sx1, sy1 = slot
    slot_w = sx1 - sx0
    slot_h = sy1 - sy0

    scale = min(1.0, slot_w / src_w, slot_h / src_h)
    w = src_w * scale
    h = src_h * scale
    x0 = sx0 + (slot_w - w) / 2.0
    y0 = sy0 + (slot_h - h) / 2.0

    return {
        "rect": (x0, y0, x0 + w, y0 + h),
        "scale": scale,
        "scaled": scale < 0.9999,
    }


def describe(opts):
    """给前端用的版式说明（毫米）。"""
    slots = slot_rects(opts)
    sx0, sy0, sx1, sy1 = slots[0]
    return {
        "page_mm": [round(config.A4_W / config.MM, 1), round(config.A4_H / config.MM, 1)],
        "slot_mm": [round((sx1 - sx0) / config.MM, 1), round((sy1 - sy0) / config.MM, 1)],
        "half_mm": round(cut_line_mm(), 1),                 # 半张 A5 的高度
        "half_box_mm": [round(config.A4_W / config.MM, 1), round(cut_line_mm(), 1)],
        "cut_line_mm": round(cut_line_mm(), 1),             # 裁切线距上边缘，恒 148.5
        "margin_mm": round(opts["margin_mm"], 1),
    }
