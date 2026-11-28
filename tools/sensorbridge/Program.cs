using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Management;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
using System.Text.Json;
using System.Threading;
using LibreHardwareMonitor.Hardware;

var outputPath = "";
var once = false;
for (var i = 0; i < args.Length; i++)
{
    if (args[i] == "--output" && i + 1 < args.Length) outputPath = args[++i];
    else if (args[i] == "--once") once = true;
}

var computer = new Computer
{
    IsCpuEnabled = true,
    IsGpuEnabled = true,
    IsMemoryEnabled = true,
    IsMotherboardEnabled = true,
    IsStorageEnabled = false,
    IsNetworkEnabled = false,
};

void UpdateAll(IHardware hw)
{
    hw.Update();
    foreach (var sub in hw.SubHardware) UpdateAll(sub);
}

double? Sensor(IHardware hw, SensorType type, string namePart)
{
    var s = hw.Sensors.FirstOrDefault(x => x.SensorType == type && x.Value.HasValue &&
                                           x.Name.Contains(namePart, StringComparison.OrdinalIgnoreCase));
    return s?.Value;
}

double? MaxSensor(IHardware hw, SensorType type)
{
    var values = hw.Sensors.Where(x => x.SensorType == type && x.Value.HasValue).Select(x => (double)x.Value!).ToList();
    return values.Count == 0 ? null : values.Max();
}

try
{
    computer.Open();
}
catch (Exception ex)
{
    var err = new { error = ex.GetType().Name, message = ex.Message, ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0 };
    var ej = JsonSerializer.Serialize(err);
    if (outputPath.Length > 0) File.WriteAllText(outputPath, ej);
    else Console.WriteLine(ej);
    return;
}

while (true)
{
    var cpu = new Dictionary<string, object?>();
    var gpu = new Dictionary<string, object?>();
    try
    {
        foreach (var hw in computer.Hardware) UpdateAll(hw);

        var cpuHw = computer.Hardware.FirstOrDefault(h => h.HardwareType == HardwareType.Cpu);
        if (cpuHw != null)
        {
            cpu["name"] = cpuHw.Name;
            cpu["temp"] = Sensor(cpuHw, SensorType.Temperature, "CPU Package") ?? MaxSensor(cpuHw, SensorType.Temperature);
            cpu["temp_max"] = MaxSensor(cpuHw, SensorType.Temperature);
            cpu["power"] = Sensor(cpuHw, SensorType.Power, "CPU Package") ?? MaxSensor(cpuHw, SensorType.Power);
            cpu["clock"] = MaxSensor(cpuHw, SensorType.Clock);
            cpu["load"] = Sensor(cpuHw, SensorType.Load, "CPU Total");
        }

        var gpuHw = computer.Hardware.FirstOrDefault(h => h.HardwareType is HardwareType.GpuNvidia or HardwareType.GpuAmd or HardwareType.GpuIntel);
        if (gpuHw != null)
        {
            gpu["name"] = gpuHw.Name;
            gpu["temp"] = Sensor(gpuHw, SensorType.Temperature, "GPU Core");
            gpu["hotspot"] = Sensor(gpuHw, SensorType.Temperature, "GPU Hot Spot");
            gpu["usage"] = Sensor(gpuHw, SensorType.Load, "GPU Core");
            gpu["power"] = Sensor(gpuHw, SensorType.Power, "GPU Package");
            gpu["clock"] = Sensor(gpuHw, SensorType.Clock, "GPU Core");
            gpu["mem_clock"] = Sensor(gpuHw, SensorType.Clock, "GPU Memory");
            gpu["vram_used_mb"] = Sensor(gpuHw, SensorType.SmallData, "GPU Memory Used");
            gpu["vram_total_mb"] = Sensor(gpuHw, SensorType.SmallData, "GPU Memory Total");
            gpu["type"] = gpuHw.HardwareType.ToString();
        }

        var lenovoCpuTemp = LenovoGameZone.Read("GetCPUTemp");
        if (lenovoCpuTemp is not null)
        {
            var lhmMax = cpu.TryGetValue("temp_max", out var maxObj) ? maxObj as double? : null;
            cpu["temp"] = (double)lenovoCpuTemp.Value;
            cpu["temp_max"] = Math.Max(lenovoCpuTemp.Value, lhmMax ?? lenovoCpuTemp.Value);
        }
        if (cpu["temp"] is null)
        {
            // Fallback for machines where the LHM driver is unavailable but
            // the firmware still publishes an ACPI thermal zone (common on
            // AMD laptops and some locked-down Windows installs).
            var acpiTemp = AcpiTemperature();
            if (acpiTemp is not null)
            {
                cpu["temp"] = Math.Round(acpiTemp.Value, 1);
                cpu["temp_max"] = acpiTemp.Value;
            }
        }
        if (cpu["clock"] is null)
        {
            var lenovoFreq = LenovoGameZone.Read("GetCpuFrequency");
            if (lenovoFreq is not null)
            {
                var mhz = Math.Round(lenovoFreq.Value / 100000.0, 0);
                if (mhz >= 400 && mhz <= 7000) cpu["clock"] = mhz;
            }
        }
        if (gpu.Count > 0 && gpu["temp"] is null)
        {
            var lenovoGpuTemp = LenovoGameZone.Read("GetGPUTemp");
            if (lenovoGpuTemp is not null) gpu["temp"] = (double)lenovoGpuTemp.Value;
        }

        var raplPower = RtcMsr.ReadPackagePower();
        if (raplPower is not null)
        {
            cpu["power"] = Math.Round(raplPower.Value, 1);
        }

        var payload = new
        {
            ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0,
            cpu,
            gpu,
            battery_power_w = BatteryPower(),
        };
        var json = JsonSerializer.Serialize(payload);
        if (outputPath.Length > 0)
        {
            var temp = outputPath + ".tmp";
            File.WriteAllText(temp, json);
            File.Move(temp, outputPath, true);
        }
        else
        {
            Console.WriteLine(json);
            Console.Out.Flush();
        }
    }
    catch (Exception ex)
    {
        Console.Error.WriteLine(ex.ToString());
    }

    if (once) { Environment.Exit(0); }
    Thread.Sleep(1000);
}

