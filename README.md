# ENDFIELD HUD · System Monitor

一个副屏系统监控 HUD，支持横屏/竖屏自动布局、CPU/GPU/温度/存储/音频/网络/帧率显示。

> **Unofficial fan project.** This project is not affiliated with or endorsed by Hypergryph / GRYPHLINE. “Arknights: Endfield” and related marks/assets belong to their respective owners. The code is Apache-2.0; official-style assets are included for fan/identification use only and are not covered by the code license. See `NOTICE`.

![landscape](docs/preview.png)

![portrait](docs/preview_portrait.png)

## Features

- Full-screen HUD for a secondary display; automatic landscape/portrait layout.
- CPU/GPU load, temperature, power, clock, VRAM, RAM and disk usage.
- Weather + air quality + local extreme-weather warning + 5-day forecast.
- System audio spectrum, network status and optional RTSS FPS.
- FPS source screen selector (multi-monitor).
- Small EXIT button; local-only HTTP/SSE service.

## Build (Windows)

Python 3.13+ and .NET 10 SDK are recommended.

```powershell
python -m pip install numpy psutil soundcard pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name EndfieldHUD `
  --add-data "web;web" --add-data "config.json;." `
  --hidden-import soundcard launch.pyw

dotnet publish tools/sensorbridge -c Release -r win-x64 --self-contained true `
  -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true `
  -o dist/sensorbridge
```

The sensor bridge requires administrator privileges once to register the `EndfieldHUD-Sensor` logon task. It reads Lenovo GameZone WMI, Intel RAPL and LibreHardwareMonitor; without it CPU temperature/power may be unavailable.

See `tools/install_sensor_task.ps1` and `tools/uninstall_sensor_task.ps1`.

## Code signing

This project is applying to the **SignPath Foundation** for free open-source code signing. Until accepted, release artifacts are unsigned or locally test-signed; expect Windows SmartScreen prompts. Code signing does not change Windows security behavior for `.bat`/`.vbs` files.

## License

- Code: **Apache License 2.0** (`LICENSE`).
- Third-party components: see `THIRD-PARTY-NOTICES.md`.
- Official-style trademarks/assets: not covered by Apache-2.0; see `NOTICE`.
