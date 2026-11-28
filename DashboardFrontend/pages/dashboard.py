from PySide6.QtWidgets import (
    QWidget,
    QGridLayout,
    QSizePolicy
)

import time

from pages.utilities.cards import (
    sensorCard,
    EcuCard,
    TirePressureCard,
    SensorTrends,
    SystemLog,
    BottomLog,
    DualStatCard,
    CompassCard,
    AvailabilityGate
)
from pages.utilities.theme import PAGE_MARGIN

#DashboardPage is the main landing page of this application.
class dashboardPage(QWidget):

    def __init__(self, connection_manager, telemetry_manager):
        super().__init__()

        #Defining dummy data stream
        self.connection_manager = connection_manager
        self.telemetry_manager = telemetry_manager
        self._known_fault_codes = set()
        self._trend_values = {
            "current": float("nan"),
            "voltage": float("nan"),
            "temp": float("nan"),
        }

        #Each big card is wrapped in a gate: it shows the real card if the car provides at
        # least one of the listed values, otherwise a "Data unavailable" placeholder.
        self.gates = []

        #3x2 sensor grid
        data_cluster = QGridLayout()
        data_cluster.setContentsMargins(0, 0, 0, 0)
        data_cluster.setSpacing(3)
        for row in range(3):
            data_cluster.setRowStretch(row, 1)
        for col in range(2):
            data_cluster.setColumnStretch(col, 1)

        self.compass_card = CompassCard()

        self.oil_card = DualStatCard(
            "OIL PRESSURE / TEMP",
            "Pressure", "--", "psi",
            "Temp", "--", "°F",
        )

        self.mileage_card = DualStatCard(
            "GAS MILEAGE",
            "Instant", "--", "mpg",
            "Average", "--", "mpg",
        )

        self.trip_card = DualStatCard(
            "TRIP A / B",
            "Trip A", "--", "mi",
            "Trip B", "--", "mi",
        )

        self.rpm_card = sensorCard(
            title="Engine Speed",
            value="--",
            units="RPM"
        )

        self.motor_temp_card = sensorCard(
            title="Coolant Temp",
            value="--",
            units="°F"
        )

        data_cluster.addWidget(self._gated(self.compass_card, "Compass", "heading"), 0, 0)
        data_cluster.addWidget(self._gated(self.rpm_card, "Engine Speed", "rpm"), 0, 1)
        data_cluster.addWidget(self._gated(self.mileage_card, "Gas Mileage", "instant_mpg", "avg_mpg"), 1, 0)
        data_cluster.addWidget(self._gated(self.trip_card, "Trip A / B", "trip_a", "trip_b"), 1, 1)
        data_cluster.addWidget(self._gated(self.oil_card, "Oil Pressure / Temp", "oil_pressure", "oil_temp"), 2, 0)
        data_cluster.addWidget(self._gated(self.motor_temp_card, "Coolant Temp", "coolant_temp"), 2, 1)

        data_cluster_widget = QWidget()
        data_cluster_widget.setLayout(data_cluster)
        data_cluster_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.Ecu_card = EcuCard()
        self.Tire_Pressure = TirePressureCard()
        self.Sensor_Trends = SensorTrends()
        self.System_Log = SystemLog(connection_manager, [
            "RPM", "Motor Current", "Battery Voltage", "Coolant Temp",
            "Oil Pressure", "Oil Temp", "Compass/Heading", "Gas Mileage",
        ])
        self.Bottom_Log = BottomLog()

        dash_layout = QGridLayout()
        dash_layout.setSpacing(12)
        dash_layout.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        dash_layout.setColumnStretch(0, 1)
        dash_layout.setColumnStretch(1, 1)
        dash_layout.setColumnStretch(2, 1)
        dash_layout.setRowStretch(0, 5)
        dash_layout.setRowStretch(1, 3)
        dash_layout.setRowStretch(2, 1)

        dash_layout.addWidget(self._gated(self.Ecu_card, "ECU Status", "faults", "engine_load", "throttle_position"), 0, 0, 1, 1)
        dash_layout.addWidget(self._gated(self.Tire_Pressure, "Tires", "tire_fl", "tire_fr", "tire_rl", "tire_rr"), 0, 1, 1, 1)
        dash_layout.addWidget(data_cluster_widget, 0, 2, 1, 1)
        dash_layout.addWidget(
            self._gated(self.Sensor_Trends, "Sensor Trends", "rpm", "motor_current", "battery_voltage", "coolant_temp"),
            1, 0, 1, 2
        )
        dash_layout.addWidget(self.System_Log, 1, 2, 1, 1)
        dash_layout.addWidget(self.Bottom_Log, 2, 0, 1, 3)

        self.setLayout(dash_layout)

        self.telemetry_manager.packet_received.connect(self._on_packet)
        self.telemetry_manager.capabilities_changed.connect(self._on_capabilities)
        if self.telemetry_manager.capabilities:
            self._on_capabilities(self.telemetry_manager.capabilities)

    def _gated(self, card, title, *keys):
        gate = AvailabilityGate(card, title, keys)
        self.gates.append(gate)
        return gate

    #Called when the car reports what it supports (once per connection). Nothing is swapped
    # for something else: a value is either available, or shown as unavailable.
    def _on_capabilities(self, caps):
        for gate in self.gates:
            gate.apply(caps)

        #Individual values inside cards that stay visible
        self.mileage_card.set_available1("instant_mpg" in caps)
        self.mileage_card.set_available2("avg_mpg" in caps)
        self.trip_card.set_available1("trip_a" in caps)
        self.trip_card.set_available2("trip_b" in caps)
        self.oil_card.set_available1("oil_pressure" in caps)
        self.oil_card.set_available2("oil_temp" in caps)

        self.Ecu_card.set_faults_available("faults" in caps)
        self.Ecu_card.load_gauge.set_available("engine_load" in caps)
        self.Ecu_card.throttle_gauge.set_available("throttle_position" in caps)

        for name in ("battery_voltage", "ambient_temp", "vehicle_speed", "motor_torque", "drive_state"):
            self.Bottom_Log.set_available(name, name in caps)

        trend_keys = {"rpm": "rpm", "current": "motor_current", "voltage": "battery_voltage", "temp": "coolant_temp"}
        self.Sensor_Trends.set_available_series({s for s, k in trend_keys.items() if k in caps})

        #Start fault tracking fresh for this car
        self._known_fault_codes = set()

    #Packet stream logic. When a new data packet is received this function is called and updates
    #the values in the 3x2 grid and other data blocks. It also handles faults which is the final
    #piece of code at the bottom of the function.
    def _on_packet(self, packet):
        if "rpm" in packet:
            self.rpm_card.update_value(f"{packet['rpm']:,.0f}")
            self.connection_manager.report_sensor_data("RPM")
        if "motor_current" in packet:
            self.connection_manager.report_sensor_data("Motor Current")
        if "battery_voltage" in packet:
            self.Bottom_Log.update_value("battery_voltage", f"{packet['battery_voltage']:.1f}")
            self.connection_manager.report_sensor_data("Battery Voltage")
        if "coolant_temp" in packet:
            self.motor_temp_card.update_value(f"{packet['coolant_temp']:.0f}")
            self.connection_manager.report_sensor_data("Coolant Temp")
        if "oil_pressure" in packet:
            self.oil_card.update_value1(f"{packet['oil_pressure']:.0f}")
            self.connection_manager.report_sensor_data("Oil Pressure")
        if "oil_temp" in packet:
            self.oil_card.update_value2(f"{packet['oil_temp']:.0f}")
            self.connection_manager.report_sensor_data("Oil Temp")
        if "engine_load" in packet:
            self.Ecu_card.update_engine_load(packet["engine_load"])
        if "throttle_position" in packet:
            self.Ecu_card.update_throttle_position(packet["throttle_position"])
        if "heading" in packet:
            self.compass_card.update_heading(packet["heading"])
            self.connection_manager.report_sensor_data("Compass/Heading")
        if "instant_mpg" in packet:
            self.mileage_card.update_value1(f"{packet['instant_mpg']:.1f}")
        if "avg_mpg" in packet:
            self.mileage_card.update_value2(f"{packet['avg_mpg']:.1f}")
            self.connection_manager.report_sensor_data("Gas Mileage")
        if "trip_a" in packet:
            self.trip_card.update_value1(f"{packet['trip_a']:.1f}")
        if "trip_b" in packet:
            self.trip_card.update_value2(f"{packet['trip_b']:.1f}")

        for key, pos in (("tire_fl", "fl"), ("tire_fr", "fr"), ("tire_rl", "rl"), ("tire_rr", "rr")):
            if key in packet:
                self.Tire_Pressure.update_tire(pos, packet[key])

        if "vehicle_speed" in packet:
            self.Bottom_Log.update_value("vehicle_speed", f"{packet['vehicle_speed']:.1f}")
        if "motor_torque" in packet:
            self.Bottom_Log.update_value("motor_torque", f"{packet['motor_torque']:.1f}")
        if "drive_state" in packet:
            self.Bottom_Log.update_value("drive_state", packet["drive_state"])
        if "ambient_temp" in packet:
            self.Bottom_Log.update_value("ambient_temp", f"{packet['ambient_temp']:.1f}")

        #Remember the latest slow values so every chart point can include them
        if "motor_current" in packet:
            self._trend_values["current"] = packet["motor_current"]
        if "battery_voltage" in packet:
            self._trend_values["voltage"] = packet["battery_voltage"]
        if "coolant_temp" in packet:
            self._trend_values["temp"] = packet["coolant_temp"]

        if "rpm" in packet:
            self.Sensor_Trends.add_data_point(
                time.time(),
                rpm=packet["rpm"],
                current=self._trend_values["current"],
                voltage=self._trend_values["voltage"],
                temp=self._trend_values["temp"],
            )

        if "faults" in packet:
            current_codes = {f["code"] for f in packet["faults"]}
            if current_codes != self._known_fault_codes:
                if current_codes:
                    self.Ecu_card._clear_faults()
                    for fault in packet["faults"]:
                        self.Ecu_card.add_fault(fault["code"], fault["description"])
                else:
                    self.Ecu_card._set_no_faults()
                self._known_fault_codes = current_codes
