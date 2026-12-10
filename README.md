# 发票拼版打印

**多张发票 PDF → A4 双联，一页两张，对半裁开即可报销。**

完全离线 · 不裁剪不拉伸 · 免费无会员 · MIT 开源

---

## 为什么做这个

因为工作原因，每个月都要打一沓发票去报销。常用的办公软件里，「一页两张」和 PDF 批量打印都锁在会员权益后面，界面也说不上顺手，用久了总觉得别扭。

索性自己写了一个：把几张发票拼到一张 A4 上，一页两张，裁开就能交。免费、离线、不限张数、不用登录，也没有任何「升级解锁」。

![界面预览](docs/screenshot.png)

## 它做什么

把一张或多张发票 PDF 拼成 **A4 纵向上下双联**，一页两张。打印后对折一下、沿折痕裁开，得到两张标准 A5 发票。

```
A4 297mm
┌─────────────────────┐
│                     │
│   发票 1（A5）      │  148.5mm
│                     │
├┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┤ ← 对折线，上下各 148.5mm
│                     │
│   发票 2（A5）      │  148.5mm
│                     │
└─────────────────────┘
```

### 核心原则：不动发票的任何内容

| 不做 | 说明 |
|---|---|
| **不裁剪** | 发票自带的留白属于它的版面，原样保留 |
| **不拉伸** | 宽高用同一个缩放比 |
| **不放大** | 缩放比永远 ≤ 100% |
| **不旋转** | 不会为了填满而把票转 90° |

只做两件事：**等比缩放** + **居中**。

## 特性

- **绿色免安装**：一个 exe，双击即用，不用装 Python、不用装依赖、不写注册表
- **独立窗口**：借系统 Edge 的 `--app` 模式开无地址栏窗口，看着就是个普通软件；没有 Edge 时自动退回默认浏览器
- **检查更新**：启动后自动查一次（每天最多一次），有新版本顶栏按钮变橙；点一下直接下载最新版 exe，不用去发布页找。已下载的文件仍需自己替换
- **完全离线**：程序只绑定 `127.0.0.1`，不上传、不统计、不加载任何外部资源。**唯一例外是更新检查**：默认每天启动时查一次 GitHub 的版本号，不上传任何数据；可在「更新日志」页关掉，关掉后完全不联网
- **图章不丢**：电子发票的红色专用章、右侧「下载次数」标签常是 PDF 注释，先烘焙成页面内容再嵌入
- **对折裁开**：单张发票是 A5，正好等于 A4 对半分。打印后对折一下沿折痕裁，不需要在 PDF 里画辅助线
- **留白可调**：0–15mm，默认 10mm；留白 0 时 A5 发票 100% 原大铺满半张
- **奇数张不凑数**：末页下半联留空，不补白页
- **走干净**：关闭页面即退出服务并删除临时文件，不留后台进程

## 下载即用（推荐，给不想折腾的人）

