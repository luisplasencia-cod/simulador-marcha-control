#!/usr/bin/env python3
"""Registrador independiente de los sensores de Ales (ESP32 por USB) para las pruebas de pisadas de 3 ejes.

Que hace:
  - Abre SOLO el puerto del ESP32 de Ales (nunca el de motores) y NO le escribe nada.
  - Guarda TODAS las lineas crudas, una fila por linea, con la hora de recepcion en la Pi:
        t_pi_unix  = time.time()       (epoch, s)
        t_pi_mono  = time.monotonic()  (CLOCK_MONOTONIC: es el MISMO reloj que usa la interfaz GAITSIM en cualquier
                                        proceso de esta Pi; sirve para alinear con sus pisadas)
        valida     = 1 si la linea tiene un tipo conocido (H/T/I/S/E) con el n.o de campos esperado o es comentario '#';
                     0 = corrupta, o repeticion exacta (mismo tipo, n y t_us) de la anterior
        linea_esp32 = la linea tal como llego (contiene comas: es siempre el ULTIMO campo, leer con split(',', 3))
  - Un CSV por sesion en reportes/datos/<YYYY-MM-DD>_sensores_ales/sensores_ales_<fecha_hora>.csv (nunca sobrescribe).
  - Cortes USB: si el puerto cae, anota '# DESCONEXION' y reintenta reabrir la MISMA ruta (usar /dev/serial/by-path/...,
    que sigue al puerto fisico aunque cambie ttyUSBn) cada 1 s; al volver anota '# RECONEXION'.
  - Tara opcional al inicio (--tarar): promedia force_N de las lineas H durante 2 s (celda sin carga, como Ales) y la anota
    como comentario '# TARA offset_N=...'. El CSV guarda la fuerza CRUDA del ESP32; el offset se resta al analizar.
    'kill -USR1 <pid>' repite la tara en cualquier momento (queda anotada con su hora).
  - Corre hasta Ctrl+C / SIGTERM (o --duracion_s) y cierra el archivo con '# fin'.
  - Imprime 1 linea/s: lineas/s por tipo, corruptas, ultima fuerza neta, roll del IMU, ToF.

Formato de lineas del firmware de Ales (de ales/visor_sensores_esp32.py):
  H,n,t_us,raw,force_N   T,n,t_us,sensor,dist_mm,status   I,n,t_us,dur_us,ok,roll,pitch,heading,sys,gyr,acc,mag
  S,n,t_us,cntH,cntT1,cntT2,cntI,errH,errT1,errT2,errI,loopMax_us,serialBloq   E,n,t_us,sensor,motivo,detalle

Seguridad:
  - Si no se da --puerto, usa herramientas/identificar_esp32.py (si existe) para hallar el de Ales; si no existe, exige --puerto.
  - Si identificar_esp32 conoce el puerto de MOTORES y coincide con el pedido, se niega a abrir (abrir el puerto de motores
    reinicia ese ESP32 y pierde el HOME).
  - Verificacion: si en los primeros --verificar_s segundos no llega ninguna linea H, I o S, se detiene (no es el ESP32 de Ales).

Uso (venv del repo):
  .venv/bin/python herramientas/registrar_sensores_ales.py --puerto /dev/serial/by-path/platform-xhci-hcd.1-usb-0:2:1.0-port0 --tarar
  .venv/bin/python herramientas/registrar_sensores_ales.py --tarar           # puerto por identificar_esp32.py
  Opciones: --baud 115200 --carpeta reportes/datos --duracion_s N (0 = hasta Ctrl+C) --verificar_s 3 --etiqueta texto
"""
import argparse
import collections
import datetime as dt
import os
import signal
import socket
import sys
import time

import serial

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMPOS = {"H": 5, "T": 6, "I": 12, "S": 13, "E": 6}
TARA_S = 2.0


def iso(t=None):
    return dt.datetime.fromtimestamp(time.time() if t is None else t).isoformat(timespec="milliseconds")


def linea_valida(linea):
    if linea.startswith("#"):
        return True
    c = linea.split(",")
    if c[0] not in CAMPOS or len(c) != CAMPOS[c[0]]:
        return False
    try:
        int(c[1]); int(c[2])
        if c[0] == "H":
            float(c[4])
        elif c[0] == "T":
            int(c[3]); float(c[4]); int(c[5])
        elif c[0] == "I":
            int(c[4]); float(c[5])
    except ValueError:
        return False
    return True


