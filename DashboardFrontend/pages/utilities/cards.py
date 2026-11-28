#This file contains the core functions in my program. Each class represents
# a new reusable card or specialized cards that are then pulled to each page.
# If you are inclined to read each function, they contain brief comments about
# how they work or what they are. You might even stumble upon some classes I 
# created when I was first
# learning PySide6.

#P.S. most of these classes do not handle any logic other than their actual designs.
# They are setup to avoid having any data touch the frontend.

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QScrollArea,
    QStackedWidget
)

from PySide6.QtGui import(
    QFont,
    QPainter,
    QPen,
    QColor
)
from PySide6.QtCore import (
    Qt,
    Signal,
    QTimer,
    QTime,
    QRectF,
    QPointF
)

from collections import deque

import qtawesome as qta
import pyqtgraph as pg
import math
from pages.utilities.theme import CARD_TITLE_STYLE

pg.setConfigOption('background', '#14191f')
pg.setConfigOption('foreground', '#6B7280')
pg.setConfigOption('antialias', True)

#One of the styles I use in the 3x2 gauge cluster
class ArcGauge(QWidget):

    def __init__(self, label, unit="%", min_value=0, max_value=100, color="#3B82F6"):
        super().__init__()

        #Starting initialization of inputed values.
        self.label = label
        self.unit = unit
        self.min_value = min_value
        self.max_value = max_value
        self.color = QColor(color)
        self.value = min_value
        self.available = True
        self.setMinimumSize(110, 110)

    def set_available(self, available):
        self.available = available
        if not available:
            self.value = self.min_value
        self.update()

    def _display_text(self):
        return f"{self.value:.0f}{self.unit}" if self.available else "N/A"

    #Simple function to be reused. Updates inputted values.
    def set_value(self, value):
        self.value = max(self.min_value, min(self.max_value, value))
        self.update()

    #Bulk of the card design lies here.
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        #Bottom strip of the widget is reserved for the caption
        caption_h = 22
        dial_h = self.height() - caption_h

        side = min(self.width(), dial_h) - 20
        x_offset = (self.width() - side) / 2
        y_offset = (dial_h - side) / 2

        rect = QRectF(x_offset, y_offset, side, side)
        start_angle = 225 * 16
        span_angle = -270 * 16

        painter.setPen(QPen(QColor("#273341"), 8, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, start_angle, span_angle)

        fraction = (self.value - self.min_value) / (self.max_value - self.min_value)
        painter.setPen(QPen(self.color, 8, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, start_angle, int(span_angle * fraction))

        painter.setPen(QColor("#FFFFFF")) if self.available else QColor("#4B5563")
        painter.setFont(QFont("Arial", 16, QFont.Bold))
        painter.drawText(QRectF(0, 0, self.width(), dial_h), Qt.AlignCenter, self._display_text())

        painter.setPen(QColor("#6B7280"))
        painter.setFont(QFont("Arial", 9))
        painter.drawText(QRectF(0, dial_h, self.width(), caption_h), Qt.AlignCenter, self.label.upper())

        painter.end()

#Handles the creation of the ECU card on the dashboard
class EcuCard(QFrame):

    def __init__(self, connection_manager=None):
        super().__init__()

        #Everything that follows here is purely cosmetic. The only logic 
        # in this main block is the initialization of a few arc gauge objects.
        self.setObjectName("EcuFrame")
        self.setStyleSheet("""
        #EcuFrame{
            background-color:#14191f;
            border:1px solid #273341;
            border-radius:10px;
        }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title = QLabel("ECU STATUS")
        title.setStyleSheet("""
            color:#A6B2C2; font-size:12px; font-weight:bold;
            border:none; background:transparent;
        """)

        self.faults_layout = QVBoxLayout()
        self.faults_layout.setSpacing(8)
        self.faults_layout.setContentsMargins(0, 0, 0, 0)
        self.faults_layout.addStretch()

        faults_container = QWidget()
        faults_container.setStyleSheet("background:transparent;")
        faults_container.setLayout(self.faults_layout)

        faults_scroll = QScrollArea()
        faults_scroll.setWidget(faults_container)
        faults_scroll.setWidgetResizable(True)
        faults_scroll.setAlignment(Qt.AlignTop) 
        faults_scroll.setFrameShape(QFrame.NoFrame)
        faults_scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical { background: transparent; width: 8px; margin: 0px; }
            QScrollBar::handle:vertical { background: #273341; border-radius: 4px; min-height: 24px; }
            QScrollBar::handle:vertical:hover { background: #3B4657; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; background: none; border: none; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
        """)

        self._set_no_faults()

        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #273341; border: none;")

        self.load_gauge = ArcGauge("Engine Load", unit="%", color="#3B82F6")
        self.throttle_gauge = ArcGauge("Throttle Position", unit="%", color="#EAB308")
        self.load_gauge.setFixedSize(150, 140)
        self.throttle_gauge.setFixedSize(150, 140)

        gauges_layout = QHBoxLayout()
        gauges_layout.addStretch()
        gauges_layout.addWidget(self.load_gauge)
        gauges_layout.addStretch()
        gauges_layout.addWidget(self.throttle_gauge)
        gauges_layout.addStretch()

        gauges_widget = QWidget()
        gauges_widget.setStyleSheet("background:transparent;")
        gauges_widget.setLayout(gauges_layout)
        gauges_widget.setFixedHeight(110)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(8)
        main_layout.addWidget(title)
        main_layout.addWidget(faults_scroll, 1)
        main_layout.addWidget(divider)
        main_layout.addWidget(gauges_widget)
        self.setLayout(main_layout)

    #Function that sets layout to a "No Faults" design. This function is called in tandem
    # with the on_packet function in dashboard.py
    def _set_no_faults(self):
        self._clear_faults()
        row = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet("color:#3CCF4E; font-size:10px; border:none; background:transparent;")
        text = QLabel("No Active Faults")
        text.setStyleSheet("color:#9CA3AF; font-size:11px; border:none; background:transparent;")
        row.addWidget(dot)
        row.addWidget(text)
        row.addStretch()
        wrapper = QFrame()
        wrapper.setStyleSheet("background:transparent; border:none;")
        wrapper.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        wrapper.setLayout(row)
        self.faults_layout.insertWidget(0, wrapper)

    #This function is also used as a utility in other functions throughout the program
    def _clear_faults(self):
        while self.faults_layout.count() > 1:
            item = self.faults_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    #Similar to the previous functions this one is called along with the on_packet function.
    def add_fault(self, code, description):
        row = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet("color:#EF4444; font-size:10px; border:none; background:transparent;")
        text = QLabel(f"{code}: {description}")
        text.setStyleSheet("color:#D1D5DB; font-size:11px; border:none; background:transparent;")
        row.addWidget(dot)
        row.addWidget(text)
        row.addStretch()
        wrapper = QFrame()
        wrapper.setStyleSheet("background:transparent; border:none;")
        wrapper.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        wrapper.setLayout(row)
        self.faults_layout.insertWidget(0, wrapper)

    def set_faults_available(self, available):
        if available:
            self._set_no_faults()
            return
        self._clear_faults()
        text = QLabel("Fault codes unavailable for this car")
        text.setStyleSheet("color:#4B5563; font-size:11px; border:none; background:transparent;")
        self.faults_layout.insertWidget(0, text)

    #These two functions just handle value updates when a new data packet is received
    def update_engine_load(self, value):
        self.load_gauge.set_value(value)

    def update_throttle_position(self, value):
        self.throttle_gauge.set_value(value)

#This class made me lose sleep. It's a lot of cosmetic HTML and PySide6.
# i won't go into depth on how the painter logic works. However, for the reader
# it works similarly to the ecuCard but with many different painters working in tandem
# with various different dimensions.
class TirePressureCard(QFrame):

    def __init__(self, target_psi=35):
        super().__init__()

        self.setObjectName("TirePressureFrame")
        self.setStyleSheet("""
        #TirePressureFrame{
            background-color:#14191f;
            border:1px solid #273341;
            border-radius:10px;
        }                
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title = QLabel("TIRES")
        title.setStyleSheet("""
            color:#A6B2C2; font-size:12px; font-weight:bold;
            border:none; background:transparent;
        """)

        self.diagram = TireDiagram(target_psi=target_psi)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)
        main_layout.addWidget(title)
        main_layout.addWidget(self.diagram, 1)
        self.setLayout(main_layout)

    def update_tire(self, position, psi):
        self.diagram.set_tire_pressure(position, psi)

class TireDiagram(QWidget):

    def __init__(self, target_psi=35):
        super().__init__()
        self.setMinimumSize(200, 160)
        self.target_psi = target_psi
        self.tire_psi = {"fl": None, "fr": None, "rl": None, "rr": None}

    def set_tire_pressure(self, position, psi):
        self.tire_psi[position] = psi
        self.update()

    #Gray = no reading, green = on target, yellow = 10% off, red = 20% off
    def _pressure_color(self, psi):
        if psi is None:
            return QColor("#6B7280")
        deviation = abs(psi - self.target_psi) / self.target_psi
        if deviation >= 0.20:
            return QColor("#EF4444")
        if deviation >= 0.10:
            return QColor("#EAB308")
        return QColor("#3CCF4E")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2

        body_color = QColor("#3B4657")
        accent_color = QColor("#3B82F6")
        wheel_color = QColor("#1F2937")
        wheel_outline = QColor("#3B4657")

        body_w = w * 0.22
        body_h = h * 0.68
        body_rect = QRectF(cx - body_w / 2, cy - body_h / 2, body_w, body_h)
        painter.setPen(QPen(body_color, 2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(body_rect, body_w * 0.45, body_w * 0.45)

        axle_half_width = w * 0.155
        front_y = cy - body_h * 0.30
        rear_y = cy + body_h * 0.30

        painter.setPen(QPen(accent_color, 3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx, front_y), QPointF(cx, rear_y))

        diff_radius = 6
        painter.setBrush(accent_color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, front_y), diff_radius, diff_radius)
        painter.drawEllipse(QPointF(cx, rear_y), diff_radius, diff_radius)

        painter.setPen(QPen(accent_color.lighter(160), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, front_y), diff_radius + 3, diff_radius + 3)
        painter.drawEllipse(QPointF(cx, rear_y), diff_radius + 3, diff_radius + 3)

        painter.setPen(QPen(body_color, 2))
        for axle_y in (front_y, rear_y):
            painter.drawLine(QPointF(cx - axle_half_width, axle_y), QPointF(cx - diff_radius - 3, axle_y))
            painter.drawLine(QPointF(cx + diff_radius + 3, axle_y), QPointF(cx + axle_half_width, axle_y))

        wheel_w = max(14, w * 0.045)
        wheel_h = max(26, body_h * 0.17)
        wheel_rects = [
            QRectF(cx - axle_half_width - wheel_w / 2, front_y - wheel_h / 2, wheel_w, wheel_h),
            QRectF(cx + axle_half_width - wheel_w / 2, front_y - wheel_h / 2, wheel_w, wheel_h),
            QRectF(cx - axle_half_width - wheel_w / 2, rear_y - wheel_h / 2, wheel_w, wheel_h),
            QRectF(cx + axle_half_width - wheel_w / 2, rear_y - wheel_h / 2, wheel_w, wheel_h),
        ]
        painter.setPen(QPen(wheel_outline, 1.5))
        painter.setBrush(wheel_color)
        for rect in wheel_rects:
            painter.drawRoundedRect(rect, 4, 4)

        #Pressure labels: left tires right-align against the left wheels,
        # right tires left-align against the right wheels
        painter.setFont(QFont("Arial", 16, QFont.Bold))
        label_w, label_h = w * 0.28, 28
        gap = wheel_w / 2 + 14
        left_edge = cx - axle_half_width - gap
        right_edge = cx + axle_half_width + gap

        labels = [
            ("fl", QRectF(left_edge - label_w, front_y - label_h / 2, label_w, label_h), Qt.AlignRight | Qt.AlignVCenter),
            ("fr", QRectF(right_edge, front_y - label_h / 2, label_w, label_h), Qt.AlignLeft | Qt.AlignVCenter),
            ("rl", QRectF(left_edge - label_w, rear_y - label_h / 2, label_w, label_h), Qt.AlignRight | Qt.AlignVCenter),
            ("rr", QRectF(right_edge, rear_y - label_h / 2, label_w, label_h), Qt.AlignLeft | Qt.AlignVCenter),
        ]
        for pos, rect, align in labels:
            psi = self.tire_psi[pos]
            painter.setPen(self._pressure_color(psi))
            text = f"{psi:.0f} psi" if psi is not None else "-- psi"
            painter.drawText(rect, align, text)

        painter.end()

#This class at one point was useful. Now its not, however if I remove it
# the entire program crashes. Could not tell you why.
class SecondsAxisItem(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        return [f"{int(v)}s" for v in values]

#This class utilizes the pyqtgraph library to draw and continuously update the dashboard
# page graphing.
class SensorTrends(QFrame):
    
    SERIES = {
        "rpm": {"label": "Motor Speed (RPM)", "color": "#3B82F6", "axis": "left"},
        "current": {"label": "Motor Current (A)", "color": "#22C55E", "axis": "right"},
        "voltage": {"label": "Battery Voltage (V)", "color": "#EAB308", "axis": "right"},
        "temp": {"label": "Coolant Temp (\u00b0F)", "color": "#A855F7", "axis": "right"}
    }
    
    def __init__(self, window_seconds=60, max_points=600):
        super().__init__()

        #Initialization
        self.window_seconds = window_seconds
        self.time_data = deque(maxlen=max_points)
        self.data = {key: deque(maxlen=max_points) for key in self.SERIES}

        #Cosmetics
        self.setObjectName("SensorTrendsFrame")
        self.setStyleSheet("""
        #SensorTrendsFrame {
            background-color: #14191f;
            border:1px solid #273341;
            border-radius:10px;
        }              
        """)
        
        
        title = QLabel("SENSOR TRENDS")
        title.setStyleSheet("""
            color:#A6B2C2;
            font-size:12px;
            font-weight:bold;
            border:none;
            background: transparent;
        """)

        #Plot widget design. This controls the actual formatting of the plot.
        self.plot_widget = pg.PlotWidget(
            axisItems = {'bottom': SecondsAxisItem(orientation='bottom')}
        )
        self.plot_widget.setBackground('#14191f')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self.plot_widget.setXRange(-self.window_seconds, 0)
        self.plot_widget.setYRange(0, 6000, padding = 0)
        self.plot_widget.getAxis('left').setTickSpacing(major=1000, minor=500)
        self.plot_widget.getAxis('right').setTickSpacing(major=20, minor=10)
        

        tick_font = QFont()
        tick_font.setPointSize(8)

        for axis_name in ('left', 'bottom', 'right'):
            axis = self.plot_widget.getAxis(axis_name)
            axis.setTickFont(tick_font)
            axis.setPen(pg.mkPen('#273341'))

        self.plot_widget.getAxis('bottom').setTextPen(pg.mkPen('#6B7280'))
        self.plot_widget.getAxis('left').setTextPen(pg.mkPen(self.SERIES["rpm"]["color"]))
        self.plot_widget.getAxis('right').setTextPen(pg.mkPen(self.SERIES["temp"]["color"]))
        
        plot_item = self.plot_widget.getPlotItem()

        axis = self.plot_widget.getAxis('left')
        axis.setStyle(maxTickLevel=1)

        self.right_vb = pg.ViewBox()
        plot_item.showAxis('right')
        plot_item.scene().addItem(self.right_vb)
        plot_item.getAxis('right').linkToView(self.right_vb)
        self.right_vb.setXLink(plot_item.vb)
        self.right_vb.setYRange(0, 120)

        def sync_right_view():
            self.right_vb.setGeometry(plot_item.vb.sceneBoundingRect())
            self.right_vb.linkedViewChanged(plot_item.vb, self.right_vb.XAxis)
        
        plot_item.vb.sigResized.connect(sync_right_view)

        #This is the drawing logic of the plotting.
        self.curves = {}
        for key, meta in self.SERIES.items():
            pen = pg.mkPen(meta["color"], width = 2)
            if meta["axis"] == "left":
                self.curves[key] = plot_item.plot(pen=pen, name=meta["label"])
            else:
                curve = pg.PlotCurveItem(pen=pen)
                self.right_vb.addItem(curve)
                self.curves[key] = curve

        #More cosmetics
        plot_item.hideButtons()
        plot_item.vb.setMouseEnabled(x=False, y=False)

        self.right_vb.setMouseEnabled(x=False, y=False)
        
        self.plot_widget.getAxis('left').setWidth(45)
        self.plot_widget.getAxis('right').setWidth(45)
        
        legend_row = self._build_legend()

        layout = QVBoxLayout()
        layout.setContentsMargins(12,12,12,12)
        layout.setSpacing(8)
        layout.addWidget(title)
        layout.addWidget(legend_row)
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)

    #This function controls the design and layout of the legend.
    def _build_legend(self):
        row = QHBoxLayout()
        row.setSpacing(16)
        row.setContentsMargins(0,0,0,0)
        self.legend_items = {}
        for key, meta in self.SERIES.items():
            dot = QLabel("-")
            dot.setStyleSheet(f"color:{meta['color']}; font-weight:bold; border:none; background:transparent;")
            text = QLabel(meta["label"])
            text.setStyleSheet("color:#6B7280; font-size:10px; border:none; background:transparent")
            pair = QHBoxLayout()
            pair.setSpacing(4)
            pair.setContentsMargins(0,0,0,0)
            pair.addWidget(dot)
            pair.addWidget(text)
            item = QWidget()
            item.setStyleSheet("background: transparent;")
            item.setLayout(pair)
            self.legend_items[key] = item
            row.addWidget(item)
        row.addStretch()
        container = QFrame()
        container.setStyleSheet("background: transparent; border: none;")
        container.setLayout(row)
        return container

    def set_available_series(self, keys):
        for key, item in self.legend_items.items():
            item.setVisible(key in keys)
        for key, curve in self.curves.items():
            curve.setVisible(key in keys)
    

    #This logic handles the actual values of the graph. Telling the plotting logic
    # where to put the points on the graph.
    def add_data_point(self, timestamp, rpm, current, voltage, temp):
        self.time_data.append(timestamp)
        self.data["rpm"].append(rpm)
        self.data["current"].append(current)
        self.data["voltage"].append(voltage)
        self.data["temp"].append(temp)
        self._redraw()

    #This just tells the painter logic to restart. Called when a new value hits the plotting logic.
    def _redraw(self):
        if not self.time_data:
            return
        latest = self.time_data[-1]
        t = [x - latest for x in self.time_data]
        for key, curve in self.curves.items():
            curve.setData(t, list(self.data[key]))

#This class handles the updates in the system log card. It describes how the program
# as a whole is functioning. Mainly cosmetic but it does handle dummy data as well.
class SystemLog(QFrame):

    MAX_ENTRIES = 100
    
    LEVEL_COLORS = {
        "info": "#3b82F6",
        "success": "#3CCF4E",
        "error": "#EF4444"
    }

    def __init__(self, connection_manager, sensor_names):
        super().__init__()
        self.conn_mgr = connection_manager
        self.sensor_names = sensor_names

        self.setObjectName("SystemLog")
        self.setObjectName("SystemLogFrame")
        self.setStyleSheet("""
            #SystemLogFrame {
                background-color:#14191f;
                border:1px solid #273341;
                border-radius:10px;
            }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title = QLabel("SYSTEM LOG")
        title.setStyleSheet("""
            color:#A6B2C2; font-size:12px; font-weight:bold;
            border:none; background:transparent;
        """)

        self.entries_layout = QVBoxLayout()
        self.entries_layout.setSpacing(10)
        self.entries_layout.setContentsMargins(0, 0, 0, 0)
        self.entries_layout.addStretch()  # keeps the list pinned to the top as it grows

        entries_container = QWidget()
        entries_container.setStyleSheet("background:transparent;")
        entries_container.setLayout(self.entries_layout)

        scroll = QScrollArea()
        scroll.setWidget(entries_container)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #273341;
                border-radius: 4px;
                min-height: 24px;
            }
            QScrollBar::handle:vertical:hover {
                background: #3B4657;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: none;
                border: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        scroll.setFrameShape(QFrame.NoFrame)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)
        main_layout.addWidget(title)
        main_layout.addWidget(scroll)
        self.setLayout(main_layout)

        self.conn_mgr.sensor_status_changed.connect(self._on_sensor_status)
        self.conn_mgr.system_status_changed.connect(self._on_system_status)
        self.conn_mgr.overall_connection_changed.connect(self._on_overall_connection)

        for name in self.sensor_names:
            self.conn_mgr.register_sensor(name)

        self._run_boot_sequence()
    
    def _run_boot_sequence(self):
        self.add_entry("System boot", "info")
    
    def _boot_check_sensor(self, name):
        self.conn_mgr.report_sensor_data(name)
        self.add_entry(f"{name}: OK", "success")
    
    def _on_sensor_status(self, name, connected):
        if connected:
            self.add_entry(f"{name} OK", "success")
        else:
            self.add_entry(f"{name} disconnected", "error")
    
    def _on_system_status(self, healthy, message):
        self.add_entry(message, "success" if healthy else "error")
    
    def _on_overall_connection(self, connected):
        self.add_entry(
            "System connected" if connected else "System disconnected",
            "success" if connected else "error"
        )

    def add_entry(self, message, level="info"):
        row = QFrame()
        row.setStyleSheet("background:transparent; border:none;")
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        timestamp = QLabel(QTime.currentTime().toString("h:mm:ss"))
        timestamp.setStyleSheet("color:#6B7280; font-size:11px; border:none; background:transparent;")
        timestamp.setFixedWidth(55)

        dot = QLabel("●")
        color = self.LEVEL_COLORS.get(level, "#6B7280")
        dot.setStyleSheet(f"color:{color}; font-size:10px; border:none; background:transparent;")

        text = QLabel(message)
        text.setStyleSheet("color:#D1D5DB; font-size:12px; border:none; background:transparent;")

        layout.addWidget(timestamp)
        layout.addWidget(dot)
        layout.addWidget(text)
        layout.addStretch()
        row.setLayout(layout)

        self.entries_layout.insertWidget(0, row)

        while self.entries_layout.count() - 1 > self.MAX_ENTRIES:
            old = self.entries_layout.takeAt(self.entries_layout.count() - 2)
            if old.widget():
                old.widget().deleteLater()

