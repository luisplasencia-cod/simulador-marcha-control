"""Figuras del reporte reportes/2026-12-01_simulacion_lazo_fz_montaje31.md (lee control/simulacion/salida_montaje31/,
generada por sim_lazo_fz_montaje31.py). Uso: interfaz/venv/bin/python control/simulacion/figuras_sim_montaje31.py"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
S = os.path.join(AQUI, "salida_montaje31")
FIG = os.path.join(RAIZ, "reportes", "figuras")
C = {40: "#257de0", 60: "#f47230", 80: "#00b894"}
TXT, GRIS = "#222222", "#9c9c9c"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRIS, "axes.labelcolor": TXT, "xtick.color": TXT,
                     "ytick.color": TXT, "axes.grid": True, "grid.color": "#e6e6e6", "figure.facecolor": "white",
                     "axes.facecolor": "white", "axes.spines.top": False, "axes.spines.right": False})
R = json.load(open(os.path.join(S, "resumen.json")))

# ---------------------------------------------------------------- figura 1: descenso y velocidad
fig, ax = plt.subplots(1, 3, figsize=(16, 5.2))
a = ax[0]
re = np.load(os.path.join(S, "real37_80.npz")); v = np.load(os.path.join(S, "val37_80.npz"))
a.plot(re["t"] / re["t"][-1] * 100, re["comp"], color=TXT, lw=2.2, label="Medido (pisada 6 real, 2026-11-19)")
a.plot(v["tB"] / v["tB"][-1] * 100, v["cB"], color=C[40], lw=2, label="Modelo B (calibrado con pisadas reales)")
a.plot(v["tA"] / v["tA"][-1] * 100, v["cA"], color=C[60], lw=2, ls="--", label="Modelo A (Ensayo A interpolado por ángulo)")
a.set_title("A. ¿Qué modelo sirve? Montaje 37, 80 kg, x10\n(descenso que ordenó el lazo desde el contacto)", fontsize=10.5)
a.set_xlabel("Apoyo [%]"); a.set_ylabel("Descenso ordenado de Y desde el contacto [mm]")
a.legend(fontsize=8.5, loc="upper left", frameon=False)

a = ax[1]
for kg in (40, 60, 80):
    d = {s: np.load(os.path.join(S, f"demanda_B_s{s}_{kg}.npz")) for s in (0.7, 1.0, 1.3)}
    a.fill_between(d[1.0]["fr"] * 100, d[1.3]["D"], d[0.7]["D"], color=C[kg], alpha=0.15, lw=0)
    a.plot(d[1.0]["fr"] * 100, d[1.0]["D"], color=C[kg], lw=2, label=f"{kg} kg")
    z = np.load(os.path.join(S, f"lazo_B_s1.0_{kg}_A_vigente.npz"))
    a.plot(z["t_9"] / z["t_9"][-1] * 100, z["comp_9"], color=C[kg], lw=1.2, ls=":")
a.axhline(60, color="#d03b3b", lw=1.5, ls="--")
a.text(1, 61.5, "tope compresion_max_mm = 60 mm", ha="left", color="#d03b3b", fontsize=8.5)
a.set_ylim(-5, 108)
a.set_title("B. Montaje 31: descenso desde el contacto\n(línea = rigidez supuesta; franja = rigidez ×0.7 a ×1.3)", fontsize=10.5)
a.set_xlabel("Apoyo [%]"); a.set_ylabel("Descenso de Y desde el contacto [mm]")
h = a.get_legend_handles_labels()
a.plot([], [], color=GRIS, ls="-", label="seguimiento perfecto de la referencia")
a.plot([], [], color=GRIS, ls=":", label="lazo simulado, pisada 10")
a.legend(fontsize=8.5, loc="upper right", frameon=False, ncol=2)

a = ax[2]
for kg in (40, 60, 80):
    d = np.load(os.path.join(S, f"demanda_B_s1.0_{kg}.npz"))
    a.plot(d["fr"] * 100, d["vel"], color=C[kg], lw=1.8, label=f"{kg} kg")
a.axhline(112.5, color="#d03b3b", lw=1.5, ls="--"); a.axhline(-112.5, color="#d03b3b", lw=1.5, ls="--")
a.text(99, 118, "techo 9000 pasos/s = 112 mm/s", ha="right", color="#d03b3b", fontsize=8.5)
a.set_xlim(0, 100); a.set_ylim(-150, 350)
a.set_title("C. Montaje 31: velocidad de Y que exige la referencia\n(rigidez supuesta; + = bajar)", fontsize=10.5)
a.set_xlabel("Apoyo [%]"); a.set_ylabel("Velocidad de Y [mm/s]   (×80 = pasos/s)")
a.legend(fontsize=8.5, frameon=False)
fig.suptitle("Simulación del lazo de Fz con el montaje 31 cm (pie_pasivo_1, x10, talla 174, referencia Gutenberg 1.40 m/s)",
             fontsize=12.5, color=TXT, x=0.01, ha="left")
fig.text(0.01, 0.005, "Solo simulación. Descenso y velocidad = ORDENADOS por el lazo (contador), no medidos. Modelo B: geometría y "
         "complianza ajustadas a las 2 últimas pisadas de 5 series reales de montaje 37 (40–80 kg, 2026-11-19)\ny escaladas por k37/k31 del Ensayo A por ángulo "
         "(talón ×3.26, plano ×1.50, punta ×1.26; supuesto).\nFranja: rigidez ×0.7–×1.3. Modelo A (pedido): curvas del Ensayo A "
         "(≤150 N) interpoladas por ángulo y endurecidas con la forma de la tabla dinámica; descartado porque sobreestima ×3.6 el "
         "descenso real de montaje 37.\nRetardo 19 ms, τ 10 ms (Ensayo B), periodo 13 ms, Kp 8 (≤65 kg)/5, ff 0.7, adelanto ILC 30 ms.",
         fontsize=7.8, color="#555555", va="bottom")
fig.tight_layout(rect=(0, 0.12, 1, 0.94))
fig.savefig(os.path.join(FIG, "2026-12-01_sim_montaje31_descenso_y_velocidad.png"), dpi=150)

# ---------------------------------------------------------------- figura 2: error, curva y ganancia
fig, ax = plt.subplots(1, 3, figsize=(16, 5.2))
a = ax[0]
for kg in (40, 60, 80):
    for nombre, ls, lab in (("A_vigente", "-", "vigente (k 15.3)"), ("param37", "--", "montaje 37 (k 26.4)")):
        y = [x["rmse_bw"] for x in R["lazo"][f"B_s1.0_{kg}_{nombre}"]]
        lo = [x["rmse_bw"] for x in R["lazo"][f"B_s1.3_{kg}_{nombre}"]]
        hi = [x["rmse_bw"] for x in R["lazo"][f"B_s0.7_{kg}_{nombre}"]]
        if nombre == "A_vigente":
            a.fill_between(range(1, 11), lo, hi, color=C[kg], alpha=0.12, lw=0)
        a.plot(range(1, 11), y, color=C[kg], ls=ls, lw=2 if ls == "-" else 1.4, marker="o" if ls == "-" else None, ms=4)
a.axhline(5, color=GRIS, lw=1, ls="-.")
a.text(1.1, 4.3, "umbral propuesto 5 %BW", ha="left", fontsize=8, color="#555555")
for kg in (40, 60, 80):
    a.plot([], [], color=C[kg], lw=2, label=f"{kg} kg")
a.plot([], [], color=GRIS, ls="-", marker="o", ms=4, label="parámetros vigentes (opción A)")
a.plot([], [], color=GRIS, ls="--", label="parámetros de montaje 37")
a.legend(fontsize=8.5, frameon=False)
a.set_xticks(range(1, 11)); a.set_ylim(0, 18)
a.set_title("A. Error por pisada con ILC (modelo B)\n(franja = rigidez ×0.7 a ×1.3, solo vigente)", fontsize=10.5)
a.set_xlabel("Pisada"); a.set_ylabel("RMSE sobre toda la curva [%BW]")

a = ax[1]
for nombre, col, ls, lab in (("A_vigente", C[80], "-", "Fz simulada, parámetros vigentes"),
                             ("param37", C[60], "--", "Fz simulada, parámetros de montaje 37")):
    z = np.load(os.path.join(S, f"lazo_B_s1.0_80_{nombre}.npz"))
    if nombre == "A_vigente":
        a.plot(z["t_9"], z["r_9"], color=TXT, lw=2.2, label="Referencia (80 kg)")
    a.plot(z["t_9"], z["F_9"], color=col, lw=1.6, ls=ls, label=lab)
TOPE = 1.25 * 1.178 * 80 * 9.81
a.axhline(TOPE, color="#d03b3b", lw=1.3, ls="--")
a.text(6.1, TOPE + 15, "tope de fuerza por defecto (1.25 × pico)", ha="right", fontsize=8, color="#d03b3b")
a.set_ylim(0, 1300)
a.set_title("B. Pisada 10, 80 kg, montaje 31 (modelo B, rigidez supuesta)\nsobrepaso en el 1.er pico (en la pisada 1 llega a 1217 N)", fontsize=10.5)
a.set_xlabel("Tiempo desde el contacto [s]  (apoyo de 6.1 s a x10)"); a.set_ylabel("Fz [N]")
a.legend(fontsize=8.5, frameon=False, loc="lower center")

a = ax[2]
for nombre, col, ls, lab in (("A_vigente", C[80], "-", "montaje 31, parámetros vigentes"),
                             ("param37", C[60], "--", "montaje 31, parámetros de montaje 37")):
    e = np.load(os.path.join(S, f"estab_{nombre}_40.npz"))
    a.plot(e["fr"] * 100, e["L"], color=col, ls=ls, lw=2, label=lab)
e = np.load(os.path.join(S, "estab_m37hw_40.npz"))
a.plot(e["fr"] * 100, e["L"], color=GRIS, lw=2, label="montaje 37 con sus parámetros (ya probado en hardware)")
a.axhline(8, color=GRIS, lw=1, ls="-.")
a.text(1, 8.2, "Kp = 8 1/s (ganancia de diseño a 40 kg)", fontsize=8, color="#555555")
a.set_ylim(0, 10)
a.set_title("C. Rapidez del lazo a lo largo del apoyo, 40 kg\n(L = Kp_ef·k_real/k_asumido; más alto = más agresivo)", fontsize=10.5)
a.set_xlabel("Apoyo [%]"); a.set_ylabel("Ganancia de lazo L [1/s]")
a.legend(fontsize=8.5, frameon=False, loc="lower right")
fig.suptitle("Lazo de Fz con el montaje 31 cm: error esperado y riesgo de oscilación (simulación, x10, talla 174)",
             fontsize=12.5, color=TXT, x=0.01, ha="left")
fig.text(0.01, 0.005, "Solo simulación, modelo B (ver figura de descenso). %BW = % del peso corporal; RMSE y r sobre TODA la curva "
         "de Fz. Kp 8 (40–60 kg) y 5 (80 kg) con Kp programado, ff 0.7, adelanto ILC 30 ms, v_max 9000 pasos/s, periodo 13 ms, "
         "retardo 19 ms, τ 10 ms, ruido 2 N.\nSin modo mecánico de 4–7 Hz, sin histéresis ni deslizamiento del pie. El modelo "
         "sobreestimó el RMSE real de montaje 37 en 0.2–0.9 %BW. L de C con F = referencia; margen de fase ≥ 75° en todos los casos.",
         fontsize=7.8, color="#555555", va="bottom")
fig.tight_layout(rect=(0, 0.07, 1, 0.94))
fig.savefig(os.path.join(FIG, "2026-12-01_sim_montaje31_error_y_estabilidad.png"), dpi=150)
print("ok")
