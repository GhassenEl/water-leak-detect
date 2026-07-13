# WaterLeak Detect — Détection automatique des fuites d'eau (IoT)

Stack :

| Techno | Rôle |
|--------|------|
| **ESP32** | Capteur fuite + MQTT publish |
| **Raspberry Pi** | Broker Mosquitto + pont Firebase |
| **MQTT** | Bus temps réel `waterleak/...` |
| **Node-RED** | Règles / alertes / dashboard |
| **Firebase** | Historique + alertes cloud |

```
[Sonde eau] → ESP32 → MQTT → Mosquitto (Pi)
                              ├→ Node-RED (alertes)
                              └→ mqtt_firebase_bridge.py → Firebase RTDB
```

## Topics MQTT

| Topic | Direction | Contenu |
|-------|-----------|---------|
| `waterleak/{id}/telemetry` | ESP → | `{leak, moisture, rssi, alarm}` |
| `waterleak/{id}/status` | ESP → | online / IP |
| `waterleak/{id}/cmd` | ← Node-RED | `{buzzer:false}` |
| `waterleak/alerts` | Node-RED → | alerte critique |

## 1) ESP32 (PlatformIO)

```bat
cd esp32
rem Éditer WIFI + MQTT_HOST dans src/main.cpp
pio run -t upload
pio device monitor
```

Câblage typique :

- Sonde digital / water sensor → GPIO **27** (ACTIVE LOW)
- Humidité analogique → GPIO **34**
- LED → GPIO **2**, Buzzer → GPIO **25**

## 2) Raspberry Pi

```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients nodejs npm
sudo npm install -g --unsafe-perm node-red
sudo systemctl enable --now mosquitto

cd pi
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export FIREBASE_DB_URL=https://YOUR_PROJECT.firebaseio.com
export GOOGLE_APPLICATION_CREDENTIALS=/home/pi/firebase-sa.json
python mqtt_firebase_bridge.py
```

Mode test local sans Firebase :

```bash
DRY_RUN=1 python mqtt_firebase_bridge.py
```

## 3) Node-RED

```bash
node-red
# UI http://raspberry:1880
# Menu → Import → nodered/flow-water-leak.json
```

Dashboard HTTP : `http://raspberry:1880/waterleak`

## 4) Firebase

1. Créer un projet Firebase → Realtime Database  
2. Copier les règles de `firebase/database.rules.json`  
3. Créer un compte de service (JSON) pour le bridge Pi  
4. Structure :

```
waterLeak/{device}/latest
waterLeak/{device}/history/{pushId}
waterLeak/alerts/{pushId}
```

## Simulateur (sans ESP32)

```bat
pip install paho-mqtt
python simulators\mqtt_leak_simulator.py --host localhost
python simulators\mqtt_leak_simulator.py --leak --cycles 5
```

## Structure

```
esp32/          firmware PlatformIO
pi/             bridge MQTT → Firebase
nodered/        flow importable
firebase/       rules + seed
simulators/     démo MQTT
```
