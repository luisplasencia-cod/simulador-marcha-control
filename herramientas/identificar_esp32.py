#!/usr/bin/env python3
"""Identifica cual CP2102 es el ESP32 de MOTORES y cual el de ALES (sensores de interfaz). 2026-12-01.

Problema: los dos ESP32 usan CP2102 con el MISMO numero de serie (0001) -> /dev/serial/by-id/... es ambiguo (apunta al
ultimo enumerado) y ttyUSB0/1 cambian tras cada corte USB. Lo estable es el conector fisico: /dev/serial/by-path/...

Como identifica (SIN escribir nunca a ningun puerto):
  1. Lista los CP2102 (10c4:ea60): by-path, ttyUSBn, hora de conexion (dmesg) y si algun proceso lo tiene abierto.
  2. Escucha PASIVAMENTE solo el puerto donde se ESPERA el de Ales (el de logs/puertos_esp32.json si existe; si no,
     el conector por defecto usb-0:2 del controlador xhci-hcd.1). Si llegan lineas H/T/I/S/E con su numero de campos
     (o el banner '# === T-INT2'), es Ales. Abrirlo REINICIA el ESP32 de Ales (no pasa nada: solo sensores).
  3. Motores = el otro CP2102, POR DESCARTE. Por defecto NO se abre (abrirlo reinicia el ESP32 de motores y pierde HOME).
     --verificar-motores lo abre y solo ESCUCHA 1 s (sin escribir): esperado = silencio o solo el banner de arranque.
  Nunca se abre un puerto que otro proceso ya tiene abierto (p. ej. la interfaz con el de motores).

Uso:
  .venv/bin/python herramientas/identificar_esp32.py            # identifica, imprime y escribe logs/puertos_esp32.json
  .venv/bin/python herramientas/identificar_esp32.py --sin-escuchar   # solo por conector/archivo, no abre nada
  .venv/bin/python herramientas/identificar_esp32.py --verificar-motores   # OJO: reinicia el ESP32 de motores

Desde otro script:
  sys.path.insert(0, "<repo>/herramientas"); import identificar_esp32
  p = identificar_esp32.puertos()          # {'motores': by-path|None, 'ales': by-path|None, ...}
  p = identificar_esp32.puertos(escuchar=False)   # sin abrir nada (usa archivo/conector por defecto)
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVO = os.path.join(RAIZ, "logs", "puertos_esp32.json")
BY_PATH = "/dev/serial/by-path"
# Conectores por defecto (medidos 2026-12-01): ambos en el controlador USB xhci-hcd.1 de la Pi 5.
#   usb-0:1 -> conector AZUL (USB 3.0; tiene par SuperSpeed usb4-port1)  = MOTORES
#   usb-0:2 -> conector NEGRO (USB 2.0; sin par SuperSpeed)             = ALES
ALES_DEFECTO = BY_PATH + "/platform-xhci-hcd.1-usb-0:2:1.0-port0"
MOTORES_DEFECTO = BY_PATH + "/platform-xhci-hcd.1-usb-0:1:1.0-port0"
UDEV = {"motores": "/dev/esp32_motores", "ales": "/dev/esp32_ales"}
CAMPOS_ALES = {"H": 5, "T": 6, "I": 12, "S": 13, "E": 6}   # de ales/visor_sensores_esp32.py
BAUD = 115200


def _usb_dev_de_tty(tty):
    """Directorio sysfs del dispositivo USB (p. ej. .../usb3/3-2) de /dev/ttyUSBn."""
    d = os.path.realpath("/sys/class/tty/%s/device" % tty)       # .../3-2/3-2:1.0/ttyUSB1
    return os.path.dirname(os.path.dirname(d))


def _leer(p):
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return None


def _procesos_con(dev_real):
    """[(pid, cmdline)] de procesos que tienen abierto dev_real (sin sudo: solo los del usuario)."""
    out = []
    for fd_dir in glob.glob("/proc/[0-9]*/fd"):
        try:
            for fd in os.listdir(fd_dir):
                if os.path.realpath(os.path.join(fd_dir, fd)) == dev_real:
                    pid = fd_dir.split("/")[2]
                    cmd = (_leer("/proc/%s/cmdline" % pid) or "").replace("\0", " ").strip()
                    out.append((int(pid), cmd))
                    break
        except OSError:
            continue
    return out


def _hora_conexion(usb_name, tty):
    """Ultima linea de dmesg 'usb <usb_name>: cp210x converter now attached to <tty>' (texto con hora), o None."""
    try:
        txt = subprocess.run(["dmesg", "-T"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    hora = None
    for ln in txt.splitlines():
        if ("usb %s:" % usb_name) in ln and ("attached to %s" % tty) in ln:
            m = re.match(r"\[(.*?)\]", ln)
            hora = m.group(1) if m else ln
    return hora


def listar_cp2102():
    """Lista de dicts {by_path, tty, usb, conector, hora, procesos} de cada CP2102 conectado (no abre nada)."""
    res = []
    for link in sorted(glob.glob(BY_PATH + "/platform-*-usb-*-port0")):   # salta los alias 'usbv2-'
        if "-usbv2-" in link:
            continue
        tty = os.path.basename(os.path.realpath(link))
        if not tty.startswith("ttyUSB"):
            continue
        usbdev = _usb_dev_de_tty(tty)
        if (_leer(usbdev + "/idVendor"), _leer(usbdev + "/idProduct")) != ("10c4", "ea60"):
            continue
        usb_name = os.path.basename(usbdev)                       # p. ej. 3-2
        bus, puerto = usb_name.split("-", 1)
        peer = os.path.exists("/sys/bus/usb/devices/%s-0:1.0/usb%s-port%s/peer" % (bus, bus, puerto))
        res.append({
            "by_path": link, "tty": "/dev/" + tty, "usb": usb_name, "serial": _leer(usbdev + "/serial"),
            "conector": "AZUL USB 3.0" if peer else "NEGRO USB 2.0",
            "hora": _hora_conexion(usb_name, tty),
            "procesos": _procesos_con(os.path.realpath(link)),
        })
    return res


def _clasificar(texto):
    """Cuenta lineas validas del formato de Ales; True en banner si aparece el del firmware T-INT2."""
    validas = 0
    for ln in texto.splitlines():
        c = ln.strip().split(",")
        if c and c[0] in CAMPOS_ALES and len(c) == CAMPOS_ALES[c[0]]:
            validas += 1
    return validas, ("T-INT2" in texto)


def escuchar(puerto, segundos, parar_si_ales=True):
    """Abre el puerto SOLO para leer (no se escribe nada) y devuelve el texto recibido.
    Ojo: abrir el puerto reinicia el ESP32 conectado (circuito de autoreset por DTR/RTS)."""
    import serial
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = puerto, BAUD, 0.1
    s.open()
    t0, datos = time.time(), b""
    try:
        while time.time() - t0 < segundos:
            datos += s.read(4096)
            if parar_si_ales and _clasificar(datos.decode("ascii", "replace"))[0] >= 5:
                break
    finally:
        s.close()
    return datos.decode("ascii", "replace")


def _cache():
    try:
        with open(ARCHIVO) as f:
            return json.load(f)
    except Exception:
        return {}


def puertos(escuchar_ales=True, verificar_motores=False, segundos_ales=6.0, guardar=True, verboso=False):
    """Devuelve {'motores': by-path|None, 'ales': by-path|None, 'metodo': {...}, 'fecha': iso, 'cp2102': [...]}.
    Nunca escribe a ningun puerto. No abre el de motores salvo verificar_motores=True (lo reinicia)."""
    def log(m):
        if verboso:
            print(m, flush=True)

    lista = listar_cp2102()
    por_path = {d["by_path"]: d for d in lista}
    cache = _cache()
    esperado_ales = cache.get("ales") if cache.get("ales") in por_path else ALES_DEFECTO
    res = {"motores": None, "ales": None, "metodo": {}, "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
           "cp2102": lista}

    if esperado_ales in por_path:
        d = por_path[esperado_ales]
        if d["procesos"]:
            cmds = " | ".join(c for _, c in d["procesos"])
            log("  %s ya esta abierto por: %s (no se abre)" % (esperado_ales, cmds))
            if re.search(r"ales/|sensores", cmds):
                res["ales"], res["metodo"]["ales"] = esperado_ales, "lo tiene abierto un programa de Ales: " + cmds
            else:
                res["metodo"]["ales"] = "NO IDENTIFICADO: puerto esperado ocupado por otro programa: " + cmds
        elif escuchar_ales:
            log("  escuchando %s (%s) hasta %.0f s, sin escribir..." % (esperado_ales, d["tty"], segundos_ales))
            try:
                txt = escuchar(esperado_ales, segundos_ales)
                validas, banner = _clasificar(txt)
                if validas >= 3 or banner:
                    res["ales"] = esperado_ales
                    res["metodo"]["ales"] = "escuchado: %d lineas H/T/I/S/E validas%s" % (
                        validas, ", banner T-INT2" if banner else "")
                else:
                    res["metodo"]["ales"] = ("NO IDENTIFICADO: escuchado %d bytes, %d lineas validas (no parece Ales; "
                                             "no se abre ningun otro puerto)" % (len(txt), validas))
            except Exception as ex:
                res["metodo"]["ales"] = "NO IDENTIFICADO: no se pudo abrir (%s)" % ex
        else:
            res["ales"] = esperado_ales
            res["metodo"]["ales"] = "sin escuchar: por %s (NO confirmado)" % ("archivo" if cache.get("ales") else "conector por defecto")
    else:
        res["metodo"]["ales"] = "NO IDENTIFICADO: no hay CP2102 en el conector esperado %s" % esperado_ales

    # Motores por descarte: el otro CP2102 (solo si Ales quedo identificado y hay exactamente 2).
    otros = [p for p in por_path if p != res["ales"]]
    if res["ales"] and len(otros) == 1:
        res["motores"], res["metodo"]["motores"] = otros[0], "por descarte (el otro CP2102; no se abrio)"
    elif not res["ales"] and len(lista) == 1 and lista[0]["by_path"] == MOTORES_DEFECTO:
        res["motores"], res["metodo"]["motores"] = MOTORES_DEFECTO, "unico CP2102, en el conector de motores (NO confirmado)"
    else:
        res["metodo"]["motores"] = "NO IDENTIFICADO (%d CP2102; Ales %s)" % (len(lista), "si" if res["ales"] else "no")

    if verificar_motores and res["motores"]:
        d = por_path[res["motores"]]
        if d["procesos"]:
            res["metodo"]["motores"] += "; verificacion omitida: lo tiene abierto " + " | ".join(c for _, c in d["procesos"])
        else:
            log("  AVISO: abriendo el de MOTORES 1 s solo para escuchar (REINICIA ese ESP32 y pierde el HOME)")
            txt = escuchar(res["motores"], 1.0, parar_si_ales=False)
            validas, banner = _clasificar(txt)
            res["metodo"]["motores"] += "; verificado 1 s: %d bytes, %d lineas de Ales%s" % (
                len(txt), validas, " -> OJO: PARECE ALES" if validas or banner else " (ok: no es Ales)")
            if validas or banner:
                res["motores"] = None

    for k in ("motores", "ales"):
        res["udev_" + k] = UDEV[k] if os.path.exists(UDEV[k]) else None
    if guardar and (res["motores"] or res["ales"]):
        os.makedirs(os.path.dirname(ARCHIVO), exist_ok=True)
        with open(ARCHIVO, "w") as f:
            json.dump({"motores": res["motores"], "ales": res["ales"], "fecha": res["fecha"],
                       "metodo": res["metodo"]}, f, indent=2, ensure_ascii=False)
    return res


def puerto_motores(defecto=None):
    """Ruta a usar para el ESP32 de motores SIN abrir nada: /dev/esp32_motores si existe (regla udev), si no el by-path
    de logs/puertos_esp32.json (si sigue conectado), si no el conector por defecto, si no `defecto`."""
    if os.path.exists(UDEV["motores"]):
        return UDEV["motores"]
    c = _cache().get("motores")
    if c and os.path.exists(c):
        return c
    if os.path.exists(MOTORES_DEFECTO):
        return MOTORES_DEFECTO
    return defecto


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sin-escuchar", action="store_true", help="no abre ningun puerto (solo archivo/conector)")
    ap.add_argument("--verificar-motores", action="store_true",
                    help="escucha 1 s el de motores SIN escribir. OJO: lo REINICIA (pierde HOME)")
    ap.add_argument("--segundos", type=float, default=6.0, help="tiempo maximo escuchando el de Ales")
    a = ap.parse_args()
    if a.verificar_motores:
        print("AVISO: --verificar-motores abre el puerto de MOTORES: el ESP32 se REINICIA y pierde el HOME.")
        print("       No usarlo con la interfaz conectada ni con la protesis cargada. Ctrl+C en 5 s para cancelar.")
        time.sleep(5)
    print("CP2102 conectados:")
    for d in listar_cp2102():
        print("  %-8s %-58s %-14s conectado %s%s" % (d["tty"], d["by_path"], d["conector"], d["hora"] or "?",
              ("  ABIERTO POR " + " | ".join("%d %s" % p for p in d["procesos"])) if d["procesos"] else ""))
    r = puertos(escuchar_ales=not a.sin_escuchar, verificar_motores=a.verificar_motores, segundos_ales=a.segundos,
                verboso=True)
    print()
    for k in ("motores", "ales"):
        tty = os.path.realpath(r[k]) if r[k] else "-"
        print("%-8s %s  (%s)\n         como: %s%s" % (k.upper() + ":", r[k] or "NO IDENTIFICADO", tty, r["metodo"].get(k),
              ("\n         udev: " + r["udev_" + k]) if r["udev_" + k] else ""))
    if r["motores"] or r["ales"]:
        print("\nescrito %s" % ARCHIVO)
    return 0 if (r["motores"] and r["ales"]) else 1


if __name__ == "__main__":
    sys.exit(main())
