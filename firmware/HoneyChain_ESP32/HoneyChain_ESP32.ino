#include <Arduino.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include <HTTPClient.h>
#include <HX711.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_task_wdt.h>
#include <time.h>

#if __has_include("config.h")
#include "config.h"
#else
// ===========================================================================
// Fallback Configuration (Used when pasted directly into an unsaved sketch)
// ===========================================================================
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

#define ENABLE_WEB_SERVER true
#define WEB_SERVER_PORT 80

#define API_HOST "192.168.1.100"
#define API_PORT 8000
#define API_PATH "/api/v1/readings"
#define USE_HTTPS false

#define DEVICE_ID "esp32-hive-001"
#define DEVICE_API_KEY "YOUR_DEVICE_API_KEY"
#define FW_VERSION "1.4.2-lm393-exact"

#define POST_INTERVAL_MS 3000
#define DHT_MIN_INTERVAL_MS 2200
#define WEIGHT_SAMPLES 10

#define HX711_DOUT_PIN 4
#define HX711_SCK_PIN 5
#define MAX_LOAD_CELL_KG 10.0f
#define DEFAULT_CAL_FACTOR 420.0f
#define ZERO_DEADBAND_G 2.0f
#define TARE_SAMPLES 10
#define AUTO_TARE_ON_BOOT true

#define DHT_PIN 15
#define DHT_TYPE DHT22

  // 3-pin LM393 Digital Sound Sensor (VCC, GND, OUT -> GPIO 27)
  // Duty-cycle approach: % of window where OUT is LOW = activity score
  #define SOUND_PIN                27
  // No SOUND_DEBOUNCE_MS needed with duty-cycle approach

#define RING_BUFFER_SIZE 25
#define NTP_SERVER "pool.ntp.org"
#define NTP_GMT_OFFSET_S 0
#define NTP_DAYLIGHT_S 0
#define WDT_TIMEOUT_S 30
#endif

// ---------------------------------------------------------------------------
// Globals
// ---------------------------------------------------------------------------
DHT dht(DHT_PIN, DHT_TYPE);
HX711 scale;
Preferences prefs;
WebServer server(WEB_SERVER_PORT);

float g_calFactor = DEFAULT_CAL_FACTOR; // Signed counts per gram
long g_tareRaw = 0;                     // Raw HX711 baseline saved in NVS
long g_lastRaw = 0;                     // Latest raw HX711 reading for diagnostics
uint32_t g_seq = 0;

// HX711 Non-Blocking Filtering & Tare State
static const int HX711_MEDIAN_SIZE = 5;
long g_hxMedianBuf[HX711_MEDIAN_SIZE] = {0};
int g_hxMedianIdx = 0;
int g_hxMedianCount = 0;
float g_filteredGrams = 0.0f;
bool g_weightValid = false;
bool g_taring = false;
int g_tareCount = 0;
int64_t g_tareSum = 0;

// Cached latest sensor state for instant web server response
float g_latestTemp = NAN;
float g_latestHum = NAN;
float g_latestWeight = NAN;
float g_latestActivity = 0.0f;
int32_t g_latestRssi = 0;
char g_latestTs[32] = "1970-01-01T00:00:00Z";

// LM393 Sound Duty-Cycle Tracking (time-fraction approach: % of window where pin is LOW)
// Replaces edge-counting which caused false HIGH readings due to rapid comparator oscillation
unsigned long g_soundLowStartMs  = 0;
unsigned long g_soundTotalLowMs  = 0;
bool          g_soundWasLow      = false;

// Ring buffer for offline queueing (optimized size to fit in ESP32 DRAM)
static char rb_buf[RING_BUFFER_SIZE][320];
static int rb_head = 0;
static int rb_tail = 0;
static int rb_count = 0;

// DHT22 timing
static unsigned long g_lastDHTRead = 0;
static float g_cachedTemp = NAN;
static float g_cachedHum = NAN;

// ---------------------------------------------------------------------------
// Ring buffer helpers
// ---------------------------------------------------------------------------
bool rb_push(const char *json) {
  if (rb_count >= RING_BUFFER_SIZE)
    return false;
  strlcpy(rb_buf[rb_tail], json, sizeof(rb_buf[0]));
  rb_tail = (rb_tail + 1) % RING_BUFFER_SIZE;
  rb_count++;
  return true;
}