#This is the only card left from when I first designed this program. It's the bottom
# wrapper you see in the program. It handles the design and cosmetics of the wrapper.
# It also provides functionality to the data stream.
class BottomLog(QFrame):

    def create_icon(self, icon_title, color="#6B7280", size=25):
        label = QLabel()
        label.setContentsMargins(0, 0, 0, 0)
        icon = qta.icon(str(icon_title), color=color)
        label.setPixmap(icon.pixmap(size, size))
        return label

    def create_separator(self):
        line = QFrame()
        line.setFrameShape(QFrame.VLine)
        line.setFixedWidth(1)
        line.setStyleSheet("background-color: #273341; border: none;")
        return line

    def create_monitor_card(self, name, value, unit, label, icon):
        monitor_card = QFrame()
        monitor_card.setObjectName("MonitorFrame")
        monitor_card.setStyleSheet("#MonitorFrame{ background:transparent; border:none; }")

        value_label = QLabel(value)
        value_label.setStyleSheet(
            "font-size:18px; color:#FFFFFF; font-weight:bold; border:none; background:transparent;"
        )
        unit_label = QLabel(unit or "")
        unit_label.setStyleSheet(
            "font-size:11px; color:#6B7280; border:none; background:transparent;"
        )
        unit_label.setContentsMargins(0, 0, 0, 4)

        top_row = QHBoxLayout()
        top_row.setSpacing(4)
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.addWidget(value_label)
        top_row.addWidget(unit_label, 0, Qt.AlignBottom)
        top_row.addStretch()

        label_widget = QLabel(label)
        label_widget.setStyleSheet(
            "font-size:10px; color:#6B7280; border:none; background:transparent;"
        )

        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.addLayout(top_row)
        text_layout.addWidget(label_widget)

        icon.setStyleSheet("border:none; background:transparent;")

        card_layout = QHBoxLayout()
        card_layout.setContentsMargins(16, 0, 0, 0)
        card_layout.setSpacing(12)
        card_layout.addWidget(icon)
        card_layout.addLayout(text_layout)
        card_layout.addStretch()
        monitor_card.setLayout(card_layout)

        self.value_labels[name] = value_label
        self.unit_labels[name] = unit_label
        return monitor_card

    def __init__(self):
        super().__init__()

        self.value_labels = {}
        self.unit_labels = {}

        self.setObjectName("DriveTrainFrame")
        self.setStyleSheet("""
        #DriveTrainFrame{
            background-color:#11161D;
            border:1px solid #273341;
            border-radius:10px;
        }                
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        bottom_log_layout = QHBoxLayout()
        bottom_log_layout.setContentsMargins(8, 6, 8, 6)

        battery_voltage_icon = self.create_icon("fa6s.battery-half")
        ambient_temp_icon = self.create_icon("fa5s.thermometer-half")
        vehicle_speed_icon = self.create_icon("mdi6.speedometer")
        motor_torque_icon = self.create_icon("fa6s.rotate")
        drive_state_icon = self.create_icon("mdi.alpha-p-box-outline")

        battery_voltage = self.create_monitor_card("battery_voltage", "12.6", "V", "Battery Voltage", battery_voltage_icon)
        ambient_temp = self.create_monitor_card("ambient_temp", "77", "°F", "Ambient Temperature", ambient_temp_icon)
        vehicle_speed = self.create_monitor_card("vehicle_speed", "0.0", "MPH", "Vehicle Speed", vehicle_speed_icon)
        motor_torque = self.create_monitor_card("motor_torque", "0.0", "ft-lbs", "Motor Torque", motor_torque_icon)
        drive_state = self.create_monitor_card("drive_state", "Park", None, "Drive State", drive_state_icon)

        bottom_log_layout.addWidget(battery_voltage, 1)
        bottom_log_layout.addWidget(self.create_separator(), 1)
        bottom_log_layout.addWidget(ambient_temp, 1)
        bottom_log_layout.addWidget(self.create_separator(), 1)
        bottom_log_layout.addWidget(vehicle_speed, 1)
        bottom_log_layout.addWidget(self.create_separator(), 1)
        bottom_log_layout.addWidget(motor_torque, 1)
        bottom_log_layout.addWidget(self.create_separator(), 1)
        bottom_log_layout.addWidget(drive_state, 1)

        self.setLayout(bottom_log_layout)

    def update_value(self, name, value):
        label = self.value_labels.get(name)
        if label is not None:
            label.setText(str(value))

    def set_available(self, name, available):
        value_label = self.value_labels.get(name)
        unit_label = self.unit_labels.get(name)
        if value_label is None:
            return
        if available:
            value_label.setText("--")
            value_label.setStyleSheet(
                "font-size:18px; color:#FFFFFF; font-weight:bold; border:none; background:transparent;"
            )
            unit_label.show()
        else:
            value_label.setText("Unavailable")
            value_label.setStyleSheet(
                "font-size:13px; color:#4B5563; border:none; background:transparent;"
            )
            unit_label.hide()

#Another relic of me learning the language.
class StatusCard(QFrame):

    def __init__(self, title, status):
        super().__init__()

        self.setObjectName("StatusCard")

        self.icon = QLabel()

        icon = qta.icon(
            "fa5s.circle",
            color="#3CCF4E"
        )

        self.icon.setPixmap(icon.pixmap(12,12))

        self.title = QLabel(title)

        self.status = QLabel(status)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        text_layout.setContentsMargins(0,0,0,0)

        text_layout.addWidget(self.title)
        text_layout.addWidget(self.status)

        layout = QHBoxLayout()
        layout.setContentsMargins(12,12,12,12)
        layout.setSpacing(10)

        layout.addWidget(self.icon)
        layout.addLayout(text_layout)

        self.setLayout(layout)

        self.setStyleSheet("""
        #StatusCard{
            background-color:#11161D;
            border:1px solid #273341;
            border-radius:10px;
        }
        QLabel{
            border:none;
        }
        """)
        self.title.setStyleSheet("""
            color:#9CA3AF;
            font-size:8px;
        """)
        self.status.setStyleSheet("""
            color:#3CCF4E;
            font-size:10px;
            font-weight:bold;
        """)

class sensorCard(QFrame):

    def __init__(self, title, value, units):
        super().__init__()

        self.setObjectName("SensorCard")
        self.setStyleSheet("""
            #SensorCard {
                background-color: #14191f;
                border: 1px solid #273341;
                border-radius: 10px;
            }
            QLabel { background-color: transparent; border: none; }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(CARD_TITLE_STYLE)

        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet("""
            color:white;
            font-size:34px;
            font-weight:bold;
        """)

        self.units_label = QLabel(units)
        self.units_label.setStyleSheet("""
            color:#3B82F6;
            font-size:13px;
            font-weight:bold;
        """)
        self.units_label.setContentsMargins(0, 0, 0, 6)

        value_row = QHBoxLayout()
        value_row.setSpacing(6)
        value_row.addWidget(self.value_label)
        value_row.addWidget(self.units_label, 0, Qt.AlignBottom)
        value_row.addStretch()

        layout = QVBoxLayout()
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        layout.addWidget(self.title_label)
        layout.addStretch()
        layout.addLayout(value_row)
        layout.addStretch()
        self.setLayout(layout)

    def update_value(self, value):
        self.value_label.setText(str(value))

