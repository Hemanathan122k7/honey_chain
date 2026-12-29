#!/usr/bin/env python3
"""
HoneyChain Device Simulator — scripts/simulate_device.py
=========================================================
Simulates one or more ESP32 devices posting realistic sensor readings
to the HoneyChain backend using the same contract as the firmware.

Usage:
    python scripts/simulate_device.py --help
    python scripts/simulate_device.py --device-id esp32-sim-001 --api-key <KEY> --hive-id 1
    python scripts/simulate_device.py --devices 3 --base-id esp32-sim --api-keys k1,k2,k3

This is a TESTING TOOL ONLY. It never runs in production.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from datetime import datetime, timezone
from typing import Optional

import httpx


# ---------------------------------------------------------------------------
# Realistic sensor simulation
# ---------------------------------------------------------------------------

class HiveSimulator:
    """
    Generates time-series sensor readings that mimic real hive behaviour.
    - Temperature: diurnal cycle (cooler at night) with bee-cluster effect
    - Humidity: correlated with temperature, slight daily cycle
    - Weight: slow growth (honey accumulation) + foraging dip/return noise
    - Sound: correlated with temperature/activity; spikes on disturbance
    """

    def __init__(self, device_id: str, seed: int = 0):
        self.device_id = device_id
        self._rng = random.Random(seed)
        self._seq = 0
        self._base_weight_kg = self._rng.uniform(25.0, 35.0)  # starting hive weight
        self._honey_accumulation_rate = self._rng.uniform(0.08, 0.15)  # kg/day
        self._start_time = time.time()
        self._temp_base = self._rng.uniform(33.0, 36.0)  # bee cluster temp
        self._fail_counters: dict[str, int] = {}

    def _simulate_sensor_fail(self, sensor: str, fail_pct: float = 2.0) -> bool:
        """Simulate occasional sensor failures (returns True if failed)."""
        return self._rng.random() < (fail_pct / 100.0)

    def _diurnal_factor(self, now: datetime) -> float:
        """Returns -1..+1 representing time-of-day offset (peak at 14:00)."""
        hour = now.hour + now.minute / 60.0
        return math.cos(2 * math.pi * (hour - 14) / 24)

    def next_reading(self) -> dict:
        now = datetime.now(timezone.utc)
        elapsed_days = (time.time() - self._start_time) / 86400.0
        diurnal = self._diurnal_factor(now)

        # --- Temperature ---
        if self._simulate_sensor_fail("temp"):
            temperature_c = None
        else:
            ambient = 20.0 + 10.0 * diurnal  # 10-30°C ambient
            # Hive interior: bee cluster keeps it warm, slight ambient influence
            temperature_c = round(
                self._temp_base + 0.3 * ambient / 20.0 + self._rng.gauss(0, 0.4),
                2,
            )

        # --- Humidity ---
        if self._simulate_sensor_fail("hum"):
            humidity_pct = None
        else:
            # Hive humidity 50-80%; inverse correlated with temp
            base_hum = 65.0 - 5.0 * diurnal
            humidity_pct = round(
                max(40.0, min(90.0, base_hum + self._rng.gauss(0, 2.0))),
                1,
            )

        # --- Weight ---
        if self._simulate_sensor_fail("weight", fail_pct=1.0):
            weight_kg = None
        else:
            # Slow accumulation + foraging (bees leave at day, return at dusk)
            honey_added = self._honey_accumulation_rate * elapsed_days
            foraging_offset = -0.3 * max(0, diurnal)  # bees lighter during day
            noise = self._rng.gauss(0, 0.05)
            weight_kg = round(
                self._base_weight_kg + honey_added + foraging_offset + noise,
                3,
            )

        # --- Sound ---
        if self._simulate_sensor_fail("sound", fail_pct=0.5):
            sound_level = None
        else:
            # Higher sound during active foraging (day); quiet at night
            base_sound = 200.0 + 400.0 * max(0, diurnal)
            sound_level = round(
                max(0.0, min(4095.0, base_sound + self._rng.gauss(0, 50.0))),
                1,
            )

        # --- RSSI ---
        wifi_rssi = round(self._rng.uniform(-75.0, -40.0), 1)

        reading = {
            "device_id": self.device_id,
            "seq": self._seq,
            "ts": now.isoformat().replace("+00:00", "Z"),
            "temperature_c": temperature_c,
            "humidity_pct": humidity_pct,
            "weight_kg": weight_kg,
            "sound_level": sound_level,
            "wifi_rssi": wifi_rssi,
            "fw_version": "sim-1.0.0",
        }
        self._seq += 1
        return reading


# ---------------------------------------------------------------------------
# Posting logic
# ---------------------------------------------------------------------------

def post_reading(client: httpx.Client, url: str, api_key: str, reading: dict) -> bool:
    try:
        resp = client.post(
            url,
            json=reading,
            headers={"X-Device-Key": api_key, "Content-Type": "application/json"},
            timeout=10.0,
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            flag_note = f" [FLAGGED: {data.get('flag_reason')}]" if data.get("flagged") else ""
            print(f"  ✓ seq={reading['seq']} reading_id={data.get('reading_id')}{flag_note}")
            return True
        elif resp.status_code == 200 and resp.json().get("status") == "duplicate":
            print(f"  ⚠ seq={reading['seq']} duplicate (already ingested)")
            return True
        else:
            print(f"  ✗ seq={reading['seq']} HTTP {resp.status_code}: {resp.text[:200]}")
            return False
    except httpx.RequestError as exc:
        print(f"  ✗ seq={reading['seq']} network error: {exc}")
        return False


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="HoneyChain ESP32 device simulator (TESTING ONLY)"
    )
    parser.add_argument("--api-url", default="http://localhost:8000/api/v1/readings",
                        help="Backend ingestion endpoint URL")
    parser.add_argument("--device-id", default="esp32-sim-001",
                        help="Simulated device_id")
    parser.add_argument("--api-key", required=True,
                        help="Per-device API key (from device registration)")
    parser.add_argument("--interval", type=float, default=5.0,
                        help="Seconds between readings (default 5)")
    parser.add_argument("--count", type=int, default=0,
                        help="Number of readings to send (0 = run forever)")
    parser.add_argument("--offline-test", type=int, default=0,
                        help="Simulate N seconds offline (queue then flush)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Random seed for reproducibility")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sim = HiveSimulator(device_id=args.device_id, seed=args.seed)
    queue: list[dict] = []

    print(f"[Simulator] Device: {args.device_id}")
    print(f"[Simulator] Target: {args.api_url}")
    print(f"[Simulator] Interval: {args.interval}s")
    print(f"[Simulator] Offline test: {args.offline_test}s")
    print("-" * 60)

    offline_until = time.time() + args.offline_test if args.offline_test > 0 else 0
    n = 0

    with httpx.Client() as client:
        while args.count == 0 or n < args.count:
            reading = sim.next_reading()
            is_offline = time.time() < offline_until

            if is_offline:
                queue.append(reading)
                remaining = offline_until - time.time()
                print(f"  [offline] queued seq={reading['seq']} ({len(queue)} queued, {remaining:.0f}s remaining)")
            else:
                # Flush queue first (maintain order)
                while queue:
                    old = queue.pop(0)
                    print(f"  [flush] ", end="")
                    post_reading(client, args.api_url, args.api_key, old)

                # Send current
                post_reading(client, args.api_url, args.api_key, reading)

            n += 1
            time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Simulator] Stopped.")
        sys.exit(0)