const char *rb_peek() { return (rb_count > 0) ? rb_buf[rb_head] : nullptr; }

void rb_pop() {
  if (rb_count == 0)
    return;
  rb_head = (rb_head + 1) % RING_BUFFER_SIZE;
  rb_count--;
}

// ---------------------------------------------------------------------------
// NVS Configuration & Calibration
// ---------------------------------------------------------------------------
void nvs_load_calibration() {
  prefs.begin("honeychain", true);
  g_calFactor = prefs.getFloat("cal_factor", DEFAULT_CAL_FACTOR);
  g_tareRaw = prefs.getLong("tare_raw", 0);
  g_seq = prefs.getUInt("last_seq", 0);
  prefs.end();
  if (isnan(g_calFactor) || fabsf(g_calFactor) < 1e-6f) {
    g_calFactor = DEFAULT_CAL_FACTOR;
  }
}

void nvs_save_hx711() {
  prefs.begin("honeychain", false);
  prefs.putFloat("cal_factor", g_calFactor);
  prefs.putLong("tare_raw", g_tareRaw);
  prefs.end();
}

void nvs_save_seq(uint32_t seq) {
  prefs.begin("honeychain", false);
  prefs.putUInt("last_seq", seq);
  prefs.end();
}

// ---------------------------------------------------------------------------
// Wi-Fi Connection
// ---------------------------------------------------------------------------
void wifi_connect() {
  if (WiFi.status() == WL_CONNECTED)
    return;

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(
      false); // Prevent Wi-Fi power-save bursts from rippling sensor power rail
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("[WiFi] Connecting to %s", WIFI_SSID);

  for (int attempts = 0; attempts < 30; attempts++) {
    if (WiFi.status() == WL_CONNECTED)
      break;
    delay(250);
    Serial.print(".");
    esp_task_wdt_reset();
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("==================================================");
    Serial.printf(" [WiFi] Connected! IP Address: %s\n",
                  WiFi.localIP().toString().c_str());
    Serial.printf(" [HoneyChain] Direct Dashboard IP: %s\n",
                  WiFi.localIP().toString().c_str());
    Serial.println("==================================================");
  } else {
    Serial.println("[WiFi] Connection failed. Will retry next cycle.");
  }
}

// ---------------------------------------------------------------------------
// NTP Time Synchronization (Non-Blocking)
// ---------------------------------------------------------------------------
void ntp_sync() {
  configTime(NTP_GMT_OFFSET_S, NTP_DAYLIGHT_S, NTP_SERVER);
  Serial.println("[NTP] Background time sync initialized.");
}

bool get_iso_timestamp(char *buf, size_t len) {
  struct tm ti;
  // Fast 15ms non-blocking check — NEVER hang waiting for NTP network packets!
  if (!getLocalTime(&ti, 15))
    return false;
  strftime(buf, len, "%Y-%m-%dT%H:%M:%SZ", &ti);
  return true;
}

// ---------------------------------------------------------------------------
// DHT22 (Temp & Humidity)
// ---------------------------------------------------------------------------
void read_dht(float *temp, float *hum) {
  unsigned long now = millis();
  if (now - g_lastDHTRead < DHT_MIN_INTERVAL_MS) {
    *temp = g_cachedTemp;
    *hum = g_cachedHum;
    return;
  }
  g_lastDHTRead = now;
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    *temp = NAN;
    *hum = NAN;
  } else {
    g_cachedTemp = t;
    g_cachedHum = h;
    *temp = t;
    *hum = h;
  }
}

// ---------------------------------------------------------------------------
// HX711 10 kg Load Cell (Weight) — Non-Blocking Raw Poll, Median-5 + EMA,
// Non-Blocking Tare, and Signed Calibration
// ---------------------------------------------------------------------------
static long hx711_median_raw() {
  long tmp[HX711_MEDIAN_SIZE];
  int n = g_hxMedianCount;
  for (int i = 0; i < n; i++) {
    tmp[i] = g_hxMedianBuf[i];
  }
  for (int i = 1; i < n; i++) {
    long key = tmp[i];
    int j = i - 1;
    while (j >= 0 && tmp[j] > key) {
      tmp[j + 1] = tmp[j];
      j--;
    }
    tmp[j + 1] = key;
  }
  return tmp[n / 2];
}

