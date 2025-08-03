#!/usr/bin/env python3
"""
Shelly Plus Plug S API - Complete programmatic interface for monitoring systems
Designed for integration with Prometheus, Grafana, and other monitoring tools
"""

import requests
from requests.auth import HTTPDigestAuth
import json
import time
import sys
import argparse
from datetime import datetime
import os

# Configuration
DEVICE_IP = os.environ.get("SHELLY_IP", "0.0.0.0")
USERNAME = os.environ.get("SHELLY_USER", "admin")
PASSWORD = os.environ.get("SHELLY_PASS", "your_password_here")


class ShellyAPI:
    def __init__(self, ip, username, password):
        self.ip = ip
        self.auth = HTTPDigestAuth(username, password)
        self.base_url = f"http://{ip}/rpc"

    def get_metrics(self):
        """
        Get all metrics as a structured dictionary
        Returns None on error, structured data on success
        """
        try:
            url = f"{self.base_url}/Switch.GetStatus?id=0"
            response = requests.get(url, auth=self.auth, timeout=10)
            response.raise_for_status()
            raw_data = response.json()

            # Normalize data into consistent structure
            metrics = {
                "timestamp": time.time(),
                "timestamp_iso": datetime.utcnow().isoformat() + "Z",
                "device_ip": self.ip,
                "switch_output": 1 if raw_data["output"] else 0,
                "power_watts": raw_data["apower"],
                "voltage_volts": raw_data["voltage"],
                "current_amperes": raw_data["current"],
                "total_energy_wh": raw_data["aenergy"]["total"],
                "temperature_celsius": raw_data["temperature"]["tC"],
                "temperature_fahrenheit": raw_data["temperature"]["tF"],
                "energy_by_minute": raw_data["aenergy"]["by_minute"],
                "source": raw_data["source"],
            }

            return metrics

        except requests.RequestException as e:
            return {"error": str(e), "timestamp": time.time()}
        except KeyError as e:
            return {
                "error": f"Missing field in response: {e}",
                "timestamp": time.time(),
            }

    def set_switch(self, state):
        """
        Set switch state
        Args: state (bool) - True for on, False for off
        Returns: dict with success status and previous state
        """
        try:
            url = f"{self.base_url}/Switch.Set?id=0&on={str(state).lower()}"
            response = requests.get(url, auth=self.auth, timeout=10)
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "was_on": result.get("was_on", False),
                "requested_state": state,
                "timestamp": time.time(),
            }

        except requests.RequestException as e:
            return {"success": False, "error": str(e), "timestamp": time.time()}

    def reset_counters(self, counter_types=None):
        """
        Reset energy counters on the device
        Args: counter_types (list) - List of counter types to reset ['aenergy', 'ret_aenergy']
                                   If None, resets all counters
        Returns: dict with success status and previous counter values
        """
        try:
            url = f"{self.base_url}/Switch.ResetCounters?id=0"
            if counter_types:
                # Convert list to JSON array string for URL parameter
                types_param = json.dumps(counter_types)
                url += f"&type={types_param}"

            response = requests.get(url, auth=self.auth, timeout=10)
            response.raise_for_status()
            result = response.json()

            return {"success": True, "reset_counters": result, "timestamp": time.time()}

        except requests.RequestException as e:
            return {"success": False, "error": str(e), "timestamp": time.time()}


