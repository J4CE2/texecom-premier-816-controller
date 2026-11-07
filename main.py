#!/usr/bin/env python3
"""
Texecom Premier 816 Control Script
Connects to the panel using settings in config.ini, reports connection status,
and provides options to Arm, Disarm, or Part-Arm areas.
"""

import os
import sys
import argparse
import configparser
from texecom import TexecomPremier


def load_config(config_path: str = "config.ini") -> configparser.ConfigParser:
    """Loads settings from config file."""
    if not os.path.exists(config_path):
        # Also check same directory as this script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        alt_path = os.path.join(script_dir, config_path)
        if os.path.exists(alt_path):
            config_path = alt_path
        else:
            print(f"[!] Error: Configuration file '{config_path}' not found.")
            print("    Please create it by copying the sample:")
            print("    cp config.ini.SAMPLE config.ini")
            sys.exit(1)

    config = configparser.ConfigParser()
    config.read(config_path)
    return config


def run_interactive(client: TexecomPremier, default_area: str):
    """Interactive console menu for controlling the panel."""
    current_area = default_area.upper()

    while True:
        print("\n" + "=" * 45)
        print(f" Texecom Premier 816 Control Menu [Area: {current_area}]")
        print("=" * 45)
        print(" 1) Arm Area (Full Arm)")
        print(" 2) Disarm Area")
        print(" 3) Part Arm Area")
        print(" 4) Query Area Status")
        print(" 5) Read Keypad LCD Display")
        print(" 6) Change Target Area (A, B, C, D)")
        print(" 7) Send Heartbeat")
        print(" 0) Disconnect & Exit")
        print("-" * 45)

        try:
            choice = input("Select an option (0-7): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break

        if choice == "1":
            print(f"[*] Sending Full Arm command for Area {current_area}...")
            ok, msg = client.arm(current_area)
            status_tag = "[OK]" if ok else "[FAIL]"
            print(f"{status_tag} {msg}")

        elif choice == "2":
            print(f"[*] Sending Disarm command for Area {current_area}...")
            ok, msg = client.disarm(current_area)
            status_tag = "[OK]" if ok else "[FAIL]"
            print(f"{status_tag} {msg}")

        elif choice == "3":
            print(f"[*] Sending Part Arm command for Area {current_area}...")
            ok, msg = client.part_arm(current_area)
            status_tag = "[OK]" if ok else "[FAIL]"
            print(f"{status_tag} {msg}")

        elif choice == "4":
            print("[*] Polling area status...")
            status = client.get_area_status()
            if status:
                print("--- Area States ---")
                for area_name, details in status.items():
                    state_str = "Disarmed"
                    if details["full_armed"]:
                        state_str = "FULL ARMED"
                    elif details["part_armed"]:
                        state_str = "PART ARMED"
                    elif details["exit_delay"]:
                        state_str = "EXIT DELAY"
                    print(f"  Area {area_name}: {state_str}")
            else:
                print("[-] Could not retrieve area status.")

        elif choice == "5":
            print("[*] Reading Keypad LCD Display...")
            lcd_text = client.get_lcd_text()
            print("┌" + "─" * 18 + "┐")
            for line in lcd_text.splitlines():
                print(f"│ {line:<16} │")
            print("└" + "─" * 18 + "┘")

        elif choice == "6":
            new_area = input("Enter Area letter (A, B, C, or D): ").strip().upper()
            if new_area in ["A", "B", "C", "D"]:
                current_area = new_area
                print(f"[+] Target Area changed to {current_area}")
            else:
                print("[!] Invalid area. Must be A, B, C, or D.")

        elif choice == "7":
            if client.heartbeat():
                print("[OK] Heartbeat acknowledged by panel.")
            else:
                print("[FAIL] Heartbeat failed.")

        elif choice == "0":
            print("[*] Disconnecting cleanly...")
            break
        else:
            print("[!] Invalid option. Please select 0 to 7.")


def main():
    parser = argparse.ArgumentParser(description="Texecom Premier 816 Control Script")
    parser.add_argument("-c", "--config", default="config.ini", help="Path to config.ini")
    parser.add_argument("-a", "--area", help="Target Area (A, B, C, or D)")
    parser.add_argument("--arm", action="store_true", help="Arm the panel")
    parser.add_argument("--disarm", action="store_true", help="Disarm the panel")
    parser.add_argument("--part-arm", action="store_true", help="Part-arm the panel")
    parser.add_argument("--status", action="store_true", help="Check area status and exit")
    parser.add_argument("--lcd", action="store_true", help="Read virtual keypad LCD text and exit")

    args = parser.parse_args()

    # Load configuration
    config = load_config(args.config)
    host = config.get("panel", "host", fallback="192.168.1.100")
    port = config.getint("panel", "port", fallback=10001)
    udl_password = config.get("panel", "udl_password", fallback="1234")
    default_area = args.area or config.get("panel", "default_area", fallback="A")

    # Map numeric area to letter if needed (e.g. 1 -> A)
    area_map = {"1": "A", "2": "B", "3": "C", "4": "D"}
    default_area = area_map.get(str(default_area), str(default_area)).upper()

    print(f"Connecting to Texecom panel at {host}:{port} with UDL '{udl_password}'...")
    client = TexecomPremier(host=host, port=port, udl_password=udl_password)

    # Attempt connection and output status message
    success, message = client.connect()
    if success:
        print(f"[+] CONNECTION SUCCESSFUL: {message}")
    else:
        print(f"[-] CONNECTION FAILED: {message}")
        sys.exit(1)

    try:
        # CLI direct action flags
        if args.arm:
            ok, msg = client.arm(default_area)
            print(f"[{'OK' if ok else 'FAIL'}] {msg}")
        elif args.disarm:
            ok, msg = client.disarm(default_area)
            print(f"[{'OK' if ok else 'FAIL'}] {msg}")
        elif args.part_arm:
            ok, msg = client.part_arm(default_area)
            print(f"[{'OK' if ok else 'FAIL'}] {msg}")
        elif args.status:
            status = client.get_area_status()
            for area_name, details in status.items():
                state_str = "Disarmed"
                if details["full_armed"]:
                    state_str = "FULL ARMED"
                elif details["part_armed"]:
                    state_str = "PART ARMED"
                elif details["exit_delay"]:
                    state_str = "EXIT DELAY"
                print(f"Area {area_name}: {state_str}")
        elif args.lcd:
            print(client.get_lcd_text())
        else:
            # Interactive mode if no direct action specified
            run_interactive(client, default_area)

    finally:
        client.disconnect()
        print("[*] Disconnected from panel.")


if __name__ == "__main__":
    main()