void startTare() {
  g_taring = true;
  g_tareCount = 0;
  g_tareSum = 0;
  Serial.printf("[HX711] Non-blocking tare started (%d samples)...\n",
                TARE_SAMPLES);
}

void hx711_poll() {
  if (!scale.is_ready()) {
    return;
  }

  long raw = scale.read();
  g_lastRaw = raw;

  if (g_taring) {
    g_tareSum += raw;
    g_tareCount++;
    if (g_tareCount >= TARE_SAMPLES) {
      g_tareRaw = (long)(g_tareSum / g_tareCount);
      g_taring = false;
      g_hxMedianIdx = 0;
      g_hxMedianCount = 0;
      g_filteredGrams = 0.0f;
      g_weightValid = true;
      nvs_save_hx711();
      Serial.printf("[HX711] Tare complete! tare_raw=%ld (saved to NVS)\n",
                    g_tareRaw);
    }
    return;
  }

  // Insert into median-of-5 buffer
  g_hxMedianBuf[g_hxMedianIdx] = raw;
  g_hxMedianIdx = (g_hxMedianIdx + 1) % HX711_MEDIAN_SIZE;
  if (g_hxMedianCount < HX711_MEDIAN_SIZE) {
    g_hxMedianCount++;
  }

  long medRaw = hx711_median_raw();
  float newGrams = (float)((double)(medRaw - g_tareRaw) / (double)g_calFactor);

  // Adaptive smoothing: jump instantly on >5g step, else EMA (alpha = 0.3)
  if (!g_weightValid) {
    g_filteredGrams = newGrams;
    g_weightValid = true;
  } else if (fabsf(newGrams - g_filteredGrams) > 5.0f) {
    g_filteredGrams = newGrams;
  } else {
    g_filteredGrams = 0.3f * newGrams + 0.7f * g_filteredGrams;
  }
}

float read_weight_kg() {
  if (!g_weightValid) {
    return NAN;
  }

  float grams = g_filteredGrams;

  // Suppress resting micro-jitter around 0 g
  if (fabsf(grams) < ZERO_DEADBAND_G) {
    grams = 0.0f;
  }

  // Clamp negative values to 0
  if (grams < 0.0f) {
    grams = 0.0f;
  }

  float kg = grams / 1000.0f;

  // Clamp to 10 kg load cell rated maximum
  if (kg > MAX_LOAD_CELL_KG) {
    kg = MAX_LOAD_CELL_KG;
  }

  // Round to 1 g (0.001 kg) resolution
  return roundf(kg * 1000.0f) / 1000.0f;
}

bool hx711_calibrate(float knownG) {
  if (knownG <= 0.0f) {
    Serial.println("[HX711] Calibration rejected: known weight must be > 0 g.");
    return false;
  }

  // Stop any pending tare before explicit calibration sampling
  g_taring = false;

  int64_t sum = 0;
  int n = 0;
  unsigned long startMs = millis();

  while (n < 10 && (millis() - startMs) < 2000UL) {
    esp_task_wdt_reset();
    if (scale.is_ready()) {
      long r = scale.read();
      g_lastRaw = r;
      sum += r;
      n++;
    } else {
      delay(2);
    }
  }

  if (n < 5) {
    Serial.printf("[HX711] Calibration failed: only %d samples read in 2 s.\n",
                  n);
    return false;
  }

  double avgRaw = (double)sum / (double)n;
  double delta = avgRaw - (double)g_tareRaw;
  if (fabs(delta) < 1000.0) {
    Serial.printf(
        "[HX711] Calibration rejected: |delta|=%.1f < 1000 (no load).\n",
        fabs(delta));
    return false;
  }

  g_calFactor = (float)(delta / (double)knownG);
  nvs_save_hx711();

  // Reset median buffer so new calibration takes effect immediately
  g_hxMedianIdx = 0;
  g_hxMedianCount = 0;
  g_filteredGrams = knownG;
  g_weightValid = true;
  g_latestWeight = read_weight_kg();

  Serial.printf("[HX711] Calibrated with %.1f g -> cal_factor=%.4f counts/g "
                "(avgRaw=%.1f, tare_raw=%ld, saved to NVS)\n",
                knownG, g_calFactor, avgRaw, g_tareRaw);
  return true;
}

