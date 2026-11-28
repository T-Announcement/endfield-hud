# ENDFIELD // SYSTEM MONITOR

一个常驻副屏的本地系统监控 HUD。界面是 **黄 / 白 / 黑** 的《明日方舟：终末地》式轻工业科幻风，顶部使用官方 ENDFIELD 标识。

横屏（1680×1050）：

![preview](docs/preview.png)

竖屏（1050×1680，副屏旋转为纵向时自动切换）：

![portrait](docs/preview_portrait.png)

> 当前实机：**MSI Afterburner 应用已关闭**；CPU 温度来自 Lenovo GameZone WMI，CPU 功耗来自 Intel RAPL，GPU 来自 LibreHardwareMonitor / `nvidia-smi`，footer `SENSOR BRIDGE OK`。RTSS 作为游戏 FPS 采集器在 HUD 启动时静默启动（先于游戏）。RUNTIME 新增 **总功率**：AC 下用 CPU+GPU+平台估算并标 `EST`；电池供电时用电池放电功率标 `BATT`。当前约 73–128W。

## 能看什么

| 区域 | 内容 |
|---|---|
| 时间 | 本地时间（时:分 + 秒）、日期/星期、年内第几天、ISO 周、日出/日落 |
| 天气 | 当前温度（右侧显示天气现象与城市）、体感、湿度、风速、空气质量 AQI、极端天气预警、未来 5 天高低温（北京·海淀，可改）；左侧 5 项指标与右侧 5 天预报分栏对齐 |
| CPU | 总占用环形表、90 秒曲线、封装温度、功率、峰值频率、24 线程逐核占用 |
| GPU | 占用环形表、90 秒曲线、核心温度、功率、核心频率、显存分布条 |
| 内存 | `RAM`、`VRAM / 显存` 占用条；下方细线分隔的系统硬盘占用横条，每排最多 4 个、按硬盘数量动态排列，≥90% 标红；不再显示“物理内存/帧缓冲”文字 |
| 温度 | CPU / GPU 温度大数字与黄色分段温度条；已去掉 FAN/LIMIT |
| 运行状态 | 开机时间、已运行时长、**总功率（AC 估算 / 电池实际）** |
| 帧率 | 主屏 3D 程序 FPS；FPS 面板右上角有 **SCREEN 下拉框**，可选择任意显示器，显示该屏的帧率或刷新率；RTSS 在 HUD 启动时静默启动，先于游戏。无游戏时显示所选屏刷新率。标题自动切换 `FRAME RATE / 帧率` 与 `REFRESH RATE / 刷新率` |
| 音频 | 独立黑色面板：WASAPI loopback、56 段频谱、4096 FFT、60Hz–16kHz、逐段 AGC |
| 网络 | 独立黑色面板：接口/SSID/信号/频段、上下行 Mbps、PING、链路速率、IP |
| 顶栏 | 右侧小型 `EXIT / 退出`，黑底黄边，不破坏滚动字；点击后先确认，再关闭本地服务与 HUD 窗口 |

## 横竖屏自动切换

HUD 按**副屏当前分辨率的长宽比**自动判断：

- 副屏横向（如 1680×1050）：三列横版。
- 副屏纵向（如 1050×1680）：自动切换为两列四行竖版：
  - 第 1 行：时间 / 天气
  - 第 2 行：CPU / GPU
  - 第 3 行：温度 / 存储
  - 第 4 行：帧率 / 运行状态
  - 底部：系统音频 / 网络
- 竖版下天气指标与 5 天预报拉满高度、CPU/GPU 曲线扩展、存储贴底，保留全部功能。
- 在 Windows 设置里把副屏旋转为纵向，然后重新启动 HUD 即可；不需要改配置。

## 帧率屏幕选择

FPS 面板右上角 `SCREEN` 下拉框自动列出当前所有显示器：

- `PRIMARY 2560×1440`、`DISPLAY 2 1680×1050` 等。
- 选中哪块屏，就按哪块屏的窗口 PID 过滤 RTSS；没有 3D 程序时显示该屏刷新率（例如 DISPLAY 2 的 165Hz）。
- 选择通过 `POST /api/fps_screen` 写入配置 `fps.screen`，重启 HUD 后保持。
- 默认 `fps.screen=0`（PRIMARY）；API 测试已切换到 DISPLAY 2 并正确显示 165Hz。

