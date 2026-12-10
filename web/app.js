/* 发票拼版打印 —— 前端交互 */

(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };

  var el = {
    dropzone: $("dropzone"),
    fileInput: $("fileInput"),
    fileList: $("fileList"),
    listTip: $("listTip"),
    fileCount: $("fileCount"),
    geomHint: $("geomHint"),
    marginRange: $("marginRange"),
    marginNum: $("marginNum"),
    scaleNote: $("scaleNote"),
    btnUpdate: $("btnUpdate"),
    autoUpdate: $("autoUpdate"),
    btnGenerate: $("btnGenerate"),
    btnClear: $("btnClear"),
    status: $("status"),
    result: $("result"),
    statLine: $("statLine"),
    chips: $("chips"),
    preview: $("preview"),
    btnDownload: $("btnDownload"),
    btnOpen: $("btnOpen"),
    btnPrint: $("btnPrint"),
    btnSystem: $("btnSystem"),
    savedPath: $("savedPath"),
    toast: $("toast"),
    btnHelp: $("btnHelp"),
    btnChangelog: $("btnChangelog"),
    helpMask: $("helpMask"),
    helpModal: $("helpModal"),
    helpClose: $("helpClose"),
    helpOk: $("helpOk"),
    helpNever: $("helpNever")
  };

  var HELP_KEY = "fapiao.help.hidden";
  var TAB_ORDER = ["intro", "about", "usage", "log"];

  var files = [];
  var busy = false;
  var current = null;
  var dragIndex = -1;
  var toastTimer = null;

  /* ------------------------------------------------------------ 工具 */
  function toast(message, bad) {
    el.toast.textContent = message;
    el.toast.className = "toast show" + (bad ? " bad" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.toast.className = "toast";
    }, bad ? 6000 : 2600);
  }

  function fmtSize(bytes) {
    if (!bytes) return "0 KB";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KB";
    return (bytes / 1048576).toFixed(1) + " MB";
  }

  function setStatus(text, kind) {
    el.status.textContent = text || "";
    el.status.className = "status" + (kind ? " " + kind : "");
  }

  /* ------------------------------------------------------------ 参数 */
  function readOptions() {
    return {
      margin_mm: parseFloat(el.marginNum.value) || 0
    };
  }

  function mm(v) {
    return (Math.abs(v - Math.round(v)) < 0.05 ? v.toFixed(0) : v.toFixed(1));
  }

  /* A4 对半 = 两张 A5（210 × 148.5mm），与留白无关 */
  var HALF_MM = 148.5;

  function updateGeom() {
    var m = Math.max(0, Math.min(15, parseFloat(el.marginNum.value) || 0));
    var slotW = 210 - 2 * m;
    var slotH = HALF_MM - 2 * m;
    el.geomHint.textContent = "A4 对半 = 两张 A5 · 210 × " + HALF_MM + " mm";
    if (slotW <= 0 || slotH <= 0) {
      el.scaleNote.textContent = "留白过大，半张纸里放不下了";
      return;
    }
    var sA5 = Math.min(1, slotW / 210, slotH / HALF_MM);
    var s140 = Math.min(1, slotW / 210, slotH / 140);
    el.scaleNote.textContent =
      "留白 " + mm(m) + "mm：A5 发票缩至 " + Math.round(sA5 * 100) + "%，" +
      "210×140 发票缩至 " + Math.round(s140 * 100) + "%" +
      (m === 0 ? "（100% 即原始大小）" : "（居中放置）");
  }

  function bindNumber(range, num) {
    range.addEventListener("input", function () {
      num.value = range.value;
      updateGeom();
    });
    num.addEventListener("input", function () {
      var v = parseFloat(num.value);
      if (isNaN(v)) return;
      v = Math.max(parseFloat(num.min), Math.min(parseFloat(num.max), v));
      range.value = v;
      updateGeom();
    });
    num.addEventListener("blur", function () {
      var v = Math.max(parseFloat(num.min), Math.min(parseFloat(num.max), parseFloat(num.value) || 0));
      num.value = v;
      range.value = v;
      updateGeom();
    });
  }

  bindNumber(el.marginRange, el.marginNum);
  updateGeom();

  /* ------------------------------------------------------------ 列表渲染 */
  function render() {
    el.fileList.innerHTML = "";

    files.forEach(function (f, i) {
      var li = document.createElement("li");
      li.className = "row";
      li.draggable = true;
      li.dataset.index = String(i);

      var idx = document.createElement("span");
      idx.className = "idx";
      idx.textContent = String(i + 1);

      var name = document.createElement("span");
      name.className = "fname";
      name.textContent = f.name;
      name.title = f.name;

      var meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = f.pages + " 页 · " + f.size_mm[0] + "×" + f.size_mm[1] + " mm";

      li.appendChild(idx);
      li.appendChild(name);

      if (f.size_mm[1] > 148.5 || f.size_mm[0] > 210) {
        var tag = document.createElement("span");
        tag.className = "tag";
        tag.textContent = "超出半页 · 等比缩至 " +
          Math.round(Math.min(210 / f.size_mm[0], 148.5 / f.size_mm[1]) * 100) + "%";
        li.appendChild(tag);
      }

      li.appendChild(meta);

      var del = document.createElement("button");
      del.className = "del";
      del.type = "button";
      del.title = "移除";
      del.textContent = "×";
      del.addEventListener("click", function (ev) {
        ev.stopPropagation();
        removeFile(f.id);
      });
      li.appendChild(del);

      li.addEventListener("dragstart", function (ev) {
        dragIndex = i;
        li.classList.add("dragging");
        try { ev.dataTransfer.setData("text/plain", String(i)); } catch (e) {}
        ev.dataTransfer.effectAllowed = "move";
      });
      li.addEventListener("dragend", function () {
        dragIndex = -1;
        li.classList.remove("dragging");
        Array.prototype.forEach.call(el.fileList.children, function (n) { n.classList.remove("over"); });
      });
      li.addEventListener("dragover", function (ev) {
        ev.preventDefault();
        ev.dataTransfer.dropEffect = "move";
        li.classList.add("over");
      });
      li.addEventListener("dragleave", function () { li.classList.remove("over"); });
      li.addEventListener("drop", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        li.classList.remove("over");
        var from = dragIndex;
        if (from < 0) {
          var raw = ev.dataTransfer.getData("text/plain");
          from = raw === "" ? -1 : parseInt(raw, 10);
        }
        if (from < 0 || from === i || isNaN(from)) return;
        var moved = files.splice(from, 1)[0];
        files.splice(i, 0, moved);
        render();
      });

      el.fileList.appendChild(li);
    });

    var totalPages = files.reduce(function (s, f) { return s + f.pages; }, 0);
    el.fileCount.textContent = files.length
      ? files.length + " 个文件 · 共 " + totalPages + " 页"
      : "还没有文件";
    el.listTip.hidden = files.length < 2;
    el.btnGenerate.disabled = busy || files.length === 0;
    el.btnClear.disabled = busy || files.length === 0;
    el.btnGenerate.textContent = busy ? "正在生成…" : "生成拼版";
  }

  /* ------------------------------------------------------------ 上传 */
  function addFiles(list) {
    var picked = Array.prototype.slice.call(list);
    var pdfs = picked.filter(function (f) {
      return /\.pdf$/i.test(f.name) || f.type === "application/pdf";
    });
    var dropped = picked.length - pdfs.length;
    if (dropped > 0) toast("已忽略 " + dropped + " 个非 PDF 文件", true);
    if (!pdfs.length) {
      if (!dropped) toast("请选择 PDF 文件", true);
      return;
    }
    uploadSequential(pdfs, 0);
  }

  function uploadSequential(pdfs, index) {
    if (index >= pdfs.length) {
      el.dropzone.classList.remove("busy");
      setStatus("");
      render();
      return;
    }
    var file = pdfs[index];
    el.dropzone.classList.add("busy");
    setStatus("正在上传 " + (index + 1) + "/" + pdfs.length + "：" + file.name, "busy");

    fetch("/api/upload?name=" + encodeURIComponent(file.name), {
      method: "POST",
      body: file,
      headers: { "Content-Type": "application/pdf" }
    })
      .then(function (res) { return res.json().then(function (data) { return { res: res, data: data }; }); })
      .then(function (out) {
        if (!out.res.ok || !out.data.ok) {
          var msg = out.data.error || "上传失败";
          if (out.data.file) msg = out.data.file + "：" + msg;
          toast(msg, true);
        } else {
          files.push(out.data);
          render();
        }
      })
      .catch(function () {
        toast("上传 " + file.name + " 时网络出错，服务可能已退出", true);
      })
      .then(function () {
        uploadSequential(pdfs, index + 1);
      });
  }

  function removeFile(id) {
    files = files.filter(function (f) { return f.id !== id; });
    render();
    fetch("/api/remove", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id })
    }).catch(function () {});
    if (!files.length) {
      el.result.hidden = true;
      setStatus("");
    }
  }

  /* ------------------------------------------------------------ 拖拽上传 */
  el.dropzone.addEventListener("click", function () { el.fileInput.click(); });
  el.dropzone.addEventListener("keydown", function (ev) {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      el.fileInput.click();
    }
  });
  el.fileInput.addEventListener("change", function () {
    if (el.fileInput.files && el.fileInput.files.length) addFiles(el.fileInput.files);
    el.fileInput.value = "";
  });

  ["dragenter", "dragover"].forEach(function (type) {
    el.dropzone.addEventListener(type, function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      el.dropzone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach(function (type) {
    el.dropzone.addEventListener(type, function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      el.dropzone.classList.remove("dragover");
    });
  });
  el.dropzone.addEventListener("drop", function (ev) {
    if (ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files.length) {
      addFiles(ev.dataTransfer.files);
    }
  });
  window.addEventListener("dragover", function (ev) { ev.preventDefault(); });
  window.addEventListener("drop", function (ev) { ev.preventDefault(); });

  /* ------------------------------------------------------------ 生成 */
  el.btnClear.addEventListener("click", function () {
    files.forEach(function (f) {
      fetch("/api/remove", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: f.id })
      }).catch(function () {});
    });
    files = [];
    current = null;
    el.result.hidden = true;
    setStatus("");
    render();
  });

  el.btnGenerate.addEventListener("click", function () {
    if (busy || !files.length) return;
    busy = true;
    render();
    setStatus("正在拼版，请稍候…", "busy");

    fetch("/api/merge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ids: files.map(function (f) { return f.id; }),
        options: readOptions()
      })
    })
      .then(function (res) { return res.json().then(function (data) { return { res: res, data: data }; }); })
      .then(function (out) {
        if (!out.data.ok) {
          var msg = out.data.error || "生成失败";
          if (out.data.file) msg = out.data.file + "：" + msg;
          setStatus(msg, "error");
          toast(msg, true);
          return;
        }
        current = out.data;
        showResult(out.data);
        setStatus("已生成 " + out.data.stats.out_pages + " 页 A4", "");
      })
      .catch(function () {
        setStatus("生成失败，服务可能已退出", "error");
        toast("生成失败，服务可能已退出", true);
      })
      .then(function () {
        busy = false;
        render();
      });
  });

  function showResult(data) {
    var s = data.stats;
    var scale;
    if (s.scale_min >= 0.9999 && s.scale_max >= 0.9999) {
      scale = "原始大小";
    } else if (Math.abs(s.scale_max - s.scale_min) < 0.002) {
      scale = Math.round(s.scale_min * 100) + "%";
    } else {
      scale = Math.round(s.scale_min * 100) + "–" + Math.round(s.scale_max * 100) + "%";
    }

    el.chips.innerHTML = "";
    [
      ["发票", s.files + " 个"],
      ["原页", s.in_pages + " 页"],
      ["输出", s.out_pages + " 页 A4"],
      ["缩放", scale],
      ["体积", fmtSize(s.bytes)]
    ].forEach(function (pair) {
      var span = document.createElement("span");
      span.className = "chip";
      span.innerHTML = pair[0] + " <b>" + pair[1] + "</b>";
      el.chips.appendChild(span);
    });

    if (s.shrunk > 0) {
      var t = document.createElement("span");
      t.className = "chip";
      t.innerHTML = "等比缩小 <b>" + s.shrunk + " 张</b>";
      el.chips.appendChild(t);
    }
    if (s.in_pages % 2 === 1) {
      var o = document.createElement("span");
      o.className = "chip";
      o.innerHTML = "奇数张 <b>末页下半留空</b>";
      el.chips.appendChild(o);
    }

    el.statLine.textContent = data.name;
    el.preview.src = data.previewUrl + "#view=FitH&toolbar=1";
    el.result.hidden = false;
    el.savedPath.textContent = s.saved_to ? "另存一份：" + s.saved_to : "";
    el.result.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  el.btnDownload.addEventListener("click", function () {
    if (current) window.location.href = current.downloadUrl;
  });

  el.btnOpen.addEventListener("click", function () {
    if (current) window.open(current.previewUrl, "_blank");
  });

  el.btnPrint.addEventListener("click", function () {
    if (!current) return;
    var win = null;
    try {
      win = el.preview.contentWindow;
      if (win) {
        win.focus();
        win.print();
        return;
      }
    } catch (e) { /* 落到下面的兜底 */ }
    window.open(current.previewUrl, "_blank");
    toast("已在新窗口打开，按 Ctrl+P 打印");
  });

  /* 内嵌窗口里打印不一定听话，留一条「交给系统 PDF 阅读器」的路 */
  el.btnSystem.addEventListener("click", function () {
    if (!current) return;
    fetch("/api/open", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: current.jobId })
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (!data.ok) toast(data.error || "没能打开", true);
      })
      .catch(function () { toast("没能打开，请改用「下载 PDF」", true); });
  });

  /* ------------------------------------------------------------ 说明窗 */
  var helpTab = "intro";

  function tabButtons() {
    return Array.prototype.slice.call(el.helpModal.querySelectorAll(".tab"));
  }

  function panes() {
    return Array.prototype.slice.call(el.helpModal.querySelectorAll(".pane"));
  }

  function switchTab(name) {
    if (TAB_ORDER.indexOf(name) < 0) name = "intro";
    helpTab = name;
    tabButtons().forEach(function (b) {
      var on = b.dataset.tab === name;
      b.classList.toggle("is-on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    panes().forEach(function (p) {
      p.hidden = p.dataset.pane !== name;
    });
    el.helpModal.querySelector(".modal-body").scrollTop = 0;
  }

  function showHelp(name) {
    switchTab(name || "intro");
    el.helpMask.hidden = false;
    document.body.style.overflow = "hidden";
    el.helpNever.checked = localStorage.getItem(HELP_KEY) === "1";
    el.helpModal.focus();
  }

  function hideHelp() {
    el.helpMask.hidden = true;
    document.body.style.overflow = "";
    if (el.helpNever.checked) {
      localStorage.setItem(HELP_KEY, "1");
    } else {
      localStorage.removeItem(HELP_KEY);
    }
  }

  el.btnHelp.addEventListener("click", function () { showHelp("usage"); });
  el.btnChangelog.addEventListener("click", function () { showHelp("log"); });
  el.helpClose.addEventListener("click", hideHelp);
  el.helpOk.addEventListener("click", hideHelp);
  el.helpMask.addEventListener("click", function (ev) {
    if (ev.target === el.helpMask) hideHelp();
  });
  tabButtons().forEach(function (b) {
    b.addEventListener("click", function () { switchTab(b.dataset.tab); });
  });

  document.addEventListener("keydown", function (ev) {
    if (el.helpMask.hidden) return;
    if (ev.key === "Escape") { hideHelp(); return; }
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
      var i = TAB_ORDER.indexOf(helpTab);
      var next = ev.key === "ArrowRight" ? i + 1 : i - 1;
      if (next < 0) next = TAB_ORDER.length - 1;
      if (next >= TAB_ORDER.length) next = 0;
      switchTab(TAB_ORDER[next]);
      ev.preventDefault();
    }
  });

  /* 打开就弹一次说明；勾了「不再自动弹出」之后就不再打扰。
     #intro / #about / #usage / #log 可直接定位到某一页，
     #help、#changelog 作为旧链接的别名保留。 */
  (function () {
    var hash = location.hash.replace(/^#/, "");
    var alias = { help: "usage", changelog: "log" };
    if (alias[hash]) hash = alias[hash];
    if (TAB_ORDER.indexOf(hash) >= 0) {
      showHelp(hash);
    } else if (localStorage.getItem(HELP_KEY) !== "1") {
      showHelp("intro");
    }
  })();

  /* ------------------------------------------------------------ 检查更新
     默认启动时静默查一次（每天最多一次），有新版本按钮自己变橙。
     手动点按钮永远强制重新查。可在说明窗里关掉自动检查。 */
  var UPDATE_AUTO_KEY = "fapiao.update.auto";
  var UPDATE_CACHE_KEY = "fapiao.update.cache";
  var UPDATE_DAY_MS = 24 * 3600 * 1000;
  var updateState = "idle";       // idle | checking | available | done | failed
  var latestTag = "";             // 检查到的最新版本号，用来拼 exe 直达地址

  function setUpdateButton(state, text) {
    updateState = state;
    el.btnUpdate.textContent = text;
    el.btnUpdate.classList.toggle("has-update", state === "available");
    el.btnUpdate.disabled = state === "checking";
  }

  function autoEnabled() {
    return localStorage.getItem(UPDATE_AUTO_KEY) !== "0";
  }

  function readUpdateCache() {
    try { return JSON.parse(localStorage.getItem(UPDATE_CACHE_KEY) || "null"); }
    catch (e) { return null; }
  }

  function showUpdateResult(data, silent) {
    latestTag = data.latest || "";
    if (data.has_update) {
      setUpdateButton("available", "有新版本可更新 " + data.latest);
      if (!silent) toast("发现新版本 " + data.latest + "，再点按钮直接下载");
    } else {
      setUpdateButton("done", "已是最新版本");
      if (!silent) toast("当前已是最新版本 " + data.current);
    }
    try {
      localStorage.setItem(UPDATE_CACHE_KEY, JSON.stringify({
        at: Date.now(), latest: data.latest, has_update: data.has_update
      }));
    } catch (e) {}
  }

  function checkUpdate(silent) {
    if (updateState === "checking") return;

    /* 有新版本时，再点一次 = 直接下载最新版 exe */
    if (updateState === "available" && !silent) {
      fetch("/api/open-release", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tag: latestTag })
      })
        .then(function (res) { return res.json(); })
        .then(function (data) {
          if (!data.ok) toast(data.error || "没能打开浏览器", true);
        })
        .catch(function () { toast("没能打开浏览器", true); });
      return;
    }

    setUpdateButton("checking", "检查中…");
    fetch("/api/check-update", { method: "POST" })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (!data.ok) {
          setUpdateButton("failed", "检查失败，重试");
          if (!silent) toast(data.error || "检查失败", true);
          return;
        }
        showUpdateResult(data, silent);
      })
      .catch(function () {
        setUpdateButton("failed", "检查失败，重试");
        if (!silent) toast("连不上 GitHub，请稍后再试", true);
      });
  }

  el.btnUpdate.addEventListener("click", function () { checkUpdate(false); });

  /* 说明窗里的开关 */
  if (el.autoUpdate) {
    el.autoUpdate.checked = autoEnabled();
    el.autoUpdate.addEventListener("change", function () {
      localStorage.setItem(UPDATE_AUTO_KEY, el.autoUpdate.checked ? "1" : "0");
      if (!el.autoUpdate.checked) {
        try { localStorage.removeItem(UPDATE_CACHE_KEY); } catch (e) {}
        setUpdateButton("idle", "检查更新");
      }
      toast(el.autoUpdate.checked ? "已开启启动检查" : "已关闭启动检查");
    });
  }

  /* 启动时：先用昨天的缓存把按钮点亮，再按天静默复查 */
  (function initUpdate() {
    if (!autoEnabled()) return;
    var cache = readUpdateCache();
    if (cache && cache.has_update) {
      latestTag = cache.latest || "";
      setUpdateButton("available", "有新版本可更新 " + cache.latest);
    }
    if (!cache || Date.now() - cache.at > UPDATE_DAY_MS) {
      setTimeout(function () { checkUpdate(true); }, 900);
    }
  })();

  /* ------------------------------------------------------------ 心跳与退出 */
  function heartbeat() {
    fetch("/api/heartbeat", { method: "POST" }).catch(function () {});
  }
  heartbeat();                                    // 立即报到：刷新页面时取消即将发生的退出
  setInterval(heartbeat, 4000);

  window.addEventListener("pagehide", function () {
    try { navigator.sendBeacon("/api/shutdown"); } catch (e) {}
  });

  render();
})();
