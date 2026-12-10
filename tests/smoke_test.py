# -*- coding: utf-8 -*-
"""冒烟测试：不依赖网络，直接用工作区里的发票 PDF 跑核心逻辑。

用法（在项目根目录）：
    .venv\\Scripts\\python.exe tests\\smoke_test.py

重点验证「不动发票内容」：不裁剪、不拉伸、不放大。
"""

import glob
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymupdf

from invoice_imposer import config, layout, pdf_engine

PASS, FAIL = "  [通过]", "  [失败]"
errors = []


def check(name, condition, detail=""):
    if condition:
        print(PASS, name, detail)
    else:
        print(FAIL, name, detail)
        errors.append(name)


def tmp(name):
    """测试产物统一放在临时根目录下的 _smoke 子目录，不污染其它会话。"""
    folder = os.path.join(config.TMP_ROOT, "_smoke")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def norm(text):
    return "".join(text.split())


def band(page, k):
    """第 k 个槽位（0=上半，1=下半）在页面上的矩形。"""
    half = config.A4_H / 2
    return pymupdf.Rect(0, 0 if k == 0 else half, config.A4_W, half if k == 0 else config.A4_H)


def crossing_blocks(page, mid):
    """跨越 A4 中线的文字块 —— 有的话说明对折裁开会切断发票。"""
    out = []
    for b in page.get_text("blocks"):
        if b[4].strip() and b[1] < mid - 1.0 and b[3] > mid + 1.0:
            out.append(b[4].strip()[:16])
    return out


