# HoneyChain ESP32 Firmware Guide — LM393 Bee Colony Activity & Direct IP Connect

This firmware runs on the **ESP32** microcontroller, gathering telemetry from sensors inside the beehive and serving live readings to the HoneyChain platform.

---

## 1. Hardware Sensor Wiring & Pinout

| Sensor Component | Module Pin | ESP32 GPIO | Notes |
|---|---|---|---|
| **LM393 Colony Activity Sensor** | **VCC** | **3.3V** (or 5V) | Power supply |
| | **GND** | **GND** | Ground |
| | **AO** (Analog Out) | **GPIO 34** | **Strictly ADC1_CH6**. ADC2 cannot be used when Wi-Fi is active. |
| | **DO** (Digital Out) | *(Unconnected or GPIO 35)* | Optional threshold interrupt. |
| **DHT22 Climate Sensor** | **VCC** | **3.3V** | Power supply |
| | **GND** | **GND** | Ground |
| | **DATA** | **GPIO 15** | Pull-up with 4.7kΩ–10kΩ resistor if module lacks one. |
| **HX711 Load Cell (Weight)** | **VCC** | **5V** (or 3.3V) | Excitation power |
| | **GND** | **GND** | Ground |
| | **DT / DOUT** | **GPIO 4** | Digital data out |
| | **SCK** | **GPIO 5** | Serial clock |

> ⚠️ **Important on LM393 Sensitivity**:
> The LM393 module features a blue trimmer potentiometer. Rotate it clockwise or counter-clockwise so that normal ambient room noise leaves the DO LED just off, while bee buzzing, fanning vibration, or tap vibrations immediately trigger activity swings on the AO pin.

---

## 2. Colony Activity Sensor Logic (`read_colony_activity_lm393`)

The LM393 module is dedicated to measuring **Bee Colony Activity**:
- **Sampling Window**: High-speed continuous sampling over 200 ms (~10 kHz).
- **Peak-to-Peak Fluctuation**: Captures the dynamic physical swing produced by bee wings, fanning, and cluster movement.
- **Root-Mean-Square (RMS) / Variance**: Quantifies acoustic and mechanical energy around the baseline DC voltage.
- **Composite Activity Index**: Combines swing and variance into a single normalized index transmitted in the telemetry packet.

---

## 3. How to Connect to Your Local Website

### Step 1: Configure Wi-Fi Credentials
Set your Wi-Fi credentials in `config.h`:
```cpp
#define WIFI_SSID       "YOUR_WIFI_SSID"
#define WIFI_PASSWORD   "YOUR_WIFI_PASSWORD"
```

### Step 2: Flash Firmware via Arduino IDE
1. Select Board: **ESP32 Dev Module**.
2. Libraries required:
   - `ArduinoJson` (v6.x)
   - `DHT sensor library` by Adafruit
   - `HX711` by Rob Tillaart or bogde
3. Upload to your ESP32.

### Step 3: Get the ESP32 Local IP
Open the **Serial Monitor** at **115200 baud**.
Upon connecting to your Wi-Fi, the ESP32 prints:
```text
==================================================
 [WiFi] Connected! IP Address: 192.168.1.145
 [HoneyChain] Direct Dashboard IP: 192.168.1.145
==================================================
```

### Step 4: Paste IP into the Website Dashboard
1. Open the website: **http://localhost:5173**
2. On the **Dashboard**, look at the top-left card: **"ESP32 Direct IP Connect"**.
3. Paste your ESP32 IP (e.g. `192.168.1.145`) into the input box.
4. Click **Connect** (or toggle **Auto-Sync** on).
5. The dashboard communicates directly with your ESP32, displaying:
   - **Cluster Temperature** (°C)
   - **Relative Humidity** (%)
   - **Total Hive Weight** (kg)
   - **Colony Activity Level** (Index from LM393)
   - **Telemetry Device**: Displays **ONLINE** with real-time ping latency.