def resolver_puertos(puerto_arg):
    """Devuelve (puerto_ales, puerto_motores_o_None). Usa identificar_esp32.py si existe."""
    motores = None
    ales = None
    try:
        sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
        import identificar_esp32  # herramientas/identificar_esp32.py
        # sin abrir ningun puerto (escuchar_ales=False): la identidad de Ales la verifica este script (lineas H/I/S)
        p = identificar_esp32.puertos(escuchar_ales=False, guardar=False)
        motores = identificar_esp32.puerto_motores(defecto=p.get("motores"))
        ales = p.get("udev_ales") or p.get("ales")
    except Exception as ex:  # no existe o fallo: no es grave si se dio --puerto
        if puerto_arg is None:
            print("identificar_esp32 no disponible (%s): use --puerto /dev/serial/by-path/..." % ex, file=sys.stderr)
    return (puerto_arg or ales), motores


def misma_ruta(a, b):
    try:
        return a is not None and b is not None and os.path.realpath(a) == os.path.realpath(b)
    except OSError:
        return False


class Registrador:
    def __init__(self, args, puerto):
        self.a = args
        self.puerto = puerto
        self.parar = False
        self.ser = None
        self.f = None
        self.ruta = ""
        self.cuenta = collections.Counter()      # por segundo
        self.total = collections.Counter()
        self.ult_fuerza = None
        self.ult_roll = None
        self.ult_imu_ok = None
        self.ult_tof = {}
        self.offset = 0.0
        self.tara_pedida = bool(args.tarar)
        self.tara_fin = None
        self.tara_muestras = []
        self.verificado = False
        self.desconexiones = 0
        self.clave_previa = None
        self.listo = False          # '# LISTO' del arranque del ESP32 (se reinicia al abrir el puerto)

    # ---------- archivo ----------
    def abrir_archivo(self):
        hoy = dt.datetime.now()
        carpeta = os.path.join(self.a.carpeta, "%s_sensores_ales" % hoy.strftime("%Y-%m-%d"))
        os.makedirs(carpeta, exist_ok=True)
        base = os.path.join(carpeta, "sensores_ales_%s" % hoy.strftime("%Y%m%d_%H%M%S"))
        self.ruta, k = base + ".csv", 2
        while os.path.exists(self.ruta):
            self.ruta, k = "%s_%d.csv" % (base, k), k + 1
        self.f = open(self.ruta, "w", buffering=1, encoding="utf-8")
        t, m = time.time(), time.monotonic()
        w = self.f.write
        w("# registrar_sensores_ales.py  host=%s  pid=%d\n" % (socket.gethostname(), os.getpid()))
        w("# puerto=%s  (resuelto=%s)  baud=%d  8N1  solo lectura\n"
          % (self.puerto, os.path.realpath(self.puerto), self.a.baud))
        w("# inicio_iso=%s  inicio_unix=%.6f  inicio_mono=%.6f\n" % (iso(t), t, m))
        if self.a.etiqueta:
            w("# etiqueta=%s\n" % self.a.etiqueta)
        w("# t_pi_unix=time.time() y t_pi_mono=time.monotonic() al RECIBIR la linea en la Pi (incluye el retardo del "
          "sensor+ESP32+USB). t_us = reloj propio del ESP32. force_N es CRUDA (restar el offset de la ultima '# TARA').\n")
        w("t_pi_unix,t_pi_mono,valida,linea_esp32\n")

    def comentario(self, texto):
        t, m = time.time(), time.monotonic()
        if self.f is not None:
            self.f.write("# %s  t_unix=%.6f  t_mono=%.6f  hora=%s\n" % (texto, t, m, iso(t)))

    # ---------- puerto ----------
    def abrir_puerto(self):
        s = serial.Serial()
        s.port = self.puerto
        s.baudrate = self.a.baud
        s.timeout = 0.05
        s.dtr = False   # intenta no reiniciar el ESP32 al abrir (en CP2102 puede reiniciarse igual)
        s.rts = False
        s.open()
        s.reset_input_buffer()   # descarta lo que quedo en el buffer de antes de abrir (lineas viejas repetidas)
        self.ser = s

    def cerrar_puerto(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    # ---------- tara ----------
    def iniciar_tara(self):
        self.tara_muestras = []
        self.tara_fin = time.monotonic() + TARA_S
        print(">>> TARANDO %.0f s: no toques la celda" % TARA_S, flush=True)

    def revisar_tara(self):
        if self.tara_fin is not None and time.monotonic() >= self.tara_fin:
            self.tara_fin = None
            if self.tara_muestras:
                self.offset = sum(self.tara_muestras) / len(self.tara_muestras)
                sd = (sum((x - self.offset) ** 2 for x in self.tara_muestras) / len(self.tara_muestras)) ** 0.5
                self.comentario("TARA offset_N=%.4f n=%d sd_N=%.3f" % (self.offset, len(self.tara_muestras), sd))
                print(">>> TARA OK: offset %.3f N (n=%d, sd %.2f N)" % (self.offset, len(self.tara_muestras), sd), flush=True)
            else:
                self.comentario("TARA FALLO sin_lineas_H")
                print(">>> TARA FALLO: no llegaron lineas H", flush=True)

    # ---------- lineas ----------
    def procesar(self, linea, t_unix, t_mono):
        ok = linea_valida(linea)
        if ok and not linea.startswith("#"):
            clave = tuple(linea.split(",", 3)[:3])    # (tipo, n, t_us)
            if clave == self.clave_previa:
                # al abrir el puerto Linux entrega la ultima linea repetida decenas de veces (medido 2026-12-01):
                # se guarda con valida=0 y no cuenta para la tara
                self.f.write("%.6f,%.6f,0,%s\n" % (t_unix, t_mono, linea))
                self.cuenta["duplicada"] += 1
                self.total["duplicada"] += 1
                return
            self.clave_previa = clave
        self.f.write("%.6f,%.6f,%d,%s\n" % (t_unix, t_mono, 1 if ok else 0, linea))
        if not ok:
            self.cuenta["corrupta"] += 1
            self.total["corrupta"] += 1
            return
        tipo = "#" if linea.startswith("#") else linea.split(",", 1)[0]
        self.cuenta[tipo] += 1
        self.total[tipo] += 1
        if tipo in ("H", "I", "S"):
            self.verificado = True
        if tipo == "#" and "LISTO" in linea:
            self.listo = True
        c = linea.split(",")
        if tipo == "H":
            f = float(c[4])
            self.ult_fuerza = f
            if self.tara_fin is not None:
                self.tara_muestras.append(f)
        elif tipo == "I":
            self.ult_imu_ok = c[4] == "1"
            self.ult_roll = float(c[5])
        elif tipo == "T":
            self.ult_tof[c[3]] = (c[4], c[5])

    def estado(self, dt_s):
        c = self.cuenta
        n = sum(v for k, v in c.items() if k != "duplicada")
        fz = "—" if self.ult_fuerza is None else "%.1f N" % (self.ult_fuerza - self.offset)
        roll = "—" if self.ult_roll is None else ("%.1f°%s" % (self.ult_roll, "" if self.ult_imu_ok else "(NO OK)"))
        tof = " ".join("ToF%s=%s(st%s)" % (k, v[0], v[1]) for k, v in sorted(self.ult_tof.items())) or "ToF —"
        aviso = "  ** SIN DATOS **" if n == 0 else ""
        print("%s  %5.1f lin/s  H %2d I %2d T %2d S %d E %d corr %d dup %d | fuerza neta %s | roll %s | %s%s"
              % (iso()[11:19], n / dt_s, c["H"], c["I"], c["T"], c["S"], c["E"], c["corrupta"], c["duplicada"], fz, roll, tof, aviso),
              flush=True)
        self.cuenta = collections.Counter()

    # ---------- bucle ----------
    def correr(self):
        self.abrir_archivo()
        print("Registrando en:", self.ruta, flush=True)
        self.abrir_puerto()
        self.comentario("PUERTO_ABIERTO %s" % os.path.realpath(self.puerto))
        t_ini = time.monotonic()
        t_est = t_ini
        buf = b""
        primera = True
        tara_iniciada = False
        while not self.parar:
            ahora = time.monotonic()
            if self.a.duracion_s and ahora - t_ini >= self.a.duracion_s:
                break
            if not self.verificado and ahora - t_ini > self.a.verificar_s:
                self.comentario("ABORTO no_llegan_lineas_H_I_S: puerto no es el ESP32 de Ales")
                print("ERROR: en %.0f s no llego ninguna linea H/I/S por %s: NO parece el ESP32 de Ales. Me detengo."
                      % (self.a.verificar_s, self.puerto), file=sys.stderr, flush=True)
                return 2
            # la tara inicial espera al '# LISTO' del ESP32 (abrir el puerto lo reinicia) o, si no llega, a verificar_s
            if (self.tara_pedida and self.verificado and not tara_iniciada
                    and (self.listo or ahora - t_ini > self.a.verificar_s)):
                tara_iniciada = True
                self.tara_pedida = False
                self.iniciar_tara()
            if self.tara_pedida and tara_iniciada:   # SIGUSR1 posterior
                self.tara_pedida = False
                self.iniciar_tara()
            self.revisar_tara()
            if ahora - t_est >= 1.0:
                self.estado(ahora - t_est)
                t_est = ahora
            if self.ser is None:
                try:
                    self.abrir_puerto()
                    buf, primera, self.listo = b"", True, False
                    self.comentario("RECONEXION %s" % os.path.realpath(self.puerto))
                    print(">>> RECONECTADO a %s" % os.path.realpath(self.puerto), flush=True)
                except (serial.SerialException, OSError):
                    time.sleep(1.0)
                continue
            try:
                datos = self.ser.read(self.ser.in_waiting or 1)
            except (serial.SerialException, OSError) as ex:
                self.desconexiones += 1
                self.comentario("DESCONEXION %s" % str(ex).replace("\n", " ")[:120])
                print(">>> DESCONEXION (%s); reintento cada 1 s" % ex, flush=True)
                self.cerrar_puerto()
                continue
            if not datos:
                continue
            t_unix, t_mono = time.time(), time.monotonic()
            buf += datos
            while b"\n" in buf:
                cruda, buf = buf.split(b"\n", 1)
                linea = cruda.replace(b"\x00", b"").decode("ascii", errors="replace").strip()
                if not linea:
                    continue
                if primera:   # la primera linea tras abrir puede venir cortada: se guarda pero se marca
                    primera = False
                    if not linea_valida(linea):
                        self.f.write("%.6f,%.6f,0,%s\n" % (t_unix, t_mono, linea))
                        continue
                self.procesar(linea, t_unix, t_mono)
            if len(buf) > 4096:   # basura sin salto de linea
                self.f.write("%.6f,%.6f,0,%s\n" % (t_unix, t_mono, buf[:200].decode("ascii", errors="replace")))
                buf = b""
        return 0

    def cerrar(self):
        self.cerrar_puerto()
        if self.f is not None:
            tot = dict(self.total)
            self.comentario("fin lineas=%s desconexiones=%d" % (tot, self.desconexiones))
            self.f.close()
            self.f = None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default=None, help="ruta /dev/serial/by-path/... del ESP32 de Ales")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--carpeta", default=os.path.join(RAIZ, "reportes", "datos"))
    ap.add_argument("--tarar", action="store_true", help="tara de 2 s al inicio (celda SIN carga)")
    ap.add_argument("--duracion_s", type=float, default=0.0, help="0 = hasta Ctrl+C / SIGTERM")
    ap.add_argument("--verificar_s", type=float, default=3.0, help="aborta si no llega H/I/S en este tiempo")
    ap.add_argument("--etiqueta", default="", help="texto libre para el encabezado (prueba/condicion)")
    a = ap.parse_args()

    puerto, motores = resolver_puertos(a.puerto)
    if puerto is None:
        print("ERROR: falta --puerto (y herramientas/identificar_esp32.py no dio el de Ales).", file=sys.stderr)
        return 2
    if misma_ruta(puerto, motores):
        print("ERROR: %s es el ESP32 de MOTORES segun identificar_esp32. No lo abro." % puerto, file=sys.stderr)
        return 2
    if "/dev/serial/by-path/" not in puerto and not puerto.startswith(("/dev/pts/", "/dev/esp32_")):
        print("AVISO: %s no es una ruta by-path; si hay un corte USB el ttyUSBn puede cambiar." % puerto, file=sys.stderr)

    r = Registrador(a, puerto)

    def _parar(signum, frame):
        r.parar = True

    def _tara(signum, frame):
        r.tara_pedida = True

    signal.signal(signal.SIGINT, _parar)
    signal.signal(signal.SIGTERM, _parar)
    signal.signal(signal.SIGUSR1, _tara)
    codigo = 1
    try:
        codigo = r.correr()
    except (serial.SerialException, OSError) as ex:
        print("ERROR abriendo %s: %s" % (puerto, ex), file=sys.stderr)
        if r.f is not None:
            r.comentario("ERROR_APERTURA %s" % ex)
        codigo = 2
    finally:
        r.cerrar()
        print("Cerrado:", r.ruta, dict(r.total), flush=True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
