import sys
import time

import obd
from serial.tools import list_ports

lines = []

def say(text=""):
    print(text)
    lines.append(text)

def finish(code=0):
    with open("obd_probe_report.txt", "w") as f:
        f.write("\n".join(lines))
    print("\nSaved obd_probe_report.txt")
    sys.exit(code)

args = [a for a in sys.argv[1: ] if not a.startswith("--")]
port = args[0] if args else None
if "--debug" in sys.argv:
    obd.logger.setLevel(obd.logging.DEBUG)

say("Serial ports on this computer:")
for p in list_ports.comports():
    say(f" {p.device} - {p.description}")
say()

say(f"Connection ({'auto-detect' if port is None else port})... this takes a few seconds")
connection = obd.OBD(portstr=port)

say("Live values this car supports:")
for cmd in sorted(connection.supported_commands, key=lambda c: (c.mode or 0, c.pid or 0)):
    if cmd.name.startswith("PIDS_"):
        continue
    if cmd.mode != 1 and cmd.name != "ELM_VOLTAGE":
        continue
    response = connection.query(cmd)
    value = "(no data)" if response.is_null() else str(response.value)
    say(f" {cmd.name:<28} {value}")
say()

say("Stored fault codes:")
dtcs = connection.query(obd.commands.GET_DTC)
if dtcs.is_null() or not dtcs.value:
    say("  none")
else:
    for code, description in dtcs.value:
        say(f" {code}: {description}")
say()

say("SensDash values:")
for name in ("RPM", "SPEED", "THROTTLE_POS", "ENGINE_LOAD", "MAF",
             "COOLANT_TEMP", "AMBIANT_AIR_TEMP", "ELM_VOLTAGE"):
     cmd = getattr(obd.commands, name)
     say(f" {name:<20} {'supported' if connection.supports(cmd) else 'NOT supported'}")
say()

start = time.time()
count = 0
while time.time() - start < 3:
    connection.query(obd.commands.RPM)
    count += 1
say(f"Polling speed: {count / 3:.1f} RPM queries per second")

connection.close()
finish()