computer.Close();

static double? BatteryPower()
{
    try
    {
        using var searcher = new ManagementObjectSearcher(@"root\WMI",
            "SELECT PowerOnline, DischargeRate FROM BatteryStatus");
        foreach (ManagementObject obj in searcher.Get())
        {
            using (obj)
            {
                var online = Convert.ToBoolean(obj["PowerOnline"]);
                var rate = Convert.ToUInt32(obj["DischargeRate"]);
                if (!online && rate > 0) return Math.Round(rate / 1000.0, 1);
            }
        }
    }
    catch
    {
    }
    return null;
}

static double? AcpiTemperature()
{
    try
    {
        using var searcher = new ManagementObjectSearcher(@"root\WMI",
            "SELECT CurrentTemperature FROM MSAcpi_ThermalZoneTemperature");
        double? best = null;
        foreach (ManagementObject obj in searcher.Get())
        {
            using (obj)
            {
                var raw = Convert.ToDouble(obj["CurrentTemperature"]);
                var celsius = raw / 10.0 - 273.15;
                if (celsius < 10 || celsius > 120) continue;
                if (best is null || celsius > best.Value) best = celsius;
            }
        }
        return best;
    }
    catch
    {
        return null;
    }
}

static class LenovoGameZone
{    // Lenovo Legion's WMI provider exposes real package temperatures and CPU
    // frequency without a kernel driver. It requires the task to run Highest.
    public static uint? Read(string method)
    {
        try
        {
            using var searcher = new ManagementObjectSearcher(@"root\WMI",
                "SELECT * FROM LENOVO_GAMEZONE_DATA");
            foreach (ManagementObject obj in searcher.Get())
            {
                using (obj)
                {
                    using var inParams = obj.GetMethodParameters(method);
                    using var outParams = obj.InvokeMethod(method, inParams, null);
                    var data = outParams?["Data"];
                    if (data is null) return null;
                    return Convert.ToUInt32(data);
                }
            }
        }
        catch
        {
            // Not a Lenovo machine / provider unavailable: caller falls back to LHM.
        }
        return null;
    }
}

static class RtcMsr
{
    private const uint RTCORE64_MSR_READ = 0x80002030;
    private const uint MSR_RAPL_POWER_UNIT = 0x606;
    private const uint MSR_PKG_ENERGY_STATUS = 0x611;
    private static SafeFileHandle? _handle;
    private static double? _energyUnit;
    private static uint? _lastEnergy;
    private static DateTime _lastSample = DateTime.MinValue;

    [StructLayout(LayoutKind.Sequential)]
    private struct MsrRead
    {
        public uint Register;
        public uint ValueHigh;
        public uint ValueLow;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    private static extern SafeFileHandle CreateFileW(
        string lpFileName, uint dwDesiredAccess, uint dwShareMode,
        IntPtr lpSecurityAttributes, uint dwCreationDisposition,
        uint dwFlagsAndAttributes, IntPtr hTemplateFile);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool DeviceIoControl(
        SafeFileHandle hDevice, uint dwIoControlCode,
        ref MsrRead lpInBuffer, int nInBufferSize,
        ref MsrRead lpOutBuffer, int nOutBufferSize,
        out int lpBytesReturned, IntPtr lpOverlapped);

    private static bool Open()
    {
        if (_handle is { IsInvalid: false }) return true;
        _handle = CreateFileW(@"\\.\RTCore64", 0xC0000000, 0, IntPtr.Zero, 3, 0, IntPtr.Zero);
        return _handle is { IsInvalid: false };
    }

    private static ulong? ReadMsr(uint register)
    {
        if (!Open()) return null;
        var input = new MsrRead { Register = register };
        var output = new MsrRead();
        if (!DeviceIoControl(_handle!, RTCORE64_MSR_READ,
                ref input, Marshal.SizeOf<MsrRead>(),
                ref output, Marshal.SizeOf<MsrRead>(), out _, IntPtr.Zero))
            return null;
        return ((ulong)output.ValueHigh << 32) | output.ValueLow;
    }

    public static double? ReadPackagePower()
    {
        try
        {
            if (_energyUnit is null)
            {
                var unit = ReadMsr(MSR_RAPL_POWER_UNIT);
                if (unit is null) return null;
                var exponent = (int)((unit.Value >> 8) & 0x1F);
                _energyUnit = 1.0 / (1 << exponent);
            }
            var raw = ReadMsr(MSR_PKG_ENERGY_STATUS);
            if (raw is null) return null;
            var energy = (uint)(raw.Value & 0xFFFFFFFF);
            var now = DateTime.UtcNow;
            double? result = null;
            if (_lastEnergy is not null && _lastSample != DateTime.MinValue)
            {
                var delta = (uint)(energy - _lastEnergy.Value);
                var seconds = (now - _lastSample).TotalSeconds;
                if (seconds > 0.2)
                    result = Math.Round(delta * _energyUnit.Value / seconds, 1);
            }
            _lastEnergy = energy;
            _lastSample = now;
            return result;
        }
        catch
        {
            return null;
        }
    }
}


