#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from typing import List, Optional
from contextlib import contextmanager
import pyvisa
import siteConfig


def _get_rm():
    return pyvisa.ResourceManager(siteConfig.OSC["VISA_BACKEND"])


def _list_resources() -> List[str]:
    rm = _get_rm()
    return list(rm.list_resources())


def _normalize_tcpip(resource: str) -> str:
    lower = resource.lower()
    if "tcpip::" in lower and "hislip" in lower:
        ip = resource.split("::")[1]
        return f"TCPIP::{ip}::INSTR"
    return resource


def _auto_find(prefer_usb: bool = True) -> str:
    resources = _list_resources()
    tek_all = []
    tek_usb = []
    tek_tcpip = []

    for r in resources:
        if "0x0699" in r or "TEKTRONIX" in r.upper() or r.upper().startswith("TCPIP::"):
            norm = _normalize_tcpip(r)
            tek_all.append(norm)
            if norm.upper().startswith("USB") or "::USB" in norm.upper():
                tek_usb.append(norm)
            elif norm.upper().startswith("TCPIP::"):
                tek_tcpip.append(norm)

    if prefer_usb and tek_usb:
        return tek_usb[0]
    if tek_tcpip:
        return tek_tcpip[0]
    if tek_all:
        return tek_all[0]
    raise RuntimeError("No Tektronix scope found.")


class ScopeSession:
    def __init__(self, resource: Optional[str] = None):
        self.rm = _get_rm()
        if resource is None:
            cfg_res = siteConfig.OSC["RESOURCE"]
            if cfg_res == "AUTO":
                self.resource = _auto_find(prefer_usb=siteConfig.OSC["PREFER_USB"])
            else:
                self.resource = cfg_res
        else:
            self.resource = _normalize_tcpip(resource)
        self.inst = None

    def open(self, timeout_ms: Optional[int] = None):
        if self.inst is None:
            self.inst = self.rm.open_resource(self.resource)
            # make Tek TCPIP happy
            self.inst.timeout = timeout_ms or siteConfig.OSC["TIMEOUT_MS"]
            self.inst.read_termination = "\n"
            self.inst.write_termination = "\n"
        return self.inst

    def close(self):
        if self.inst is not None:
            self.inst.close()
            self.inst = None

    @contextmanager
    def session(self, timeout_ms: Optional[int] = None):
        inst = self.open(timeout_ms)
        try:
            yield inst
        finally:
            self.close()

    def idn(self) -> str:
        with self.session() as s:
            return s.query("*IDN?\n").strip()


def list_instruments():
    return _list_resources()