def main():
    print("=" * 64)
    print(" 发票拼版打印 · 冒烟测试")
    print("=" * 64)

    opts = dict(config.DEFAULTS)

    # ---------------------------------------------------------- 版式几何
    print("\n[1] 版式几何")
    check("A4 尺寸 210×297mm",
          abs(config.A4_W / config.MM - 210) < 0.01 and abs(config.A4_H / config.MM - 297) < 0.01)

    # 留白 0 = 上下联就是纸的上半张 / 下半张
    opts0 = {**config.DEFAULTS, "margin_mm": 0.0}
    top, bottom = layout.slot_rects(opts0)
    check("留白 0：上半联 = 210×148.5mm",
          abs((top[2] - top[0]) / config.MM - 210) < 0.01 and abs((top[3] - top[1]) / config.MM - 148.5) < 0.01,
          "%.1f×%.1fmm" % ((top[2] - top[0]) / config.MM, (top[3] - top[1]) / config.MM))
    check("上半联在纸张上部", top[3] <= config.A4_H / 2 + 0.01 and top[1] >= -0.01)
    check("下半联在纸张下部", bottom[1] >= config.A4_H / 2 - 0.01 and bottom[3] <= config.A4_H + 0.01)
    check("上下联不重叠", bottom[1] >= top[3] - 0.01)

    d_top, _ = layout.slot_rects(opts)
    check("默认留白 10mm：发票可用区 190×128.5mm",
          abs((d_top[2] - d_top[0]) / config.MM - 190) < 0.01 and abs((d_top[3] - d_top[1]) / config.MM - 128.5) < 0.01,
          "%.1f×%.1fmm" % ((d_top[2] - d_top[0]) / config.MM, (d_top[3] - d_top[1]) / config.MM))

    plan = layout.plan_slot(210 * config.MM, 140 * config.MM, top)
    check("留白 0 时 210×140 按 100% 原大", abs(plan["scale"] - 1.0) < 1e-9, "%.4f" % plan["scale"])
    check("原大时不缩放标记为假", plan["scaled"] is False)
    rect = plan["rect"]
    check("上下留白对称（各 4.25mm）",
          abs((rect[1] - top[1]) - (top[3] - rect[3])) < 0.01,
          "上 %.2fmm / 下 %.2fmm" % ((rect[1] - top[1]) / config.MM, (top[3] - rect[3]) / config.MM))

    small = layout.plan_slot(100, 60, top)
    check("小页面不放大", small["scale"] == 1.0 and small["scaled"] is False)

    tall = layout.plan_slot(210 * config.MM, 184 * config.MM, top)
    check("高于半页才等比缩小", 0.80 < tall["scale"] < 0.82, "%.3f" % tall["scale"])
    check("缩小后仍保持比例",
          abs((tall["rect"][2] - tall["rect"][0]) / (tall["rect"][3] - tall["rect"][1])
              - 210 / 184) < 0.001)

    # ---------------------------------------------------------- 真实发票
    print("\n[2] 真实发票拼版")
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    paths = sorted(glob.glob(os.path.join(here, "*.pdf")))
    paths = [p for p in paths if not os.path.basename(p).startswith("_")]

    if len(paths) < 2:
        print("  [跳过] 工作区里没有足够的发票 PDF")
    else:
        out = tmp("smoke_real.pdf")
        stats = pdf_engine.impose(paths, opts, out)
        check("输出页数 = ceil(原页/2)", stats["out_pages"] == (stats["in_pages"] + 1) // 2,
              "%d 页 -> %d 页 A4" % (stats["in_pages"], stats["out_pages"]))
        check("输出文件非空", os.path.getsize(out) > 1024, "%.2f MB" % (os.path.getsize(out) / 1048576))

        # 缩放比应当等于 min(1, 槽宽/源宽, 槽高/源高)
        slot = layout.slot_rects(opts)[0]
        slot_w = (slot[2] - slot[0]) / config.MM
        slot_h = (slot[3] - slot[1]) / config.MM
        expected = []
        for path in paths:
            src = pymupdf.open(path)
            w_mm = src[0].rect.width / config.MM
            h_mm = src[0].rect.height / config.MM
            src.close()
            expected.append(min(1.0, slot_w / w_mm, slot_h / h_mm))
        check("缩放比与理论值一致",
              abs(stats["scale_min"] - min(expected)) < 0.002 and abs(stats["scale_max"] - max(expected)) < 0.002,
              "实测 %.3f–%.3f / 理论 %.3f–%.3f"
              % (stats["scale_min"], stats["scale_max"], min(expected), max(expected)))
        check("缩放标记数量与理论一致",
              sum(1 for v in expected if v < 0.9999) == stats["shrunk"],
              "实测缩小 %d 张" % stats["shrunk"])

        doc = pymupdf.open(out)
        check("每页都是 A4 纵向",
              all(abs(doc[i].rect.width - config.A4_W) < 1 and abs(doc[i].rect.height - config.A4_H) < 1
                  for i in range(doc.page_count)))

        # 逐张核对：内容一字不少、比例未变
        lost, distorted = [], []
        for i, path in enumerate(paths):
            src = pymupdf.open(path)
            page = doc[i // 2]
            area = band(page, i % 2)

            src_blocks = [(norm(b[4]), pymupdf.Rect(b[:4]))
                          for b in src[0].get_text("blocks") if b[4].strip()]
            out_blocks = {}
            for b in page.get_text("blocks", clip=area):
                if b[4].strip():
                    out_blocks.setdefault(norm(b[4]), pymupdf.Rect(b[:4]))

            src_text = norm(src[0].get_text())
            if src_text and src_text != norm(page.get_text(clip=area)):
                lost.append(os.path.basename(path))

            # 用同一段文字在源页 / 输出页的宽高比，检验有没有被拉伸
            for text, rect in sorted(src_blocks, key=lambda x: -len(x[0])):
                if text in out_blocks and rect.width > 30 and rect.height > 6:
                    sx = out_blocks[text].width / rect.width
                    sy = out_blocks[text].height / rect.height
                    if abs(sx - sy) > 0.02:
                        distorted.append("%s (%.3f/%.3f)" % (os.path.basename(path), sx, sy))
                    break
            src.close()

        check("发票内容一字不少（未被裁剪）", not lost, "缺失：" + "、".join(lost) if lost else "全部完整")
        check("文字未被拉伸（横纵比例一致）", not distorted, "异常：" + "、".join(distorted) if distorted else "全部 1:1")
        doc.close()

    # ---------------------------------------------------------- 对折裁开
    mid = config.A4_H / 2
    check("半张 A5 高度精确 148.5mm",
          abs(config.HALF_H / config.MM - 148.5) < 0.01,
          "%.2fmm" % (config.HALF_H / config.MM))
    if paths:
        out = tmp("smoke_half.pdf")
        pdf_engine.impose(paths[:2], {"margin_mm": 10}, out)
        doc = pymupdf.open(out)
        cross = crossing_blocks(doc[0], mid)
        check("对折后沿中线裁开不会切断发票", not cross,
              "跨界：" + "、".join(cross) if cross else "干净")
        check("输出里没有画任何辅助虚线",
              not [d for d in doc[0].get_drawings()
                   if d["rect"].width > config.A4_W * 0.9
                   and d["rect"].height < 2.0
                   and (d.get("dashes") or "").strip()
                   and "[] 0" not in (d.get("dashes") or "")])
        doc.close()

    # ---------------------------------------------------------- 多页 / 奇数
    print("\n[3] 多页与奇数张")
    if len(paths) >= 3:
        multi = tmp("smoke_multi.pdf")
        src = pymupdf.open()
        for p in paths[:3]:
            src.insert_pdf(pymupdf.open(p))
        src.save(multi)
        src.close()
        check("合成多页 PDF", pdf_engine.probe(multi)["pages"] == 3)

        out = tmp("smoke_multi_out.pdf")
        stats = pdf_engine.impose([multi], opts, out)
        check("3 页 -> 2 页 A4", stats["out_pages"] == 2, "%d 页" % stats["out_pages"])

        doc = pymupdf.open(out)
        last = doc[doc.page_count - 1]
        ink = [r for r in (pymupdf.Rect(b[:4]) for b in last.get_text("blocks")) if band(last, 1).contains(r)]
        check("奇数张：末页下半联留空", len(ink) == 0, "下半联文字块 %d 个" % len(ink))
        doc.close()

    # ---------------------------------------------------------- 参数
    print("\n[4] 留白参数")
    check("默认留白 10mm", abs(config.DEFAULTS["margin_mm"] - 10.0) < 0.001,
          "%.1fmm" % config.DEFAULTS["margin_mm"])
    if paths:
        s0 = pdf_engine.impose([paths[0]], {**opts, "margin_mm": 0}, tmp("smoke_m0.pdf"))
        s10 = pdf_engine.impose([paths[0]], {**opts, "margin_mm": 10}, tmp("smoke_m10.pdf"))
        check("留白 0 时原大", s0["scale_min"] == 1.0, "%.3f" % s0["scale_min"])
        check("留白 10mm 时等比缩小", 0.89 < s10["scale_min"] < 0.92, "%.3f" % s10["scale_min"])
        check("留白越大缩得越小", s10["scale_min"] < s0["scale_min"])

    # ---------------------------------------------------------- 异常
    print("\n[5] 异常处理")
    bad = tmp("smoke_bad.pdf")
    with open(bad, "wb") as fh:
        fh.write(b"this is not a pdf at all")
    try:
        pdf_engine.probe(bad)
        check("损坏文件应报错", False)
    except pdf_engine.PdfError as exc:
        check("损坏文件报中文错误", "损坏" in exc.message, exc.message)

    empty = tmp("smoke_empty.pdf")
    open(empty, "wb").close()
    try:
        pdf_engine.probe(empty)
        check("空文件应报错", False)
    except pdf_engine.PdfError as exc:
        check("空文件报中文错误", "空" in exc.message, exc.message)

    if paths:
        enc = tmp("smoke_enc.pdf")
        d = pymupdf.open(paths[0])
        d.save(enc, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
        d.close()
        try:
            pdf_engine.probe(enc)
            check("加密文件应报错", False)
        except pdf_engine.PdfError as exc:
            check("加密文件报中文错误", "密码" in exc.message, exc.message)

    try:
        pdf_engine.impose([], opts, tmp("x.pdf"))
        check("空列表应报错", False)
    except pdf_engine.PdfError as exc:
        check("空列表报中文错误", "没有" in exc.message, exc.message)

    # ---------------------------------------------------------- 版本一致
    print("\n[6] 版本一致性与说明窗")
    check("后端版本 v0.2.2", config.APP_VERSION == "v0.2.2", config.APP_VERSION)
    html = io.open(os.path.join(here, "web", "index.html"), encoding="utf-8").read()
    check("界面版本徽标与后端一致",
          ('<span class="ver">%s</span>' % config.APP_VERSION) in html)
    check("更新日志含当前版本条目", ("<b>%s</b>" % config.APP_VERSION) in html)

    # 说明窗：四个分页齐全，标签与内容一一对应
    tabs = re.findall(r'data-tab="(\w+)"', html)
    panes = re.findall(r'data-pane="(\w+)"', html)
    check("说明窗四个分页", tabs == ["intro", "about", "usage", "log"], "、".join(tabs))
    check("分页标签与内容一一对应", tabs == panes, "、".join(panes))
    for label in ("引言", "软件介绍", "使用方法", "更新日志"):
        check("分页「%s」有标签" % label, ">%s</button>" % label in html)

    js = io.open(os.path.join(here, "web", "app.js"), encoding="utf-8").read()
    check("打开页面会自动弹说明窗", 'localStorage.getItem(HELP_KEY) !== "1"' in js)
    check("勾选后不再自动弹出（写 localStorage）", "localStorage.setItem(HELP_KEY" in js)
    check("分页可用 URL hash 直达",
          all(('"%s"' % t) in js for t in ("intro", "about", "usage", "log")))

    # 开源配套
    check("引言页有「欢迎一起开发」", "欢迎一起开发" in html)
    check("引言页给出仓库地址",
          "https://github.com/coco1652/invoice-imposer" in html)
    readme = os.path.join(here, "README.md")
    check("仓库有 README", os.path.isfile(readme))
    if os.path.isfile(readme):
        text = io.open(readme, encoding="utf-8").read()
        check("README 含参与方式", "欢迎一起开发" in text)
        check("README 给出仓库地址", "github.com/coco1652/invoice-imposer" in text)
    lic = os.path.join(here, "LICENSE")
    check("仓库有 LICENSE", os.path.isfile(lic))
    if os.path.isfile(lic):
        check("许可是 MIT", "MIT License" in io.open(lic, encoding="utf-8").read())

    # ---------------------------------------------------------- 绿色版配套
    print("\n[7] 绿色免安装配套")
    check("config 区分源码/打包两种形态", hasattr(config, "FROZEN"))
    check("源码运行时 FROZEN 为假", config.FROZEN is False)
    check("WEB_DIR 指向存在的目录", os.path.isdir(config.WEB_DIR))
    check("输出目录可用", bool(config.OUTPUT_DIR))

    fav = os.path.join(config.WEB_DIR, "favicon.ico")
    check("有 favicon.ico（Edge 窗口图标来源）", os.path.isfile(fav),
          "%.1f KB" % (os.path.getsize(fav) / 1024.0) if os.path.isfile(fav) else "缺失")
    check("页面引用了 favicon", 'rel="icon" href="/favicon.ico"' in html)

    check("界面有「用系统程序打开」按钮", 'id="btnSystem"' in html)
    srv_src = io.open(os.path.join(here, "invoice_imposer", "server.py"), encoding="utf-8").read()
    check("服务端注册了 /api/open", '"/api/open"' in srv_src)
    check("断连不再刷 traceback", "ConnectionResetError" in srv_src)

    app_src = io.open(os.path.join(here, "app.py"), encoding="utf-8").read()
    check("启动器会尝试 Edge --app 窗口", "--app=" in app_src)
    check("找不到 Edge 时退回浏览器", "webbrowser.open" in app_src)
    check("打包后出错会弹窗而不是静默", "MessageBoxW" in app_src)
    check("说明窗使用方法区分绿色版/源码版", "绿色版" in html and "源码版" in html)

    spec = os.path.join(here, "build", "invoice_imposer.spec")
    check("有 PyInstaller 打包配置", os.path.isfile(spec))
    if os.path.isfile(spec):
        text = io.open(spec, encoding="utf-8").read()
        check("打包不用 UPX（降误报）", "upx=False" in text)
        check("打包为无控制台单文件", "console=False" in text)
        check("打包带版本信息", "version_info.txt" in text)
    check("有 CI 构建工作流",
          os.path.isfile(os.path.join(here, ".github", "workflows", "build.yml")))

    # ---------------------------------------------------------- 检查更新
    print("\n[8] 检查更新")
    from invoice_imposer import updater

    check("版本解析 v0.2.1 → (0,2,1)", updater.parse_version("v0.2.1") == (0, 2, 1))
    check("版本解析带前缀也能读", updater.parse_version("release-v1.10.2") == (1, 10, 2))
    check("新版本判定正确", updater.parse_version("v0.3.0") > updater.parse_version(config.APP_VERSION))
    check("旧版本判定正确", not (updater.parse_version("v0.1.9") > updater.parse_version(config.APP_VERSION)))
    check("只查 github.com，不查 api.github.com",
          "api.github.com" not in config.RELEASES_LATEST_URL
          and "github.com" in config.RELEASES_LATEST_URL)

    check("前端有检查更新按钮", 'id="btnUpdate"' in html)
    check("有新版本时按钮变色样式存在",
          ".btn-mini.has-update" in io.open(os.path.join(here, "web", "style.css"), encoding="utf-8").read())
    check("服务端注册了 /api/check-update", '"/api/check-update"' in srv_src)
    check("服务端注册了 /api/open-release", '"/api/open-release"' in srv_src)
    check("没有后台定时检查更新",
          "setInterval(checkUpdate" not in js and "checkUpdate()" not in js.split("el.btnUpdate.addEventListener")[1])
    check("说明窗有自动检查开关", 'id="autoUpdate"' in html)
    check("说明里写明每天最多一次", "每天最多一次" in html)
    check("启动时静默检查", "checkUpdate(true)" in js and "function initUpdate()" in js)
    check("检查结果本地缓存", "UPDATE_CACHE_KEY" in js and "24 * 3600 * 1000" in js)
    check("手动点击强制检查", "checkUpdate(false)" in js)
    check("可关闭自动检查", 'localStorage.setItem(UPDATE_AUTO_KEY, el.autoUpdate.checked' in js)

    check("能拼出 exe 直达下载地址",
          updater.download_url("v0.2.5").endswith(
              "/releases/download/v0.2.5/invoice-imposer-v0.2.5-win64.exe"),
          updater.download_url("v0.2.5"))
    check("非法 tag 退回发布页", updater.download_url("../evil") == config.RELEASES_LATEST_URL)
    check("检查结果带 download_url", "download_url" in updater.check())

    # ---------------------------------------------------------- 结果
    print("\n" + "=" * 64)
    if errors:
        print(" 失败 %d 项：%s" % (len(errors), "、".join(errors)))
        return 1
    print(" 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