class OutputFormatter:
    @staticmethod
    def json_output(data, pretty=False):
        """Output as JSON"""
        if pretty:
            return json.dumps(data, indent=2)
        return json.dumps(data)

    @staticmethod
    def prometheus_output(data):
        """Output in Prometheus metrics format"""
        if "error" in data:
            return f"# ERROR: {data['error']}\nshelly_up 0"

        metrics = []
        timestamp_ms = int(data["timestamp"] * 1000)

        # Add labels for the device
        labels = f'{{device_ip="{data["device_ip"]}"}}'

        metrics.extend(
            [
                "# HELP shelly_up Device reachability (1 = up, 0 = down)",
                "# TYPE shelly_up gauge",
                f"shelly_up{labels} 1 {timestamp_ms}",
                "",
                "# HELP shelly_switch_output Switch output state (1 = on, 0 = off)",
                "# TYPE shelly_switch_output gauge",
                f"shelly_switch_output{labels} {data['switch_output']} {timestamp_ms}",
                "",
                "# HELP shelly_power_watts Current power consumption in watts",
                "# TYPE shelly_power_watts gauge",
                f"shelly_power_watts{labels} {data['power_watts']} {timestamp_ms}",
                "",
                "# HELP shelly_voltage_volts Supply voltage in volts",
                "# TYPE shelly_voltage_volts gauge",
                f"shelly_voltage_volts{labels} {data['voltage_volts']} {timestamp_ms}",
                "",
                "# HELP shelly_current_amperes Current draw in amperes",
                "# TYPE shelly_current_amperes gauge",
                f"shelly_current_amperes{labels} {data['current_amperes']} {timestamp_ms}",
                "",
                "# HELP shelly_energy_total_wh Total energy consumed in watt-hours",
                "# TYPE shelly_energy_total_wh counter",
                f"shelly_energy_total_wh{labels} {data['total_energy_wh']} {timestamp_ms}",
                "",
                "# HELP shelly_temperature_celsius Device temperature in Celsius",
                "# TYPE shelly_temperature_celsius gauge",
                f"shelly_temperature_celsius{labels} {data['temperature_celsius']} {timestamp_ms}",
            ]
        )

        return "\n".join(metrics)

    @staticmethod
    def key_value_output(data):
        """Output as key=value pairs (good for shell scripts)"""
        if "error" in data:
            return f"error={data['error']}\nup=0"

        return "\n".join(
            [
                f"timestamp={data['timestamp']}",
                f"device_ip={data['device_ip']}",
                f"switch_output={data['switch_output']}",
                f"power_watts={data['power_watts']}",
                f"voltage_volts={data['voltage_volts']}",
                f"current_amperes={data['current_amperes']}",
                f"total_energy_wh={data['total_energy_wh']}",
                f"temperature_celsius={data['temperature_celsius']}",
                "up=1",
            ]
        )

    @staticmethod
    def influxdb_output(data, measurement="shelly_power"):
        """Output in InfluxDB line protocol format"""
        if "error" in data:
            timestamp_ns = int(data["timestamp"] * 1_000_000_000)
            return f'{measurement},device_ip={data.get("device_ip", "unknown")} up=0i,error="{data["error"]}" {timestamp_ns}'

        timestamp_ns = int(data["timestamp"] * 1_000_000_000)
        tags = f"device_ip={data['device_ip']}"

        fields = [
            "up=1i",
            f"switch_output={data['switch_output']}i",
            f"power_watts={data['power_watts']}",
            f"voltage_volts={data['voltage_volts']}",
            f"current_amperes={data['current_amperes']}",
            f"total_energy_wh={data['total_energy_wh']}",
            f"temperature_celsius={data['temperature_celsius']}",
        ]

        return f"{measurement},{tags} {','.join(fields)} {timestamp_ns}"