到 [Releases](https://github.com/coco1652/invoice-imposer/releases/latest) 下载 **`invoice-imposer-v*-win64.exe`**，放到任意文件夹（桌面也行），双击打开。

> 文件名是英文的，因为 GitHub 的 Release 附件不支持中文名（会被强制改成 `default.exe`）。程序本身是中文界面，窗口标题是「发票拼版打印」。

不需要装 Python，不需要装依赖，不写注册表，删掉文件就是卸载。

**首次运行会有两个拦截，都是正常的：**

1. **Windows SmartScreen** 提示「已保护你的电脑」——点「更多信息」→「仍要运行」。
   原因：exe 没有买代码签名证书（几千元/年），不是有病毒。
2. **杀毒软件可能误报**。PyInstaller 打的包容易被启发式规则误伤。如果被拦：
   - 火绒：主界面 → 防护中心 → 信任区 → 添加文件，选中 `发票拼版打印.exe`
   - 360：弹出提示时选「允许程序运行」并加入信任
   - 也可以先用下面的源码方式跑，功能完全一样

**校验文件完整性**（可选）：同目录 `sha256.txt` 里有官方校验值。

```powershell
Get-FileHash .\invoice-imposer-v0.2.0-win64.exe -Algorithm SHA256
```

## 从源码运行（给开发者和被误报拦住的用户）

需要 Windows + Python 3.10 以上。

```bash
git clone https://github.com/coco1652/invoice-imposer.git
cd invoice-imposer
```

1. 双击 **`安装依赖.bat`**（只装 PyMuPDF 1.28.2）
2. 双击 **`启动.bat`**（不想看黑窗口就用 `静默启动.vbs`）
3. 把发票 PDF 拖进页面，点「生成拼版」
4. 下载或直接打印，**打印时选 A4、缩放 100%，不要选「适合页面」**
5. 对折一下，沿折痕裁开，上半张下半张各是一张 A5 发票

手动跑也行：

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```

## 自己打包

```bash
.venv\Scripts\pip install -r build\requirements-build.txt
.venv\Scripts\python tools\make_icon.py
.venv\Scripts\python -m PyInstaller build\invoice_imposer.spec --noconfirm --workpath .build-tmp --distpath dist
```

产物在 `dist\发票拼版打印.exe`，单文件约 28 MB。冷启动实测：本机热态 0.8 秒，
刚下载首次运行 1.7 秒（含杀软扫描新文件）。

打 tag（`v*`）会自动触发 [GitHub Actions](.github/workflows/build.yml) 构建并挂到 Release。

## 项目结构

```
invoice-imposer/
├── app.py                    入口：选端口 → 起服务 → 开 Edge 应用窗口 → 窗口关闭即退出
├── invoice_imposer/
│   ├── config.py             A4 常量、默认参数、限制、路径（区分源码/打包两种形态）
│   ├── layout.py             纯几何：槽位矩形、缩放比、居中（不含 fitz，可单测）
│   ├── pdf_engine.py         解析、注释烘焙、拼版、写出
│   ├── storage.py            临时目录、job 生命周期、过期清理
│   └── server.py             路由、静态文件、API、Origin 校验
├── web/                      原生 HTML / CSS / JS，无构建、无 CDN
├── build/                    打包配置：spec、图标、版本信息、构建依赖
├── tools/make_icon.py        纯 Python 生成 ico（不依赖 Pillow）
├── tests/smoke_test.py       冒烟测试（89 项）
├── .github/workflows/        CI：打 tag 自动出 exe 并发布
├── 启动.bat / 静默启动.vbs / 安装依赖.bat
└── 输出/                     成品副本（git 忽略）
```

**技术栈**：Python 3 + PyMuPDF（锁 `1.28.2`，2.x 会拖进 180 MB 用不上的依赖）+ 标准库 `http.server` + 原生前端。

## 测试

```bash
.venv\Scripts\python.exe tests\smoke_test.py
```

覆盖版式几何、内容完整性（逐张比对文字，确认一字不少）、横纵比例一致（未被拉伸）、奇数张、留白参数、对折裁开不切断发票、异常处理、版本一致性、绿色版配套、检查更新。

> 仓库里不含真实发票样本。缺少样本时，「真实发票」相关用例会自动跳过。

## 欢迎一起开发

作者学识浅薄，现在这些功能只是刚好够自己用。欢迎有兴趣的伙伴一起协作、优化、升级——不限于发票，任何想法都可以聊。

Issue、PR、吐槽都欢迎。提 PR 前麻烦跑一下 `tests/smoke_test.py`，保持全绿。

## 已知限制

- 只支持 PDF；OFD 请先用税务 App 或 WPS 导出
- 高度超过半页（148.5mm）的发票会被等比缩小
- 留白大于 0 时，A5 发票必然被缩小（半张只有 148.5mm 高，留白只能从发票尺寸里让出来）
- 仅支持 Windows（Windows 10 1803 以上 / Windows 11）
- 绿色版界面依赖系统 Edge 内核；极少数没有 Edge 的机器会退回默认浏览器打开
- exe 未做代码签名，首次运行会有 SmartScreen 提示，且可能被部分杀软误报

## 许可

[MIT](LICENSE) © 2026 coco
