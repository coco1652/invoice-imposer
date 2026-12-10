# -*- coding: utf-8 -*-
"""发票拼版打印 —— 启动入口。

流程：依赖自检 → 清理历史临时目录 → 选端口 → 起本地服务 → 等端口可连
      → 用 Edge 的 --app 模式开独立窗口（没有 Edge 就退回默认浏览器）
      → 窗口关闭 / 心跳超时 → 退出并清理临时文件。
"""

import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser


def _prepare_console():
    """pythonw / 打包后的无控制台模式：stdout/stderr 为 None，改为写日志文件。"""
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


def _wait_ready(port, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def find_edge():
    """找 msedge.exe：先查注册表 App Paths，再扫几个常见安装目录。"""
    candidates = []

    if os.name == "nt":
        try:
            import winreg
            key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
            for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(root, key) as handle:
                        value = winreg.QueryValue(handle, None)
                        if value:
                            candidates.append(value)
                except OSError:
                    continue
        except Exception:
            pass

    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            candidates.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))

    for path in candidates:
        try:
            if path and os.path.isfile(path):
                return path
        except OSError:
            continue
    return None


def open_app_window(url, profile_dir):
    """用 Edge 的 --app 模式开一个无地址栏、无标签页的独立窗口。

    返回 Popen；找不到 Edge 或启动失败返回 None（调用方退回默认浏览器）。

    为什么要 --user-data-dir：
      不加的话 Edge 会把窗口塞进用户已有的浏览器进程，我们启动的进程会立刻退出，
      既拿不到「窗口关闭」的信号，用户的扩展也可能注入页面把它弄坏。
      独立 profile 换来独立进程树 + 干净的页面环境。
    """
    edge = find_edge()
    if not edge:
        return None

    try:
        os.makedirs(profile_dir, exist_ok=True)
    except OSError:
        return None

    width, height = 1120, 880
    try:
        from invoice_imposer import config
        width, height = config.WINDOW_SIZE
    except Exception:
        pass

    args = [
        edge,
        "--app=%s" % url,
        "--user-data-dir=%s" % profile_dir,
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-sync",
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-session-crashed-bubble",
        "--disable-features=msEdgeIdentityFeature,msEdgeSidebarV2,msEdgeWorkspaces",
        "--window-size=%d,%d" % (width, height),
    ]
    try:
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=creationflags,
        )
    except OSError:
        return None


def main():
    _prepare_console()

    no_browser = "--no-browser" in sys.argv
    force_browser = "--browser" in sys.argv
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
    if fixed_port:
        try:
            httpd = srv.make_server(session, fixed_port)
        except OSError:
            print("端口 %d 被占用，改用系统分配端口。" % fixed_port)
    if httpd is None:
        # 交给系统分配空闲端口，避免"端口全占用"这种用户看不懂的报错
        httpd = srv.make_server(session, 0)

    port = httpd.state.port
    url = "http://%s:%d/" % (config.HOST, port)

    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True)
    thread.start()

    window_proc = None
    if _wait_ready(port) and not no_browser:
        if force_browser:
            webbrowser.open(url)
        else:
            window_proc = open_app_window(url, os.path.join(config.TMP_ROOT, config.EDGE_PROFILE))
            if window_proc is None:
                webbrowser.open(url)
                print("未找到 Edge，已用系统默认浏览器打开。")

    print("")
    print("  发票拼版打印 %s 已启动" % config.APP_VERSION)
    print("  地址：%s" % url)
    print("  临时目录：%s" % session.dir)
    print("  成品另存：%s" % config.OUTPUT_DIR)
    print("  关闭窗口即自动退出。")
    print("")

    # Edge 偶尔会把窗口移交给已有实例后自身退出。给它几秒，若很快退出就改用心跳判定。
    if window_proc is not None:
        deadline = time.time() + config.EDGE_HANDOFF_GRACE
        while time.time() < deadline and window_proc.poll() is None:
            time.sleep(0.1)
        if window_proc.poll() is not None:
            window_proc = None

    state = httpd.state
    try:
        while True:
            time.sleep(0.4)
            now = time.time()
            if window_proc is not None and window_proc.poll() is not None:
                print("窗口已关闭，正在退出…")
                break
            if state.shutdown_at is not None and now >= state.shutdown_at:
                print("页面已关闭，正在退出…")
                break
            if state.ever_connected:
                if now - state.last_seen > config.IDLE_TIMEOUT:
                    print("已 %d 秒无操作，自动退出。" % config.IDLE_TIMEOUT)
                    break
            elif now - state.started_at > config.STARTUP_GRACE:
                print("界面长时间未连接，自动退出。")
                break
    except KeyboardInterrupt:
        print("\n收到中断信号，正在退出…")

    if window_proc is not None and window_proc.poll() is None:
        try:
            window_proc.terminate()
        except Exception:
            pass

    try:
        httpd.shutdown()
        httpd.server_close()
    except Exception:
        pass
    session.cleanup()
    print("临时文件已清理，程序结束。")
    return 0


def _fatal(message):
    """打包后没有控制台，出错必须让用户看见，否则就是「双击没反应」。"""
    try:
        import tempfile
        log_dir = os.path.join(tempfile.gettempdir(), "invoice_imposer")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "crash.log"), "w", encoding="utf-8") as fh:
            fh.write(message)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                message[-1200:],
                "发票拼版打印 - 启动失败",
                0x10,
            )
        except Exception:
            pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        detail = traceback.format_exc()
        print(detail)
        _fatal("程序启动时出错，详细信息如下：\n\n" + detail)
        sys.exit(1)