def main():
    parser = argparse.ArgumentParser(
        description="Shelly Plus Plug S API for monitoring systems",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s metrics --format json          # JSON output for scripts
  %(prog)s metrics --format prometheus    # Prometheus metrics format
  %(prog)s metrics --format kv            # Key-value pairs
  %(prog)s metrics --format influxdb      # InfluxDB line protocol
  %(prog)s switch on                      # Turn switch on
  %(prog)s switch off                     # Turn switch off
  %(prog)s health                         # Simple health check (exit code based)
  %(prog)s reset                          # Reset all energy counters (interactive)
  %(prog)s reset --confirm                # Reset all counters (no prompt)
  %(prog)s reset --counters aenergy       # Reset only active energy counter
  %(prog)s reset --confirm --format kv    # Reset for automation

Environment variables:
  SHELLY_IP    Device IP address (default: 0.0.0.0)
  SHELLY_USER  Username (default: admin)
  SHELLY_PASS  Password (required)
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Metrics command
    metrics_parser = subparsers.add_parser("metrics", help="Get device metrics")
    metrics_parser.add_argument(
        "--format",
        choices=["json", "prometheus", "kv", "influxdb"],
        default="json",
        help="Output format (default: json)",
    )
    metrics_parser.add_argument(
        "--pretty", action="store_true", help="Pretty-print JSON output"
    )

    # Switch control command
    switch_parser = subparsers.add_parser("switch", help="Control switch")
    switch_parser.add_argument(
        "action", choices=["on", "off", "status"], help="Switch action"
    )
    switch_parser.add_argument(
        "--format", choices=["json", "kv"], default="json", help="Output format"
    )

    # Health check command
    health_parser = subparsers.add_parser(
        "health", help="Health check (exit code based)"
    )
    health_parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress output, only use exit codes",
    )

    # Reset command
    reset_parser = subparsers.add_parser("reset", help="Reset energy counters")
    reset_parser.add_argument(
        "--counters",
        nargs="*",
        choices=["aenergy", "ret_aenergy"],
        help="Specific counter types to reset (default: all)",
    )
    reset_parser.add_argument(
        "--format", choices=["json", "kv"], default="json", help="Output format"
    )
    reset_parser.add_argument(
        "--confirm",
        action="store_true",
        help="Skip confirmation prompt (required for automation)",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Initialize API
    api = ShellyAPI(DEVICE_IP, USERNAME, PASSWORD)

    if args.command == "metrics":
        data = api.get_metrics()

        if args.format == "json":
            print(OutputFormatter.json_output(data, args.pretty))
        elif args.format == "prometheus":
            print(OutputFormatter.prometheus_output(data))
        elif args.format == "kv":
            print(OutputFormatter.key_value_output(data))
        elif args.format == "influxdb":
            print(OutputFormatter.influxdb_output(data))

        # Exit with error code if there was an error
        if "error" in data:
            sys.exit(1)

    elif args.command == "switch":
        if args.action in ["on", "off"]:
            state = args.action == "on"
            result = api.set_switch(state)

            if args.format == "json":
                print(OutputFormatter.json_output(result))
            elif args.format == "kv":
                if result["success"]:
                    print(
                        f"success=1\nwas_on={int(result['was_on'])}\nrequested_state={int(state)}"
                    )
                else:
                    print(f"success=0\nerror={result['error']}")

            if not result["success"]:
                sys.exit(1)

        elif args.action == "status":
            data = api.get_metrics()
            if "error" in data:
                print(f"Error: {data['error']}")
                sys.exit(1)
            else:
                state = "on" if data["switch_output"] else "off"
                if args.format == "json":
                    print(
                        OutputFormatter.json_output(
                            {
                                "switch_state": state,
                                "switch_output": data["switch_output"],
                            }
                        )
                    )
                else:
                    print(f"switch_state={state}")

    elif args.command == "health":
        data = api.get_metrics()

        if "error" in data:
            if not args.quiet:
                print(f"CRITICAL - {data['error']}")
            sys.exit(2)  # Critical
        else:
            if not args.quiet:
                print(f"OK - Device responding, {data['power_watts']}W")
            sys.exit(0)  # OK

    elif args.command == "reset":
        # Safety check - require confirmation unless --confirm is used
        if not args.confirm:
            current_data = api.get_metrics()
            if "error" not in current_data:
                current_energy = current_data["total_energy_wh"]
                print(f"⚠️  About to reset energy counters!")
                print(f"Current total energy: {current_energy} Wh")

                if args.counters:
                    print(f"Resetting counters: {', '.join(args.counters)}")
                else:
                    print("Resetting ALL energy counters")

                confirm = input("Continue? [y/N]: ").strip().lower()
                if confirm not in ["y", "yes"]:
                    print("Reset cancelled")
                    sys.exit(0)

        # Perform the reset
        counter_types = args.counters if args.counters else None
        result = api.reset_counters(counter_types)

        if args.format == "json":
            print(OutputFormatter.json_output(result))
        elif args.format == "kv":
            if result["success"]:
                reset_info = result["reset_counters"]
                output_lines = ["success=1"]

                if "aenergy" in reset_info:
                    output_lines.append(
                        f"previous_total_energy_wh={reset_info['aenergy']['total']}"
                    )
                if "ret_aenergy" in reset_info:
                    output_lines.append(
                        f"previous_returned_energy_wh={reset_info['ret_aenergy']['total']}"
                    )

                print("\n".join(output_lines))
            else:
                print(f"success=0\nerror={result['error']}")

        if not result["success"]:
            sys.exit(1)
        else:
            if args.format != "json" and args.format != "kv":
                print("✅ Energy counters reset successfully")


if __name__ == "__main__":
    main()
