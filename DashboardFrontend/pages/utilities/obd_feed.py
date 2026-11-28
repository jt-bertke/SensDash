#obd_feed.py -- reads live data from a car through an OBD-II adapter using python-OBD and
# hands it to the rest of the app. It works with any car: on every connect it asks the car
# what it supports, checks the catalog in sensors.py, and tells the UI what's available.


import time

from PySide6.QtCore import QObject, QThread, Signal

from pages.utilities import sensors

try:
    import obd
except ImportError:
    obd = None

#Fault code descriptions python-OBD doesn't know. Add your own once you've looked a code up:
#   "P0XXX": "Description here",
DTC_NOTES = {}


#python-OBD returns "pint" quantities (a number that carries its unit).
# This turns one into a plain float, converting units first if asked.
def to_number(value, unit=None):
    if value is None:
        return None
    try:
        if unit is not None and hasattr(value, "to"):
            value = value.to(unit)
        return float(getattr(value, "magnitude", value))
    except Exception:
        return None


class ObdWorker(QThread):
    packet_ready = Signal(dict)         #a new batch of readings
    capabilities_ready = Signal(dict)   #what this car supports (sent once per connection)
    link_changed = Signal(bool)         #True = adapter AND car are responding
    message = Signal(str)               #human readable status text

    RECONNECT_DELAY_MS = 3000
    SLOW_PER_PASS = 2           #slow values read per pass (they take turns)
    RARE_EVERY = 10             #one rare value every 10th pass
    DTC_EVERY = 100             #fault codes are checked every 100th pass
    MAX_EMPTY_PASSES = 15       #this many passes with no data = assume the link died

    def __init__(self, port=None, baudrate=None, unit_system=sensors.UNIT_SYSTEM):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.unit_system = unit_system
        self._running = False

    def stop(self):
        self._running = False
        self.wait(8000)

    def _pause(self, ms):
        waited = 0
        while self._running and waited < ms:
            self.msleep(100)
            waited += 100

    def run(self):
        if obd is None:
            self.message.emit("python-OBD is not installed (pip install obd)")
            return

        self._running = True
        while self._running:
            connection = self._connect()
            if connection is None:
                self._pause(self.RECONNECT_DELAY_MS)
                continue

            self.link_changed.emit(True)
            try:
                self._poll(connection)
            except Exception as exc:
                self.message.emit(f"OBD error: {exc}")
            finally:
                connection.close()
                self.link_changed.emit(False)

            self._pause(self.RECONNECT_DELAY_MS)

    def _connect(self):
        self.message.emit("Connecting to OBD adapter...")
        try:
            connection = obd.OBD(portstr=self.port, baudrate=self.baudrate, fast=True)
        except Exception as exc:
            self.message.emit(f"Adapter error: {exc}")
            return None

        status = connection.status()
        if status != obd.OBDStatus.CAR_CONNECTED:
            self.message.emit(f"Adapter status: {status} (is the ignition on?)")
            connection.close()
            return None

        self.message.emit("OBD connected")
        return connection

    #Step 1: work out which catalog values this car really provides.
    # A value counts only if the car lists it as supported AND answers with a number,
    # because some cars list values they never actually send.
    def _discover(self, connection):
        found = []
        for metric in sensors.CATALOG:
            command = getattr(obd.commands, metric.command, None)
            if command is None or not connection.supports(command):
                continue
            response = connection.query(command)
            if response.is_null() or to_number(response.value) is None:
                continue
            found.append((metric, command))
        return found

    def _poll(self, connection):
        found = self._discover(connection)
        if not found:
            self.message.emit("The car reported none of the values we know about")
            return

        dtc_command = getattr(obd.commands, "GET_DTC", None)
        keys = {metric.key for metric, _ in found}
        capabilities = {m.key: sensors.describe(m, self.unit_system) for m, _ in found}
        method = sensors.fuel_economy_method(keys)
        if method:
            capabilities[sensors.FUEL_ECONOMY.key] = sensors.describe(sensors.FUEL_ECONOMY, self.unit_system)
        if dtc_command is not None and connection.supports(dtc_command):
            capabilities["faults"] = {"label": "Fault Codes", "unit": "", "lo": 0, "hi": 0, "decimals": 0}
        self.capabilities_ready.emit(capabilities)
        self.message.emit(f"Car supports {len(found)} usable values (fuel economy: {method or 'not available'})")

        fast = [f for f in found if f[0].group == sensors.FAST]
        slow = [f for f in found if f[0].group == sensors.SLOW]
        rare = [f for f in found if f[0].group == sensors.RARE]
        

        raw = {}       #latest python-OBD value for each key, used for calculated values
        slow_index = 0
        rare_index = 0
        cycle = 0
        empty = 0

        while self._running:
            packet = {}

            #This pass: every fast value, the next couple of slow ones, and sometimes a rare one
            todo = list(fast)
            for _ in range(min(self.SLOW_PER_PASS, len(slow))):
                todo.append(slow[slow_index % len(slow)])
                slow_index += 1
            if rare and cycle % self.RARE_EVERY == 0:
                todo.append(rare[rare_index % len(rare)])
                rare_index += 1

            for metric, command in todo:
                response = connection.query(command)
                if response.is_null():
                    continue
                unit = getattr(metric, self.unit_system)[0]
                number = to_number(response.value, unit)
                if number is not None:
                    raw[metric.key] = response.value
                    packet[metric.key] = number

            #Calculated value: fuel economy (only when a fresh fast reading arrived)
            if method and any(k in packet for k in ("vehicle_speed", "rpm", "maf", "fuel_rate", "intake_pressure")):
                mpg = sensors.compute_mpg(
                    method,
                    speed_mph=to_number(raw.get("vehicle_speed"), "mph"),
                    rpm=to_number(raw.get("rpm")),
                    map_kpa=to_number(raw.get("intake_pressure"), "kilopascal"),
                    intake_c=to_number(raw.get("intake_temp"), "degC"),
                    maf_gps=to_number(raw.get("maf")),
                    fuel_gph=to_number(raw.get("fuel_rate"), "gallon / hour"),
                    ratio=to_number(raw.get("commanded_ratio")) or 1.0,
                )
                if self.unit_system == "metric":
                    mpg = sensors.mpg_to_l_per_100km(mpg)
                if mpg is not None:
                    packet["instant_mpg"] = mpg

            #Fault codes. We only ever READ them, never clear them.
            if dtc_command is not None and cycle % self.DTC_EVERY == 0:
                response = connection.query(dtc_command)
                if not response.is_null() and response.value is not None:
                    packet["faults"] = [
                        {
                            "code": code.upper(),
                            "description": description or DTC_NOTES.get(code.upper(), "No description available"),
                        }
                        for code, description in response.value
                    ]

            readings = [k for k in packet if k != "faults"]
            if readings:
                empty = 0
            else:
                empty += 1
                if empty >= self.MAX_EMPTY_PASSES:
                    self.message.emit("Lost contact with the car")
                    return

            if packet:
                packet["ts"] = time.time()
                self.packet_ready.emit(packet)

            cycle += 1
            self.msleep(10)


#Same interface as SimulatedFeed, so main_window can use either one.
class ObdFeed(QObject):

    def __init__(self, telemetry_manager, connection_manager, port=None, baudrate=None,
                 unit_system=sensors.UNIT_SYSTEM):
        super().__init__()
        self.telemetry_manager = telemetry_manager
        self.connection_manager = connection_manager

        self.worker = ObdWorker(port, baudrate, unit_system)
        self.worker.packet_ready.connect(self.telemetry_manager.ingest)
        self.worker.capabilities_ready.connect(self.telemetry_manager.set_capabilities)
        self.worker.link_changed.connect(self._on_link_changed)
        self.worker.message.connect(self._on_message)

    def start(self):
        self.worker.start()

    def stop(self):
        self.worker.stop()

    def _on_link_changed(self, connected):
        self.connection_manager.set_usb_connected(connected)
        if connected:
            self.connection_manager.set_system_health(True)
        else:
            self.connection_manager.set_system_health(False, "OBD Adapter Not Connected")

    def _on_message(self, text):
        print(f"[OBD] {text}")
