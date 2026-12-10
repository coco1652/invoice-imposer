# -*- coding: utf-8 -*-
"""临时文件与会话管理。

目录结构：
    %TEMP%\\invoice_imposer\\<pid>-<时间戳>\\
        in\\    上传的原始 PDF
        out\\   拼版结果
"""

import os
import shutil
import time
import uuid

from . import config


class Session:
    def __init__(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.dir = os.path.join(config.TMP_ROOT, "%d-%s" % (os.getpid(), stamp))
        self.in_dir = os.path.join(self.dir, "in")
        self.out_dir = os.path.join(self.dir, "out")
        os.makedirs(self.in_dir, exist_ok=True)
        os.makedirs(self.out_dir, exist_ok=True)
        self.files = {}          # id -> {id, name, path, bytes, pages, size_mm}
        self.jobs = {}           # job_id -> {path, name, stats}
        self.total_bytes = 0

    # ------------------------------------------------------------ 上传
    def add_upload(self, name, data):
        if len(self.files) >= config.MAX_FILES:
            raise ValueError("一次最多上传 %d 个文件" % config.MAX_FILES)
        if len(data) > config.MAX_FILE_BYTES:
            raise ValueError("文件 %s 为 %.1f MB，超过单文件 %d MB 限制"
                             % (name, len(data) / 1048576.0, config.MAX_FILE_BYTES // 1048576))
        if self.total_bytes + len(data) > config.MAX_TOTAL_BYTES:
            raise ValueError("本次上传总量已超过 %d MB，请分批处理"
                             % (config.MAX_TOTAL_BYTES // 1048576))

        file_id = uuid.uuid4().hex[:12]
        path = os.path.join(self.in_dir, file_id + ".pdf")
        with open(path, "wb") as fh:
            fh.write(data)
        self.total_bytes += len(data)
        record = {"id": file_id, "name": name, "path": path, "bytes": len(data)}
        self.files[file_id] = record
        return record

    def get_file(self, file_id):
        return self.files.get(file_id)

    def remove_file(self, file_id):
        record = self.files.pop(file_id, None)
        if record:
            self.total_bytes -= record["bytes"]
            try:
                os.remove(record["path"])
            except OSError:
                pass
        return record

    # ------------------------------------------------------------ 结果
    def new_job(self, name):
        job_id = uuid.uuid4().hex[:12]
        path = os.path.join(self.out_dir, job_id + ".pdf")
        self.jobs[job_id] = {"id": job_id, "path": path, "name": name, "stats": None}
        return self.jobs[job_id]

    def get_job(self, job_id):
        return self.jobs.get(job_id)

    # ------------------------------------------------------------ 清理
    def cleanup(self):
        """删除本会话目录；Windows 下句柄未释放时重试几次。"""
        for _ in range(3):
            try:
                shutil.rmtree(self.dir, ignore_errors=False)
                return True
            except FileNotFoundError:
                return True
            except OSError:
                time.sleep(0.2)
        shutil.rmtree(self.dir, ignore_errors=True)
        return False


def cleanup_stale():
    """启动时清理历史残留（超过 TTL 的旧会话目录与散落文件）。"""
    removed = 0
    if not os.path.isdir(config.TMP_ROOT):
        return removed
    now = time.time()
    for entry in os.listdir(config.TMP_ROOT):
        path = os.path.join(config.TMP_ROOT, entry)
        try:
            if now - os.path.getmtime(path) <= config.TMP_TTL:
                continue
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            else:
                os.remove(path)
            removed += 1
        except OSError:
            continue
    return removed
