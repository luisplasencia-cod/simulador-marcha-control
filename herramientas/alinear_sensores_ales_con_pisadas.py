#!/usr/bin/env python3
"""Alinea en el tiempo los sensores de Ales (celda axial, IMU, ToF) con las pisadas guardadas por la interfaz GAITSIM
y grafica una figura por pisada (fondo blanco, en reportes/figuras/).

Entradas:
  --pisadas  uno o varios CSV de interfaz/logs/fz/<stamp>_<trayectoria>_p<n>.csv
             (columnas t_s,objetivo_N,delta_ilc_N,Fz_N,vel_pasos_s; t_s = time.monotonic() - t0 de ESA pisada)
  --ales     CSV de herramientas/registrar_sensores_ales.py (t_pi_unix,t_pi_mono,valida,linea_esp32)
             o de ales/visor_sensores_esp32.py / app_sensores.py (t_pi_iso,t_pi_unix,offset_N,linea_esp32)

Como se ubica cada pisada en el reloj de la Pi (en este orden):
  1. Si el CSV de la pisada trae la columna t_mono_s (o t_unix_s) = reloj absoluto: alineacion EXACTA (mismo reloj
     CLOCK_MONOTONIC que usa el registrador). Hoy la interfaz NO la escribe (ver "cambio minimo" en el reporte).
  2. --t0_unix: inicio de la pisada dado a mano (solo con una pisada).
  3. Si no: estimacion GRUESA con la hora de modificacion del archivo (mtime): la interfaz escribe el CSV despues de
     esperar FINISHED y subir Y, asi que t0 ~ mtime - t_ultimo - d, con d desconocido (0 a ~6 s). Se refina con
     correlacion cruzada entre Fz del AMTI y la fuerza de la celda buscando d en [-0.5, --ventana_busqueda_s].
     El mtime solo sirve si el archivo no fue copiado/clonado (se comprueba contra el stamp del nombre).
  Con reloj exacto (1) la correlacion se calcula igual pero solo se INFORMA (retardo celda vs AMTI), no se aplica.

Tiempo de la celda: la hora de recepcion en la Pi tiene la fluctuacion del USB; si las lineas traen t_us (reloj del
ESP32) se usa el ajuste lineal t_pi ~ a + b*t_us por la envolvente inferior (minimo retardo) para quitarla.

Uso:
  .venv/bin/python herramientas/alinear_sensores_ales_con_pisadas.py \\
      --pisadas interfaz/logs/fz/20261201_170000_Control_apoyo_talla174_montaje31_p*.csv \\
      --ales reportes/datos/2026-12-01_sensores_ales/sensores_ales_20261201_165900.csv \\
      --condicion "80 kg, x10, pie pasivo 1, montaje 31"
  Opciones: --trayectorias interfaz/data/trajectories  --salida reportes/figuras  --escala N  --offset_celda_n N
            --ventana_busqueda_s 6  --sin_xcorr  --mostrar
"""
import argparse
import datetime as dt
import glob
import os
import re
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMPOS = {"H": 5, "T": 6, "I": 12, "S": 13, "E": 6}
PATRON = re.compile(r"(?P<stamp>\d{8}_\d{6})_(?P<tray>.+)_p(?P<n>\d+)\.csv$")


# ---------------------------------------------------------------- lectura de Ales
class DatosAles:
    def __init__(self):
        self.h = []      # (t_unix, t_mono, t_us, force_crudo, offset)
        self.i = []      # (t_unix, t_mono, t_us, ok, roll, pitch)
        self.t = {1: [], 2: []}   # (t_unix, t_mono, t_us, mm, status)
        self.formato = ""
        self.tiene_mono = False


