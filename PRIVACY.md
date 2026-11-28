# Local-only privacy notice

Endfield HUD is a local Windows application.

- It does not create an account, collect telemetry, or upload usage data.
- It listens only on `127.0.0.1` by default.
- Weather and air-quality requests send the latitude/longitude configured in
  `config.json` to Open-Meteo. No API key or personal identity is sent.
- Sensor data is read locally and written to a local JSON file for the HUD.
- The optional sensor task runs with highest privileges to read hardware
  sensors; it does not transmit sensor data off the machine.

Users can remove the sensor task with `tools/uninstall_sensor_task.ps1`.
