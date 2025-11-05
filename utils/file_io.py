#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
from pathlib import Path
from datetime import datetime
import json
import numpy as np


# name -> (label, scale)
_MEAS_META = {
    "vpp": ("V-peak-to-peak (mV)", 1_000.0),
    "ampl": ("Amplitude (mV)", 1_000.0),
    "max": ("Maximum (mV)", 1_000.0),
    "min": ("Minimum (mV)", 1_000.0),
    "mean": ("Mean/DC (mV)", 1_000.0),
    "rms": ("RMS (mV)", 1_000.0),
    "top": ("Top level (mV)", 1_000.0),
    "base": ("Base level (mV)", 1_000.0),
    "high": ("High ref (mV)", 1_000.0),
    "low": ("Low ref (mV)", 1_000.0),

    "freq": ("Frequency (Hz)", 1.0),

    "period": ("Period (ns)", 1_000_000_000.0),
    "risetime": ("Rise time (ns)", 1_000_000_000.0),
    "falltime": ("Fall time (ns)", 1_000_000_000.0),
    "pos_pw": ("Positive pulse width (ns)", 1_000_000_000.0),
    "neg_pw": ("Negative pulse width (ns)", 1_000_000_000.0),

    "pos_duty": ("Positive duty (%)", 1.0),
    "neg_duty": ("Negative duty (%)", 1.0),

    "overshoot": ("Overshoot (%)", 1.0),
    "undershoot": ("Undershoot (%)", 1.0),

    "area": ("Area (mV·s)", 1_000.0),
    "cycle_area": ("Cycle area (mV·s)", 1_000.0),

    "pkpos": ("Positive peak (mV)", 1_000.0),
    "pkneg": ("Negative peak (mV)", 1_000.0),

    "ts": ("Timestamp (s)", 1.0),
}



def save_waveform_csv(path: str, time_s, volts, meta: dict = None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["# saved_at", datetime.utcnow().isoformat() + "Z"])
        if meta:
            w.writerow(["# meta", json.dumps(meta)])
        w.writerow(["time_s", "voltage_v"])
        for t, v in zip(time_s, volts):
            w.writerow([f"{t:.9e}", f"{v:.9e}"])


def save_chunked_session(folder: str, chunks):
    base = Path(folder)
    base.mkdir(parents=True, exist_ok=True)
    for i, (t, v) in enumerate(chunks):
        save_waveform_csv(str(base / f"chunk_{i:04d}.csv"), t, v)


def save_numpy(path: str, time_s, volts):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, time_s=time_s, volts=volts)


def save_measurements_csv(path: str, rows: list):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        with path.open("w", newline="") as f:
            f.write("ts [s]\n")
        return

    fieldnames = sorted(rows[0].keys())

    # build header
    header = []
    for name in fieldnames:
        meta = _MEAS_META.get(name)
        if meta:
            label, _ = meta
            header.append(f"{name} [{label}]")
        else:
            header.append(name)

    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            out = []
            for name in fieldnames:
                val = r.get(name, "")
                meta = _MEAS_META.get(name)
                if isinstance(val, (int, float)) and meta:
                    _, scale = meta
                    val = val * scale
                out.append(val)
            w.writerow(out)