class TopBanner(QFrame): 

    def _update_status(self, connected):
        if connected:
            self.status.setText("● CONNECTED")
            self.status.setStyleSheet("color:#009D22; font-size:12px;")
        else:
            self.status.setText("● DISCONNECTED")
            self.status.setStyleSheet("color:#EF4444; font-size:12px;")

    def _update_usb(self, connected):
        color = "#FFFFFF" if connected else "#4B5563"
        icon = qta.icon("mdi.usb", color=color)
        self.connection.setPixmap(icon.pixmap(20,20))
    
    def _update_wifi_manual(self, connected):
        color = "#FFFFFF" if connected else "#4B5563"
        icon = qta.icon("ph.wifi-high-light" if connected else "ph.wifi-slash-light")
        self.network.setPixmap(icon.pixmap(20,20))
 
    def __init__(self, connection_manager):
        super().__init__()

        self.conn_mgr = connection_manager

        #Main layout for the banner
        layout = QHBoxLayout()
        self.setFixedHeight(45)

        #Setting up banner logo using pixmap
        self.logo = QLabel()
        logo_icon = qta.icon("ph.gauge-bold", color="#FFFFFF")
        logo_pixmap = logo_icon.pixmap(20, 20)
        self.logo.setPixmap(logo_pixmap)

        #Setting up title and wifi connection (need to add functionality to this later)
        self.title = QLabel("Sensor Dashboard")
        self.status = QLabel("● CONNECTED")

        #Setting up usb connection logo (need to add functionality to this later)
        self.connection = QLabel()
        usb_icon = qta.icon("mdi.usb", color="#FFFFFF")
        usb_pixmap = usb_icon.pixmap(20, 20)
        self.connection.setPixmap(usb_pixmap)

        #Setting up network logo
        self.network = QLabel()
        wifi_icon = qta.icon("ph.wifi-high-light", color="#FFFFFF")
        wifi_pixmap = wifi_icon.pixmap(20, 20)
        self.network.setPixmap(wifi_pixmap)

        #Setting up clock (Need to add functionality to this later)
        self.clock = QLabel("5:11 PM")
        self._update_clock()
        
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)

        #Connection
        self.conn_mgr.overall_connection_changed.connect(self._update_status)
        self.conn_mgr.usb_changed.connect(self._update_usb)
        self.conn_mgr.wifi_changed.connect(self._update_wifi_manual)

        self._update_status(self.conn_mgr.overall_connected)
        self._update_usb(self.conn_mgr._usb_connected)
        self._update_wifi_manual(self.conn_mgr._wifi_connected)

        #adding widgets to banner layout
        layout.addWidget(self.logo)
        layout.addWidget(self.title)
        layout.addStretch()
        layout.addStretch()
        layout.addWidget(self.status)
        layout.addSpacing(15)
        layout.addWidget(self.connection)
        layout.addSpacing(15)
        layout.addWidget(self.network)
        layout.addSpacing(15)
        layout.addWidget(self.clock)

        self.setLayout(layout)

        self.setObjectName("TopBanner")
        self.setStyleSheet("""
        #TopBanner{
            background: #11161D;
            border-bottom: 2px solid #141a1f;           
        }
        """)

        self.title.setStyleSheet("""
            font-size: 15px;
            color: #FFFFFF;
        """)

        self.status.setStyleSheet("""
            color: #009D22;
            font-size: 12px;
        """)

        self.clock.setStyleSheet("""
            font-size: 12px;
            color: #FFFFFF;
        """)
    
    def _update_clock(self):
        self.clock.setText(QTime.currentTime().toString("h:mm AP"))

