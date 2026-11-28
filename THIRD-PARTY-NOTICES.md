# Third-party notices

This project includes or links the following third-party components. Keep this
file with any distributed copy.

## LibreHardwareMonitorLib 0.9.6

- Copyright: LibreHardwareMonitor contributors
- License: **Mozilla Public License 2.0 (MPL-2.0)**
- Source: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor
- Used by: `tools/sensorbridge` (CPU/GPU sensor bridge, no source modifications)
- MPL-2.0: https://www.mozilla.org/en-US/MPL/2.0/

The bridge uses LibreHardwareMonitorLib to read hardware sensors. LHM's own
kernel driver is used for CPU MSR access; it is installed/loaded by the
`EndfieldHUD-Sensor` task. No LHM source files are modified in this project.

## Transitive NuGet dependencies of the sensor bridge

| Package | Version | License | Project |
|---|---|---|---|
| DiskInfoToolkit | 1.1.2 | MPL-2.0 | https://github.com/Blacktempel/DiskInfoToolkit |
| RAMSPDToolkit-NDD | 1.4.2 | MPL-2.0 | https://github.com/Blacktempel/RAMSPDToolkit |
| HidSharp | 2.6.4 | Apache-2.0 | https://software.seekye.com/hidsharp |
| Mono.Posix.NETStandard | 1.0.0 | MIT | https://github.com/mono/mono |
| System.Management | 10.0.0 | MIT | https://github.com/dotnet/dotnet |

## .NET

- .NET 10 runtime / SDK, Copyright .NET Foundation and contributors, **MIT**.
- https://github.com/dotnet/runtime
- The framework-dependent bridge requires the .NET 10 Desktop Runtime on the
  target machine. For redistribution, publish it self-contained or ship the
  runtime with the installer.

## Python packages used by the HUD

| Package | License |
|---|---|
| numpy | BSD-3-Clause |
| psutil | BSD-3-Clause |
| soundcard | BSD-3-Clause |

The HUD also uses the Python standard library, Windows APIs, and (optionally)
MSI Afterburner / RTSS shared memory. MSI Afterburner and RTSS are **not**
bundled or redistributed by this project; they are optional, user-installed
fallbacks for CPU temperature and game FPS.
