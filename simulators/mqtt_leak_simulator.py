#!/usr/bin/env python3
"""
Simulateur ESP32 — publie des télémetries MQTT (fuite / sec) sans matériel.

Usage:
  pip install paho-mqtt
  python simulators/mqtt_leak_simulator.py
  python simulators/mqtt_leak_simulator.py --leak
"""

from __future__ import annotations

import argparse
import json
import random
import time

try:
    import paho.mqtt.client as mqtt
except ImportError:
    raise SystemExit("pip install paho-mqtt")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--device", default="esp32-leak-01")
    ap.add_argument("--leak", action="store_true", help="Forcer fuite")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--cycles", type=int, default=15)
    args = ap.parse_args()

    topic = f"waterleak/{args.device}/telemetry"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{args.device}")
    try:
        client.connect(args.host, args.port, 60)
    except Exception as e:
        print(f"[SIM] MQTT indisponible ({e}) — mode offline print")
        client = None

    if client:
        client.loop_start()
        status = {
            "device": args.device,
            "online": True,
            "sim": True,
        }
        client.publish(f"waterleak/{args.device}/status", json.dumps(status), retain=True)

    for i in range(args.cycles):
        leak = args.leak or (i >= args.cycles // 2 and i % 3 == 0)
        if args.leak:
            leak = True
        payload = {
            "device": args.device,
            "ts": int(time.time()),
            "leak": leak,
            "moisture": 70 + random.randint(0, 25) if leak else random.randint(5, 20),
            "rssi": random.randint(-70, -40),
            "alarm": leak,
            "sim": True,
        }
        line = json.dumps(payload)
        print(f"[SIM] {topic} {line}")
        if client:
            client.publish(topic, line)
        time.sleep(args.interval)

    if client:
        client.loop_stop()
        client.disconnect()
    print("[SIM] Terminé.")


if __name__ == "__main__":
    main()