#The bulk of the side bar wrapper. It only handles the actual logic of switching
# the sidebar styling. This does not control which pages the program switches to.
class SideBanner(QFrame):

    dashboard_clicked = Signal()
    livedata_clicked = Signal()
    logs_clicked = Signal()
    about_clicked = Signal()

    #HTML for the Button
    NORMAL_BUTTON_STYLE = """
        QPushButton {
            background: transparent;
            border: none;
            border-left: 2px solid transparent;
            border-radius: 8px;
            color: #FFFFFF;
            text-align: left;
            padding-left: 8px;
            font-size: 14px;
        }

        QPushButton:hover {
            background-color: #1A222C;
        }
    """

    #HTML for the actively selected button
    ACTIVE_BUTTON_STYLE = """
        QPushButton {
            background-color: rgba(1,47,99,0.5);
            color: white;
            border-left: 2px solid #3B82F6;
            border-radius: 8px;
            color: #FFFFFF;
            text-align: left;
            padding-left: 8px;
            font-size: 14px;
        }
    """
    
    def create_icon(self, icon_name, color="#FFFFFF"):
        return qta.icon(icon_name, color=color)
    
    def _update_system_status(self, healthy, message):
        color = "#3CCF4E" if healthy else "#EF4444"
        self.system_card.status.setText(message)
        self.system_card.status.setStyleSheet(f"color:{color}; font-size:10px; font-weight:bold;")

    def __init__(self, connection_manager):
        super().__init__()

        
        self.system_card = StatusCard(
            "System Status",
            "All Systems Normal"
        )

        self.conn_mgr = connection_manager
        self.conn_mgr.system_status_changed.connect(self._update_system_status)

        self.setObjectName("SideBanner")
        self.setFixedWidth(170)
        self.setStyleSheet("""
            #SideBanner {
                background-color: #11161D;
                border-right: 2px solid #141a1f;
            }
        """)

        # Setting up button
        self.dashboard_button = QPushButton("Dashboard")
        self.livedata_button = QPushButton("Live Data")
        self.logs_button = QPushButton("Data Logger")
        self.about_button = QPushButton("About")
        
        # Setting up array of buttons to reduce code amount
        self.buttons = [
            self.dashboard_button,
            self.livedata_button,
            self.logs_button,
            self.about_button
        ]

        self.dashboard_button.setIcon(
            self.create_icon("fa5s.home")
        )
        self.livedata_button.setIcon(
            self.create_icon("ph.database")
        )
        self.logs_button.setIcon(
            self.create_icon("ri.file-paper-2-fill")
        )

        self.about_button.setIcon(
            self.create_icon("mdi.information-outline")
        )

        #Setting up button sizes and styles
        for button in self.buttons:
            button.setFixedSize(150, 42)
            button.setStyleSheet(self.NORMAL_BUTTON_STYLE)

        # Button Connections
        self.dashboard_button.clicked.connect(
            self.dashboard_clicked.emit
        )

        self.livedata_button.clicked.connect(
            self.livedata_clicked.emit
        )

        self.logs_button.clicked.connect(
            self.logs_clicked.emit
        )

        self.about_button.clicked.connect(
            self.about_clicked.emit
        )

        sidebar_layout = QVBoxLayout()
        sidebar_layout.setAlignment(Qt.AlignTop)
        sidebar_layout.setSpacing(10)
        sidebar_layout.addSpacing(20)      
        
        sidebar_layout.addWidget(
            self.dashboard_button,
            alignment=Qt.AlignHCenter
        )

        sidebar_layout.addWidget(
            self.livedata_button,
            alignment=Qt.AlignHCenter
        )

        sidebar_layout.addWidget(
            self.logs_button,
            alignment=Qt.AlignHCenter
        )

        sidebar_layout.addWidget(
            self.about_button,
            alignment=Qt.AlignHCenter
        )

        sidebar_layout.addStretch()

        sidebar_layout.addWidget(self.system_card)

        self.version = QLabel("v1.0.0")
        self.version.setStyleSheet("""
            color:#6B7280;
            font-size: 11px;
            border:none;
        """)
        sidebar_layout.addWidget(self.version)

        self.setLayout(sidebar_layout)
        
    def set_active_button(self, active_button):

        for button in self.buttons:
            button.setStyleSheet(self.NORMAL_BUTTON_STYLE)
        
        active_button.setStyleSheet(self.ACTIVE_BUTTON_STYLE)

