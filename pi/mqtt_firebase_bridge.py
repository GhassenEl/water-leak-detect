#!/usr/bin/env python3
"""
Pont Raspberry Pi — MQTT -> Firebase Realtime Database.

Usage:
  export MQTT_HOST=localhost
  export FIREBASE_DB_URL=https://YOUR_PROJECT.firebaseio.com
  export FIREBASE_API_KEY=...
  # ou chemin service account:
  export GOOGLE_APPLICATION_CREDENTIALS=/home/pi/firebase-sa.json
  python3 mqtt_firebase_bridge.py
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

try:
    import firebase_admin
    from firebase_admin import credentials, db
except ImportError:
    firebase_admin = None
    credentials = None
    db = None


MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "waterleak/+/telemetry")
FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL", "")
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"


def init_firebase():
    if DRY_RUN or not FIREBASE_DB_URL:
        print("[FB] DRY_RUN ou URL absente — log local uniquement")
        return False
    if firebase_admin is None:
        raise SystemExit("pip install firebase-admin")
    if not firebase_admin._apps:
        sa = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if sa and os.path.isfile(sa):
            cred = credentials.Certificate(sa)
            firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})
        else:
            # App Check / rest fallback minimal: requires credentials in env
            firebase_admin.initialize_app(options={"databaseURL": FIREBASE_DB_URL})
    return True


FB_OK = False


def push_firebase(device: str, payload: dict):
    ts = datetime.now(timezone.utc).isoformat()
    record = {**payload, "receivedAt": ts}
    if not FB_OK:
        print(f"[LOCAL] {device} {json.dumps(record)}")
        return
    ref = db.reference(f"waterLeak/{device}")
    ref.child("latest").set(record)
    ref.child("history").push(record)
    if payload.get("leak"):
        db.reference("waterLeak/alerts").push(
            {
                "device": device,
                "at": ts,
                "message": "FUITE DETECTEE",
                "payload": payload,
            }
        )
        print(f"[ALERT] fuite {device}")


def on_connect(client, _userdata, _flags, rc, _props=None):
    print(f"[MQTT] connected rc={rc} subscribe {MQTT_TOPIC}")
    client.subscribe(MQTT_TOPIC)


def on_message(_client, _userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
    except Exception as e:
        print(f"[MQTT] bad json {e}")
        return
    parts = msg.topic.split("/")
    device = data.get("device") or (parts[1] if len(parts) > 1 else "unknown")
    push_firebase(device, data)


def main():
    global FB_OK
    FB_OK = init_firebase()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pi-waterleak-bridge")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, 60)
    print(f"[RUN] MQTT {MQTT_HOST}:{MQTT_PORT} -> Firebase={FB_OK}")
    client.loop_forever()


if __name__ == "__main__":
    main()
