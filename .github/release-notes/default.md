## 绿色免安装

下载下面的 **`invoice-imposer-v*-win64.exe`**，放到任意文件夹（桌面也行），双击打开。

> 文件名是英文的：GitHub 的 Release 附件不支持中文名，非 ASCII 会被强制改成 `default.exe`。
> 程序本身是中文界面，窗口标题是「发票拼版打印」。
不需要装 Python，不需要装任何依赖，不写注册表，删掉文件就是卸载。

**首次运行会有两个拦截，都是正常的：**

1. **SmartScreen 提示「已保护你的电脑」** —— 点「更多信息」→「仍要运行」。
   exe 没有买代码签名证书（几千元/年），不是有病毒。
2. **杀软可能误报** —— PyInstaller 打的包容易被启发式规则误伤。被拦时加进信任区即可，
   或者改用源码方式运行，功能完全一样。

### 校验完整性（可选）

同目录 `sha256.txt` 里有官方校验值：

```powershell
Get-FileHash .\invoice-imposer-v*-win64.exe -Algorithm SHA256
```

### 系统要求

Windows 10 1803 以上 / Windows 11，64 位。界面用系统自带的 Edge 内核显示，
没有 Edge 的机器会自动退回默认浏览器打开。