#Specialized widget. Nothing special about it other than cosmetic HTML and PySide6.
# It is setup to handle data in the future.
class DualStatCard(QFrame):

    def __init__(self, title, label1, value1, unit1, label2, value2, unit2):
        super().__init__()

        self.setObjectName("DualStatFrame")
        self.setStyleSheet("""
        #DualStatFrame {
            background-color: #14191f;
            border: 1px solid #273341;
            border-radius: 10px;
        }
        QLabel { background-color: transparent; }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title_label = QLabel(title)
        title_label.setStyleSheet("color: #A6B2C2; font-size: 12px; font-weight: bold; border:none;")

        self.value1_label = QLabel(str(value1))
        self.value2_label = QLabel(str(value2))
        for lbl in (self.value1_label, self.value2_label):
            lbl.setStyleSheet("color:white; font-size:26px; font-weight:bold; border:none;")

        self.unit1_label = QLabel(unit1)
        self.unit2_label = QLabel(unit2)
        for lbl in (self.unit1_label, self.unit2_label):
            lbl.setStyleSheet("color:#3B82F6; font-size:11px; font-weight:bold; border:none;")

        label1_widget = QLabel(label1)
        label2_widget = QLabel(label2)
        for lbl in (label1_widget, label2_widget):
            lbl.setStyleSheet("color:#6B7280; font-size:10px; border:none;")

        col1 = QVBoxLayout()
        col1.setSpacing(2)
        row1 = QHBoxLayout()
        row1.addWidget(self.value1_label)
        row1.addWidget(self.unit1_label)
        row1.addStretch()
        col1.addLayout(row1)
        col1.addWidget(label1_widget)

        col2 = QVBoxLayout()
        col2.setSpacing(2)
        row2 = QHBoxLayout()
        row2.addWidget(self.value2_label)
        row2.addWidget(self.unit2_label)
        row2.addStretch()
        col2.addLayout(row2)
        col2.addWidget(label2_widget)

        stats_layout = QHBoxLayout()
        stats_layout.addLayout(col1)
        stats_layout.addSpacing(20)
        stats_layout.addLayout(col2)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)
        main_layout.addWidget(title_label)
        main_layout.addStretch()
        main_layout.addLayout(stats_layout)
        main_layout.addStretch()
        self.setLayout(main_layout)

    def update_value1(self, value):
        self.value1_label.setText(str(value))

    def update_value2(self, value):
        self.value2_label.setText(str(value))

    def _set_half_available(self, value_label, unit_label, available):
        if available:
            value_label.setText("--")
            value_label.setStyleSheet(
                "color:white; font-size:26px; font-weight:bold; border:none;"
            )
            unit_label.show()
        else:
            value_label.setText("Unavailable")
            value_label.setStyleSheet(
                "color:#4B5563; font-size:13px; border:none;"
            )
            unit_label.hide()

    def set_available1(self, available):
        self._set_half_available(self.value1_label, self.unit1_label, available)    

    def set_available2(self, available):
        self._set_half_available(self.value2_label, self.unit2_label, available)
    

#See below class
class CompassCard(QFrame):

    def __init__(self):
        super().__init__()

        self.setObjectName("CompassFrame")
        self.setStyleSheet("""
        #CompassFrame {
            background-color: #14191f;
            border: 1px solid #273341;
            border-radius: 10px;
        }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title = QLabel("COMPASS")
        title.setStyleSheet("color:#A6B2C2; font-size:12px; font-weight:bold; border:none; background:transparent;")

        self.compass_widget = CompassDial()

        self.heading_label = QLabel("0°")
        self.heading_label.setAlignment(Qt.AlignCenter)
        self.heading_label.setStyleSheet("""
            color:#FFFFFF; font-size:18px; font-weight:bold;
            border:none; background:transparent;
        """)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(4)
        main_layout.addWidget(title)
        main_layout.addWidget(self.compass_widget, 1)
        main_layout.addWidget(self.heading_label)
        self.setLayout(main_layout)

    def update_heading(self, degrees):
        self.compass_widget.set_heading(degrees)
        self.heading_label.setText(f"{degrees:.0f}°")

