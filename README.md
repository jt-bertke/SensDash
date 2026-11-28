# SensDash

SensDash is a desktop dashboard that pulls live data from a car's OBD-II port and displays it in a custom UI. It is built with Python and PySide6, and it was developed and tested on a 2009 Jeep Grand Cherokee Laredo (3.7L V6, AWD) using an OBDLink EX adapter on macOS.

The project is in early development. Many dashboard values are not available on every car, and some features (listed under [Known limitations](#known-limitations)) are still being built. The long-term plan is for a Raspberry Pi in the car to read the OBD-II data and stream it to SensDash over a radio telemetry link.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Running SensDash](#running-sensdash)
- [Data sources: simulated vs. real car](#data-sources-simulated-vs-real-car)
- [Connecting to a car](#connecting-to-a-car)
- [How unavailable data is handled](#how-unavailable-data-is-handled)
- [Configuration reference](#configuration-reference)
- [Adding a new sensor value](#adding-a-new-sensor-value)
- [Data packet format](#data-packet-format)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Safety](#safety)
- [Built with](#built-with)

## Features

### Dashboard page
The main landing page. Every card updates live as data arrives.

| Card | What it shows |
|---|---|
| **ECU Status** | Stored fault codes (DTCs) with descriptions, plus Engine Load and Throttle Position arc gauges |
| **Tires** | A top-down vehicle diagram with the pressure of each tire, colored green (on target), yellow (10% off target) or red (20% off target) |
| **Compass** | Heading dial with a degree readout |
| **Engine Speed** | Current RPM |
| **Gas Mileage** | Instant and average fuel economy |
| **Trip A / B** | Two trip distance counters |
| **Oil Pressure / Temp** | Oil pressure and oil temperature |
| **Coolant Temp** | Engine coolant temperature |
| **Sensor Trends** | A rolling 60-second chart of engine speed, motor current, battery voltage and coolant temperature, with a left axis for RPM and a right axis for the other series |
| **System Log** | Timestamped events: connection changes, sensors coming online or going offline, system health (keeps the latest 100 entries) |
| **Bottom bar** | Battery voltage, ambient temperature, vehicle speed, motor torque and drive state |

The top banner shows the overall connection status, USB and Wi-Fi link icons, and a clock. The side banner has the page navigation and a System Status card.

### Live Data page
An expanded, single-value time-series chart.
- **Metric:** choose which value to plot.
- **Window:** 30 seconds, 1 minute, 2 minutes or 5 minutes.
- **Style:** line, or line with data points.

Up to 10 minutes of history is kept for each value.

### Data Logger page
Lists recorded sensor sessions (session name, date, duration, number of records and size).
- Export the selected sessions or all sessions to CSV.
- Clear the log.

> The Data Logger currently shows placeholder sessions. Recording real sessions from the live stream is planned (see [Roadmap](#roadmap)).

### About page
Project description, vehicle information and the tech stack.

### Works with any car (in progress)
SensDash does not assume what a car can report. Each time it connects, it asks the car which values it supports, checks them against its own catalog, and tells the dashboard what is available. Cards for values the car does not provide show a **"Data unavailable for this car"** placeholder. See [How unavailable data is handled](#how-unavailable-data-is-handled).

### What a user can change
There is no settings page. Settings are changed directly in the code, in a few clearly marked places. See the [Configuration reference](#configuration-reference) for the full list. In short, you can:
- switch between simulated data and a real car
- choose the OBD adapter's serial port
- pick imperial or metric units
- set the engine size used for fuel economy estimates
- add or remove the values SensDash can read
- add descriptions for fault codes
- change tire pressure targets, chart windows, polling rates, colors, margins and window size

## Requirements

- **Python 3** (developed on Python 3.14.0; other recent Python 3 versions will likely work but have not been tested)
- These Python libraries:
  - [PySide6](https://pypi.org/project/PySide6/) for the user interface (version 6.8 or newer is recommended, so the window title bar can follow the dark theme)
  - [qtawesome](https://pypi.org/project/QtAwesome/) for icons
  - [pyqtgraph](https://pypi.org/project/pyqtgraph/) for the charts
  - [obd](https://pypi.org/project/obd/) (python-OBD) for talking to the car. It also installs `pyserial`.
- **For a real car:** an OBD-II adapter (an ELM327-compatible adapter or an OBDLink adapter) and a vehicle with an OBD-II port. Simulated mode needs no hardware.

## Installation

1. **Install Python 3** and make sure it is available from your terminal.

2. **Open a terminal in the `DashboardFrontend` folder** (the folder that contains `main.py`).

3. **Create a virtual environment:**

   Windows:
   ```
   python -m venv .venv
   ```
   macOS:
   ```
   python3 -m venv .venv
   ```

4. **Activate the virtual environment:**

   Windows (PowerShell):
   ```
   .\.venv\Scripts\Activate.ps1
   ```
   Windows (Command Prompt):
   ```
   .venv\Scripts\activate.bat
   ```
   macOS:
   ```
   source .venv/bin/activate
   ```

   Your terminal prompt should now start with `(.venv)`. If you are using an IDE, select this environment as the project interpreter.

5. **Install the libraries.** With the environment active, `pip` works the same on every platform:
   ```
   pip install PySide6 qtawesome pyqtgraph obd
   ```
   Or save these four names in a file called `requirements.txt` and run:
   ```
   pip install -r requirements.txt
   ```

## Running SensDash

With the virtual environment active, run this from the `DashboardFrontend` folder:

Windows:
```
python main.py
```
macOS:
```
python3 main.py
```

SensDash starts in **simulated** mode by default, so you can explore the whole interface without a car.

## Data sources: simulated vs. real car

The data source is chosen by two settings at the top of `main_window.py`:

```python
DATA_SOURCE = "simulated"   # "simulated" = fake data, "obd" = the real car through the OBD adapter
OBD_PORT = None             # None = auto-detect, or something like "/dev/cu.usbserial-XXXX"
```

- **`"simulated"`** generates random but plausible values every half second for every card. Use it to work on the interface or to demo the app.
- **`"obd"`** reads live data from a car through an OBD-II adapter.

Restart the app after changing either setting.

## Connecting to a car

Tested with an OBDLink EX USB adapter on macOS and a 2009 Jeep Grand Cherokee. Other ELM327-compatible adapters should work through python-OBD, but they have not been tested here.

### 1. Plug in the adapter
Plug the adapter into the car's OBD-II port (usually under the dashboard on the driver's side), then connect it to your computer. Turn the ignition **on**. The engine running gives the most data.

### 2. Find the serial port
Run the probe script, which also lists every serial port on your computer:
```
python obd_probe.py
```
Look for your adapter in the list, for example:
```
/dev/cu.usbserial-223230441420 - OBDLink EX
```
On Windows it will look like `COM3`. If auto-detection does not find the adapter, pass the port explicitly:
```
python obd_probe.py /dev/cu.usbserial-223230441420
```

### 3. Read the probe report
`obd_probe.py` connects to the car and writes `obd_probe_report.txt`. It reports:
- the connection status, port and protocol
- every live value the car supports, with a sample reading
- any stored fault codes
- which of the values SensDash uses are supported
- how many queries per second the adapter can do

Add `--debug` to see python-OBD's full low-level output when something goes wrong:
```
python obd_probe.py --debug
```
The `Status:` line tells you how far the connection got:

| Status | Meaning |
|---|---|
| `Not Connected` | The computer cannot talk to the adapter at all |
| `ELM Connected` or `OBD Connected` | The adapter works, but the car is not answering (is the ignition on?) |
| `Car Connected` | Everything is working |

### 4. Point SensDash at the car
In `main_window.py`:
```python
DATA_SOURCE = "obd"
OBD_PORT = "/dev/cu.usbserial-223230441420"   # use the port from step 2, or None to auto-detect
```
Run the app. The terminal prints `[OBD] ...` messages as it connects. When the car responds, the banner switches to CONNECTED and the cards begin to fill in. If you unplug the adapter, the app shows DISCONNECTED and reconnects automatically when it comes back.

## How unavailable data is handled

Every time SensDash connects to a car, it:
1. Asks the car which values it supports.
2. Test-reads each value, because some cars list values they never actually answer.
3. Reports the list of available values (called "capabilities") to the dashboard.

The dashboard then works like this. Nothing is swapped for something else: a value is either available or shown as unavailable.

- **A whole card** with no available values is replaced by a dashed **"Data unavailable for this car"** card that keeps its title.
- **A single value inside a card** that stays visible (one half of a two-value card, a bottom bar cell, a gauge, a chart line) shows **Unavailable** or **N/A** in gray.
- **Before a car has connected**, nothing is marked unavailable. Cards show `--` until the car reports what it supports.
- **Fuel economy** is only available when it can be calculated from what the car reports (a fuel-rate value, a MAF sensor, or manifold pressure plus RPM and intake temperature).

On the 2009 Jeep Grand Cherokee used for development, engine speed, coolant temperature, engine load, throttle position, battery voltage, ambient temperature, vehicle speed, estimated fuel economy and fault codes are available. Compass, tire pressure, trip counters, oil pressure and oil temperature are not provided over OBD-II on that car, so those cards show the unavailable placeholder.

## Configuration reference

All settings live in the code. These are the places to look.

### Main settings

| Setting | File | Default | What it does |
|---|---|---|---|
| `DATA_SOURCE` | `main_window.py` | `"simulated"` | `"simulated"` for fake data, `"obd"` for a real car |
| `OBD_PORT` | `main_window.py` | `None` | Adapter serial port (`None` auto-detects; examples: `"/dev/cu.usbserial-XXXX"`, `"COM3"`) |
| `UNIT_SYSTEM` | `pages/utilities/sensors.py` | `"imperial"` | `"imperial"` (mph, °F) or `"metric"` (km/h, °C). **Keep this on `"imperial"` for now:** the unit labels printed on the dashboard cards are still fixed to imperial |
| `ENGINE_DISPLACEMENT_L` | `pages/utilities/sensors.py` | `3.7` | Engine size in liters. Only used to estimate fuel economy on cars with no MAF or fuel-rate value |
| `VOLUMETRIC_EFFICIENCY` | `pages/utilities/sensors.py` | `0.80` | Also used only for that estimate. It is a guess; to calibrate it, compare a real tank of gas against SensDash's average and adjust until they agree |
| `CATALOG` | `pages/utilities/sensors.py` | see file | The list of values SensDash knows how to read. See [Adding a new sensor value](#adding-a-new-sensor-value) |
| `DTC_NOTES` | `pages/utilities/obd_feed.py` | `{}` | Descriptions for fault codes python-OBD doesn't know. Add entries like `"P0XXX": "Description here"` once you have looked a code up |

### Polling behavior (`ObdWorker` in `pages/utilities/obd_feed.py`)

| Setting | Default | What it does |
|---|---|---|
| `SLOW_PER_PASS` | `2` | How many slow-changing values are read each pass (they take turns) |
| `RARE_EVERY` | `10` | One rarely-changing value (such as fuel level) is read every this many passes |
| `DTC_EVERY` | `100` | Fault codes are checked every this many passes |
| `MAX_EMPTY_PASSES` | `15` | Passes with no data before SensDash decides the link has died and reconnects |
| `RECONNECT_DELAY_MS` | `3000` | Wait between reconnect attempts |

Each value in the catalog has a polling group: `FAST` (every pass), `SLOW` or `RARE`. The adapter can only answer one question at a time (about 60 per second in testing with the OBDLink EX), so the groups keep the dashboard responsive on cars that support many values.

### Interface settings

| Setting | File | Default | What it does |
|---|---|---|---|
| `interval_ms` | `fetcher.py` (`SimulatedFeed`) | `500` | How often simulated data updates |
| `SENSOR_STALE_THRESHOLD` | `fetcher.py` (`ConnectionManager`) | `3.0` | Seconds without data before a sensor is logged as disconnected |
| `target_psi` | `cards.py` (`TirePressureCard`) | `35` | Target tire pressure used for the color coding |
| Tire color thresholds | `cards.py` (`TireDiagram._pressure_color`) | 10% / 20% | How far off target before a tire turns yellow / red |
| `window_seconds`, `max_points` | `cards.py` (`SensorTrends`) | `60`, `600` | Trend chart time window and how many points it keeps |
| Trend chart right axis | `cards.py` (`SensorTrends`, `right_vb.setYRange`) | `0` to `250` | Scale for the voltage and temperature lines |
| `MAX_ENTRIES` | `cards.py` (`SystemLog`) | `100` | Number of System Log entries kept |
| `WINDOW_OPTIONS`, `MAX_HISTORY_SECONDS`, `METRICS` | `livedata.py` | see file | Time windows, history length and the values listed on the Live Data page |
| Colors, `PAGE_MARGIN` | `pages/utilities/theme.py` | see file | Shared colors and page spacing |
| Window size | `main_window.py` (`resize`, `setMinimumSize`) | 1200x700 / min 1600x900 | Window dimensions. The layout is designed for 1600x900 or larger |

## Adding a new sensor value

To teach SensDash a new value the car can report, add one line to `CATALOG` in `pages/utilities/sensors.py`:

```python
Metric("oil_temp", "Oil Temp", "OIL_TEMP",
       ("degF", "°F", 100, 300), ("degC", "°C", 40, 150), SLOW),
```

The fields are:
1. **key**: the name used in data packets (for example `oil_temp`)
2. **label**: the name shown in the interface
3. **command**: the python-OBD command name (run `obd_probe.py` to see what your car supports)
4. **imperial / metric**: `(unit to convert to, label to show, low end of range, high end of range)`
5. **group**: `FAST`, `SLOW` or `RARE`
6. an optional number of decimal places

Once a value is in the catalog, it is read automatically on any car that supports it, and it appears in the data packets and in the list of available values. Showing it on the dashboard still means pointing a card at its key in `pages/dashboard.py`.

## Data packet format

Everything that reaches the interface is a packet: a plain Python dictionary of readings. The simulator, the OBD reader and (in the future) the Raspberry Pi all produce the same format, which is what keeps the interface independent of where the data comes from. Only the keys that were read are included in a packet, and the dashboard handles partial packets.

Packets use the units of the selected `UNIT_SYSTEM` (shown here for imperial):

| Key | Unit | Source |
|---|---|---|
| `rpm` | RPM | OBD-II |
| `vehicle_speed` | mph | OBD-II |
| `throttle_position` | % | OBD-II |
| `engine_load` | % | OBD-II |
| `coolant_temp` | °F | OBD-II |
| `ambient_temp` | °F | OBD-II |
| `battery_voltage` | V | Adapter (voltage at the OBD port) |
| `instant_mpg` | mpg | Calculated from other values |
| `faults` | list of `{"code": ..., "description": ...}` | OBD-II (read only) |
| `ts` | seconds since 1970 | Time the packet was produced |
| `oil_temp` | °F | OBD-II, only on cars that support it |

The catalog also reads `intake_temp`, `intake_pressure`, `maf`, `fuel_rate`, `accelerator_pos`, `timing_advance`, the fuel trims, `commanded_ratio`, `catalyst_temp_b1s1`, `fuel_level` and `barometric_pressure` whenever a car supports them. They appear in packets but do not have a dashboard card yet.

These dashboard values are not standard OBD-II data, so they need other hardware or calculations. They are supported by the interface and the simulator, and show as unavailable on a real car for now:

| Key | Unit |
|---|---|
| `oil_pressure` | psi |
| `motor_current` | A |
| `motor_torque` | ft-lbs |
| `drive_state` | text, such as `P` or `D` |
| `heading` | degrees |
| `tire_fl`, `tire_fr`, `tire_rl`, `tire_rr` | psi |
| `avg_mpg` | mpg |
| `trip_a`, `trip_b` | miles |

## Project structure

```
DashboardFrontend/
├── main.py                   # Starts the app
├── main_window.py            # Window, page switching, data source settings
├── obd_probe.py              # Standalone tool: finds the adapter and reports what a car supports
└── pages/
    ├── dashboard.py          # Dashboard page and the "unavailable" logic
    ├── livedata.py           # Live Data page
    ├── logs.py               # Data Logger page
    ├── about.py              # About page
    └── utilities/
        ├── cards.py          # Every reusable card and widget (gauges, tires, charts, banners)
        ├── theme.py          # Shared colors, spacing and page header
        ├── fetcher.py        # ConnectionManager, TelemetryManager and the simulated feed
        ├── obd_feed.py       # Real OBD reader (background thread, discovery, polling)
        └── sensors.py        # Catalog of known values, units, and fuel economy math
```

How the pieces fit together:

```
main_window.py        creates the ConnectionManager, TelemetryManager and the data feed
      |
obd_feed.py           background thread owns the OBD connection and polls the car
      |  packets ------------> TelemetryManager ----> dashboard and Live Data pages
      |  what the car supports ---> TelemetryManager ----> dashboard (shows or hides cards)
      |  link up / down ------> ConnectionManager ---> banners, System Log
```

The OBD connection runs in its own thread because connecting takes several seconds and would otherwise freeze the window.

## Troubleshooting

**`ModuleNotFoundError: No module named 'pages.dashboard'`**
A file is not where Python expects it. Check that the `pages` folder is named exactly `pages`, that `dashboard.py`, `livedata.py`, `logs.py` and `about.py` are inside it, and that `cards.py`, `theme.py`, `fetcher.py`, `obd_feed.py` and `sensors.py` are inside `pages/utilities`. A browser may also have saved a download as something like `dashboard (1).py`; rename it to exactly `dashboard.py`.

**`python-OBD is not installed (pip install obd)` in the terminal**
Run `pip install obd` with the virtual environment active. Simulated mode works without it.

**"query failed, no connection available" or the probe reports `Not Connected`**
The computer could not talk to the adapter. Check that the adapter appears in the port list printed by `obd_probe.py` (try another USB port or cable, and avoid hubs), that it is plugged into the car and powered, and that no other program is holding the port. Pass the port explicitly (`python obd_probe.py /dev/cu.usbserial-XXXX`), because auto-detect can try the wrong ports on macOS.

**The adapter connects but the car does not respond (`ELM Connected` / `OBD Connected`)**
Turn the ignition on and make sure the adapter is fully seated in the OBD port.

**Cards stay on `--` in OBD mode**
The car has not connected yet. Watch the terminal for `[OBD] ...` messages. The app retries every few seconds.

**A card says "Data unavailable for this car"**
The car does not provide that value over OBD-II, or it listed the value but never answered. Run `obd_probe.py` to see what the car actually reports.

**The title bar is white instead of dark**
The dark title bar needs PySide6 6.8 or newer. It is cosmetic only.

**The window does not fit on my screen**
The layout expects at least 1600x900. Lower the `setMinimumSize` values in `main_window.py` if your screen is smaller, though the cards may look cramped.

## Known limitations

- **The Data Logger shows placeholder sessions.** Recording real sessions from the live stream is not built yet.
- **The Live Data page uses a fixed list of values** (`METRICS` in `livedata.py`) instead of the values the connected car supports.
- **Metric units are partial.** The packet data follows `UNIT_SYSTEM`, but the unit labels printed on the dashboard cards are fixed to imperial.
- **Fuel economy is an estimate.** On cars without a fuel-rate or MAF value it is calculated from manifold pressure and a guessed engine efficiency, so it may be off by 15-20% until calibrated. It assumes a gasoline engine.
- **Average mpg and trip counters are not calculated yet**, so they show as unavailable on a real car.
- **Oil pressure, tire pressure, compass heading, motor torque and drive state** are not standard OBD-II values. They need additional hardware or manufacturer-specific data.
- **Some labels come from the original design inspiration** (for example "Motor Current" and "Motor Torque") and do not all apply to a gasoline car.
- Tested only with an OBDLink EX on macOS and one vehicle. Behavior with other adapters, operating systems and cars is untested. Older cars that do not use CAN (before about 2008) are handled by python-OBD but update more slowly.

## Roadmap

- Record real data sessions to the Data Logger and export them to CSV
- Let the Live Data page list only the values the connected car supports
- Calculate average mpg and trip counters
- Fully metric-aware cards
- A Raspberry Pi in the car that reads OBD-II data and streams it to SensDash over a radio telemetry link, using the same packet format
- Optional extra sensors (GPS or compass, TPMS) to fill in the values OBD-II cannot provide

## Safety

SensDash only **reads** data from the car. It never clears fault codes or sends commands that change anything on the vehicle. Even so:
- Do not operate or look at the laptop while driving. Set it up while parked or have a passenger run it.
- The fuel economy figure is an estimate, and this is a hobby project. Do not rely on it for safety decisions.
- Use an adapter that is rated for your car and follow the adapter manufacturer's instructions.

## Built with

- [PySide6](https://doc.qt.io/qtforpython-6/) (Qt for Python)
- [pyqtgraph](https://www.pyqtgraph.org/)
- [QtAwesome](https://github.com/spyder-ide/qtawesome)
- [python-OBD](https://python-obd.readthedocs.io/)
