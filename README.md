# Texecom Premier 816 Python Client

A lightweight, standalone Python client for connecting to a **Texecom Premier 816** alarm panel over TCP (via ComIP or SmartCom), authenticating with the UDL password, checking connection status, and arming, disarming, or part-arming areas.

## Tested Panels

This client has only been tested on the following panel:

**Premier International 816**

Panel Software:
* 14.x
* 16.x

## Features

- **Connect & Authenticate**: Connects to the panel over TCP socket and authenticates with the panel's UDL password using Texecom's native framing (`\W<password>/`).
- **Connection Status Report**: Returns clear status feedback on whether connection and authentication succeeded or failed.
- **Arming Controls**:
  - Full Arm (`\A<area>/`)
  - Disarm (`\D<area>/`)
  - Part Arm (`\Y<area>/`)
  - Reset (`\R<area>/`)
- **Area Status & LCD Monitoring**:
  - Polls armed state for Areas A, B, C, and D (`\P\x07\x0A/`)
  - Live 2×16 keypad LCD screen retrieval (`\L/`)
  - Heartbeat keep-alive (`\V/`)
  - Clean hangup disconnect (`\H/`)

---

## Configuration

Copy the sample configuration file to `config.ini`:

```bash
cp config.ini.SAMPLE config.ini
```

Then edit `config.ini` with your panel's details:

```ini
[panel]
# IP address or hostname of your Texecom ComIP / SmartCom module
host = 192.168.1.100

# Port (Texecom ComIP default is usually 10001)
port = 10001

# UDL (Upload/Download) password configured in panel Wintex/options (default often 1234 or 0000)
udl_password = 0000

# Optional: User PIN code if needed
user_pin = 0000

# Default area to control (1 or A = Area A, 2 or B = Area B, etc.)
default_area = A
```

---

## Usage

### 1. Interactive Menu Mode
Run without arguments to launch an interactive menu:

```bash
python3 main.py
```

Example Menu:
```text
=============================================
 Texecom Premier 816 Control Menu [Area: A]
=============================================
 1) Arm Area (Full Arm)
 2) Disarm Area
 3) Part Arm Area
 4) Query Area Status
 5) Read Keypad LCD Display
 6) Change Target Area (A, B, C, D)
 7) Send Heartbeat
 0) Disconnect & Exit
---------------------------------------------
Select an option (0-7): 
```

### 2. Command Line Arguments
You can also automate actions from other scripts or Home Assistant / cron jobs:

```bash
# Arm default area
python3 main.py --arm

# Arm specific area (e.g. Area B)
python3 main.py --arm -a B

# Disarm Area A
python3 main.py --disarm -a A

# Part-arm Area A
python3 main.py --part-arm -a A

# Check armed/disarmed status of all areas
python3 main.py --status

# Read current Keypad LCD display
python3 main.py --lcd
```
