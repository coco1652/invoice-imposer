# -*- coding: utf-8 -*-
"""本地 HTTP 服务：静态页面 + 上传/拼版/下载 API。

只绑定 127.0.0.1；所有写操作校验 Origin，防止其它网页跨站调用本地服务。
"""

import json
import mimetypes
import os
import re
import shutil
import sys
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, layout, pdf_engine, updater

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
}

UNSAFE_NAME = re.compile(r'[\\/:*?"<>|\r\n\t]')


def _safe_name(name, default="发票.pdf"):
    name = (name or "").strip() or default
    name = UNSAFE_NAME.sub("_", name)
    name = name.strip(". ")
    if not name:
        name = default
    if len(name) > 120:
        stem, ext = os.path.splitext(name)
        name = stem[:110] + ext
    return name


def _content_disposition(kind, filename):
    quoted = urllib.parse.quote(filename, safe="")
    return "%s; filename=\"%s\"; filename*=UTF-8''%s" % (kind, "invoice.pdf", quoted)


class State:
    def __init__(self, session):
        self.session = session
        self.started_at = time.time()
        self.last_seen = time.time()
        self.ever_connected = False
        self.shutdown_at = None
        self.port = 0

    def touch(self):
        self.last_seen = time.time()
        self.ever_connected = True

    def request_shutdown(self, delay=None):
        delay = config.SHUTDOWN_DELAY if delay is None else delay
        self.shutdown_at = time.time() + delay

    def cancel_shutdown(self):
        self.shutdown_at = None


