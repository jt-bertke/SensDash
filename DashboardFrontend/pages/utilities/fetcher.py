#The fetcher file holds some logic of the future data stream. It is
# mostly dummy data but will be setup to handle the data from the Pi.
# Some classes are not being used anymore, but I haven't removed them
# just in case I want to use them in the future.

from PySide6.QtCore import (
    QObject,
    Signal,
    Slot,
    QTimer
)

import random, time

SIM_KEYS = (
    "rpm", "motor_current", "battery_voltage", "coolant_temp", "oil_pressure", "oil_temp",
    "engine_load", "throttle_position", "heading", "instant_mpg", "avg_mpg", "trip_a", "trip_b",
    "tire_fl", "tire_fr", "tire_rl", "tire_rr", "vehicle_speed", "motor_torque",
    "drive_state", "ambient_temp", "faults",
)

class ConnectionManager(QObject):
    usb_changed = Signal(bool)
    wifi_changed = Signal(bool)
    overall_connection_changed = Signal(bool)    
    system_status_changed = Signal(bool, str)     
    sensor_status_changed = Signal(str, bool)   

    SENSOR_STALE_THRESHOLD = 3.0 

    def __init__(self):
        super().__init__()
        self._usb_connected = False
        self._wifi_connected = False
        self._system_healthy = True
        self._system_message = "All Systems Normal"
        self._sensor_last_seen = {}
        self._sensor_connected = {}

        self.sensor_check_timer = QTimer(self)
        self.sensor_check_timer.timeout.connect(self._check_sensor_staleness)
        self.sensor_check_timer.start(1000)

    def set_usb_connected(self, connected):
        if connected != self._usb_connected:
            self._usb_connected = connected
            self.usb_changed.emit(connected)
            self._emit_overall()

    def set_wifi_connected(self, connected):
        if connected != self._wifi_connected:
            self._wifi_connected = connected
            self.wifi_changed.emit(connected)
            self._emit_overall()

    def set_system_health(self, healthy, message=None):
        if message is None:
            message = "All Systems Normal" if healthy else "Data Pipeline Error"
        if healthy != self._system_healthy or message != self._system_message:
            self._system_healthy = healthy
            self._system_message = message
            self.system_status_changed.emit(healthy, message)

    def _emit_overall(self):
        self.overall_connection_changed.emit(self.overall_connected)

    @property
    def overall_connected(self):
        return self._usb_connected or self._wifi_connected

    def register_sensor(self, name):
        if name not in self._sensor_connected:
            self._sensor_connected[name] = False
            self._sensor_last_seen[name] = 0

    def report_sensor_data(self, name):
        self._sensor_last_seen[name] = time.time()
        if not self._sensor_connected.get(name, False):
            self._sensor_connected[name] = True
            self.sensor_status_changed.emit(name, True)

    def _check_sensor_staleness(self):
        now = time.time()
        for name, last_seen in self._sensor_last_seen.items():
            connected = (now - last_seen) < self.SENSOR_STALE_THRESHOLD
            if connected != self._sensor_connected.get(name, False):
                self._sensor_connected[name] = connected
                self.sensor_status_changed.emit(name, connected)



class TelemetryManager(QObject):
    packet_received = Signal(dict)

    @Slot(dict)
    def ingest(self, packet):
        self.packet_received.emit(packet)

    capabilities_changed = Signal(dict)

    def __init__(self):
        super().__init__()
        self.capabilities = {}

    @Slot(dict)
    def ingest(self, packet):
        self.packet_received.emit(packet)

    @Slot(dict)
    def set_capabilities(self, capabilities):
        self.capabilities = capabilities
        self.capabilities_changed.emit(capabilities)

class SimulatedFeed(QObject):
    
    def __init__(self, telemetry_manager, connection_manager, interval_ms=500):
        super().__init__()
        self.telemetry_manager = telemetry_manager
        self.connection_manager = connection_manager
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)
        self.interval_ms = interval_ms

    def start(self):
        self.telemetry_manager.set_capabilities({key: {} for key in SIM_KEYS})
        self.connection_manager.set_usb_connected(True)
        self.connection_manager.set_wifi_connected(True)
        self.timer.start(self.interval_ms)
    
    def stop(self):
        self.timer.stop()
    
    def _tick(self):
        packet = {
            "ts": time.time(),
            "rpm": random.uniform(700, 4000),
            "motor_current": random.uniform(20, 40),
            "battery_voltage": random.uniform(12.0, 14.4),
            "coolant_temp": random.uniform(180, 220),
            "oil_pressure": random.uniform(25, 60),
            "oil_temp": random.uniform(190, 240),
            "engine_load": random.uniform(10, 80),
            "throttle_position": random.uniform(0, 100),
            "heading": random.uniform(0, 360),
            "instant_mpg": random.uniform(15, 28),
            "avg_mpg": 19.8,
            "trip_a": 293.0,
            "trip_b": 1042.3,
            "tire_fl": random.uniform(30, 36),
            "tire_fr": random.uniform(30, 36),
            "tire_rl": random.uniform(30, 36),
            "tire_rr": random.uniform(30, 36),
            "vehicle_speed": random.uniform(0, 70),
            "motor_torque": random.uniform(100, 260),
            "drive_state": "D",
            "ambient_temp": random.uniform(60, 90),
            "faults": [],
        }
        self.telemetry_manager.ingest(packet)