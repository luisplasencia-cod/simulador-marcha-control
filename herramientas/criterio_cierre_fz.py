#!/usr/bin/env python3
"""Criterio de CIERRE del lazo de Fz sobre las pisadas de la interfaz (2026-12-01).

Criterio de trabajo (propuesta 2026-11-26, reportes/2026-11-20_protocolo_proxima_sesion_rpi.md §0, punto 3-4;
umbral NO confirmado por Luis):
  - por pisada: RMSE(objetivo - Fz) sobre TODA la curva, en %BW, y r de Pearson(objetivo, Fz);
  - una SERIE cumple si CADA una de las pisadas 6..10 tiene RMSE <= 5 %BW y r >= 0.986 (y existen las 10);
  - Fz queda "repetible" si al menos 2 series (arranques distintos) cumplen.
El %BW usa g = 9.81 (el mismo que la interfaz, src/fz/fz_loop.py FzParams.peso_n). La referencia es objetivo_N
(SIN el delta del ILC): se mide contra la curva de marcha sana, no contra lo que el ILC pidió.

Además, por pisada, chequeos de seguridad/salud que el criterio no mide pero que hay que vigilar:
  - duracion_s vs la más larga de la serie (una pisada ABORTADA deja un CSV más corto);
  - periodo máximo del lazo (huecos tipo 82 ms del 2026-11-18);
  - descenso ORDENADO máximo desde el inicio de la pisada (integral de vel_pasos_s/80; no medido) frente a
    compresion_max_mm = 60 mm (src/fz/fz_loop.py), que con montaje 31 (pie más blando) puede quedarse corto.

Entradas: CSV de interfaz/logs/fz/ (t_s, objetivo_N, delta_ilc_N, Fz_N, vel_pasos_s), nombre
<YYYYMMDD_HHMMSS>_<trayectoria>_p<n>.csv; una serie = mismo prefijo fecha_hora.
El peso se infiere de la referencia (pico de objetivo_N / (1.178*9.81), PEAK_BW_FACTOR de la pantalla Fz) si no se da
--peso_kg; si se da y difiere > 2 % del inferido, se avisa.

Uso:
  criterio_cierre_fz.py [--peso_kg 80] [--umbral_bw 5] [--r_min 0.986] [--desde 6 --hasta 10]
                        [--salida_csv tabla.csv] csv_o_carpeta_o_patron [...]
Solo lee archivos: no abre puertos ni mueve nada.
"""
import argparse
import csv
import glob
import os
import re
import sys

import numpy as np

G = 9.81                  # igual que FzParams.peso_n de la interfaz
PEAK_BW_FACTOR = 1.178    # src/ui/screens/fz_control_screen.py (pico Gutenberg 1.40 m/s, %BW/100)
PASOS_POR_MM_Y = 80.0     # Ensayo 0, 2026-11-05
COMPRESION_MAX_MM = 60.0  # src/fz/fz_loop.py FzParams.compresion_max_mm (al 2026-12-01)
PATRON = re.compile(r"^(\d{8}_\d{6})_(.+)_p(\d+)\.csv$")


def recolectar(entradas):
    archivos = []
    for e in entradas:
        if os.path.isdir(e):
            archivos += glob.glob(os.path.join(e, "*_p*.csv"))
        else:
            archivos += glob.glob(e) or [e]
    series = {}
    for f in sorted(set(archivos)):
        m = PATRON.match(os.path.basename(f))
        if not m:
            print(f"AVISO: nombre no reconocido, se omite: {f}", file=sys.stderr)
            continue
        series.setdefault(m.group(1), []).append((int(m.group(3)), m.group(2), f))
    for k in series:
        series[k].sort()
    return series


def leer(f):
    with open(f, newline="") as fh:
        filas = list(csv.DictReader(fh))
    return {k: np.array([float(x[k]) for x in filas]) for k in ("t_s", "objetivo_N", "delta_ilc_N", "Fz_N", "vel_pasos_s")}


