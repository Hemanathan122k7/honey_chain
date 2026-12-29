# HONEY CHAIN 🍯
### Production-Grade AI-IoT Beehive Monitoring & Honey Harvest Prediction Platform

---

## 🌐 Localhost Access

Both backend and frontend are running live:

- **Frontend Web Dashboard**: [http://localhost:5173](http://localhost:5173)
- **FastAPI REST & WebSocket Backend**: [http://localhost:8000](http://localhost:8000)
- **Swagger / OpenAPI Documentation**: [http://localhost:8000/api/docs](http://localhost:8000/api/docs)
- **Interactive ReDoc**: [http://localhost:8000/api/redoc](http://localhost:8000/api/redoc)

### Default Local Accounts (Pre-seeded)

| Role | Email | Password |
|---|---|---|
| **Beekeeper** | `beekeeper@honeychain.com` | `Bees1234!` |
| **Admin** | `admin@honeychain.com` | `Admin1234!` |

*(Automatic login is enabled on initial load for a frictionless local developer experience).*

---

## 📱 The 8 Frontend Modules

1. **Dashboard**: Live sensor telemetry cards (Temperature, Humidity, Load Cell Weight, Acoustic RMS), device online/delayed/offline sentinel, last communication age, and 6-hour weight variation chart.
2. **Live Hive Monitoring**: 2×2 real-time time-series streams (5s interval), 1-hour weight delta rate indicators, and acoustic alert sentinels.
3. **AI Yield Prediction**:
   - Transparent formula: $\text{Net Honey} = \text{Total Weight} - \text{Tare} - \text{Bee Mass Baseline}$.
   - **Tiered logic**: Displays clearly labeled **Preliminary Estimate** when data volume is $< 14$ days or without harvest records, and switches to **Trained ML Model** (Ridge / Random Forest / Gradient Boosting with time-series CV) once calibrated.
   - Harvest readiness progress gauge, target yield tracking, confidence scoring with explanation, and harvest date estimation.
4. **Hive Health Sentinel**: Rule-based explainable alert feed (swarming, sudden weight loss $> X\%$, abrupt temperature change, abnormal acoustic baseline) with hysteresis, cooldown, and acknowledge/resolve actions.
5. **Historical Data & Analytics**: Date-range filtering (1h, 6h, 24h, 7d, 30d). Automatically queries 1-minute and 1-hour rollups for $> 24\text{h}$ ranges. Direct CSV report download.
6. **Harvest Records**: Ground-truth logbook for actual extractions (quantity, date, tare notes, before/after mass) that recalibrates the yield models.
7. **Device Management**: Fleet registry for ESP32 nodes, one-time per-device API key generation and rotation, transmission metrics, and load cell tare guidance.
8. **Settings**: Per-hive tare weights, biological baseline bee mass, temperature & weight units ($^\circ\text{C}/^\circ\text{F}$, $\text{kg}/\text{lb}$), and threshold tuning.

---

## 🛠️ Tech Stack

- **Frontend**: React 18, TypeScript, Tailwind CSS, Recharts, Lucide Icons, Vite
- **Backend**: Python FastAPI, SQLAlchemy 2.0 (Async), Pydantic v2, APScheduler, WebSockets
- **ML / AI**: Scikit-Learn (Ridge, Random Forest, Gradient Boosting), NumPy, Pandas
- **Database**: SQLite / PostgreSQL with automated rollups (1-min and 1-hour intervals)
- **IoT Firmware**: ESP32 (Arduino C++), FreeRTOS Watchdog, HX711, DHT22, KY-037 on ADC1

---

## 🐝 Hardware Wiring & ESP32 Pinout

| Sensor | ESP32 Pin | Function | Notes |
|---|---|---|---|
| **HX711 DOUT** | `GPIO 4` | Load cell data | High-precision weight telemetry |
| **HX711 SCK** | `GPIO 5` | Load cell clock | 10-sample median filter in firmware |
| **DHT22 DATA** | `GPIO 15` | Temp & Humidity | 2.2s minimum read interval |
| **KY-037 Analog** | `GPIO 34` | Acoustic mic | **Must be ADC1 (GPIO 32–39)**; ADC2 disabled during Wi-Fi |
| **VCC** | `3.3V / 5V` | Sensor power | Common ground required |
