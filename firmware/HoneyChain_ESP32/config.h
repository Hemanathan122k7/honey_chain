// =============================================================================
// HoneyChain ESP32 Firmware — config.h
// Configured for LM393 Bee Colony Activity Sensor & Embedded HTTP Server
// =============================================================================
#pragma once

// --- Network ---
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// --- Embedded Web Server (for Direct Dashboard IP Connect) ---
#define ENABLE_WEB_SERVER true
#define WEB_SERVER_PORT 80 // HTTP server listening on ESP32 IP

// --- Backend Destination (if direct push to server is also enabled) ---
#define API_HOST "192.168.1.100" // Your computer/server IP
#define API_PORT 8000
#define API_PATH "/api/v1/readings"
#define USE_HTTPS false

// --- Device Identity ---
#define DEVICE_ID "esp32-hive-001"
#define DEVICE_API_KEY "YOUR_DEVICE_API_KEY"
#define FW_VERSION "1.5.0-lm393-dutycycle"

// --- Sampling Intervals ---
#define POST_INTERVAL_MS 3000    // Telemetry update rate: 3 seconds
#define DHT_MIN_INTERVAL_MS 2200 // DHT22 minimum read interval
#define ACTIVITY_SAMPLE_MS 200   // LM393 colony activity sampling window (ms)
#define WEIGHT_SAMPLES 10        // HX711 median filter sample count

// --- HX711 10 kg Load Cell Configuration ---
#define HX711_DOUT_PIN           4
#define HX711_SCK_PIN            5
#define MAX_LOAD_CELL_KG         10.0f    // Rated capacity: 10 kg load cell
#define DEFAULT_CAL_FACTOR       420.0f   // Signed ADC counts per gram (calibrated via 'cNNN' or /calibrate)
#define ZERO_DEADBAND_G          2.0f     // Zero deadband in grams to suppress resting jitter
#define TARE_SAMPLES             10       // Number of raw samples averaged during non-blocking tare
#define AUTO_TARE_ON_BOOT        true     // Automatically starts non-blocking tare on boot (assumes empty platform)

// --- DHT22 Temperature & Humidity ---
#define DHT_PIN 15
#define DHT_TYPE DHT22

// --- LM393 Digital Sound & Bee Colony Activity Sensor (3-pin: VCC, GND, OUT)
// --- Wiring:
//   LM393 VCC -> 3.3V (preferred for clean power) or 5V
//   LM393 GND -> GND
//   LM393 OUT -> GPIO 27 (goes LOW when sound above threshold is detected)
// Logic: Duty-cycle time-fraction — measures % of 3s window where OUT is LOW
//   <5%  -> LOW (quiet hive)  |  5-29% -> MODERATE  |  >=30% -> HIGH (active
//   colony)
// Note: No debounce needed — raw LOW duration accumulation gives natural
// smoothing.
//       Adjust trimmer pot so LED is OFF in quiet room and blinks when you
//       speak/clap.
#define SOUND_PIN 27 // Digital OUT pin from 3-pin LM393 sensor
// SOUND_DEBOUNCE_MS removed — duty-cycle approach needs no debounce

// --- Ring buffer for offline queueing (optimized size to fit in ESP32 DRAM)
// ---
#define RING_BUFFER_SIZE                                                       \
  25 // 25 × 3 s backlog (fits comfortably in internal DRAM)

// --- NTP Time Sync ---
#define NTP_SERVER "pool.ntp.org"
#define NTP_GMT_OFFSET_S 0
#define NTP_DAYLIGHT_S 0

// --- Watchdog ---
#define WDT_TIMEOUT_S 30