def metricas_pisada(d, peso_kg):
    t, r, F, u = d["t_s"], d["objetivo_N"], d["Fz_N"], d["vel_pasos_s"]
    e = r - F
    rmse_n = float(np.sqrt(np.mean(e ** 2)))
    # descenso ordenado (retención de orden cero), + = bajar (comprimir); u + = subir
    z_bajada_mm = np.concatenate([[0.0], np.cumsum(-u[:-1] / PASOS_POR_MM_Y * np.diff(t))])
    return {
        "n_muestras": len(t),
        "duracion_s": float(t[-1]),
        "periodo_max_ms": float(1000 * np.max(np.diff(t))) if len(t) > 1 else float("nan"),
        "periodo_mediana_ms": float(1000 * np.median(np.diff(t))) if len(t) > 1 else float("nan"),
        "objetivo_max_N": float(r.max()),
        "F_max_N": float(F.max()),
        "RMSE_N": rmse_n,
        "RMSE_pct_BW": 100.0 * rmse_n / (peso_kg * G),
        "RMSE_pct_pico": 100.0 * rmse_n / float(r.max()),
        "r": float(np.corrcoef(r, F)[0, 1]),
        "descenso_ordenado_max_mm": float(z_bajada_mm.max()),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--peso_kg", type=float, default=None, help="si se omite, se infiere de objetivo_N")
    ap.add_argument("--umbral_bw", type=float, default=5.0, help="RMSE máx. en %%BW (propuesta, no confirmada por Luis)")
    ap.add_argument("--r_min", type=float, default=0.986, help="r mínimo (propuesta, no confirmada por Luis)")
    ap.add_argument("--desde", type=int, default=6, help="primera pisada evaluada (1-based)")
    ap.add_argument("--hasta", type=int, default=10, help="última pisada evaluada (1-based)")
    ap.add_argument("--series_min", type=int, default=2, help="series que deben cumplir para 'repetible'")
    ap.add_argument("--salida_csv", default=None, help="tabla por pisada (opcional)")
    ap.add_argument("entradas", nargs="+")
    a = ap.parse_args()

    series = recolectar(a.entradas)
    if not series:
        sys.exit("No se encontraron CSV de pisadas.")
    filas_out, series_ok = [], []
    for serie, lista in series.items():
        datos = [(p, tray, leer(f)) for p, tray, f in lista]
        pico = max(float(d["objetivo_N"].max()) for _, _, d in datos)
        peso_inf = pico / (PEAK_BW_FACTOR * G)
        peso = a.peso_kg if a.peso_kg else peso_inf
        aviso_peso = ""
        if a.peso_kg and abs(a.peso_kg - peso_inf) / peso_inf > 0.02:
            aviso_peso = f"  AVISO: --peso_kg {a.peso_kg} difiere del inferido {peso_inf:.1f} kg"
        dur_ref = max(float(d["t_s"][-1]) for _, _, d in datos)
        print(f"\n=== Serie {serie}  ({datos[0][1]})  peso {peso:.1f} kg "
              f"({'dado' if a.peso_kg else 'inferido'}; inferido {peso_inf:.1f}){aviso_peso}")
        print(f"    criterio: pisadas {a.desde}-{a.hasta}, RMSE <= {a.umbral_bw} %BW y r >= {a.r_min}")
        print("  p  dur[s]  RMSE[N]  %BW   %pico    r      Fmax/obj[N]   T_max[ms]  bajada_max[mm]  cumple  avisos")
        cumple_ventana, presentes = [], set()
        for p, tray, d in datos:
            m = metricas_pisada(d, peso)
            ok = (m["RMSE_pct_BW"] <= a.umbral_bw) and (m["r"] >= a.r_min)
            avisos = []
            if m["duracion_s"] < 0.95 * dur_ref:
                avisos.append("CORTA(¿abortada?)")
                ok = False
            if m["periodo_max_ms"] > 40:
                avisos.append(f"hueco {m['periodo_max_ms']:.0f}ms")
            if m["descenso_ordenado_max_mm"] > 0.8 * COMPRESION_MAX_MM:
                avisos.append(f"bajada >80% de {COMPRESION_MAX_MM:.0f}mm")
            en_ventana = a.desde <= p <= a.hasta
            if en_ventana:
                presentes.add(p)
                cumple_ventana.append(ok)
            print(f" {p:2d}  {m['duracion_s']:5.2f}  {m['RMSE_N']:6.1f}  {m['RMSE_pct_BW']:5.2f}  {m['RMSE_pct_pico']:5.2f}  "
                  f"{m['r']:.4f}  {m['F_max_N']:6.1f}/{m['objetivo_max_N']:6.1f}  {m['periodo_max_ms']:7.1f}  "
                  f"{m['descenso_ordenado_max_mm']:10.1f}      {('SI' if ok else 'NO') if en_ventana else '  -'}    "
                  f"{' '.join(avisos)}")
            filas_out.append({"serie": serie, "trayectoria": tray, "pisada": p, "peso_kg": round(peso, 2),
                              "en_ventana": en_ventana, "cumple": ok, "avisos": " ".join(avisos), **m})
        faltan = [p for p in range(a.desde, a.hasta + 1) if p not in presentes]
        if faltan:
            veredicto = f"INCOMPLETA (faltan pisadas {faltan})"
        elif all(cumple_ventana):
            veredicto = "CUMPLE"
            series_ok.append(serie)
        else:
            veredicto = f"NO CUMPLE ({cumple_ventana.count(False)} de {len(cumple_ventana)} pisadas fuera)"
        ventana = [f for f in filas_out if f["serie"] == serie and f["en_ventana"]]
        if ventana:
            print(f"    ventana {a.desde}-{a.hasta}: RMSE %BW media {np.mean([f['RMSE_pct_BW'] for f in ventana]):.2f} "
                  f"(máx {max(f['RMSE_pct_BW'] for f in ventana):.2f}); r media {np.mean([f['r'] for f in ventana]):.4f} "
                  f"(mín {min(f['r'] for f in ventana):.4f})")
        print(f"    VEREDICTO SERIE: {veredicto}")

    print(f"\n=== Repetibilidad: {len(series_ok)} serie(s) cumplen {series_ok}; se piden >= {a.series_min} "
          f"-> {'CUMPLE' if len(series_ok) >= a.series_min else 'NO CUMPLE TODAVÍA'}")
    print("    (recordar: el criterio completo de cierre exige además flujo HOME->pisadas en la interfaz, 80 kg x10, "
          "R6 con masas y parámetros congelados; esta herramienta solo evalúa los puntos 3-4)")
    if a.salida_csv:
        os.makedirs(os.path.dirname(os.path.abspath(a.salida_csv)), exist_ok=True)
        with open(a.salida_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas_out[0].keys()))
            w.writeheader()
            for f in filas_out:
                w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in f.items()})
        print(a.salida_csv)


if __name__ == "__main__":
    main()