class Handler(BaseHTTPRequestHandler):
    server_version = "InvoiceImposer/1.0"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------ 基础设施
    @property
    def state(self):
        return self.server.state

    def log_message(self, fmt, *args):
        pass                                          # 静默访问日志，控制台只留关键信息

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, message, status=400, filename=None):
        self._json({"ok": False, "error": message, "file": filename}, status)

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = self.headers.get("Host", "")
        return origin in ("http://%s" % host, "https://%s" % host)

    def _read_body(self, limit):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return b""
        if length > limit:
            raise ValueError("请求体超过限制")
        chunks = []
        remain = length
        while remain > 0:
            chunk = self.rfile.read(min(remain, 1 << 20))
            if not chunk:
                break
            chunks.append(chunk)
            remain -= len(chunk)
        return b"".join(chunks)

    # ------------------------------------------------------------ 路由
    def do_GET(self):
        self.state.touch()
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path in ("/", "/index.html"):
            return self._serve_static("index.html")
        if path == "/favicon.ico":
            # Edge --app 窗口的图标取自页面 favicon，所以这里要真的给出文件
            if not os.path.isfile(os.path.join(config.WEB_DIR, "favicon.ico")):
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            return self._serve_static("favicon.ico")
        if path == "/api/health":
            return self._json({"ok": True, "port": self.state.port})
        if path.startswith("/api/preview/"):
            return self._serve_pdf(path[len("/api/preview/"):], inline=True)
        if path.startswith("/api/download/"):
            return self._serve_pdf(path[len("/api/download/"):], inline=False)
        if path.startswith("/api/"):
            return self._error("接口不存在", 404)

        return self._serve_static(path.lstrip("/"))

    def do_POST(self):
        self.state.touch()
        if not self._origin_ok():
            return self._error("非本机来源的请求已被拒绝", 403)

        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/upload":
                return self._handle_upload(parsed)
            if path == "/api/merge":
                return self._handle_merge()
            if path == "/api/heartbeat":
                self.state.ever_connected = True
                self.state.cancel_shutdown()
                return self._json({"ok": True})
            if path == "/api/shutdown":
                self.state.request_shutdown()
                return self._json({"ok": True})
            if path == "/api/remove":
                return self._handle_remove()
            if path == "/api/open":
                return self._handle_open()
            if path == "/api/check-update":
                return self._handle_check_update()
            if path == "/api/open-release":
                return self._handle_open_release()
            return self._error("接口不存在", 404)
        except Exception:
            traceback.print_exc()
            try:
                return self._error("服务内部错误，详情见控制台窗口", 500)
            except Exception:
                return

    # ------------------------------------------------------------ 静态文件
    def _serve_static(self, rel):
        rel = rel.replace("\\", "/").lstrip("/")
        if ".." in rel.split("/"):
            return self._error("非法路径", 403)
        full = os.path.join(config.WEB_DIR, *[p for p in rel.split("/") if p])
        if not os.path.isfile(full):
            return self._error("文件不存在: %s" % rel, 404)
        ext = os.path.splitext(full)[1].lower()
        ctype = MIME.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream"
        with open(full, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    # ------------------------------------------------------------ PDF 输出
    def _serve_pdf(self, rest, inline):
        job_id = rest.split(".")[0]
        job = self.state.session.get_job(job_id)
        if not job or not os.path.isfile(job["path"]):
            return self._error("结果已失效，请重新生成", 404)

        size = os.path.getsize(job["path"])
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        partial = False
        if rng and rng.startswith("bytes="):
            try:
                spec = rng[6:].split(",")[0].strip()
                a, _, b = spec.partition("-")
                if a:
                    start = int(a)
                    end = int(b) if b else size - 1
                elif b:
                    start = max(0, size - int(b))
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
                partial = True
            except ValueError:
                start, end, partial = 0, size - 1, False

        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        kind = "inline" if inline else "attachment"
        self.send_header("Content-Disposition", _content_disposition(kind, job["name"]))
        self.end_headers()
        with open(job["path"], "rb") as fh:
            fh.seek(start)
            remain = length
            while remain > 0:
                chunk = fh.read(min(remain, 1 << 20))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remain -= len(chunk)

    # ------------------------------------------------------------ 上传
    def _handle_upload(self, parsed):
        params = urllib.parse.parse_qs(parsed.query)
        name = _safe_name((params.get("name") or ["发票.pdf"])[0])
        if not name.lower().endswith(".pdf"):
            return self._error("只接受 PDF 文件（当前：%s）。OFD 请先用税务 App 或 WPS 导出为 PDF" % name)

        try:
            data = self._read_body(config.MAX_FILE_BYTES + 1024)
        except ValueError:
            return self._error("文件 %s 超过单文件 %d MB 限制" % (name, config.MAX_FILE_BYTES // 1048576), 413)
        if not data:
            return self._error("文件 %s 内容为空" % name)

        try:
            record = self.state.session.add_upload(name, data)
        except ValueError as exc:
            return self._error(str(exc), 400, name)

        try:
            info = pdf_engine.probe(record["path"])
        except pdf_engine.PdfError as exc:
            self.state.session.remove_file(record["id"])
            return self._error(exc.message, 400, name)
        except Exception:
            traceback.print_exc()
            self.state.session.remove_file(record["id"])
            return self._error("解析 %s 时出错" % name, 500, name)

        record.update(info)
        return self._json({
            "ok": True,
            "id": record["id"],
            "name": record["name"],
            "pages": info["pages"],
            "size_mm": info["size_mm"],
            "bytes": record["bytes"],
        })

    # ------------------------------------------------------------ 移除
    def _handle_remove(self):
        try:
            payload = json.loads(self._read_body(65536) or b"{}")
        except Exception:
            return self._error("请求格式错误")
        self.state.session.remove_file(payload.get("id", ""))
        return self._json({"ok": True})

    # ------------------------------------------------------------ 用系统程序打开
    def _handle_open(self):
        """调用系统默认 PDF 阅读器打开结果。

        内嵌窗口里 window.print() 的行为不完全可控，留这条「绕开浏览器直接打印」的路。
        只接受本会话生成的文件，路径由服务端自己拼，不接受客户端传路径。
        """
        try:
            payload = json.loads(self._read_body(65536) or b"{}")
        except Exception:
            return self._error("请求格式错误")

        job = self.state.session.get_job(payload.get("id", ""))
        if not job or not os.path.isfile(job["path"]):
            return self._error("结果已失效，请重新生成", 404)

        try:
            if os.name == "nt":
                os.startfile(job["path"])            # noqa: S606 只打开本会话产物
            else:
                import subprocess
                subprocess.Popen(["xdg-open", job["path"]])
        except Exception:
            return self._error("没能调起系统程序，请改用「下载 PDF」")
        return self._json({"ok": True})

    # ------------------------------------------------------------ 检查更新
    def _handle_check_update(self):
        """只有用户点「检查更新」才会走到这里 —— 全程序唯一的对外请求。"""
        try:
            info = updater.check()
        except updater.UpdateError as exc:
            return self._error(exc.message, 502)
        except Exception as exc:
            return self._error("检查更新失败：%s" % exc, 502)
        return self._json({"ok": True, **info})

    def _handle_open_release(self):
        """打开最新版 exe 的直达下载地址，点一下就开始下载。

        客户端可以传 tag（来自检查结果或本地缓存）；不传则退回发布页。
        tag 经过严格校验，拼出来的域名永远是自己的仓库。
        """
        try:
            payload = json.loads(self._read_body(65536) or b"{}")
        except Exception:
            payload = {}
        tag = payload.get("tag") or ""
        url = updater.download_url(tag)

        try:
            if os.name == "nt":
                os.startfile(url)                       # noqa: S606 只打开自己仓库的固定地址
            else:
                import subprocess
                subprocess.Popen(["xdg-open", url])
        except Exception:
            return self._error("没能打开浏览器，请手动访问 %s" % config.REPO_URL)
        return self._json({"ok": True, "url": url})

    # ------------------------------------------------------------ 拼版
    def _handle_merge(self):
        try:
            payload = json.loads(self._read_body(1 << 20) or b"{}")
        except Exception:
            return self._error("请求格式错误")

        ids = payload.get("ids") or []
        if not ids:
            return self._error("请先上传发票 PDF")

        paths, names = [], []
        for file_id in ids:
            record = self.state.session.get_file(file_id)
            if not record:
                return self._error("有文件已失效，请重新上传")
            paths.append(record["path"])
            names.append(record["name"])

        options = dict(config.DEFAULTS)
        incoming = payload.get("options") or {}
        if "margin_mm" in incoming:
            try:
                value = float(incoming["margin_mm"])
            except (TypeError, ValueError):
                return self._error("边距参数不是数字")
            low, high = config.MARGIN_RANGE
            options["margin_mm"] = max(low, min(high, value))

        stamp = time.strftime("%Y%m%d_%H%M%S")
        out_name = "发票拼版_%s.pdf" % stamp
        job = self.state.session.new_job(out_name)

        try:
            stats = pdf_engine.impose(paths, options, job["path"])
        except pdf_engine.PdfError as exc:
            return self._error(exc.message, 400, exc.filename)
        except ValueError as exc:
            return self._error(str(exc), 400)
        except Exception:
            traceback.print_exc()
            return self._error("生成失败，请检查文件是否正常（详情见控制台）", 500)

        job["stats"] = stats
        saved_to = None
        try:
            os.makedirs(config.OUTPUT_DIR, exist_ok=True)
            target = os.path.join(config.OUTPUT_DIR, out_name)
            shutil.copy2(job["path"], target)
            saved_to = target
        except OSError:
            saved_to = None

        stats["saved_to"] = saved_to
        return self._json({
            "ok": True,
            "jobId": job["id"],
            "name": out_name,
            "previewUrl": "/api/preview/%s.pdf" % job["id"],
            "downloadUrl": "/api/download/%s.pdf" % job["id"],
            "stats": stats,
        })


class QuietServer(ThreadingHTTPServer):
    """关窗口时浏览器会掐断在途连接，这类断连不是错误，别往日志里刷 traceback。"""

    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def make_server(session, port):
    server = QuietServer((config.HOST, port), Handler)
    server.daemon_threads = True
    server.state = State(session)
    server.state.port = server.server_address[1]
    return server
