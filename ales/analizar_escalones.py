#!/usr/bin/env python3
"""Analisis de una sesion de escalones (ales/datos/escalones_<...>/resumen.csv): celda de Ales vs Fz del AMTI.

Calcula (el AMTI es la referencia):
  - Ajuste lineal celda = a * Fz + b, global y por trial: pendiente, ordenada, R^2, RMSE, error maximo.
  - Error de cada escalon (celda - Fz) en N y en % del fondo de escala (FE = 979 N, celda de 220 lb).
  - Histeresis: |celda(baja) - celda(sube)| al mismo objetivo, en N y % FE (maximo y por objetivo).
  - Repetibilidad entre trials: DE y CV de la celda por (objetivo, sentido).
Escribe analisis.txt y analisis_celda_vs_amti.png en la misma carpeta.

Uso:  python ales/analizar_escalones.py ales/datos/escalones_<fecha>
"""
import csv
import os
import sys
from collections import defaultdict

import numpy as np

FE_N = 220 * 0.45359237 * 9.80665   # 220 lb -> 978.6 N


def _ajuste(x, y):
    a, b = np.polyfit(x, y, 1)
    pred = a * x + b
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return a, b, r2, float(np.sqrt(ss_res / len(x))), float(np.max(np.abs(y - pred)))


def analizar(carpeta):
    filas = []
    with open(os.path.join(carpeta, "resumen.csv")) as f:
        for r in csv.DictReader(f):
            filas.append(dict(trial=int(r["trial"]), sentido=r["sentido"], obj=float(r["objetivo_N"]),
                              fz=float(r["fz_amti_media_N"]), celda=float(r["celda_media_N"]),
                              celda_sd=float(r["celda_sd_N"] or "nan")))
    if len(filas) < 2:
        txt = "Analisis: menos de 2 escalones completos en resumen.csv; nada que ajustar."
        open(os.path.join(carpeta, "analisis.txt"), "w").write(txt + "\n")
        return txt
    fz = np.array([r["fz"] for r in filas])
    ce = np.array([r["celda"] for r in filas])
    L = ["ANALISIS — celda de Ales vs Fz del AMTI (referencia)", "Carpeta: %s" % carpeta,
         "Escalones completos: %d   trials: %s   fondo de escala FE = %.0f N" % (
             len(filas), sorted({r["trial"] for r in filas}), FE_N), ""]
    a, b, r2, rmse, emax = _ajuste(fz, ce)
    L += ["GLOBAL: celda = %.4f * Fz %+.2f N   R² %.5f   RMSE %.2f N (%.2f %% FE)   error máx %.2f N (%.2f %% FE)"
          % (a, b, r2, rmse, 100 * rmse / FE_N, emax, 100 * emax / FE_N), ""]
    L.append("Por trial:")
    for t in sorted({r["trial"] for r in filas}):
        sel = [r for r in filas if r["trial"] == t]
        if len(sel) >= 2:
            at, bt, r2t, rm, em = _ajuste(np.array([r["fz"] for r in sel]), np.array([r["celda"] for r in sel]))
            L.append("  trial %d: pendiente %.4f  ordenada %+.2f N  R² %.5f  RMSE %.2f N  (%d escalones)"
                     % (t, at, bt, r2t, rm, len(sel)))
    L += ["", "Error celda − Fz por escalón (media entre trials):",
          "  objetivo  sentido   error_N   error_%FE   DE_entre_trials_N   CV_%"]
    grupos = defaultdict(list)
    for r in filas:
        grupos[(r["obj"], r["sentido"])].append(r)
    for (obj, sen), rs in sorted(grupos.items(), key=lambda kv: (kv[0][1] != "sube", kv[0][0] if kv[0][1] == "sube" else -kv[0][0])):
        err = np.array([r["celda"] - r["fz"] for r in rs])
        cel = np.array([r["celda"] for r in rs])
        de = cel.std(ddof=1) if len(cel) > 1 else float("nan")
        L.append("  %7.0f   %-6s   %+7.2f   %+8.2f    %8.2f            %6.2f" % (
            obj, sen, err.mean(), 100 * err.mean() / FE_N, de, 100 * de / cel.mean() if cel.mean() else float("nan")))
    L += ["", "Histéresis (celda bajando − celda subiendo, mismo objetivo, mismo trial):"]
    hist = []
    for t in sorted({r["trial"] for r in filas}):
        sube = {r["obj"]: r for r in filas if r["trial"] == t and r["sentido"] == "sube"}
        baja = {r["obj"]: r for r in filas if r["trial"] == t and r["sentido"] == "baja"}
        for obj in sorted(set(sube) & set(baja)):
            # se corrige por la diferencia de Fz real entre ambos (el lazo no deja exactamente el mismo valor)
            h = (baja[obj]["celda"] - baja[obj]["fz"]) - (sube[obj]["celda"] - sube[obj]["fz"])
            hist.append((t, obj, h))
    if hist:
        hv = np.array([h for *_, h in hist])
        L.append("  máx |H| = %.2f N (%.2f %% FE); media %.2f N" % (np.abs(hv).max(), 100 * np.abs(hv).max() / FE_N, hv.mean()))
        for obj in sorted({o for _, o, _ in hist}):
            vals = [h for _, o, h in hist if o == obj]
            L.append("  %6.0f N: %+.2f N (n=%d)" % (obj, float(np.mean(vals)), len(vals)))
    else:
        L.append("  (sin pares subida/bajada completos)")
    L += ["", "Notas: Fz y celda = media de la ventana de medición de cada escalón; la celda aporta ~11 muestras/s.",
          "La histéresis se calcula sobre el error (celda − Fz) para no confundirla con diferencias del lazo de fuerza."]
    txt = "\n".join(L)
    with open(os.path.join(carpeta, "analisis.txt"), "w") as f:
        f.write(txt + "\n")
    try:
        _grafica(carpeta, filas, a, b)
    except Exception as e:  # noqa: BLE001
        txt += "\n(no se pudo hacer la gráfica: %r)" % e
    return txt


