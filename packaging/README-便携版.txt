ENDFIELD // SYSTEM MONITOR  v1.1.0  —  便携版
================================================

1. 双击「启动 HUD.bat」直接运行（它通过 launch.vbs 直接 CreateProcess，避免 Explorer 对未签名 exe 的 SmartScreen 拦截）；不需要安装 Python。
   不要直接双击 EndfieldHUD.exe：未签名 exe 双击可能触发 Windows SmartScreen。
2. 首次运行会在程序目录生成 data\config.json；城市、端口等改这里后重启。
3. 需要 CPU 温度/功耗时，双击「安装传感器服务.bat」，允许一次 UAC。
   不需要时双击「卸载传感器服务.bat」。
4. 退出：右上角 EXIT 按钮，或「停止 HUD.bat」。
5. 横竖屏：HUD 根据副屏当前分辨率自动切换；副屏在 Windows 设置中旋转为纵向后重启 HUD 即可。
6. 浏览器：使用本机 Chrome 或 Edge 的 app 模式；没有 Chrome 时自动用 Edge。
7. 本程序不联网上传数据；天气/AQI 只向 Open-Meteo 请求当前坐标。
8. 未签名/本地测试签名说明：
   - `EndfieldHUD.exe` 已用本机测试证书签名（CN=ENDFIELD HUD LOCAL TEST），但这台电脑信任、其他电脑默认不信任。
   - 对外分发只有购买 OV/EV 公共代码签名证书才能消除 SmartScreen；BAT/VBS 本身无法签名。
   - 若文件已有 Mark-of-the-Web，先右键 ZIP → 属性 → 勾选“解除锁定”，再解压；或解压后运行「解除下载锁定.bat」。
   - 当前版本不要直接双击 BAT；优先运行 `EndfieldHUD.exe`（本机签名有效）。
9. 传感器服务会以最高权限登录任务运行 sensorbridge.exe，用于读取 Lenovo WMI / RAPL / LHM；不安装时 CPU 温度/功耗可能不可用。

建议：先运行一次 HUD，确认画面正常，再安装传感器服务。
