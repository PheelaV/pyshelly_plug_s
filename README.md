# Shelly API

A programmatic interface for monitoring and controlling Shelly Plus Plug S devices. Designed for power consumption monitoring, remote control, and integration with monitoring systems like Prometheus and Grafana.

## Features

- Real-time power consumption monitoring
- Remote switch control
- Multiple output formats (JSON, Prometheus, InfluxDB, key-value)
- Energy counter management
- Health checks for monitoring integration

## Configuration

1. Plug the plug and connect to it's WiFi
2. Set ad administration password in the web interface on `http://192.168.0.33`
3. Connect it to the LAN WiFi
4. Disable the AP (optional)
5. Make it's IP static (either in the web interface or using your router's DHCP settings)
6. configure .env

## Environment configuration

Create `.env` file and fill in your values:

```env
SHELLY_IP=0.0.0.0           # change
SHELLY_USER=admin
SHELLY_PASS='yourPassword'. # change
```

> friendly TIP: escape special characters, e.g. `'myPa\$\$word'`

## Running example

### Quick health check

```sh
uv run --env-file .env shelly-api health
```

yields

```output
OK - Device responding, 6.5W
```

### Show help

```sh
uv run --env-file .env shelly-api --help
```

or

```sh
uv run --env-file .env shelly-api
```

yields

```output
➜  shelly_api git:(main) ✗ uv run --env-file .env shelly-api                              
usage: shelly-api [-h] {metrics,switch,health,reset} ...

Shelly Plus Plug S API for monitoring systems

positional arguments:
  {metrics,switch,health,reset}
                        Available commands
    metrics             Get device metrics
    switch              Control switch
    health              Health check (exit code based)
    reset               Reset energy counters

options:
  -h, --help            show this help message and exit

Examples:
  shelly-api metrics --format json          # JSON output for scripts
  shelly-api metrics --format prometheus    # Prometheus metrics format
  shelly-api metrics --format kv            # Key-value pairs
  shelly-api metrics --format influxdb      # InfluxDB line protocol
  shelly-api switch on                      # Turn switch on
  shelly-api switch off                     # Turn switch off
  shelly-api health                         # Simple health check (exit code based)
  shelly-api reset                          # Reset all energy counters (interactive)
  shelly-api reset --confirm                # Reset all counters (no prompt)
  shelly-api reset --counters aenergy       # Reset only active energy counter
  shelly-api reset --confirm --format kv    # Reset for automation

Environment variables:
  SHELLY_IP    Device IP address (default: 0.0.0.0)
  SHELLY_USER  Username (default: admin)
  SHELLY_PASS  Password (required)
 
```

### Get metrics

```sh
uv run --env-file .env shelly-api metrics --format json | jq .
```

yields

```json
{
  "timestamp": 1754244890.4944289,
  "timestamp_iso": "2025-08-03T18:14:50.494438Z",
  "device_ip": "192.168.0.146",
  "switch_output": 1,
  "power_watts": 6.9,
  "voltage_volts": 245.5,
  "current_amperes": 0.185,
  "total_energy_wh": 43.356,
  "temperature_celsius": 44.7,
  "temperature_fahrenheit": 112.5,
  "energy_by_minute": [
    109.957,
    110.892,
    109.957
  ],
  "source": "HTTP_in"
}
```

## TODO

Enable SSL on the API and record the factory cert signature on first request.

## Notes

[device API docs](https://shelly-api-docs.shelly.cloud/gen2/Devices/Gen2/ShellyPlusPlugS)
