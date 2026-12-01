"""Figura presentable sola: Ensayo A (rigidez k por angulo sagital) montaje 37 cm (2026-11-05) vs 31 cm (2026-12-01).
Mismo pie pasivo, misma rutina (ensayo_A_rigidez.py). Usa leer()/k_por_bandas igual que comparar_k_por_angulo.py."""
import sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parent)); from ajuste_k import k_por_bandas
R = Path(__file__).resolve().parent / "resultados"
CORRIDAS = [  # (condicion, montaje, archivo)
    ("Talón", 37, "ensayo_A_ang11.14_talon_20261105_160831.csv"),
    ("Plano", 37, "ensayo_A_ang0_plana_20261105_162448.csv"),
    ("Punta", 37, "ensayo_A_ang-37.3_punta_20261105_164410.csv"),
    ("Talón", 31, "ensayo_A_ang11.59_talon_montaje31_20261201_160739.csv"),
    ("Plano", 31, "ensayo_A_ang0_plana_montaje31_20261201_155641.csv"),
    ("Punta", 31, "ensayo_A_ang-37.55_punta_montaje31_20261201_161159.csv")]
ANG = {37: {"Talón": "+11.1°", "Plano": "0°", "Punta": "−37.3°"}, 31: {"Talón": "+11.6°", "Plano": "0°", "Punta": "−37.6°"}}
COL = {"Talón": "#1f77b4", "Plano": "#d62728", "Punta": "#2ca02c"}
def leer(f):
    fase, mm, F = [], [], []
    for l in open(f):
        if l.startswith("#") or l.startswith("t_s"): continue
        p = l.strip().split(",")
        if len(p) == 4: fase.append(p[1]); mm.append(float(p[2])); F.append(float(p[3]))
    return fase, mm, F
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 5.6), facecolor="white", gridspec_kw={"width_ratios": [1.5, 1]})
k = {}
for cond, mon, arch in CORRIDAS:
    fase, mm, F = leer(R / arch)
    baj = sorted((m, v) for m, v, ph in zip(mm, F, fase) if ph == "fino" and v >= 0)
    k[(cond, mon)] = k_por_bandas([p[0] for p in baj], [p[1] for p in baj])["todo >=8 N"][0]
    c0 = next(m for m, v in baj if v >= 3.0)
    ax.plot([m - c0 for m, v in baj], [v for m, v in baj], "-" if mon == 31 else "--", lw=2 if mon == 31 else 1.3,
            color=COL[cond], alpha=1 if mon == 31 else .6, label=f"{cond} {ANG[mon][cond]}, montaje {mon} cm")
ax.set_xlabel("Penetración desde el contacto [mm]"); ax.set_ylabel("Fuerza vertical Fz [N]"); ax.set_xlim(left=-1); ax.set_ylim(0, 110)
ax.set_title("Curva fuerza–penetración (bajada)"); ax.grid(alpha=.3); ax.legend(fontsize=9, loc="upper right")
x = range(3); w = .38
for i, mon in enumerate((37, 31)):
    vals = [k[(c, mon)] for c in ("Talón", "Plano", "Punta")]
    b = bx.bar([j + (i - .5) * w for j in x], vals, w, color=["#9ecae1", "#fcae91", "#a1d99b"] if mon == 37 else [COL[c] for c in ("Talón", "Plano", "Punta")],
               edgecolor="black", lw=.6, label=f"montaje {mon} cm" + (" (2026-11-05)" if mon == 37 else " (2026-12-01)"))
    for r, v in zip(b, vals): bx.text(r.get_x() + r.get_width() / 2, v + .4, f"{v:.1f}", ha="center", fontsize=10)
bx.set_xticks(list(x)); bx.set_xticklabels(["Talón", "Plano", "Punta"]); bx.set_ylabel("Rigidez k [N/mm] (ajuste lineal, Fz ≥ 8 N)")
bx.set_title("Rigidez de contacto por posición del pie"); bx.grid(axis="y", alpha=.3); bx.legend(fontsize=9, title="claros = 37 cm, oscuros = 31 cm", title_fontsize=8)
fig.suptitle("Ensayo A: con el montaje de 31 cm el mismo pie pasivo es más blando en talón (≈3×) y plano (≈1.5×),\ny en punta es más blando a baja carga (8–40 N: 1.0 vs 2.1 N/mm)", fontsize=12)
fig.text(.01, .01, "Una pasada por condición. Penetración = desplazamiento ORDENADO del eje vertical (80 pasos/mm), no medido. Ángulo sagital estimado por pasos\n"
         "(convención del simulador: + = pie adelante/talón abajo). Tope 100 N en talón/punta, 150 N en plano. Línea continua = 31 cm, discontinua = 37 cm.", fontsize=8)
fig.tight_layout(rect=(0, .06, 1, .92))
out = Path(__file__).resolve().parents[2] / "reportes/figuras/2026-12-01_comparacion_k_montaje37_vs_31_claro.png"; fig.savefig(out, dpi=130); print("guardado", out)
