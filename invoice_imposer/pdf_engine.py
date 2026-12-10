# -*- coding: utf-8 -*-
"""PDF 解析与拼版核心。

对外只暴露三个函数：
    open_document(path)  -> 打开并做基础校验（抛 PdfError）
    probe(path)          -> 探测页数与首页尺寸
    impose(paths, opts, out_path) -> 拼版并写出，返回统计

拼版只做一件事：把每张发票原样搬到 A4 的上半张 / 下半张。
不裁剪、不拉伸、不放大，发票自带的留白保持原样。
"""

import os
import time

try:
    import pymupdf
except ImportError:                                  # 兼容旧版本命名
    import fitz as pymupdf

from . import config, layout


class PdfError(Exception):
    """面向用户的、带文件名的中文错误。"""

    def __init__(self, message, filename=None):
        self.filename = filename
        self.message = message
        super().__init__(message)

    def as_dict(self):
        return {"ok": False, "error": self.message, "file": self.filename}


def _label(path):
    return os.path.basename(path)


def open_document(path):
    """打开 PDF 并校验：存在、非空、可解析、无密码、至少一页。"""
    name = _label(path)
    if not os.path.isfile(path):
        raise PdfError("文件不存在或已被移动", name)
    if os.path.getsize(path) == 0:
        raise PdfError("文件是空的（0 字节）", name)

    try:
        doc = pymupdf.open(path)
    except Exception:
        raise PdfError("无法解析，文件可能已损坏或不是真正的 PDF（如把 .ofd/.jpg 改了后缀）", name)

    if doc.needs_pass:
        doc.close()
        raise PdfError("有密码保护，请先用阅读器另存为无密码版本", name)
    if doc.page_count == 0:
        doc.close()
        raise PdfError("文件里没有页面", name)
    return doc


def probe(path):
    """返回 {"pages": 页数, "size_mm": [宽, 高]}"""
    doc = open_document(path)
    try:
        rect = doc[0].rect
        size_mm = [round(rect.width / config.MM, 1), round(rect.height / config.MM, 1)]
        return {"pages": doc.page_count, "size_mm": size_mm}
    finally:
        doc.close()


def _draw_cut_line(page):
    """在纸张水平正中画裁切虚线 + 两端短刻度。

    位置固定死在 A4 的一半（148.5mm），与留白参数无关：
    A5 正好是 A4 对半分，沿这条线裁开就是两张标准 A5。
    这里用实际页面高度算，并断言结果确实在正中 —— 万一哪天版式改动
    把线带偏了，宁可报错也不要画出一条位置不对的裁切线。
    """
    y = layout.cut_line_y(page.rect.height)
    mid = config.A4_H / 2.0
    if abs(y - mid) > 0.01:
        raise PdfError("裁切线未落在 A4 正中（%.2fpt，应为 %.2fpt）" % (y, mid))

    grey = (0.55, 0.55, 0.55)
    # 横贯整幅（0 → 纸宽），保证裁的时候两头都看得见
    page.draw_line(
        pymupdf.Point(0, y),
        pymupdf.Point(config.A4_W, y),
        color=grey, width=0.5, dashes="[4 4] 0",
    )
    # 两端各一个短竖刻度，标记落刀点
    for x in (6.0, config.A4_W - 6.0):
        page.draw_line(
            pymupdf.Point(x, y - 6),
            pymupdf.Point(x, y + 6),
            color=grey, width=0.8,
        )


def impose(paths, opts, out_path):
    """把 paths 里的所有页面按顺序两两拼到 A4 上，写出到 out_path。

    paths 的顺序即拼版顺序；一个多页 PDF 会被展平成多个独立条目。
    奇数张时最后一张 A4 的下半联留空。
    """
    opts = {**config.DEFAULTS, **(opts or {})}
    slots = layout.slot_rects(opts)                  # 参数非法时这里就抛 ValueError

    docs = []
    entries = []                                     # 展平后的页序列
    try:
        for path in paths:
            doc = open_document(path)
            # 发票里的红色专用章、右侧「下载次数」标签常常是 Stamp 注释，
            # 不属于页面内容，show_pdf_page 不会带上它们。先烘焙成页面内容再嵌入。
            # bake 只改内存中的对象，源文件不会被写回。
            try:
                doc.bake(annots=True, widgets=False)
            except Exception:
                pass
            docs.append(doc)
            for pno in range(doc.page_count):
                rect = doc[pno].rect
                entries.append({
                    "doc": doc, "pno": pno,
                    "w": rect.width, "h": rect.height,
                })

        if not entries:
            raise PdfError("没有可拼版的页面")

        out_pages = (len(entries) + config.PER_PAGE - 1) // config.PER_PAGE
        if out_pages > config.MAX_OUT_PAGES:
            raise PdfError("拼版后需要 %d 页 A4，超过 %d 页上限，请分批处理"
                           % (out_pages, config.MAX_OUT_PAGES))

        out = pymupdf.open()
        scales = []
        shrunk = 0
        for start in range(0, len(entries), config.PER_PAGE):
            target = out.new_page(width=config.A4_W, height=config.A4_H)
            for k in range(config.PER_PAGE):
                index = start + k
                if index >= len(entries):
                    break                                # 奇数张：下半联留空
                entry = entries[index]
                plan = layout.plan_slot(entry["w"], entry["h"], slots[k])
                scales.append(plan["scale"])
                if plan["scaled"]:
                    shrunk += 1
                # keep_proportion=True：即使矩形与源比例有极微小出入，也只会留边，
                # 绝不会拉伸。不传 clip，发票的可见区域完整搬过去。
                target.show_pdf_page(
                    pymupdf.Rect(plan["rect"]),
                    entry["doc"], entry["pno"],
                    keep_proportion=True,
                )
            if opts["cut_line"]:
                _draw_cut_line(target)

        out.set_metadata({
            "title": "发票拼版 %s" % time.strftime("%Y-%m-%d %H:%M"),
            "producer": config.APP_TITLE,
            "creator": config.APP_TITLE,
        })
        tmp_out = out_path + ".part"
        # 注意：不要加 clean=True —— 它会重写内容流，把嵌入页改坏
        out.save(tmp_out, garbage=4, deflate=True)
        out.close()
        os.replace(tmp_out, out_path)

        return {
            "ok": True,
            "files": len(paths),
            "in_pages": len(entries),
            "out_pages": out_pages,
            "shrunk": shrunk,
            "scale_min": round(min(scales), 3) if scales else 0,
            "scale_max": round(max(scales), 3) if scales else 0,
            "layout": layout.describe(opts),
            "bytes": os.path.getsize(out_path),
        }
    finally:
        for doc in docs:
            try:
                doc.close()
            except Exception:
                pass
