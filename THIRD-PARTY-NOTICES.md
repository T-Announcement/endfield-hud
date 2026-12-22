# ENDFIELD HUD 2.0 third-party notices

The Apache-2.0 license applies to the project code. See NOTICE for the separate
terms applicable to the ENDFIELD fan graphics, icons, names and screenshots.

## Windows distribution

- CPython is distributed under the Python Software Foundation license.
- NumPy, psutil and SoundCard are distributed under BSD-style licenses.
  NumPy includes additional numerical components and their license notices.
- CFFI and pycparser have their own licenses. PyInstaller supplies the bootloader
  under its GPL terms with the PyInstaller bootloader exception.
- The distribution includes Python package notices under _internal/licenses and
  the corresponding package metadata directories.
- Microsoft Edge WebView2 SDK 1.0.3179.45 provides the x64 loader. The loader,
  license and notice are included in _internal/tools/panel. The Microsoft
  Evergreen Bootstrapper is supplied for optional installation of the runtime.
  Microsoft components remain subject to the applicable Microsoft terms.
  [Microsoft distribution guide](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)
- The Windows installer is compiled with [Inno Setup](https://jrsoftware.org/isinfo.php).
- Windows, NVIDIA NVML, MSI Afterburner and RivaTuner Statistics Server are
  external components. No GPU driver or hardware-monitoring utility is installed
  by the 2.0 setup program.

## Weather and location

Weather data by [Open-Meteo](https://open-meteo.com/).
Air quality data from the [Copernicus Atmosphere Monitoring Service](https://atmosphere.copernicus.eu/)
via [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api).
The dashboard displays US AQI. Weather indicators are computed locally from
forecast data. Approximate IP location comes from [ipwho.is](https://ipwho.is/)
or [ipapi.co](https://ipapi.co/). See PRIVACY.md for controls.

## Legacy optional sensor bridge

The tools/sensorbridge source is retained for reference with earlier versions.
It uses [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
0.9.6 under MPL 2.0, without changes to its source, and .NET 10.
The bridge, its NuGet dependencies and kernel driver are not packaged with HUD 2.0.
The HUD can read an existing local sensor file when an older bridge is running.
