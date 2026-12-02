#!/usr/bin/env python3
"""Cambia el numero de serie USB del CP2102 del ESP32 de ALES (2026-12-02).

Por que: el ESP32 de motores y el de Ales usan CP2102 con el MISMO serial (0001) -> /dev/serial/by-id es ambiguo.
Con un serial propio (p. ej. ALES01) la Pi distingue la placa en cualquier conector.

Que toca: SOLO la EEPROM del chip USB-serie CP2102 de la placa de Ales (no el firmware del ESP32, no los motores).
Protocolo (Silicon Labs AN721, igual que cp210x-cfg): control OUT 0x40, bRequest 0xFF, wValue 0x3704,
datos = descriptor de cadena USB (longitud, 0x03, texto UTF-16LE).

Guardas (aborta si alguna falla):
  - exactamente un CP2102 (10c4:ea60) en el conector de Ales: bus 3, puerto 2 (= by-path usb-0:2, conector NEGRO);
  - NUNCA el del puerto 1 (motores);
  - su tty debe ser el mismo al que apunta /dev/esp32_ales;
  - serial actual = el esperado (--serial_actual, por defecto 0001).
Sin --grabar solo muestra lo que haria. Necesita sudo (acceso a /dev/bus/usb).
Tras grabar: reset USB del chip -> la placa reaparece y el ESP32 de Ales se reinicia (tara del HX711: celda SIN carga).

Uso:  sudo <python con pyusb> ales/cambiar_serial_cp2102.py --nuevo ALES01 [--grabar]
"""
import argparse
import glob
import os
import sys
import time

import usb.core

VID, PID = 0x10C4, 0xEA60
BUS_ALES, PUERTO_ALES, PUERTO_MOTORES = 3, 2, 1


def tty_de(bus, puerto):
    t = glob.glob("/sys/bus/usb/devices/%d-%d/%d-%d:1.0/ttyUSB*" % (bus, puerto, bus, puerto))
    return "/dev/" + os.path.basename(t[0]) if t else None


def serial_sysfs(bus, puerto):
    try:
        return open("/sys/bus/usb/devices/%d-%d/serial" % (bus, puerto)).read().strip()
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nuevo", required=True)
    ap.add_argument("--serial_actual", default="0001")
    ap.add_argument("--grabar", action="store_true")
    a = ap.parse_args()
    if not (1 <= len(a.nuevo) <= 63 and a.nuevo.isascii() and a.nuevo.isalnum()):
        sys.exit("serial nuevo invalido (1-63 caracteres alfanumericos ASCII)")

    devs = [d for d in usb.core.find(find_all=True, idVendor=VID, idProduct=PID)
            if d.bus == BUS_ALES and tuple(d.port_numbers or ()) == (PUERTO_ALES,)]
    if len(devs) != 1:
        sys.exit("ABORTO: se esperaba 1 CP2102 en bus %d puerto %d, hay %d" % (BUS_ALES, PUERTO_ALES, len(devs)))
    d = devs[0]
    assert tuple(d.port_numbers) != (PUERTO_MOTORES,)
    tty = tty_de(BUS_ALES, PUERTO_ALES)
    ales = os.path.realpath("/dev/esp32_ales") if os.path.exists("/dev/esp32_ales") else None
    actual = serial_sysfs(BUS_ALES, PUERTO_ALES)
    print("Placa: bus %d puerto %d dir %d  tty %s  /dev/esp32_ales -> %s  serial actual %r"
          % (d.bus, PUERTO_ALES, d.address, tty, ales, actual))
    if not tty or tty != ales:
        sys.exit("ABORTO: el tty del puerto 2 no coincide con /dev/esp32_ales")
    if actual != a.serial_actual:
        sys.exit("ABORTO: serial actual %r != esperado %r" % (actual, a.serial_actual))

    texto = a.nuevo.encode("utf-16-le")
    desc = bytes([2 + len(texto), 0x03]) + texto
    print("Grabaria serial %r (descriptor %d bytes)" % (a.nuevo, len(desc)))
    if not a.grabar:
        print("Simulacion: no se grabo nada (usar --grabar).")
        return
    n = d.ctrl_transfer(0x40, 0xFF, 0x3704, 0, desc)
    print("ctrl_transfer escribio %d bytes" % n)
    try:
        d.reset()
    except usb.core.USBError as e:
        print("reset USB: %s (normal si el chip se reenumero)" % e)
    for _ in range(20):
        time.sleep(0.5)
        s = serial_sysfs(BUS_ALES, PUERTO_ALES)
        if s:
            break
    print("Serial tras reenumerar: %r -> %s" % (s, "OK" if s == a.nuevo else "NO COINCIDE (desconectar y reconectar el USB)"))


if __name__ == "__main__":
    main()