def _grafica(carpeta, filas, a, b):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    trials = sorted({r["trial"] for r in filas})
    cm = plt.get_cmap("tab10")
    for j, t in enumerate(trials):
        for sen, mk in (("sube", "o"), ("baja", "v")):
            sel = [r for r in filas if r["trial"] == t and r["sentido"] == sen]
            if sel:
                x = [r["fz"] for r in sel]
                ax1.plot(x, [r["celda"] for r in sel], mk, color=cm(j % 10), mfc="none" if sen == "baja" else cm(j % 10),
                         label="trial %d %s" % (t, "subiendo" if sen == "sube" else "bajando"))
                ax2.plot(x, [r["celda"] - r["fz"] for r in sel], mk + "-", color=cm(j % 10),
                         mfc="none" if sen == "baja" else cm(j % 10))
    lim = [0, max(max(r["fz"] for r in filas), max(r["celda"] for r in filas)) * 1.05]
    ax1.plot(lim, lim, "k:", lw=1, label="identidad (celda = AMTI)")
    ax1.plot(lim, [a * v + b for v in lim], "k-", lw=1, label="ajuste: %.3f·Fz %+.1f N" % (a, b))
    ax1.set(xlabel="Fuerza vertical del AMTI (referencia) [N]", ylabel="Fuerza de la celda de Ales [N]",
            title="Celda vs AMTI en cada escalón")
    ax1.legend(fontsize=7)
    ax1.grid(alpha=.3)
    ax2.axhline(0, color="k", lw=.8)
    ax2.set(xlabel="Fuerza vertical del AMTI [N]", ylabel="Error celda − AMTI [N]",
            title="Error por escalón (lleno = subiendo, vacío = bajando)")
    ax2.grid(alpha=.3)
    fig.suptitle("Prueba escalonada: celda de carga de Ales contra la plataforma de fuerza AMTI", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(carpeta, "analisis_celda_vs_amti.png"), dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(analizar(sys.argv[1]))
