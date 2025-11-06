#!/usr/bin/env python3
# -*- coding: utf-8 -*-

OSC = {
    "RESOURCE": "AUTO",      # AUTO or explicit VISA string
    "VISA_BACKEND": "@py",
    "PREFER_USB": False,     # if RESOURCE=AUTO, try USB first, then TCPIP/VXI-11
    "TIMEOUT_MS": 10000,
}

READBACK = {
    "enable": False,   # set to False to skip all SCPI readback/printing
}


# ---------------------------------------------------------------------
# CHANNEL SETTINGS
# ---------------------------------------------------------------------
CHANNELS = {
    "CH1": {
        "enable": True,
        "scale": 0.1,         # V/div
        "position": 3,        # move N div up/down
        "bandwidth": "250e6", # "FULL" or "250e6" = "250MHz"
        "termination": 1e6,   # 50 or 1e6
        "coupling": "DC",
    },
    "CH2": {
        "enable": True,
        "scale": 0.1,         # V/div
        "position": 3,        # move N div up/down
        "bandwidth": "250e6", # "FULL" or "250e6" = "250MHz"
        "termination": 1e6,   # 50 or 1e6
        "coupling": "DC",
    },
}

# ---------------------------------------------------------------------
# ACQUISITION SETTINGS
# ---------------------------------------------------------------------
ACQUISITION = {
    "encoding": "ASCII",
    "data_start": 1,
    "data_stop": 20000,        # how many points per CURVe?
    "sleep": 0.0,              # pause between chunks
    "horizontal_scale": 40e-9, # 1e-3 = 1.0 ms/div
    "horizontal_mode": "AUTO",
}

# ---------------------------------------------------------------------
# TRIGGER SETTINGS
# ---------------------------------------------------------------------
TRIGGER = {
    "enable": True,
    "mode": "NORMal",  # AUTO or NORMal
    "type": "EDGE",    # EDGE or LOGIc; overridden by COINCIDENCE
    "source": "CH1",
    "level_mv": -50,   # mV - osilloscope may slightly adjust this according to the div settings (eg. 50 -> 48)
    "coupling": "DC",
    "slope": "FALL",   # FALL / RISE
    "holdoff_us": 0,   # microseconds
}

# ---------------------------------------------------------------------
# COINCIDENCE / LOGIC TRIGGER
# ---------------------------------------------------------------------
COINCIDENCE = {
    "enable": True,
    "mode": "NORMal",
    "function": "AND",
    "sources": ["CH1", "CH2"],
    "clock_source": "CH1",
    "clock_threshold": -50,
    "holdoff_us": 0,
    "slope": "FALL",
}


# ---------------------------------------------------------------------
# ACQUISITION MODE
#   "waveform"    -> save full traces
#   "measurement" -> save only measurement values per trigger
# ---------------------------------------------------------------------
ACQ_MODE = "measurement"   # "waveform" or "measurement"

# which measurements to read when ACQ_MODE == "measurement"
MEASUREMENTS = [
    {"name": "vpp",          "type": "PK2PK",             "source": "CH1"}, # -- peak-to-peak: highest sample minus lowest sample in the waveform (V)
    {"name": "ampl",         "type": "AMPlitude",         "source": "CH1"}, # -- amplitude: top level minus base level (uses scope’s level detection) (V)
    {"name": "max",          "type": "MAXimum",           "source": "CH1"}, # -- maximum: highest voltage seen (V)
    {"name": "min",          "type": "MINImum",           "source": "CH1"}, # -- minimum: lowest voltage seen (V)
    {"name": "mean",         "type": "MEAN",              "source": "CH1"}, # -- mean: average (DC) value over the waveform (V)
    {"name": "rms",          "type": "RMS",               "source": "CH1"}, # -- RMS: root-mean-square over the waveform (V)
    #{"name": "top",          "type": "TOP",               "source": "CH1"}, # -- top: average of the high (logic “1”) part of the waveform (V)
    #{"name": "base",         "type": "BASE",              "source": "CH1"}, # -- base: average of the low (logic “0”) part of the waveform (V)
    #{"name": "high",         "type": "HIGH",              "source": "CH1"}, # -- high: top reference level (often 90% of amplitude) (V)
    #{"name": "low",          "type": "LOW",               "source": "CH1"}, # -- low: base reference level (often 10% of amplitude) (V)

    #{"name": "freq",         "type": "FREQuency",         "source": "CH1"}, # -- frequency: 1 / period, from edges (Hz)
    #{"name": "period",       "type": "PERiod",            "source": "CH1"}, # -- period: time for one cycle (s)
    #{"name": "risetime",     "type": "RISetime",          "source": "CH1"}, # -- rise time: time from low (e.g. 10%) to high (e.g. 90%) (s)
    #{"name": "falltime",     "type": "FALLtime",          "source": "CH1"}, # -- fall time: time from high (e.g. 90%) to low (e.g. 10%) (s)
    #{"name": "pos_pw",       "type": "POSitivePULSEwidth","source": "CH1"}, # -- positive pulse width: width of the high pulse (s)
    #{"name": "neg_pw",       "type": "NEGativePULSEwidth","source": "CH1"}, # -- negative pulse width: width of the low pulse (s)

    #{"name": "pos_duty",     "type": "POSitiveDutyCycle", "source": "CH1"}, # -- positive duty cycle: % of time signal is high (%)
    #{"name": "neg_duty",     "type": "NEGativeDutyCycle", "source": "CH1"}, # -- negative duty cycle: % of time signal is low (%)

    #{"name": "overshoot",    "type": "OVershoot",         "source": "CH1"}, # -- overshoot: how much the rising edge goes above the top level (% or V depending on scope)
    #{"name": "undershoot",   "type": "UNdershoot",        "source": "CH1"}, # -- undershoot: how much the falling edge goes below the base level (% or V depending on scope)

    {"name": "area",         "type": "AREa",              "source": "CH1"}, # -- area: integral (area) of the waveform over one acquisition (V*s)
    #{"name": "cycle_area",   "type": "CYCLeAREa",         "source": "CH1"}, # -- cycle area: area of a single cycle (V*s)

    #{"name": "pkpos",        "type": "PKPOSitive",        "source": "CH1"}, # -- positive peak: highest positive excursion (V)
    {"name": "pkneg",        "type": "PKNEGative",        "source": "CH1"}, # -- negative peak: most negative excursion (V)
]