// ---------------------------------------------------------------------------
// LM393 3-Pin Digital Sound Sensor — Duty-Cycle / Time-Fraction Approach
// (VCC, GND, OUT -> GPIO 27)
//
// WHY: Edge-counting produced false HIGH readings (100-300 events/3s) because
// the LM393 comparator oscillates rapidly during borderline/ambient sounds.
//
// SOLUTION: Measure what FRACTION of the 3-second window the OUT pin is LOW.
//   - 0–4%  of window LOW  -> LOW    (quiet hive, no significant activity)
//   - 5–29% of window LOW  -> MODERATE (some colony activity detected)
//   - >=30% of window LOW  -> HIGH   (active bee colony / loud environment)
//
// No debounce needed — we accumulate raw LOW duration, natural smoothing.
// No delay/delayMicroseconds — safe to call every loop() tick.
// ---------------------------------------------------------------------------
void poll_sound_sensor_lm393() {
    bool isLow = (digitalRead(SOUND_PIN) == LOW);
    unsigned long nowMs = millis();

    if (isLow && !g_soundWasLow) {
        // Transition HIGH->LOW: start accumulating LOW duration
        g_soundLowStartMs = nowMs;
    } else if (!isLow && g_soundWasLow) {
        // Transition LOW->HIGH: add completed LOW segment to total
        g_soundTotalLowMs += (nowMs - g_soundLowStartMs);
    }
    g_soundWasLow = isLow;
}

// Returns 0-100: percentage of the POST_INTERVAL_MS window where pin was LOW
int read_and_reset_sound_events() {
    // Close any currently-open LOW segment before reading
    if (g_soundWasLow) {
        unsigned long nowMs = millis();
        g_soundTotalLowMs += (nowMs - g_soundLowStartMs);
        g_soundLowStartMs = nowMs;  // reset start for next window
    }
    unsigned long totalLow = g_soundTotalLowMs;
    g_soundTotalLowMs = 0;

    // Convert accumulated LOW ms to a 0-100% score over the 3s window
    int pct = (int)((totalLow * 100UL) / POST_INTERVAL_MS);
    if (pct > 100) pct = 100;
    return pct;
}

// 0-4%  -> LOW | 5-29% -> MODERATE | >=30% -> HIGH
const char* classify_activity_level(int activityPct) {
    if (activityPct < 5)   return "LOW";
    else if (activityPct < 30) return "MODERATE";
    else return "HIGH";
}

// ---------------------------------------------------------------------------
// Build JSON Payload
// ---------------------------------------------------------------------------
void build_payload(char *buf, size_t len, float temp, float hum, float weight,
                   float activity, int32_t rssi, const char *ts) {
  StaticJsonDocument<512> doc;
  doc["device_id"] = DEVICE_ID;
  doc["ip"] = WiFi.localIP().toString();
  doc["seq"] = g_seq;
  doc["ts"] = ts;
  doc["fw_version"] = FW_VERSION;
  doc["activity_sensor"] = "LM393-DO-GPIO27";

  if (isnan(temp))
    doc["temperature_c"] = nullptr;
  else
    doc["temperature_c"] = serialized(String(temp, 2));

  if (isnan(hum))
    doc["humidity_pct"] = nullptr;
  else
    doc["humidity_pct"] = serialized(String(hum, 1));

  if (isnan(weight))
    doc["weight_kg"] = nullptr;
  else
    doc["weight_kg"] = serialized(String(weight, 3));

    // sound_level = 0-100 (% of 3s window where OUT pin was LOW = active sound detection)
    if (isnan(activity)) {
        doc["sound_level"]    = nullptr;
        doc["activity_level"] = "UNKNOWN";
    } else {
        int evCount = (int)roundf(activity);
        doc["sound_level"]    = evCount;
        doc["activity_level"] = classify_activity_level(evCount);
    }

  doc["wifi_rssi"] = rssi;

  serializeJson(doc, buf, len);
}

// ---------------------------------------------------------------------------
// Embedded Web Server Handlers (Direct Dashboard IP Access)
// ---------------------------------------------------------------------------
void handleGetReadings() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "*");

  char payload[320];
  build_payload(payload, sizeof(payload), g_latestTemp, g_latestHum,
                g_latestWeight, g_latestActivity, g_latestRssi, g_latestTs);

  server.send(200, "application/json", payload);
}