def leer_ales(ruta):
    d = DatosAles()
    taras = []   # (t_unix, offset) del registrador
    with open(ruta, encoding="utf-8", errors="replace") as fh:
        for linea in fh:
            linea = linea.rstrip("\n")
            if linea.startswith("#"):
                m = re.search(r"TARA offset_N=([-\d.]+).*?t_unix=([\d.]+)", linea)
                if m:
                    taras.append((float(m.group(2)), float(m.group(1))))
                continue
            if linea.startswith("t_pi_unix,t_pi_mono"):
                d.formato, d.tiene_mono = "registrador", True
                continue
            if linea.startswith("t_pi_iso,t_pi_unix"):
                d.formato = "ales"
                continue
            try:
                if d.formato == "registrador":
                    a, b, val, esp = linea.split(",", 3)
                    tu, tm, off = float(a), float(b), None
                    if val != "1":
                        continue
                elif d.formato == "ales":
                    _, a, off, esp = linea.split(",", 3)
                    tu, tm, off = float(a), float("nan"), float(off)
                else:
                    continue
            except ValueError:
                continue
            c = esp.split(",")
            if c[0] not in CAMPOS or len(c) != CAMPOS[c[0]]:
                continue
            try:
                tus = int(c[2])
                if c[0] == "H":
                    d.h.append([tu, tm, tus, float(c[4]), off])
                elif c[0] == "I":
                    d.i.append([tu, tm, tus, int(c[4]), float(c[5]), float(c[6])])
                elif c[0] == "T" and int(c[3]) in d.t:
                    d.t[int(c[3])].append([tu, tm, tus, float(c[4]), int(c[5])])
            except ValueError:
                continue
    if d.formato == "":
        raise SystemExit("No reconozco el formato de %s" % ruta)
    d.h = np.array(d.h, dtype=float).reshape(-1, 5)
    d.i = np.array(d.i, dtype=float).reshape(-1, 6)
    d.t = {k: np.array(v, dtype=float).reshape(-1, 5) for k, v in d.t.items()}
    if d.formato == "registrador" and len(d.h):   # offset vigente = ultima tara anterior a la muestra
        off = np.zeros(len(d.h))
        if taras:   # antes de la primera tara se usa la primera tara (misma sesion; force_N es crudo)
            off[:] = sorted(taras)[0][1]
        for tt, o in sorted(taras):
            off[d.h[:, 0] >= tt] = o
        d.h[:, 4] = off
    d.taras = taras
    return d


def tiempo_corregido(arr, col_pi):
    """Tiempo de muestreo estimado en el reloj de la Pi a partir de t_us (envolvente inferior), por tramo continuo de t_us.
    Devuelve el tiempo de recepcion si no se puede."""
    if len(arr) < 5:
        return arr[:, col_pi].copy()
    tpi, tus = arr[:, col_pi], arr[:, 2] / 1e6
    out = tpi.copy()
    cortes = np.where(np.diff(tus) <= 0)[0] + 1     # reinicio del ESP32 -> nuevo tramo
    for seg in np.split(np.arange(len(tus)), cortes):
        if len(seg) < 5 or not np.all(np.isfinite(tpi[seg])):
            continue
        b, a = np.polyfit(tus[seg], tpi[seg], 1)
        if not (0.99 < b < 1.01):     # deriva absurda: no tocar
            continue
        res = tpi[seg] - (a + b * tus[seg])
        out[seg] = a + b * tus[seg] + np.percentile(res, 2)
    return out


# ---------------------------------------------------------------- pisadas
def leer_pisada(ruta):
    with open(ruta, encoding="utf-8") as fh:
        cab = fh.readline().strip().split(",")
    datos = np.genfromtxt(ruta, delimiter=",", skip_header=1)
    datos = datos.reshape(-1, len(cab))
    col = {n: datos[:, i] for i, n in enumerate(cab)}
    m = PATRON.search(os.path.basename(ruta))
    info = {"ruta": ruta, "stamp": m.group("stamp") if m else "", "tray": m.group("tray") if m else "",
            "n": int(m.group("n")) if m else 0, "mtime": os.path.getmtime(ruta)}
    return col, info


def angulo_comandado(tray_dir, tray_id, duracion_s):
    ruta = os.path.join(tray_dir, tray_id + ".csv")
    if not os.path.exists(ruta):
        return None
    t, ang = [], []
    with open(ruta, encoding="utf-8", errors="replace") as fh:
        fh.readline()
        for linea in fh:
            c = linea.strip().split(";")
            try:
                t.append(float(c[0])); ang.append(float(c[3]))
            except (ValueError, IndexError):
                continue
    if len(t) < 2 or t[-1] <= 0:
        return None
    t = np.array(t)
    return t / t[-1] * duracion_s, np.array(ang), ruta


