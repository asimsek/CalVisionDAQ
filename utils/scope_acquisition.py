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
        self.total_acq_since_init = 0
        self._cleared_once = False

    # ------------------------------------------------------
    # setup
    # ------------------------------------------------------
    def _apply_channel_settings(self, scope):
        co = getattr(siteConfig, "COINCIDENCE", {})
        do_align = co.get("enable", False) and co.get("clock_source", None) is not None
        ref_ch = co.get("clock_source", "CH1")
        ref_pos = None

        if do_align:
            ref_conf = siteConfig.CHANNELS.get(ref_ch, {})
            ref_pos = ref_conf.get("position", None)

        for ch_name, ch_conf in siteConfig.CHANNELS.items():
            if not ch_conf.get("enable", False):
                continue
            if "scale" in ch_conf:
                scope.write(f"{ch_name}:SCALE {ch_conf['scale']}")
            if do_align and ref_pos is not None:
                scope.write(f"{ch_name}:POSITION {ref_pos}")
            elif "position" in ch_conf:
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

        # map sources, no per-channel levels
        for src in co.get("sources", []):
            try:
                scope.write(f"TRIGger:A:LOGIc:INPut:{src} X")
            except Exception:
                pass

        clk = co.get("clock_source", None)
        if clk:
            # this is the one we saw working on your scope
            scope.write(f"TRIGger:A:LOGIc:INPut:CLOCk:SOURce {clk}")

            # clock edge / polarity
            slope = str(co.get("slope", "FALL")).upper()
            pol = "NEGative" if slope == "FALL" else "POSitive"
            for cmd in (
                f"TRIGger:A:LOGIc:INPut:CLOCk:EDGE {slope}",
                f"TRIGger:A:LOGIc:INPut:CLOCk:POLarity {pol}",
                f"TRIGger:A:LOGIc:POLarity {pol}",
            ):
                try:
                    scope.write(cmd)
                except Exception:
                    pass

            # clock threshold
            clk_mv = co.get("clock_threshold", None)
            if clk_mv is not None:
                clk_v = float(clk_mv) / 1000.0
                # fire all plausible Tek spellings
                for cmd in (
                    f"TRIGger:A:LEVel:{clk} {clk_v}",
                ):
                    try:
                        scope.write(cmd)
                    except Exception:
                        pass

        # holdoff
        holdoff_s = co.get("holdoff", None)
        holdoff_us = co.get("holdoff_us", None)
        if holdoff_us is not None:
            holdoff_s = float(holdoff_us) * 1e-6
        if holdoff_s is None:
            holdoff_s = 0.0
        scope.write(f"TRIGger:A:HOLDoff:TIME {holdoff_s}")

    def _apply_trigger_settings(self, scope):
        if siteConfig.COINCIDENCE.get("enable", False):
            self._apply_logic_trigger(scope)
        elif siteConfig.TRIGGER.get("enable", True):
            self._apply_edge_trigger(scope)
        else:
            scope.write("TRIGger:A:MODE AUTO")

    def apply_all_settings(self):
        with self.session.session() as scope:
            try:
                scope.write("ACQuire:STATE STOP")
            except Exception:
                pass

            self._apply_channel_settings(scope)
            self._apply_horizontal_settings(scope)
            self._apply_trigger_settings(scope)

            # turn off search tab if it pops up
            try:
                scope.write("SEARCH:STATE OFF")
            except Exception:
                pass

            # clear only once
            if not self._cleared_once:
                try:
                    scope.write("*CLS")
                except Exception:
                    pass
                self._cleared_once = True

            # --- NEW: conditionally read back ---
            do_readback = getattr(siteConfig, "READBACK", {}).get("enable", True)
            if do_readback:
                self.acq_counter_base = self._read_acq_count(scope)
                current = self._read_back_settings(scope)
                self._pretty_print_settings(current)

            try:
                scope.write("ACQuire:STATE RUN")
            except Exception:
                pass

    def _read_acq_count(self, scope) -> int:
        try:
            val = scope.query("ACQuire:NUMACq?").strip()
            return int(float(val))
        except Exception:
            return 0


    def _read_back_settings(self, scope):
        out = {"channels": {}, "horizontal": {}, "trigger": {}}
        for ch_name, ch_conf in siteConfig.CHANNELS.items():
            ch = {}
            if not ch_conf.get("enable", False):
                out["channels"][ch_name] = ch
                continue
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
        try:
            out["horizontal"]["mode"] = scope.query("HORizontal:MODE?").strip()
        except Exception:
            pass
        try:
            out["horizontal"]["scale"] = scope.query("HORizontal:MAIN:SCALE?").strip()
        except Exception:
            pass
        trig = {}
        try:
            trig["type"] = scope.query("TRIGger:A:TYPE?").strip()
        except Exception:
            pass
        try:
            trig["mode"] = scope.query("TRIGger:A:MODE?").strip()
        except Exception:
            pass
        if siteConfig.COINCIDENCE.get("enable", False):
            trig["logic_func"] = siteConfig.COINCIDENCE.get("function", "AND")

            # source
            clk_src = ""
            for q in (
                "TRIGger:A:LOGIc:INPut:CLOCk:SOURce?",
                "TRIGger:A:LOGIc:CLOCk:SOURce?",
            ):
                try:
                    clk_src = scope.query(q).strip()
                    if clk_src:
                        break
                except Exception:
                    continue
            if clk_src:
                trig["clock_source"] = clk_src

            for q in (
                "TRIGger:A:LOGIc:INPut:CLOCk:EDGE?",
                "TRIGger:A:LOGIc:INPut:CLOCk:POLarity?",
                "TRIGger:A:LOGIc:POLarity?",
            ):
                try:
                    val = scope.query(q).strip()
                    if val:
                        trig["clock_edge"] = val
                        break
                except Exception:
                    continue

            thr_val = ""
            for q in (
                # try level first
                "TRIGger:A:LOGIc:INPut:CLOCk:LEVel?",
                "TRIGger:A:LOGIc:CLOCk:LEVel?",
                # then the older threshold-style forms
                "TRIGger:A:LOGIc:INPut:CLOCk:THReshold?",
                "TRIGger:A:LOGIc:THReshold?",
                f"TRIGger:A:LOGIc:THReshold:{clk_src}?" if clk_src else "",
                f"TRIGger:A:LOGIc:INPut:{clk_src}:THReshold?" if clk_src else "",
            ):
                if not q:
                    continue
                try:
                    v = scope.query(q).strip()
                    if v:
                        thr_val = v
                        break
                except Exception:
                    continue
            if thr_val:
                trig["clock_level_v"] = thr_val
        else:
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
                v = fmt_sdiv(v)
            elif k == "clock_level_v":
                try:
                    f = float(v)
                    v = f"{f*1000:.1f} mV"
                except Exception:
                    pass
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

        self.total_acq_since_init += len(chunks)
        print(f"Oscilloscope nAcquisition (since init): {self.total_acq_since_init}")

        return chunks

    def acquire_measurements_for(self, duration_s: float):
        sleep_s = siteConfig.ACQUISITION["sleep"]
        rows = []
        start_wall = time.time()

        with self.session.session() as scope:
            start_acq = self._read_acq_count(scope)
            last_acq = start_acq

            while (time.time() - start_wall) < duration_s:
                cur_acq = self._read_acq_count(scope)
                if cur_acq < last_acq:
                    start_acq = cur_acq
                    last_acq = cur_acq
                    time.sleep(sleep_s)
                    continue

                if cur_acq > last_acq:
                    missed = cur_acq - last_acq
                    for i in range(missed):
                        meas_vals = self._read_measurements(scope)
                        meas_vals["ts"] = time.time()
                        meas_vals["acq_idx"] = last_acq + 1 + i
                        rows.append(meas_vals)
                    last_acq = cur_acq
                time.sleep(sleep_s)

            end_acq = self._read_acq_count(scope)
            run_triggers = max(0, end_acq - start_acq)
            if run_triggers != len(rows):
                print(f"[warn] scope recorded {run_triggers} acquisitions, collected {len(rows)} rows")

        # the scope's current value
        self.total_acq_since_init += run_triggers
        print(f"Oscilloscope nAcquisition (since init): {self.total_acq_since_init}")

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