void handleTareScale() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "*");

  startTare();
  server.send(200, "application/json",
              "{\"status\":\"ok\",\"message\":\"Tare started\"}");
}

void handleCalibrateScale() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "*");

  if (!server.hasArg("grams")) {
    server.send(400, "application/json",
                "{\"status\":\"error\",\"message\":\"No load detected\"}");
    return;
  }

  float knownG = server.arg("grams").toFloat();
  if (hx711_calibrate(knownG)) {
    char resp[192];
    snprintf(resp, sizeof(resp),
             "{\"status\":\"ok\",\"message\":\"Calibrated with %.1f "
             "g\",\"cal_factor\":%.4f,\"tare_raw\":%ld}",
             knownG, g_calFactor, g_tareRaw);
    server.send(200, "application/json", resp);
  } else {
    server.send(400, "application/json",
                "{\"status\":\"error\",\"message\":\"No load detected\"}");
  }
}

void setupWebServer() {
  server.on("/", HTTP_GET, handleGetReadings);
  server.on("/readings", HTTP_GET, handleGetReadings);
  server.on("/data", HTTP_GET, handleGetReadings);
  server.on("/status", HTTP_GET, handleGetReadings);
  server.on("/tare", HTTP_POST, handleTareScale);
  server.on("/calibrate", HTTP_POST, handleCalibrateScale);
  server.onNotFound([]() {
    if (server.method() == HTTP_OPTIONS) {
      server.sendHeader("Access-Control-Allow-Origin", "*");
      server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
      server.sendHeader("Access-Control-Allow-Headers", "*");
      server.send(204);
    } else {
      handleGetReadings();
    }
  });
  server.begin();
  Serial.println("[HTTP Server] Listening on port 80");
}

// ---------------------------------------------------------------------------
// HTTP POST to Backend
// ---------------------------------------------------------------------------
bool http_post_backend(const char *json_body) {
  if (String(API_HOST) == "192.168.1.100" || String(API_HOST) == "") {
    return false;
  }
  HTTPClient http;
  char url[128];
  snprintf(url, sizeof(url), "http://%s:%d%s", API_HOST, API_PORT, API_PATH);

  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_API_KEY);
  http.setTimeout(4000);

  int code = http.POST((uint8_t *)json_body, strlen(json_body));
  bool ok = (code == 200 || code == 201);
  http.end();
  return ok;
}

void flush_ring_buffer() {
  while (rb_count > 0 && WiFi.status() == WL_CONNECTED) {
    const char *json = rb_peek();
    if (http_post_backend(json)) {
      rb_pop();
    } else {
      break;
    }
    esp_task_wdt_reset();
    delay(20);
  }
}

// ---------------------------------------------------------------------------
// Setup
// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  delay(500);

#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  esp_task_wdt_config_t twdt_config = {
      .timeout_ms = 30000, .idle_core_mask = 0, .trigger_panic = true};
  esp_task_wdt_reconfigure(&twdt_config);
  esp_task_wdt_add(nullptr);
#else
  esp_task_wdt_init(30, true);
  esp_task_wdt_add(nullptr);
#endif

  Serial.println("\n\n==================================================");
  Serial.println("  HONEY CHAIN — AI-IoT Beehive Sentinel");
  Serial.println(
      "  Sensor Suite: LM393 Colony Activity + DHT22 + HX711 (10kg)");
  Serial.println("==================================================");

  nvs_load_calibration();

    // Initialize 3-pin LM393 Sound Sensor OUT on GPIO 27
    pinMode(SOUND_PIN, INPUT);  // NOT INPUT_PULLUP: LM393 module has its own pull-up
    g_soundWasLow = (digitalRead(SOUND_PIN) == LOW);
    g_soundTotalLowMs = 0;
    g_soundLowStartMs = 0;

  dht.begin();
  scale.begin(HX711_DOUT_PIN, HX711_SCK_PIN);
  Serial.printf("[HX711] Loaded NVS: cal_factor=%.4f counts/g | tare_raw=%ld\n",
                g_calFactor, g_tareRaw);
#if AUTO_TARE_ON_BOOT
  startTare();
