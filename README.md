<div align="center">

# ENDFIELD // SYSTEM MONITOR

**把时间、天气、日程和电脑状态放到一块屏幕上。**

Windows 10 / 11 x64　·　横屏与竖屏　·　单屏与多屏

[**下载安装版 2.0.0**](https://github.com/T-Announcement/endfield-hud/releases/download/v2.0.0/EndfieldHUD-Setup-2.0.0.exe)　/　[**下载便携版 ZIP**](https://github.com/T-Announcement/endfield-hud/releases/download/v2.0.0/EndfieldHUD-2.0.0-win-x64.zip)　/　[更新记录](https://github.com/T-Announcement/endfield-hud/releases/latest)　/　[问题反馈](https://github.com/T-Announcement/endfield-hud/issues)

![ENDFIELD HUD 2.0 横屏预览，左侧是时间、天气与运行时间，中间为 CPU 和 GPU 曲线，右侧为温度、存储与刷新率](docs/preview.png)

</div>

画面使用 2.0 的实际界面和演示数据。点击 [竖屏预览](docs/portrait.png) 或 [日程预览](docs/agenda.png) 查看其他布局。温度、功耗和游戏帧率的可用性取决于设备和数据源。

## 第一次使用

| 选择 | 下载后怎么做 |
| --- | --- |
| [安装版 EXE](https://github.com/T-Announcement/endfield-hud/releases/download/v2.0.0/EndfieldHUD-Setup-2.0.0.exe) | 双击安装，完成后启动。按当前用户安装，可从开始菜单再次打开 |
| [便携版 ZIP](https://github.com/T-Announcement/endfield-hud/releases/download/v2.0.0/EndfieldHUD-2.0.0-win-x64.zip) | 完整解压，再运行 `EndfieldHUD.exe`。请保留同目录的 `_internal` 文件夹 |
| [SHA256SUMS.txt](https://github.com/T-Announcement/endfield-hud/releases/download/v2.0.0/SHA256SUMS.txt) | 在 PowerShell 中对下载文件运行 `Get-FileHash .\EndfieldHUD-Setup-2.0.0.exe`，按文件名核对 SHA-256 |

无需单独安装 Python、.NET、Chrome 或硬件监控软件。界面优先使用 Windows 的 WebView2。首次启动发现缺失时，会询问是否运行[微软安装引导程序](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)联网安装。拒绝或无法启动 WebView2 时会尝试已安装的 Edge、Chrome。离线电脑请提前准备其中一种运行环境。

公开版本没有受信任的发布者签名，Windows 可能提示未知发布者。请从此仓库的 [Releases](https://github.com/T-Announcement/endfield-hud/releases) 下载并校验文件。GitHub 的绿色 Code 按钮下载的是源码。

**从 1.x 升级**　先退出旧版并备份 `data`，尤其是 `agenda.json`。使用过旧安装版的用户建议先通过 Windows「已安装的应用」卸载旧版，清理它创建的传感器任务，再安装 2.0。便携版请解压到新目录。首次运行后退出，按需迁移日程。2.0 不会主动删除旧版任务或个人数据。

## 怎么看面板

- **屏幕**　多屏时优先选择面积最大的副屏，单屏时使用主屏。接入或拔出显示器后会重新选择。右上角 `?` 打开教程，`EXIT` 退出。帧率卡片的下拉菜单只切换监测对象。
- **天气和日程**　点击 `AGENDA` 切到日历，选日期后点击「添加」。`WEATHER` 切回天气，可调整自动切换间隔。提醒需要 HUD 保持运行。
- **负载与存储**　CPU 线程条根据逻辑处理器数量生成，曲线保留最近 90 秒。GPU 优先读取 NVIDIA 驱动，其他适配器可使用 Windows 的 DXGI 和性能计数器。显存只统计可获取的专用显存。
- **声音和网络**　频谱分析默认播放设备的输出。网络卡显示上下行速度、延迟和可用的无线网络信息。系统权限可能限制无线网络名称的读取。

| 如果看到 | 含义 |
| --- | --- |
| CPU 温度或部分功率为 `--` | 驱动或硬件未提供该数据。若已有兼容的 MSI Afterburner 或旧传感器桥在运行，可读取其可用指标。2.0 不会安装、启动它们或加载监测驱动 |
| 系统功耗为 `--` | 仅显示可取得的电池放电读数，标为 `BATT`。台式机或接电时通常没有此项 |
| 显示 `Hz` | 当前展示屏幕刷新率。RTSS 或兼容的帧率数据源提供读数后才会显示游戏 `FPS` |
| 天气位置不准 | IP 定位会受代理和网络出口影响。可以手动配置经纬度。断网时显示已有缓存或缺省状态 |

## 本地配置与隐私

首次运行在程序旁生成 `data/config.json`。若目录不可写，改用 `%LOCALAPPDATA%\EndfieldHUD\data`。退出后修改配置，重启生效。完整默认值见 [config-public.json](config-public.json)。

默认通过 IP 估算城市，向 Open-Meteo 查询天气和空气质量，并通过 TCP 连接测试网络延迟。日程和音频分析留在本机。要在首次启动前关闭天气与延迟请求，可先在程序目录创建 `data/config.json` 并写入以下内容。

```json
{
  "weather": { "enabled": false },
  "network": { "latency_probe": false }
}
```

需要手动定位时，在 `weather` 中将 `enabled` 设为 `true`、`auto_location` 设为 `false`，填写 `city`、`latitude`、`longitude`，`timezone` 可用 `"auto"`。需要在主屏上显示时，将 `display.mode` 改为 `"primary"`。默认 `panel_scale` 为 `"auto"`，不调整 Windows 全局缩放。

[隐私和联网说明](PRIVACY.md)　·　[第三方组件和数据来源](THIRD-PARTY-NOTICES.md)　·　[签名说明](docs/SIGNPATH.md)

## 兼容性与反馈

目标平台为 Windows 10 / 11 x64。开发环境已验证 Intel 核显、NVIDIA 独显及 WebView2、Edge 两条显示路径。AMD 使用 Windows 通用采集路径，尚缺实机验证。暂未提供原生 ARM64、32 位、macOS 或 Linux 包。

在 Windows WebView2 窗口中检查了 1280×720、1366×768、1680×1050、1920×1080、2560×1440 和 1080×1920 六种布局，覆盖主界面、日程、编辑、选屏、教程与退出框。各分辨率为窗口模拟，测试结果不代表所有显卡驱动或物理显示器组合。

遇到问题请[提交 Issue](https://github.com/T-Announcement/endfield-hud/issues/new/choose)，注明 Windows 版本、显卡、分辨率、缩放和重现步骤。日志在 `data/work/app.log`，分享前请隐去用户名、位置、网络地址与日程内容。

## 从源码构建

Windows x64 需要 Python 3.14、MinGW-w64 的 `gcc`、Inno Setup 6 和 PowerShell 7。在仓库根目录执行以下命令。

```powershell
python -m venv .buildvenv
.\.buildvenv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.buildvenv\Scripts\python.exe tools\verify_all.py
.\tools\build.ps1 -Python .\.buildvenv\Scripts\python.exe
.\.buildvenv\Scripts\python.exe tools\check_package.py
```

脚本会下载并核验 WebView2 SDK 和微软引导程序，在 `dist` 输出安装版、便携版与 SHA-256 文件。构建脚本会重建 `dist/EndfieldHUD`，请使用单独解压的副本运行。参见 [Windows 构建流程](.github/workflows/build.yml)。

## 声明

这是受《明日方舟：终末地》视觉风格启发的非官方粉丝项目，与 Hypergryph、GRYPHLINE 无隶属关系，未获得官方背书。源码使用 [Apache-2.0](LICENSE)。名称、标志、图标与相关美术素材的权利归各自权利人，详见 [NOTICE](NOTICE)。