## 后台占用优化

- SSE 推送从 20Hz 降到 **10Hz**，减少重复遥测帧和浏览器解析。
- 音频播放静音时**跳过 FFT**，只做衰减显示；无声音时 HUD Python 进程约 **5%** 单核（此前约 10%）。
- 硬盘枚举/容量缓存 **5 秒**，进程计数缓存 **5 秒**，RTSS 进程检测缓存 **2 秒**。
- 指标仍每秒采集一次；音频/图表视觉更新 10Hz；不影响读数。

## 直接读传感器

- **CPU 温度/频率**：最高权限传感器桥读 **Lenovo GameZone WMI**（`GetCPUTemp` / `GetCpuFrequency`）。
- **CPU 功耗**：Intel RAPL（MSR `0x606`/`0x611` 能量差）；当前约 30–82W。
- **GPU**：LHM 传感器桥；`nvidia-smi` 兜底。
- **总功率**：AC 下没有标准墙插功率 API，使用 **CPU + GPU + 平台模型**（18W + 6% 动态）估算，UI 标 `EST`；电池供电时用 `BatteryStatus.DischargeRate` 实际总功率，标 `BATT`。当前约 73–128W。
- **天气/空气质量**：Open-Meteo forecast（6 天，显示未来 5 天）+ air-quality（US AQI、PM2.5/PM10）。极端天气预警是本地规则（高温/低温/大风/暴雨/雷暴/AQI），不是气象台官方预警。
- **CPU 占用/内存/网络/音频**：`psutil`、Win32、WASAPI，不依赖第三方监控程序。
- **FPS**：RTSS 作为可选 FPS 采集器，HUD 启动时静默启动，先于游戏；`fps.auto_start_rtss=false` 可关闭，只显示主屏刷新率。

## 安装与分发：为什么选便携版

这个 HUD 是**单机小工具**，没有常驻系统服务；唯一需要管理员权限的是可选的传感器桥。因此当前选 **便携版（直接下载应用程序）**，而不是完整安装包：

