#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from typing import Tuple, List, Dict, Callable
import time
import numpy as np

import siteConfig
from .scope_connection import ScopeSession


class ScopeAcquisition:
    def __init__(self, resource: str = None):
        self.session = ScopeSession(resource=resource)
        self.scale_cache: Dict[str, Dict[str, float]] = {}
        self.chunk_points = siteConfig.ACQUISITION["data_stop"]
        self.acq_counter_base = 0

    # ------------------------------------------------------
    # setup
    # ------------------------------------------------------
    def _apply_channel_settings(self, scope):
        for ch_name, ch_conf in siteConfig.CHANNELS.items():
            if not ch_conf.get("enable", False):
                continue
            if "scale" in ch_conf:
                scope.write(f"{ch_name}:SCALE {ch_conf['scale']}")
            if "position" in ch_conf:
                scope.write(f"{ch_name}:POSITION {ch_conf['position']}")
            if "bandwidth" in ch_conf:
                scope.write(f"{ch_name}:BANDWIDTH {ch_conf['bandwidth']}")
            if "termination" in ch_conf:
                scope.write(f"{ch_name}:TERMINATION {ch_conf['termination']}")
            if "coupling" in ch_conf:
                scope.write(f"{ch_name}:COUPLING {ch_conf['coupling']}")

    def _apply_horizontal_settings(self, scope):
        horiz = siteConfig.ACQUISITION
        if horiz.get("horizontal_mode"):
            scope.write(f"HORizontal:MODE {horiz['horizontal_mode']}")
        if horiz.get("horizontal_scale"):
            scope.write(f"HORizontal:MAIN:SCALE {horiz['horizontal_scale']}")

    def _apply_edge_trigger(self, scope):
        trig = siteConfig.TRIGGER
        scope.write("TRIGger:A:TYPE EDGE")
        scope.write(f"TRIGger:A:MODE {trig.get('mode', 'NORMal')}")
        scope.write(f"TRIGger:A:EDGE:SOURCE {trig.get('source', 'CH1')}")
        scope.write(f"TRIGger:A:EDGE:SLOPE {trig.get('slope', 'FALL')}")
        scope.write(f"TRIGger:A:EDGE:COUPLING {trig.get('coupling', 'DC')}")

        # allow mV in config
        level_v = trig.get("level", None)
        level_mv = trig.get("level_mv", None)
        if level_mv is not None:
            level_v = float(level_mv) / 1000.0

        if level_v is not None:
            src = trig.get("source", "CH1")
            scope.write(f"TRIGger:A:LEVel:{src} {level_v}")

        holdoff_s = trig.get("holdoff", None)
        holdoff_us = trig.get("holdoff_us", None)
        if holdoff_us is not None:
            holdoff_s = float(holdoff_us) * 1e-6
        if holdoff_s is None:
            holdoff_s = 0.0
        scope.write(f"TRIGger:A:HOLDoff:TIME {holdoff_s}")

    def _apply_logic_trigger(self, scope):
        co = siteConfig.COINCIDENCE
        scope.write("TRIGger:A:TYPE LOGIc")
        scope.write(f"TRIGger:A:MODE {co.get('mode', 'NORMal')}")
        scope.write(f"TRIGger:A:LOGIc:FUNC {co.get('function', 'AND')}")
        for i, src in enumerate(co.get("sources", []), start=1):
            scope.write(f"TRIGger:A:LOGIc:INPut{i}:SOURCE {src}")
            lvl_v = co.get("level_volts", None)
            lvl_mv = co.get("level_mv", None)
            if lvl_mv is not None:
                lvl_v = float(lvl_mv) / 1000.0
            if lvl_v is not None:
                scope.write(f"TRIGger:A:LOGIc:INPut{i}:LEVEL {lvl_v}")

    def _apply_trigger_settings(self, scope):
        if siteConfig.COINCIDENCE.get("enable", False):
            self._apply_logic_trigger(scope)
        elif siteConfig.TRIGGER.get("enable", True):
            self._apply_edge_trigger(scope)
        else:
            scope.write("TRIGger:A:MODE AUTO")

    def apply_all_settings(self):
        with self.session.session() as scope:
            self._apply_channel_settings(scope)
            self._apply_horizontal_settings(scope)
            self._apply_trigger_settings(scope)

            # Clear acquisition stats on the scope
            try:
                scope.write("CLEAR")
            except Exception:
                try:
                    scope.write("*CLS")
                except Exception:
                    pass

            self.acq_counter_base = self._read_acq_count(scope)
            current = self._read_back_settings(scope)
            self._pretty_print_settings(current)
            #print(f"(scope acq count baseline = {self.acq_counter_base})")

    def _read_acq_count(self, scope) -> int:
        try:
            val = scope.query("ACQuire:NUMACq?").strip()
            return int(float(val))
        except Exception:
            return 0


    def _read_back_settings(self, scope):
        out = {
            "channels": {},
            "horizontal": {},
            "trigger": {},
        }

        # channels we have in config
        for ch_name in siteConfig.CHANNELS.keys():
            ch = {}
            try:
                ch["scale"] = scope.query(f"{ch_name}:SCALE?").strip()
            except Exception:
                pass
            try:
                ch["position"] = scope.query(f"{ch_name}:POSITION?").strip()
            except Exception:
                pass
            try:
                ch["bandwidth"] = scope.query(f"{ch_name}:BANDWIDTH?").strip()
            except Exception:
                pass
            try:
                ch["termination"] = scope.query(f"{ch_name}:TERMINATION?").strip()
            except Exception:
                pass
            try:
                ch["coupling"] = scope.query(f"{ch_name}:COUPLING?").strip()
            except Exception:
                pass

            out["channels"][ch_name] = ch

        # horizontal
        try:
            out["horizontal"]["mode"] = scope.query("HORizontal:MODE?").strip()
        except Exception:
            pass
        try:
            out["horizontal"]["scale"] = scope.query("HORizontal:MAIN:SCALE?").strip()
        except Exception:
            pass

        # trigger (A)
        trig = {}
        try:
            trig["type"] = scope.query("TRIGger:A:TYPE?").strip()
        except Exception:
            pass
        try:
            trig["mode"] = scope.query("TRIGger:A:MODE?").strip()
        except Exception:
            pass
        try:
            trig["source"] = scope.query("TRIGger:A:EDGE:SOURCE?").strip()
        except Exception:
            pass
        try:
            trig["slope"] = scope.query("TRIGger:A:EDGE:SLOPE?").strip()
        except Exception:
            pass
        try:
            trig["coupling"] = scope.query("TRIGger:A:EDGE:COUPLING?").strip()
        except Exception:
            pass
        try:
            src = siteConfig.TRIGGER.get("source", "CH1")
            trig["level_v"] = scope.query(f"TRIGger:A:LEVel:{src}?").strip()
        except Exception:
            pass
        try:
            trig["holdoff_s"] = scope.query("TRIGger:A:HOLDoff:TIME?").strip()
        except Exception:
            pass

        out["trigger"] = trig

        return out

    def _pretty_print_settings(self, settings: dict):
        def fmt_vdiv(vstr: str) -> str:
            try:
                v = float(vstr)
            except Exception:
                return vstr
            if v < 1.0:
                return f"{v*1000:.1f} mV/div"
            return f"{v:.3f} V/div"

        def fmt_sdiv(sstr: str) -> str:
            try:
                s = float(sstr)
            except Exception:
                return sstr
            if s < 1e-6:
                return f"{s*1e9:.1f} ns/div"
            if s < 1e-3:
                return f"{s*1e6:.1f} µs/div"
            if s < 1.0:
                return f"{s*1e3:.1f} ms/div"
            return f"{s:.3f} s/div"

        def fmt_ohm(ostr: str) -> str:
            try:
                o = float(ostr)
            except Exception:
                return ostr
            if abs(o - 50.0) < 1e-3:
                return "50 Ω"
            if abs(o - 1e6) < 1e3:
                return "1 MΩ"
            return f"{o:.0f} Ω"

        def fmt_bw(bstr: str) -> str:
            try:
                b = float(bstr)
            except Exception:
                return bstr
            if b >= 1e9:
                return f"{b/1e9:.3g} GHz"
            if b >= 1e6:
                return f"{b/1e6:.3g} MHz"
            return f"{b:.0f} Hz"

        def fmt_pos(pstr: str) -> str:
            try:
                p = float(pstr)
            except Exception:
                return pstr
            return f"{p:.2f} div"

        def fmt_trigger_level(tstr: str) -> str:
            # scope may return "0.0E+0;0.0E+0;0.0E+0;0.0E+0"
            parts = [p.strip() for p in tstr.split(";")]
            out_parts = []
            for p in parts:
                try:
                    v = float(p)
                except Exception:
                    out_parts.append(p)
                    continue
                out_parts.append(f"{v*1000:.1f} mV")
            return "; ".join(out_parts)

        print("=== Scope settings (readback) ===")
        # channels
        for ch_name, ch_vals in settings.get("channels", {}).items():
            print(f"[{ch_name}]")
            for k, v in ch_vals.items():
                if k == "scale":
                    v = fmt_vdiv(v)
                elif k == "termination":
                    v = fmt_ohm(v)
                elif k == "bandwidth":
                    v = fmt_bw(v)
                elif k == "position":
                    v = fmt_pos(v)
                print(f"  {k:12s}: {v}")
        # horizontal
        horiz = settings.get("horizontal", {})
        print("[HORIZONTAL]")
        for k, v in horiz.items():
            if k == "scale":
                v = fmt_sdiv(v)
            print(f"  {k:12s}: {v}")
        # trigger
        trig = settings.get("trigger", {})
        print("[TRIGGER A]")
        for k, v in trig.items():
            if k == "level_v":
                v = fmt_trigger_level(v)
            elif k == "holdoff_s":
                # holdoff is in seconds, make it nicer too
                v = fmt_sdiv(v)
            print(f"  {k:12s}: {v}")
        print("=== end ===")


    # ------------------------------------------------------
    # acquisition helpers
    # ------------------------------------------------------

    def _read_measurements(self, scope):
        results = {}
        meas_list = getattr(siteConfig, "MEASUREMENTS", [])
        for i, m in enumerate(meas_list, start=1):
            name = m.get("name", f"meas{i}")
            src = m.get("source", "CH1")
            mtype = m.get("type", "MEAN")
            try:
                scope.write(f"MEASUrement:IMMed:SOURce {src}")
                scope.write(f"MEASUrement:IMMed:TYPe {mtype}")
                val_str = scope.query("MEASUrement:IMMed:VALue?").strip()
                val = float(val_str)
            except Exception:
                val = float("nan")
            results[name] = val
        return results

    def _prepare_data_source(self, scope, channel: str):
        scope.write(f"DATa:SOUrce {channel}")
        scope.write(f"DATa:ENCdg {siteConfig.ACQUISITION['encoding']}")
        scope.write(f"DATa:STARt {siteConfig.ACQUISITION['data_start']}")
        scope.write(f"DATa:STOP {self.chunk_points}")

    def _read_scaling(self, scope) -> Dict[str, float]:
        try:
            ymult = float(scope.query("WFMPRE:YMULT?"))
            yoff = float(scope.query("WFMPRE:YOFF?"))
            yzero = float(scope.query("WFMPRE:YZERO?"))
            xincr = float(scope.query("WFMPRE:XINCR?"))
            return {"YMULT": ymult, "YOFF": yoff, "YZERO": yzero, "XINCR": xincr}
        except Exception:
            blob = scope.query("WFMOUTPRE?").strip()
            fields = {}
            for part in blob.split(";"):
                part = part.strip()
                if not part:
                    continue

                if " " in part:
                    key, val = part.split(" ", 1)
                elif ":" in part:
                    key, val = part.split(":", 1)
                else:
                    continue
                key = key.replace(":", "").upper()
                fields[key] = val.strip()

            ymult = float(fields["YMULT"])
            yoff = float(fields.get("YOFF", "0"))
            yzero = float(fields.get("YZERO", "0"))
            xincr = float(fields["XINCR"])
            return {"YMULT": ymult, "YOFF": yoff, "YZERO": yzero, "XINCR": xincr}

    def _convert_raw(self, raw: str, scale: Dict[str, float]):
        vals = raw.strip().split(",")
        arr = np.array([float(x) for x in vals], dtype=float)
        volts = (arr - scale["YOFF"]) * scale["YMULT"] + scale["YZERO"]
        time_axis = np.arange(len(arr)) * scale["XINCR"]
        return time_axis, volts

    # ------------------------------------------------------
    # public
    # ------------------------------------------------------
    def read_once(self, channel: str = None):
        ch = channel or "CH1"
        with self.session.session() as scope:
            self._prepare_data_source(scope, ch)

            if ch not in self.scale_cache:
                self.scale_cache[ch] = self._read_scaling(scope)

            raw = scope.query("CURVe?")
            t, v = self._convert_raw(raw, self.scale_cache[ch])

            return t, v, self.scale_cache[ch]


    def acquire_for(self, duration_s: float, channel: str = None):
        ch = channel or "CH1"
        sleep_s = siteConfig.ACQUISITION["sleep"]
        chunks = []
        start = time.time()
        with self.session.session() as scope:
            self._prepare_data_source(scope, ch)

            if ch not in self.scale_cache:
                self.scale_cache[ch] = self._read_scaling(scope)

        with self.session.session() as scope:
            self._prepare_data_source(scope, ch)

            if ch not in self.scale_cache:
                self.scale_cache[ch] = self._read_scaling(scope)

            last_state = ""  # remember previous trigger state
            while (time.time() - start) < duration_s:
                trig_state = scope.query("TRIGger:STATE?").strip().upper()
                if trig_state == "TRIGGER" and last_state != "TRIGGER":
                    raw = scope.query("CURVe?")
                    t, v = self._convert_raw(raw, self.scale_cache[ch])
                    chunks.append((t, v))

                last_state = trig_state
                time.sleep(sleep_s)

        with self.session.session() as scope:
            cur = self._read_acq_count(scope)
            rel = cur - self.acq_counter_base
            #print(f"Oscilloscope nAcquisition: {rel}")

        return chunks

    def acquire_measurements_for(self, duration_s: float):
        sleep_s = siteConfig.ACQUISITION["sleep"]
        rows = []
        start = time.time()
        with self.session.session() as scope:
            last_state = ""
            while (time.time() - start) < duration_s:
                trig_state = scope.query("TRIGger:STATE?").strip().upper()
                if trig_state == "TRIGGER" and last_state != "TRIGGER":
                    meas_vals = self._read_measurements(scope)
                    meas_vals["ts"] = time.time()
                    rows.append(meas_vals)
                last_state = trig_state
                time.sleep(sleep_s)

        # show how many acquisitions the scope thinks happened
        with self.session.session() as scope:
            cur = self._read_acq_count(scope)
            rel = cur - self.acq_counter_base
            #print(f"Oscilloscope nAcquisition: {rel}")

        return rows

    def acquire_until_stop(self,
                           channel: str = None,
                           callback: Callable = None):
        ch = channel or "CH1"
        sleep_s = siteConfig.ACQUISITION["sleep"]
        with self.session.session() as scope:
            self._prepare_data_source(scope, ch)

            if ch not in self.scale_cache:
                self.scale_cache[ch] = self._read_scaling(scope)

            print("Starting unlimited acquisition (Ctrl+C to stop)...")
            last_state = ""
            try:
                while True:
                    trig_state = scope.query("TRIGger:STATE?").strip().upper()
                    if trig_state == "TRIGGER" and last_state != "TRIGGER":
                        raw = scope.query("CURVe?")
                        t, v = self._convert_raw(raw, self.scale_cache[ch])
                        if callback:
                            meta = {"scale": self.scale_cache[ch]}
                            callback(t, v, meta)
                    last_state = trig_state
                    time.sleep(sleep_s)

            except KeyboardInterrupt:
                print("Stopped by user.")
