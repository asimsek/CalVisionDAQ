#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
from datetime import datetime
from pathlib import Path

from utils.scope_connection import list_instruments
from utils.scope_acquisition import ScopeAcquisition
from utils.file_io import save_waveform_csv, save_chunked_session
from siteConfig import ACQ_MODE as CFG_MODE


def main():
    parser = argparse.ArgumentParser("Tektronix DAQ")
    parser.add_argument("--list", action="store_true", help="List VISA instruments.")
    parser.add_argument("--once", action="store_true", help="Acquire 1 waveform.")
    parser.add_argument("--duration", type=float, default=0.0, help="Acquire for N seconds.")
    parser.add_argument("--unlimited", action="store_true", help="Acquire until Ctrl+C.")
    parser.add_argument("--channel", type=str, default=None, help="Channel, e.g. CH1.")
    parser.add_argument("--outdir", type=str, default="data_out", help="Output folder.")
    args = parser.parse_args()

    if args.list:
        print("Instruments:", list_instruments())
        return

    acq = ScopeAcquisition()
    acq.apply_all_settings()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    mode = CFG_MODE

    if args.once:
        t, v, meta = acq.read_once(channel=args.channel)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_waveform_csv(str(outdir / f"waveform_{ts}.csv"), t, v, meta=meta)
        print("Saved 1 waveform.")
        return

    if args.duration > 0.0:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if mode == "measurement":
            rows = acq.acquire_measurements_for(duration_s=args.duration)
            from utils.file_io import save_measurements_csv
            out_csv = outdir / f"measurements_{ts}.csv"
            save_measurements_csv(str(out_csv), rows)
            print(f"Run finished. Total triggered events: {len(rows)}")
        else:
            chunks = acq.acquire_for(duration_s=args.duration, channel=args.channel)
            session_dir = outdir / f"session_{ts}"
            save_chunked_session(str(session_dir), chunks)
            print(f"Run finished. Total chunks: {len(chunks)}")
        return

    if args.unlimited:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_dir = outdir / f"session_unlimited_{ts}"
        session_dir.mkdir(parents=True, exist_ok=True)
        counter = {"i": 0}

        def cb(time_s, volts, meta):
            i = counter["i"]
            fname = session_dir / f"chunk_{i:05d}.csv"
            save_waveform_csv(str(fname), time_s, volts, meta=meta)
            counter["i"] += 1
            print(f"saved chunk {i}")

        acq.acquire_until_stop(channel=args.channel, callback=cb)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