- 便携版不写 Program Files/注册表，不申请全局权限；下载解压即可运行。
- 唯一的 UAC 出现在「安装传感器服务.bat」，用于 CPU 温度/功耗/GPU 读取；不安装也能运行（只是传感器可能为空）。
- 不需要安装器读取硬件信息、不需要卸载残留；配置和日志都在程序自己的 `data\` 目录。
- 如果以后要商业化安装包，再考虑签名 EXE + Inno Setup/MSI；当前阶段用便携版更符合这个工具的使用方式。

便携包：

```text
dist\ENDFIELD-HUD-Portable-1.1.0.zip
```

解压后：

1. 双击「启动 HUD.bat」或 `EndfieldHUD.exe` 直接运行，不需要 Python。
2. 首次运行生成 `data\config.json`；城市、端口、显示模式在这里改。
3. 需要 CPU 温度/功耗时，双击「安装传感器服务.bat」，允许一次 UAC。
4. 退出：右上角 **EXIT**（默认先确认），或「停止 HUD.bat」。
5. 不需要时运行「卸载传感器服务.bat」。
6. 使用本机 Chrome 或 Edge 的 app 模式；没有 Chrome 时自动用 Edge。

开发/源码运行仍可用 `D:\anaconda\pythonw.exe launch.pyw`。

> `EndfieldHUD.exe` 已用本机测试证书签名（`CN=ENDFIELD HUD LOCAL TEST`，时间戳 DigiCert）；本机 `Valid`，但其他机器默认不信任。对外分发仍需公共 OV/EV 证书。传感器服务是最高权限登录任务，安装脚本会注册 `EndfieldHUD-Sensor`。

## 配置

打包版编辑 `data\config.json`，源码版编辑根目录 `config.json`，重启 HUD：

| 字段 | 默认 | 说明 |
|---|---|---|
| `port` | `8765` | 本地 HTTP 端口 |
| `weather.city` | `北京 · 海淀` | 城市名 |
| `weather.latitude/longitude` | `39.98 / 116.31` | Open-Meteo 坐标 |
| `weather.timezone` | `Asia/Shanghai` | 天气/日出日落的 IANA 时区；时钟显示系统本地时间 |
| `afterburner.auto_start` | `false` | HUD 不再拉起 AB |
| `fps.auto_start_rtss` | `true` | HUD 启动时静默拉起 RTSS，保证游戏前已挂钩 |
| `fps.screen` | `0` | FPS 来源显示器索引；`0` 为 PRIMARY，UI 下拉框自动写回 |
| `display.mode` | `secondary` | `secondary` / `primary` / 索引 |
| `display.fullscreen` | `true` | 无标题栏全屏；横竖由屏幕分辨率自动判断 |
| `audio.enabled` | `true` | 关闭后音频显示 NO SIGNAL |
| `fps_ignore` | 浏览器/桌面 | 不把 HUD 自身当游戏 |

## 日程 / Agenda

天气面板右上角的 `AGENDA` / `WEATHER` 可以在天气和日程之间切换；默认每 **3 分钟**自动切换一次，手动切换会重新计时。右上角的 `AUTO` 下拉可以选择 1/3/5/10/15/30 分钟。

日程视图包含：

- 未来月份的日历网格，点击日期查看/编辑当天日程。
- 红色 = 重要，黄色 = 一般；日历上的圆点显示完成、待完成、未完成状态。
- 添加/编辑使用屏幕中央的弹窗，包含日期、开始/结束时间、标题、地点、内容、完成标记。
- 提醒：提前天/时/分、提醒次数、重复间隔。
- 到提醒时间会自动切到日程栏，响两声提示音，整栏按重要程度以 2 秒节拍闪烁 20 秒；`已了解 OK` 停止提醒，`5 分钟后再次提醒` 延后一次。
- 日程过了结束时间自动变为“未完成”；勾选完成后显示“已完成”。

天气/日程切换和 FPS 面板的“刷新率/帧率”切换都带左侧退出、右侧进入的短动画。

## 新手教程与退出

- 首次启动自动显示 15 步精简教程，逐栏高亮；支持上一步、下一步、完成、跳过。教程包含天气/日程切换、日程日期选择、帧率显示器选择、刷新率/帧率切换等控件说明。
- 顶栏 `?` 可随时重新打开教程。
- 点 `EXIT` 默认弹出退出确认；勾选“以后直接退出，不再提醒”后，下次直接退出。
- 想恢复每次确认：按住 `Shift` 点击 `EXIT`。

日程保存在安装目录的 `data\agenda.json`，可直接备份/迁移。提醒依赖 HUD 页面处于运行状态；页面关闭期间不会弹系统通知。

## 安全警告与代码签名

Windows 对**下载来的未签名 exe/bat** 会弹：

- “Windows 已保护你的电脑 / SmartScreen”
- “打开这些文件可能会对你的计算机有害”
- “无法验证发布者，你确定要运行此软件吗？”

这些**不是 HUD 代码能关闭的**，也不是病毒；是 Windows 的信任策略。当前 exe 只有**本机测试证书**，没有公共 CA 证书，所以不能承诺对外分发零警告。

已尽量降低摩擦：

- 只有可选的传感器服务会申请一次 **UAC**（最高权限登录任务）；HUD 本身不需要管理员。
- 便携版不写 Program Files/注册表；`launch.vbs` 通过 `WScript.Shell.Exec` 直接 CreateProcess 启动 exe，避免 Explorer 对 exe 的 ShellExecute 拦截。注意：如果 `.bat` 本身已经带下载锁定，Windows 仍会先弹“打开文件 - 安全警告”，需要右键属性解除锁定或运行「解除下载锁定.bat」。
- 解压后运行「解除下载锁定.bat」可去掉当前文件的 Mark-of-the-Web。
- 本机测试签名只让本机信任；其他电脑仍需公共证书。不要直接双击未解封的 BAT；本机可直接运行已签名的 `EndfieldHUD.exe`。

要真正做到“最多 UAC”，需要：

1. 购买受信任的 **OV/EV 代码签名证书**；
2. 用 `tools\sign_release.ps1 -Pfx ... -Password ...` 签名 `EndfieldHUD.exe`；
3. 以签名后的 exe 作为唯一入口（BAT/VBS 无法 Authenticode 签名）。
4. EV 证书有即时 SmartScreen 信誉；OV 需要积累下载量。

### 本机已做的测试签名

已创建 **本地测试证书** 并签名：

- 证书：`signing\EndfieldHUD-LocalTest.cer`（公钥）
- 私钥：`signing\EndfieldHUD-LocalTest.pfx`（密码保护，**绝不能放进分发包**）
- 当前用户 `Root` / `TrustedPublisher` 已信任该证书（只对本机生效）
- `dist\EndfieldHUD\EndfieldHUD.exe` 状态：**Valid**，带 DigiCert RFC3161 时间戳
- 签名者：`CN=ENDFIELD HUD LOCAL TEST`

这只能让**本机**认可签名；其他电脑没有这个根证书，仍然不会信任。它用于验证签名流程，不能替代公共 OV/EV 证书。

没有证书前，无法通过改代码消除这些系统提示。

## 已验证

- **横竖屏**：1680×1050 三列横版、1050×1680 两列四行竖版，所有 10 个面板均无溢出；竖版天气两栏、CPU/GPU 曲线、存储贴底正常。
- **退出**：右上角 EXIT 默认先确认；可勾选以后直接退出；按住 Shift 点击可恢复确认。本地服务停止；备用「停止 HUD.bat」。
- **性能**：SSE 10Hz（6 秒约 61 帧）；静音时跳过 FFT；HUD 空闲约 5% 单核。
- **传感器独立**：AB 应用关闭，`sources.mahm=false`、`sensor_cpu=true`；CPU 81–92°C、CPU 30–82W、总功率 73–128W、GPU 48–60°C、显存 2.4/8.0GB、网络、音频、180Hz 均正常。RTSS 仅作为 FPS 采集器自动启动。
- **天气**：天气现象/城市在温度右侧；AQI 164 / 中度污染；本地极端预警；未来 5 天；1680 和 1440 均无溢出。
- **存储**：C/D/E 三块盘按数量动态三列，横条 + 百分比，≥90% 红；2/4/7 块纯示例见 `docs/disk_demo_{2,4,7}.png`。
- **列精简**：CPU 去掉“最高核心”，GPU 去掉“显存”；温度栏改名“温度”。
- **运行状态**：UPTIME 字号缩小，总功率字号增大；总功率 W 与数字同行，标签/数值与 BOOT TIME 严格对齐。
- **顶栏**：LOGO 固定、`SYSTEM MONITOR` 从右到左；无顶部黄色短横线；顶栏高 75px（+3mm），文字垂直居中，右侧小型 EXIT。
- **音频/网络**：两个独立黑色 panel；1680 下音频 1151×150、网络 482×150，1440 下 990×118 / 415×118，无溢出。
- `verify_all.py`：**30 passed / 0 failed**。

## 文件结构

```
endfield-hud/
  launch.pyw / config.json
  app/            server.py metrics.py sensors.py audio.py network.py rtss.py weather.py ...
  web/            index.html style.css app.js / assets/endfield-logo.svg
  tools/
    sensorbridge/ .NET 传感器桥（LHM + Lenovo WMI + Intel RAPL）
    install_sensor_task.ps1 / uninstall_sensor_task.ps1
    verify_all.py / stop.ps1 / shot.js / disk_demo.js
  packaging/      便携版启动/停止/安装/卸载脚本
  dist/
    EndfieldHUD/  打包后的便携目录（含 self-contained 传感器桥）
    ENDFIELD-HUD-Portable-1.1.0.zip
  docs/preview.png / preview_portrait.png / preview_1440x900.png
  安装传感器服务.bat
```

## 出售/分发注意

- 便携版未签名，SmartScreen 会提示；正式销售建议购买代码签名证书。
- 传感器桥已用 .NET self-contained 发布，客户机器无需安装 .NET。
- 使用本机 Chrome 或 Edge；不需要额外浏览器安装器。
- CPU 功耗依赖 `RTCore64` 驱动服务；销售版应自带可再分发驱动或独立 RAPL 安装项。
- 天气/空气质量只向 Open-Meteo 发送配置的经纬度；没有账号、没有遥测上传。
