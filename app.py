# -*- coding: utf-8 -*-
"""发票拼版打印 —— 启动入口。

流程：依赖自检 → 清理历史临时目录 → 选端口 → 起本地服务 → 等端口可连 → 打开浏览器
      → 心跳/空闲监控 → 退出并清理临时文件。
"""

import os
import socket
import sys
import threading
import time
import webbrowser


def _prepare_console():
    """pythonw（静默启动）下 stdout/stderr 为 None，改为写日志文件。"""
    if sys.stdout is None or sys.stderr is None:
        try:
            import tempfile
            log_dir = os.path.join(tempfile.gettempdir(), "invoice_imposer")
            os.makedirs(log_dir, exist_ok=True)
            handle = open(os.path.join(log_dir, "launch.log"), "a", encoding="utf-8", buffering=1)
            if sys.stdout is None:
                sys.stdout = handle
            if sys.stderr is None:
                sys.stderr = handle
        except Exception:
            return
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW("发票拼版打印 - 关闭本窗口即退出")
        except Exception:
            pass


def _wait_ready(port, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def main():
    _prepare_console()

    no_browser = "--no-browser" in sys.argv
    fixed_port = None
    for i, arg in enumerate(sys.argv):
        if arg == "--port" and i + 1 < len(sys.argv):
            try:
                fixed_port = int(sys.argv[i + 1])
            except ValueError:
                fixed_port = None

    try:
        import pymupdf  # noqa: F401
    except ImportError:
        print("=" * 62)
        print(" 未检测到 PyMuPDF，程序无法处理 PDF。")
        print(" 请先双击运行：安装依赖.bat")
        print("=" * 62)
        return 1

    from invoice_imposer import config, server as srv, storage

    removed = storage.cleanup_stale()
    if removed:
        print("已清理 %d 个历史临时目录。" % removed)

    session = storage.Session()

    httpd = None
    ports = [fixed_port] if fixed_port else list(range(config.PORT_START, config.PORT_END + 1))
    for port in ports:
        try:
            httpd = srv.make_server(session, port)
            break
        except OSError:
            continue
    if httpd is None:
        httpd = srv.make_server(session, 0)
        print("端口 %d-%d 均被占用，已改用系统分配端口。"
              % (config.PORT_START, config.PORT_END))

    port = httpd.state.port
    url = "http://%s:%d/" % (config.HOST, port)

    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True)
    thread.start()

    if _wait_ready(port):
        if not no_browser:
            try:
                webbrowser.open(url)
            except Exception:
                pass
    else:
        print("服务启动较慢，请手动在浏览器打开下面的地址。")

    print("")
    print("  发票拼版打印  已启动")
    print("  地址：%s" % url)
    print("  临时目录：%s" % session.dir)
    print("  关闭浏览器页面，或直接关闭本窗口，程序会自动退出。")
    print("")

    state = httpd.state
    try:
        while True:
            time.sleep(0.4)
            now = time.time()
            if state.shutdown_at is not None and now >= state.shutdown_at:
                print("页面已关闭，正在退出…")
                break
            if state.ever_connected:
                if now - state.last_seen > config.IDLE_TIMEOUT:
                    print("已 %d 秒无操作，自动退出。" % config.IDLE_TIMEOUT)
                    break
            elif now - state.started_at > config.STARTUP_GRACE:
                print("浏览器长时间未连接，自动退出。")
                break
    except KeyboardInterrupt:
        print("\n收到中断信号，正在退出…")

    try:
        httpd.shutdown()
        httpd.server_close()
    except Exception:
        pass
    session.cleanup()
    print("临时文件已清理，程序结束。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