def xcorr(t_celda, f_celda, t_fz, fz, lags):
    """Para cada lag (s): r de Pearson entre la celda y Fz interpolada en (t_celda - lag). Devuelve (lags, r)."""
    rs = np.full(len(lags), np.nan)
    for k, L in enumerate(lags):
        tt = t_celda - L
        sel = (tt >= t_fz[0]) & (tt <= t_fz[-1])
        if sel.sum() < 15:
            continue
        a = f_celda[sel]; b = np.interp(tt[sel], t_fz, fz)
        if np.std(a) < 1e-6 or np.std(b) < 1e-6:
            continue
        rs[k] = np.corrcoef(a, b)[0, 1]
    return rs


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pisadas", nargs="+", required=True)
    ap.add_argument("--ales", required=True)
    ap.add_argument("--trayectorias", default=os.path.join(RAIZ, "interfaz", "data", "trajectories"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "reportes", "figuras"))
    ap.add_argument("--condicion", default="", help="texto para el titulo: carga, escala, protesis, montaje...")
    ap.add_argument("--escala", type=float, default=0, help="escala temporal (x10...). 0 = inferir de la duracion")
    ap.add_argument("--offset_celda_n", type=float, default=None, help="forzar el offset de la celda (N)")
    ap.add_argument("--t0_unix", type=float, default=None, help="inicio de la pisada (epoch) dado a mano")
    ap.add_argument("--ventana_busqueda_s", type=float, default=6.0)
    ap.add_argument("--sin_xcorr", action="store_true", help="no refinar con correlacion (usar solo mtime)")
    ap.add_argument("--prefijo", default="", help="prefijo del PNG (por defecto la fecha de la pisada)")
    ap.add_argument("--mostrar", action="store_true", help="abrir la figura en la pantalla (herramientas/mostrar_figura.py)")
    a = ap.parse_args()

    rutas = []
    for p in a.pisadas:
        rutas += sorted(glob.glob(p)) or [p]
    d = leer_ales(a.ales)
    print("Ales: %s | formato %s | H %d  I %d  ToF1 %d  ToF2 %d | taras %d"
          % (a.ales, d.formato, len(d.h), len(d.i), len(d.t[1]), len(d.t[2]), len(d.taras)))
    if len(d.h) == 0:
        raise SystemExit("El CSV de Ales no tiene lineas H (celda).")
    os.makedirs(a.salida, exist_ok=True)

    th_unix = tiempo_corregido(d.h, 0)
    th_mono = tiempo_corregido(d.h, 1) if d.tiene_mono else None
    off = d.h[:, 4] if a.offset_celda_n is None else np.full(len(d.h), a.offset_celda_n)
    f_celda = d.h[:, 3] - off
    ti_unix = tiempo_corregido(d.i, 0) if len(d.i) else np.zeros(0)
    ti_mono = tiempo_corregido(d.i, 1) if (len(d.i) and d.tiene_mono) else None

    salidas = []
    for ruta in rutas:
        col, info = leer_pisada(ruta)
        t, fz, obj = col["t_s"], col["Fz_N"], col["objetivo_N"]
        reloj, metodo, t0 = "unix", "", None
        if "t_mono_s" in col and d.tiene_mono:
            reloj, t0, metodo = "mono", col["t_mono_s"][0] - t[0], "EXACTO (columna t_mono_s de la interfaz)"
        elif "t_unix_s" in col:
            t0, metodo = col["t_unix_s"][0] - t[0], "EXACTO (columna t_unix_s de la interfaz)"
        elif a.t0_unix is not None:
            t0, metodo = a.t0_unix, "t0 dado a mano (--t0_unix)"
        th = th_mono if reloj == "mono" else th_unix
        ti = ti_mono if reloj == "mono" else ti_unix

        exacto = t0 is not None
        lag_txt = ""
        if not exacto:
            t_stamp = dt.datetime.strptime(info["stamp"], "%Y%m%d_%H%M%S").timestamp() if info["stamp"] else None
            if t_stamp is None or not (t_stamp <= info["mtime"] <= t_stamp + 4 * 3600):
                print("  %s: mtime (%s) incoherente con el stamp del nombre: archivo copiado. Use --t0_unix."
                      % (os.path.basename(ruta), dt.datetime.fromtimestamp(info["mtime"]).isoformat()))
                continue
            t0_grueso = info["mtime"] - t[-1]
            metodo = "GRUESO por mtime del CSV (t0 = mtime - %.2f s)" % t[-1]
            t0 = t0_grueso
            if not a.sin_xcorr:
                ds = np.arange(-0.5, a.ventana_busqueda_s, 0.005)    # t0 = t0_grueso - d
                rs = xcorr(th, f_celda, t + t0_grueso, fz, -ds)       # celda(t) ~ Fz(t - (t0-t0_grueso))
                # celda en t_abs corresponde a Fz en t_abs - t0 ; con t0 = t0_grueso - d  ->  lag = -d
                if np.any(np.isfinite(rs)) and np.nanmax(np.abs(rs)) > 0.7:
                    k = int(np.nanargmax(np.abs(rs)))
                    t0 = t0_grueso - ds[k]
                    metodo = ("mtime + correlacion Fz-celda: d = %.3f s, r = %.3f (resolucion ~1/frec. de la celda)"
                              % (ds[k], rs[k]))
                elif not np.any(np.isfinite(rs)):
                    metodo += "; SIN datos de la celda alrededor de la pisada: sin refinar"
                else:
                    metodo += "; correlacion NO concluyente (max |r| %.2f): sin refinar" % np.nanmax(np.abs(rs))
        else:
            # con reloj exacto: informar el retardo aparente celda vs AMTI (no se aplica)
            lags = np.arange(-0.3, 0.5, 0.005)
            rs = xcorr(th, f_celda, t + t0, fz, lags)
            if np.any(np.isfinite(rs)):
                k = int(np.nanargmax(np.abs(rs)))
                lag_txt = "retardo aparente celda vs AMTI = %.0f ms (r = %.3f), NO aplicado%s" % (
                    1000 * lags[k], rs[k], "" if abs(rs[k]) >= 0.7 else " [r bajo: NO fiable]")

        # recorte: la pisada +/- 1 s
        ini, fin = t0 + t[0] - 1.0, t0 + t[-1] + 1.0
        sh = (th >= ini) & (th <= fin)
        tc, fc = th[sh] - t0, f_celda[sh]
        if len(ti):
            si = (ti >= ini) & (ti <= fin)
            ti_p, ok_i, roll = ti[si] - t0, d.i[si, 3], d.i[si, 4]
            roll = np.where(ok_i == 1, roll, np.nan)
        else:
            ti_p, roll = np.zeros(0), np.zeros(0)
        tofs = {}
        for s in (1, 2):
            arr = d.t[s]
            if len(arr):
                tt = tiempo_corregido(arr, 1 if reloj == "mono" else 0)
                st = (tt >= ini) & (tt <= fin)
                mm = np.where(arr[st, 4] == 0, arr[st, 3], np.nan)
                if np.any(np.isfinite(mm)):
                    tofs[s] = (tt[st] - t0, mm)

        dur = t[-1]
        escala = a.escala
        tray = None
        if info["tray"]:
            r_tray = angulo_comandado(a.trayectorias, info["tray"], 1.0)
            if r_tray is not None:
                t_tray_real = None
                with open(r_tray[2], encoding="utf-8", errors="replace") as fh:
                    filas = [l.split(";")[0] for l in fh.readlines()[1:] if l.strip()]
                t_tray_real = float(filas[-1])
                if not escala:
                    escala = round(dur / t_tray_real)
                duracion = escala * t_tray_real if escala else dur
                tray = angulo_comandado(a.trayectorias, info["tray"], duracion)

        # ---------------- figura
        n_pan = 3 if tofs else 2
        fig, ax = plt.subplots(n_pan, 1, figsize=(11, 3.1 * n_pan + 1.6), sharex=True, facecolor="white")
        titulo = "Pisada %d — %s%s" % (info["n"], info["tray"], (" — " + a.condicion) if a.condicion else "")
        fecha = dt.datetime.fromtimestamp(t0).strftime("%Y-%m-%d %H:%M:%S") if reloj == "unix" else info["stamp"]
        fig.suptitle("%s\nFuerza vertical del AMTI y sensores del encaje (Ales), inicio %s" % (titulo, fecha),
                     fontsize=12, fontweight="bold")
        A = ax[0]
        A.plot(t, obj, color="0.55", lw=1.6, ls="--", label="Fz objetivo (curva de marcha sana)")
        A.plot(t, fz, color="#1f4e9c", lw=1.6, label="Fz medida por la plataforma AMTI")
        if len(tc):
            A.plot(tc, fc, "o-", color="#c0392b", ms=3, lw=1.1, label="Fuerza axial en la celda del encaje (tarada)")
        A.set_ylabel("Fuerza (N)")
        A.axvspan(t[0], t[-1], color="#f3f6fb", zorder=0)
        A.legend(loc="upper right", fontsize=8.5, framealpha=0.95)
        A.grid(alpha=0.3)
        pk = "pico Fz AMTI %.0f N" % np.nanmax(fz)
        if len(tc):
            dentro = (tc >= t[0]) & (tc <= t[-1])
            if dentro.any():
                pk += " | pico celda %.0f N" % np.nanmax(fc[dentro])
        A.set_title(pk, fontsize=9.5, loc="left")

        B = ax[1]
        if np.any(np.isfinite(roll)):
            B.plot(ti_p, roll, "o-", color="#27864a", ms=3, lw=1.1, label="Ángulo del IMU del encaje (roll)")
        else:
            B.text(0.5, 0.55, "IMU sin datos válidos en este registro", transform=B.transAxes, ha="center",
                   color="#c0392b", fontsize=10)
        if tray is not None:
            B.plot(tray[0], tray[1], color="#8e44ad", lw=1.6, ls="--",
                   label="Ángulo sagital comandado (trayectoria, x%g)" % escala)
        B.set_ylabel("Ángulo (°)")
        B.grid(alpha=0.3)
        if B.get_legend_handles_labels()[0]:
            B.legend(loc="upper right", fontsize=8.5, framealpha=0.95)
        B.axvspan(t[0], t[-1], color="#f3f6fb", zorder=0)
        if n_pan == 3:
            C = ax[2]
            for s, (tt, mm) in tofs.items():
                C.plot(tt, mm, "o-", ms=2.5, lw=1, label="Distancia ToF%d" % s)
            C.set_ylabel("Distancia (mm)")
            C.grid(alpha=0.3)
            C.legend(loc="upper right", fontsize=8.5)
            C.axvspan(t[0], t[-1], color="#f3f6fb", zorder=0)
        ax[-1].set_xlabel("Tiempo desde el inicio de la pisada (s)  [franja clara = pisada registrada por la interfaz]")
        nota = ("Abreviaturas: Fz = fuerza vertical de reacción del suelo; AMTI = plataforma de fuerza; celda = celda de "
                "carga axial del sensor de interfaz (HX711, ~11 Hz); IMU = BNO055; ToF = sensor de distancia VL53L1X.\n"
                "Alineación: %s.%s\nArchivos: %s | %s"
                % (metodo, (" " + lag_txt) if lag_txt else "", os.path.basename(ruta), os.path.basename(a.ales)))
        if tray is not None:
            nota += ("\nÁngulo comandado: supuesto que la trayectoria arranca en t = 0 (RUN) y dura escala × su duración; "
                     "el cero/signo del IMU NO está referido al ángulo comandado.")
        fig.text(0.01, 0.005, nota, fontsize=7.3, va="bottom", ha="left", wrap=True)
        fig.tight_layout(rect=(0, 0.04 + 0.013 * nota.count("\n"), 1, 0.96))
        pref = a.prefijo or (info["stamp"][:8] if info["stamp"] else dt.date.today().strftime("%Y%m%d"))
        pref = "%s-%s-%s" % (pref[:4], pref[4:6], pref[6:8]) if re.fullmatch(r"\d{8}", pref) else pref
        png = os.path.join(a.salida, "%s_sensores_ales_%s_%s_p%d.png" % (pref, info["stamp"], info["tray"], info["n"]))
        fig.savefig(png, dpi=130, facecolor="white")
        plt.close(fig)
        salidas.append(png)
        print("  p%d: %s | celda %d muestras, IMU %d, ToF %s -> %s"
              % (info["n"], metodo, len(tc), int(np.isfinite(roll).sum()), sorted(tofs), png))
        if lag_txt:
            print("       " + lag_txt)
        if a.mostrar:
            os.system("%s %s %s &" % (sys.executable, os.path.join(RAIZ, "herramientas", "mostrar_figura.py"), png))
    return 0 if salidas else 1


if __name__ == "__main__":
    sys.exit(main())