# Dummy compass widget. Will eventually have true ECU data in the future
# Uses same logic as other painter cards.
class CompassDial(QWidget):

    DIRECTIONS = [("N", 0), ("E", 90), ("S", 180), ("W", 270)]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(140, 120)
        self.heading = 0

    def set_heading(self, degrees):
        self.heading = degrees % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        side = min(w, h) - 30   
        cx, cy = w / 2, h / 2
        radius = side / 2

        painter.setPen(QPen(QColor("#273341"), 2))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        painter.setFont(QFont("Arial", 11, QFont.Bold))
        for label, angle in self.DIRECTIONS:
            rad = math.radians(angle - 90)
            label_x = cx + (radius - 16) * math.cos(rad)
            label_y = cy + (radius - 16) * math.sin(rad)
            color = QColor("#3B82F6") if label == "N" else QColor("#6B7280")
            painter.setPen(color)
            painter.drawText(QRectF(label_x - 10, label_y - 10, 20, 20), Qt.AlignCenter, label)

        needle_len = radius - 28
        rad = math.radians(self.heading - 90)
        tip_x = cx + needle_len * math.cos(rad)
        tip_y = cy + needle_len * math.sin(rad)

        painter.setPen(QPen(QColor("#3B82F6"), 3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx, cy), QPointF(tip_x, tip_y))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#3B82F6"))
        painter.drawEllipse(QPointF(cx, cy), 4, 4)

        # heading text removed from here — now a QLabel below the dial in CompassCard
        painter.end()

