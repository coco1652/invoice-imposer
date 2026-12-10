# -*- coding: utf-8 -*-
"""检查更新。

**只在用户点「检查更新」时才联网**，程序不会后台发起任何请求。

为什么不查 api.github.com：
  - 国内经常不通
  - 匿名调用有 60 次/小时的限流

改成请求 https://github.com/<repo>/releases/latest，让它自己 302 到
/releases/tag/<tag>，从最终 URL 里把版本号抠出来。只依赖 github.com，
不吃限流，也不需要 token。
"""

import os
import re
import urllib.error
import urllib.request

from . import config


class UpdateError(Exception):
    def __init__(self, message):
        Exception.__init__(self, message)
        self.message = message


def parse_version(text):
    """'v0.2.1' / '0.2.1' / 'release-v0.2.1' → (0, 2, 1)。"""
    nums = re.findall(r"\d+", text or "")
    parts = [int(n) for n in nums[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def _system_proxy():
    """读 Windows 系统代理（Clash 之类会写注册表），让检查更新也能走代理。"""
    if os.name != "nt":
        return None
    try:
        import winreg
        key = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            enabled = winreg.QueryValueEx(handle, "ProxyEnable")[0]
            if not enabled:
                return None
            server = winreg.QueryValueEx(handle, "ProxyServer")[0] or ""
    except OSError:
        return None
    except Exception:
        return None

    server = server.strip()
    if not server:
        return None
    # 可能是 "127.0.0.1:7890"，也可能是 "http=...;https=..."
    if "=" in server:
        mapping = {}
        for part in server.split(";"):
            if "=" in part:
                name, _, value = part.partition("=")
                mapping[name.strip().lower()] = value.strip()
        return mapping.get("https") or mapping.get("http")
    return server


def _open(url, timeout):
    handlers = []
    proxy = _system_proxy()
    if proxy:
        if "://" not in proxy:
            proxy = "http://" + proxy
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={
        "User-Agent": "invoice-imposer/%s" % config.APP_VERSION,
        "Accept": "text/html,application/xhtml+xml",
    })
    return opener.open(req, timeout=timeout)


def latest_tag(timeout=None):
    """返回最新 release 的 tag，例如 'v0.2.1'。失败抛 UpdateError。"""
    timeout = timeout or config.UPDATE_TIMEOUT
    try:
        with _open(config.RELEASES_LATEST_URL, timeout) as resp:
            final = resp.geturl() or ""
    except urllib.error.HTTPError as exc:
        raise UpdateError("GitHub 返回 %d，稍后再试" % exc.code)
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise UpdateError("连不上 GitHub（%s）。如果开了代理，请确认系统代理可用" % reason)
    except Exception as exc:
        raise UpdateError("检查更新失败：%s" % exc)

    match = re.search(r"/releases/tag/([^/?#]+)", final)
    if not match:
        raise UpdateError("没能从 GitHub 拿到版本号，请直接去发布页看")
    return urllib.request.unquote(match.group(1))


def download_url(tag):
    """最新版 exe 的直达下载地址。

    打包工作流固定把附件命名为 invoice-imposer-<tag>-win64.exe，
    所以不需要再请求 GitHub API 查 asset 列表，拼出来即可。
    """
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag or ""):
        return config.RELEASES_LATEST_URL
    name = "invoice-imposer-%s-win64.exe" % tag
    return "%s/releases/download/%s/%s" % (config.REPO_URL, tag, name)


def check():
    """返回 {current, latest, has_update, url, download_url}。"""
    latest = latest_tag()
    current = config.APP_VERSION
    return {
        "current": current,
        "latest": latest,
        "has_update": parse_version(latest) > parse_version(current),
        "url": config.RELEASES_LATEST_URL,
        "download_url": download_url(latest),
    }
