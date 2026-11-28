<div align="center">

# ENDFIELD // SYSTEM MONITOR

**把一块副屏，变成终末地工业终端的监控界面。**

黄 / 白 / 黑的轻工业科幻视觉 · 常驻副屏 · 本地运行 · 一键安装

[![License](https://img.shields.io/badge/license-Apache--2.0-black?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-101010?style=flat-square)](#快速开始)
[![Download](https://img.shields.io/badge/download-Setup%201.2.2-F2B400?style=flat-square)](https://github.com/T-Announcement/endfield-hud/releases/download/v1.2.2/EndfieldHUD-Setup-1.2.2.exe)
[![Local only](https://img.shields.io/badge/network-local%20only-2F7D5A?style=flat-square)](#隐私)

[⬇ 下载安装版（推荐）](https://github.com/T-Announcement/endfield-hud/releases/download/v1.2.2/EndfieldHUD-Setup-1.2.2.exe) · [下载便携版](https://github.com/T-Announcement/endfield-hud/releases/download/v1.2.2/ENDFIELD-HUD-Portable-1.2.2.zip) · [源码](https://github.com/T-Announcement/endfield-hud) · [问题反馈](https://github.com/T-Announcement/endfield-hud/issues)

</div>

---

## 下载哪一个？

### 普通用户请下载安装版

[**⬇ EndfieldHUD-Setup-1.2.2.exe**](https://github.com/T-Announcement/endfield-hud/releases/download/v1.2.2/EndfieldHUD-Setup-1.2.2.exe)

- 双击安装，一次 UAC
- 自动安装 HUD 和传感器服务
- 自动创建桌面/开始菜单快捷方式
- 会自动启动 HUD
- **第一次使用就选这个**

### 不想安装才选便携版

[ENDFIELD-HUD-Portable-1.2.2.zip](https://github.com/T-Announcement/endfield-hud/releases/download/v1.2.2/ENDFIELD-HUD-Portable-1.2.2.zip)

- 解压后手动运行
- CPU 温度/功耗需要额外运行 `安装传感器服务.bat`
- 适合移动硬盘、绿色版用户

> **不确定选哪个？选安装版。** 两个文件功能相同，安装版只是替你完成了传感器注册、快捷方式和路径配置。

---

![ENDFIELD HUD 横屏预览](docs/preview.png)

> 这不是一块传统仪表盘。它更像一台被遗落在工业区控制室里的终端：硬质边框、纸张质感、扫描线、等宽编号、黄色警示条，以及永远在滚动的系统标语。

> **非官方粉丝项目。** 本项目与 Hypergryph / GRYPHLINE 无隶属关系，也没有获得官方背书。视觉语言是向《明日方舟：终末地》的工业科幻风格致意；相关商标与素材的权利归其各自所有者所有。

---

## 它是什么

一个为 **Windows 副屏** 设计的本地系统监控 HUD。

它不占用主屏，不弹通知，不依赖云账号；启动后以无边框全屏窗口常驻副屏，实时显示：

- 时间、日期、日出日落
- 天气、空气质量、未来几天预报
- 日历、日程、重要性与提醒
- CPU / GPU 负载、温度、功耗、频率
- 内存、显存、硬盘分区
- 游戏帧率 / 显示器刷新率
- 系统音频频谱、网络状态
- 运行时长与总功率估算

窗口会自动适配横屏与竖屏。

![ENDFIELD HUD 竖屏预览](docs/preview_portrait.png)

---

## 终末地工业风

界面的视觉语言围绕三个关键词：**黄、白、黑**。

- **黄色**是危险、注意力和工业警示；也是界面的唯一高亮色。
- **白色**是纸张、标签和旧式控制面板；不是纯白，而是带一点灰的暖白。
- **黑色**是机箱、阴影和信息密度；让数据像刻在金属上。
- **硬边框 + 切角**：没有圆润的卡片，只有控制台模块。
- **扫描线 / 网格 / 纸张噪点**：不是纯色背景，而是有磨损感的表面。
- **等宽编号与全大写标签**：像设备编号、工单和状态码，而不是普通 App 标题。
- **数据优先**：数字、条形、曲线先出现，装饰只负责建立秩序感。

![显示器选择与刷新率](docs/screen_selector_display2.png)

---

## 功能一览

| 模块 | 说明 |
|---|---|
| **当地时间** | 时:分 + 秒、日期、星期、年内天数、周数、日出日落；跟随系统时区 |
| **天气 / 日程** | 温度、体感、湿度、风速、空气质量、预报；日历、日程、提醒 |
| **天气与日程轮换** | 右上角手动切换；自动轮换可选 1 / 3 / 5 / 10 / 15 / 30 分钟 |
| **日程日历** | 月历、翻月、点击日期查看；红 = 重要，黄 = 一般；完成 / 待完成 / 未完成状态 |
| **日程提醒** | 提前天/时/分、提醒次数、重复间隔；到点自动切到日程栏并提示 |
| **中央处理器** | 占用、封装温度、功耗、峰值频率、90 秒曲线、每核心占用 |
| **图形处理器** | 占用、核心温度、功耗、频率、90 秒曲线 |
| **温度** | CPU / GPU 温度总览，接近阈值变色 |
| **内存与存储** | RAM / VRAM / 各硬盘分区占用 |
| **帧率 / 刷新率** | 有三维程序时显示 FPS，没有时显示刷新率；右上角选择显示器 |
| **运行状态** | 运行时长、启动时间、总功率估算 |
| **系统音频** | 实时频谱与输出电平 |
| **网络** | 上下行速度、无线网络名称、信号质量与频段、延迟、链路速率、网络地址 |
| **新手教程** | 首次启动逐栏高亮介绍；顶栏 `?` 可重看 |
| **退出确认** | 默认每次确认；可勾选以后直接退出；按住 Shift 点击退出可恢复确认 |

---

## 日程与提醒

天气栏右上角可以在 **天气** 和 **日程** 之间切换。

- 日程以月历展示，支持翻月和按日期查看。
- 添加日程时可填写日期、开始/结束时间、标题、地点和内容。
- 重要性用整块底色表示：**黄色一般**、**红色重要**。
- 提醒可设置提前 **天 / 时 / 分**，以及提醒次数和重复间隔。
- 提醒到点时，整个日程区域会按重要性变成黄色或红色并缓慢闪烁，同时响两声提示音。
- 可以点 **已了解** 停止提醒，或点 **5 分钟后再次提醒** 延后一次。
- 过了结束时间的日程会自动进入“未完成”；勾选完成后显示“已完成”。

日程和配置保存在安装目录的 `data\` 下，可直接备份和迁移。

---

## 快速开始

### 环境

- Windows 10 / 11，64 位
- Chrome 或 Edge
- 建议两块显示器；单屏也可以改配置把 HUD 放到主屏

### 下载安装（推荐）

从 GitHub Release 下载安装程序：

```text
EndfieldHUD-Setup-1.2.2.exe
```

双击运行，Windows UAC 弹窗选择“是”。安装程序会自动：

1. 安装 HUD 到当前用户目录
2. 安装并启动最高权限的传感器服务
3. 创建桌面和开始菜单快捷方式
4. 启动 ENDFIELD HUD

安装完成后，CPU 温度、功耗、频率和总功率应该直接可用，不需要再手动运行任何 BAT。

### 便携版

如果不希望安装，也可以下载：

```text
ENDFIELD-HUD-Portable-1.2.2.zip
```

解压后先运行：

```text
安装传感器服务.bat
```

右键 **以管理员身份运行**，然后再打开 `EndfieldHUD.exe`。

首次启动会显示新手教程。

### 退出

右上角 `EXIT`，默认会先确认；也可以使用：

```text
停止 HUD.bat
```

---

## 传感器与硬件兼容性

安装程序会自动注册并启动最高权限的本地传感器服务，不需要用户再单独运行 BAT。

- 传感器桥使用 LibreHardwareMonitor，支持 Intel / AMD 处理器和 NVIDIA / AMD / Intel 显卡
- CPU 频率在传感器不可用时，会回退到 Windows 当前逻辑频率
- CPU 封装温度 / 功耗依赖主板、驱动和 Windows 安全策略；极少数机型（尤其启用了内存完整性、核心隔离或厂商锁定传感器）仍可能读不到
- 读不到时，HUD 会继续显示 CPU 占用、显卡数据和网络等信息，不会崩溃
- 传感器桥是单个后台进程，约每秒采样一次；HUD 没有云端心跳、没有常驻更新器

---

## 安全与签名现状

当前是 **测试版**，`EndfieldHUD.exe` 使用本机测试证书签名：

- 本机 `Get-AuthenticodeSignature` 为 `Valid`
- 其他电脑默认不信任该测试证书
- 因此朋友首次运行可能看到 SmartScreen 或“未知发布者”

这是正常的 Windows 信任策略，不是 HUD 自己能关闭的。对外正式分发需要 **公共 OV/EV 代码签名证书**。项目正在申请 SignPath Foundation 的开源代码签名；审核状态以仓库为准。

**BAT / VBS 无法 Authenticode 签名**，所以建议直接运行 `EndfieldHUD.exe`，不要以 BAT 作为主入口。

---

## 隐私

- 服务只监听 `127.0.0.1`
- 没有账号、没有遥测、没有使用数据上传
- 天气请求只把配置中的经纬度发送给 Open-Meteo
- 传感器数据只在本机读取和显示

详见 [PRIVACY.md](PRIVACY.md)。

---

## 构建

需要 Python 3.13+、.NET 10 SDK。

```powershell
python -m pip install numpy psutil soundcard pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name EndfieldHUD `
  --add-data "web;web" --add-data "config.json;." `
  --add-data "THIRD-PARTY-NOTICES.md;." --hidden-import soundcard `
  --exclude-module tkinter --exclude-module unittest launch.pyw

dotnet publish tools/sensorbridge -c Release -r win-x64 --self-contained true `
  -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true `
  -o dist/sensorbridge
```

GitHub Actions 构建流程见 [`.github/workflows/build.yml`](.github/workflows/build.yml)。

---

## 配置

打包版编辑：

```text
data\config.json
```

源码版编辑根目录的 `config.json`。

常用字段：

| 字段 | 默认 | 说明 |
|---|---|---|
| `weather.city` | `北京 · 海淀` | 城市显示名 |
| `weather.latitude/longitude` | `39.98 / 116.31` | 天气坐标 |
| `weather.timezone` | `Asia/Shanghai` | 天气时区 |
| `display.mode` | `secondary` | `secondary` / `primary` / 显示器索引 |
| `display.fullscreen` | `true` | 无边框全屏 |
| `fps.screen` | `0` | 帧率来源显示器 |
| `audio.enabled` | `true` | 是否显示音频频谱 |

---

## 技术栈

- **前端**：原生 HTML / CSS / JavaScript，Canvas 绘图，无前端框架
- **本地服务**：Python HTTP + Server-Sent Events
- **传感器桥**：.NET 10，自包含单文件
- **硬件读取**：Lenovo GameZone WMI、Intel RAPL、LibreHardwareMonitor、`nvidia-smi`
- **显示器/窗口**：Win32 API
- **天气**：Open-Meteo
- **运行方式**：Chrome/Edge `--app` 无边框窗口 + 本地静态页面

---

## 目录

```text
app/                 本地 HTTP、指标采集、天气、日程、网络
web/                 HUD 页面、样式、Canvas 图表
tools/sensorbridge/  .NET 传感器桥
docs/                预览图与文档
packaging/           便携版启动/停止脚本
launch.pyw           启动器
```

---

## 许可与声明

- 代码：**Apache-2.0**，见 [LICENSE](LICENSE)
- 第三方组件：见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)
- 官方风格标识与素材：不覆盖在代码许可证内，详见 [NOTICE](NOTICE)

> ENDFIELD HUD 是非官方粉丝项目，与 Hypergryph / GRYPHLINE 无隶属关系。  
> “明日方舟：终末地”及相关商标、素材归其各自所有者所有。

---

<div align="center">

**BUILD THE SECOND SCREEN. // 让副屏开始工作。**

</div>
