/**
 * Water Leak Detect — firmware ESP32
 * Capteurs : digital water leak (GPIO) + optionnel humidité analogique
 * Pub MQTT : leak/status, leak/telemetry
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

// ====== À PERSONNALISER ======
static const char *WIFI_SSID = "YOUR_WIFI";
static const char *WIFI_PASS = "YOUR_PASS";
static const char *MQTT_HOST = "192.168.1.50";  // IP Raspberry Pi
static const uint16_t MQTT_PORT = 1883;
static const char *DEVICE_ID = "esp32-leak-01";
// =============================

static const int PIN_LEAK = 27;      // contact eau / sonde (actif LOW avec pull-up)
static const int PIN_MOIST = 34;     // ADC humidité (optionnel)
static const int PIN_BUZZER = 25;
static const int PIN_LED = 2;

static const char *TOPIC_STATUS = "waterleak/esp32-leak-01/status";
static const char *TOPIC_TELE = "waterleak/esp32-leak-01/telemetry";
static const char *TOPIC_CMD = "waterleak/esp32-leak-01/cmd";

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

unsigned long lastTeleMs = 0;
bool lastLeak = false;

void setAlarm(bool on) {
  digitalWrite(PIN_LED, on ? HIGH : LOW);
  digitalWrite(PIN_BUZZER, on ? HIGH : LOW);
}

void ensureWifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000) {
    delay(300);
  }
}

void onMqttMessage(char *topic, byte *payload, unsigned int len) {
  // cmd: {"buzzer":false} ou {"reboot":true}
  StaticJsonDocument<128> doc;
  if (deserializeJson(doc, payload, len)) return;
  if (doc.containsKey("buzzer")) {
    setAlarm(doc["buzzer"].as<bool>());
  }
}

void ensureMqtt() {
  if (mqtt.connected()) return;
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  String clientId = String(DEVICE_ID) + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
  if (mqtt.connect(clientId.c_str())) {
    mqtt.subscribe(TOPIC_CMD);
    StaticJsonDocument<128> st;
    st["device"] = DEVICE_ID;
    st["online"] = true;
    st["ip"] = WiFi.localIP().toString();
    char buf[128];
    serializeJson(st, buf);
    mqtt.publish(TOPIC_STATUS, buf, true);
  }
}

bool readLeak() {
  // pull-up interne : sec = HIGH, eau = LOW
  return digitalRead(PIN_LEAK) == LOW;
}

int readMoisturePct() {
  int raw = analogRead(PIN_MOIST); // 0..4095
  int pct = map(constrain(raw, 800, 3200), 800, 3200, 0, 100);
  return constrain(pct, 0, 100);
}

void publishTelemetry(bool leak, int moist) {
  StaticJsonDocument<256> doc;
  doc["device"] = DEVICE_ID;
  doc["ts"] = (uint32_t)(millis() / 1000);
  doc["leak"] = leak;
  doc["moisture"] = moist;
  doc["rssi"] = WiFi.RSSI();
  doc["alarm"] = leak;
  char buf[256];
  size_t n = serializeJson(doc, buf);
  mqtt.publish(TOPIC_TELE, buf, n);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LEAK, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED, OUTPUT);
  setAlarm(false);
  ensureWifi();
  ensureMqtt();
}

void loop() {
  ensureWifi();
  ensureMqtt();
  mqtt.loop();

  bool leak = readLeak();
  int moist = readMoisturePct();

  if (leak != lastLeak) {
    lastLeak = leak;
    setAlarm(leak);
    publishTelemetry(leak, moist);
    Serial.printf("[EVENT] leak=%d moisture=%d\n", leak, moist);
  }

  unsigned long now = millis();
  if (now - lastTeleMs >= 5000) {
    lastTeleMs = now;
    publishTelemetry(leak, moist);
  }

  delay(50);
}