#endif

  wifi_connect();
  setupWebServer();
  ntp_sync();

  // Initial sensor read so web server has fresh data immediately
  read_dht(&g_latestTemp, &g_latestHum);
  g_latestWeight = read_weight_kg();
  g_latestActivity = (float)read_and_reset_sound_events();
  g_latestRssi = WiFi.RSSI();

  Serial.println("\n==================================================");
  Serial.println("  [HoneyChain] Setup Complete! Telemetry Active.");
  Serial.printf("  [Web Server] Ready for Dashboard at http://%s/\n",
                WiFi.localIP().toString().c_str());
  Serial.println("==================================================\n");
  Serial.println("[HX711] Tip: Send 't' to tare or 'cNNN' (e.g. c200 for "
                 "200g) in Serial Monitor to calibrate.");
  esp_task_wdt_reset();
}

// ---------------------------------------------------------------------------
// Main Loop
// ---------------------------------------------------------------------------
void loop() {
  // 1. Service direct web requests from Dashboard immediately
  server.handleClient();
  esp_task_wdt_reset();

  // 2. Continuously poll 3-pin LM393 OUT (GPIO 27) — duty-cycle time-fraction
  // measurement
  poll_sound_sensor_lm393();

  // 3. Non-blocking HX711 raw poll (~10 Hz when ready)
  hx711_poll();

  // 4. Handle newline-terminated Serial commands: "t" = tare, "cNNN" = calibrate
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.equalsIgnoreCase("t")) {
      startTare();
    } else if (cmd.length() > 1 && (cmd[0] == 'c' || cmd[0] == 'C')) {
      float knownG = cmd.substring(1).toFloat();
      hx711_calibrate(knownG);
    } else if (cmd.length() > 0) {
      Serial.printf("[Serial] Unknown command '%s'. Use 't' or 'cNNN' (e.g. "
                    "c200).\n",
                    cmd.c_str());
    }
  }

  static unsigned long lastWeightCacheMs = 0;
  static unsigned long lastSampleTime = 0;
  unsigned long now = millis();

  // Refresh cached weight every 250 ms for fresh dashboard reads
  if (now - lastWeightCacheMs >= 250) {
    lastWeightCacheMs = now;
    g_latestWeight = read_weight_kg();
  }

  if (now - lastSampleTime >= POST_INTERVAL_MS) {
    lastSampleTime = now;

    // Check Wi-Fi
    if (WiFi.status() != WL_CONNECTED) {
      wifi_connect();
    }

    // Read all sensors
    float temp, hum;
    read_dht(&temp, &hum);
    float weight = read_weight_kg();
    int soundEvents = read_and_reset_sound_events();
    const char *activityLabel = classify_activity_level(soundEvents);
    float activity = (float)soundEvents;
    int32_t rssi = WiFi.RSSI();
    int wifiQualityPct = constrain(2 * (rssi + 100), 0, 100);
    const char *pin27State =
        (digitalRead(SOUND_PIN) == LOW) ? "LOW(LED ON)" : "HIGH(Quiet)";

    char ts[32];
    if (!get_iso_timestamp(ts, sizeof(ts))) {
      snprintf(ts, sizeof(ts), "1970-01-01T00:00:00Z");
    }

    // Update cached state for WebServer
    g_latestTemp = temp;
    g_latestHum = hum;
    g_latestWeight = weight;
    g_latestActivity = activity;
    g_latestRssi = rssi;
    strlcpy(g_latestTs, ts, sizeof(g_latestTs));

    // Build JSON payload
    char payload[320];
    build_payload(payload, sizeof(payload), temp, hum, weight, activity, rssi,
                  ts);

        Serial.printf("[Telemetry] Temp=%.1f C | Hum=%.1f %% | Weight=%.3f kg | Raw=%ld | Sound=%d%% (%s) [Pin27=%s] | WiFi=%d%%\n",
                      temp, hum, weight, g_lastRaw, soundEvents, activityLabel, pin27State, wifiQualityPct);

    // Try push to backend if reachable
    if (WiFi.status() == WL_CONNECTED) {
      flush_ring_buffer();
      if (!http_post_backend(payload)) {
        rb_push(payload);
      }
    } else {
      rb_push(payload);
    }

    g_seq++;
    nvs_save_seq(g_seq);
  }

  // Yield cleanly without sleeping 1ms so brief 0.2-0.5ms voice pulses are
  // never missed
  yield();
}