#This was used during the development of this program. Pretty much obsolete, but
# a relic of my time here.
class PlaceholderCard(QFrame):

    def __init__(self, label="Coming Soon"):
        super().__init__()
        self.setObjectName("PlaceholderFrame")
        self.setStyleSheet("""
        #PlaceholderFrame {
            background-color: #14191f;
            border: 1px dashed #273341;
            border-radius: 10px;
        }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        text = QLabel(label)
        text.setAlignment(Qt.AlignCenter)
        text.setStyleSheet("color:#4B5563; font-size:13px; border:none; background:transparent;")

        layout = QVBoxLayout()
        layout.addWidget(text)
        self.setLayout(layout)

class UnavailableCard(QFrame):

    MESSAGE = "Data unavailable for this car"

    def __init__(self, title=""):
        super().__init__()
        self.setObjectName("UnavailableFrame")
        self.setStyleSheet("""
        #UnavailableFrame {
            background-color: #14191f;
            border: 1px dashed #273341;
            border-radius: 10px;
        }
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        title_label = QLabel(title.upper())
        title_label.setStyleSheet("color:#4B5563; font-size:12px; font-weight:bold; border:none; background:transparent;")
        
        message = QLabel(self.MESSAGE)
        message.setAlignment(Qt.AlignCenter)
        message.setWordWrap(True)
        message.setStyleSheet("color:#4B5563; font-size:12px; border:none; background:transparent;")

        layout = QVBoxLayout()
        layout.setContentsMargins(14,14,14,14)
        layout.addWidget(title_label)
        layout.addStretch()
        layout.addWidget(message)
        layout.addStretch()
        self.setLayout(layout)

class AvailabilityGate(QStackedWidget):

    def __init__(self, card, title, keys):
        super().__init__()
        self.card = card
        self.keys = tuple(keys)
        self.placeholder = UnavailableCard(title)
        self.addWidget(card)
        self.addWidget(self.placeholder)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def apply(self, capabilities):
        available = any(key in capabilities for key in self.keys)
        self.setCurrentWidget(self.card if available else self.placeholder)
        return available