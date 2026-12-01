"""Simulación del lazo de Fz (eje Y) con el MONTAJE 31 cm y rigidez que depende del ÁNGULO a lo largo del apoyo.
SOLO SIMULACIÓN (no abre puertos ni toca hardware). 2026-12-01.

Preguntas (reportes/2026-12-01_simulacion_lazo_fz_montaje31.md):
  1. velocidad de Y que exige la referencia a 40/60/80 kg, x10;  2. descenso ordenado desde el contacto (tope 60 mm);
  3. RMSE %BW y r en pisadas 1-10 con ILC, parámetros vigentes (opción A) vs los de montaje 37;  4. riesgo de oscilación.

PLANTA (supuestos marcados):
  - Curva fuerza-penetración por condición (talón/plano/punta) = bajada 'fino' del Ensayo A (montaje 31: 2026-12-01; montaje 37:
    2026-11-05). delta = 0 en F = 8 N (umbral de contacto del lazo). Por encima de la última fuerza medida (100-155 N):
    k_tangente(F) = k_final_medido * Ktabla(F)/Ktabla(F_final) * s  (SUPUESTO: se endurece con la carga en la misma proporción
    relativa que la tabla dinámica medida con montaje 37 el 2026-11-19 -- la tabla x0.667 de la interfaz tiene la misma forma);
    s barre 0.7 / 1.0 / 1.3 (rampa de 300 N para que no haya salto).
  - Ángulo -> mezcla lineal de las COMPLIANCIAS delta_c(F) entre talón (+11.6) y plano (0) y entre plano y punta (-37.5)
    (SUPUESTO, no medido a ángulos intermedios). Ángulo(t) de la trayectoria Control_apoyo_talla174_montaje{31,37}.csv.
  - Geometría: variante 'sin' (la altura del punto de contacto no cambia al rotar) y 'Ytraj' (la columna Y de la trayectoria
    = bajada geométrica que el generador de trayectorias usa para mantener el contacto; en el lazo cerrado Y va plana, así que el
    lazo debe hacer ese recorrido además de la compresión). Ninguna está medida; se comparan contra pisadas reales de montaje 37.
  - Servo: retardo comando->Fz total 19 ms (Ensayo B 2026-11-18: 15-23 ms) repartido 12 ms actuación + 7 ms medición;
    primer orden tau 10 ms (Ensayo B: 3-14 ms). Ruido de Fz filtrado sigma 2 N (supuesto: mediana de 7 de un ruido crudo 4-5 N).
  - Sin histéresis (Ensayo A: 22-29 %), sin modo mecánico de ~4-7 Hz, sin deslizamiento del pie.
LAZO: copia fiel de interfaz/src/fz/fz_loop.py (FzLoop.pisada) con periodo 13 ms (medido en los logs de la interfaz 2026-11-19),
  kp_programado, ff=0.7, adelanto ILC 30 ms; ILC = ControlFzILC/ILCController de la interfaz (importados, sin modificarlos).
Uso: interfaz/venv/bin/python control/simulacion/sim_lazo_fz_montaje31.py
"""
import csv, glob, json, os, sys
import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INTERFAZ = os.path.join(RAIZ, "interfaz")
sys.path.insert(0, INTERFAZ)
from src.fz.fz_ilc import ControlFzILC  # noqa: E402  (solo lectura, no se modifica)

RES = os.path.join(RAIZ, "control", "identificacion", "resultados")
TRAY = os.path.join(INTERFAZ, "data", "trajectories")
SALIDA = os.path.join(RAIZ, "control", "simulacion", "salida_montaje31")
os.makedirs(SALIDA, exist_ok=True)

G = 9.81
PASOS_MM = 80.0
TAB_F = np.array([100.0, 300.0, 500.0, 700.0])
TAB37 = np.array([19.5, 34.5, 48.0, 54.0])                    # medida 2026-11-19 (montaje 37), fz_loop.py
TAB31 = np.array([round(k * 15.3 / 23.0, 1) for k in TAB37])   # = interfaz vigente (opción A)

ENSAYOS = {
    31: {"talon": ("ensayo_A_ang11.59_talon_montaje31_20261201_160739.csv", 11.59),
         "plano": ("ensayo_A_ang0_plana_montaje31_20261201_155641.csv", 0.0),
         "punta": ("ensayo_A_ang-37.55_punta_montaje31_20261201_161159.csv", -37.55)},
    37: {"talon": ("ensayo_A_ang11.14_talon_20261105_160831.csv", 11.14),
         "plano": ("ensayo_A_ang0_plana_20261105_162448.csv", 0.0),
         "punta": ("ensayo_A_ang-37.3_punta_20261105_164410.csv", -37.3)},
}
F_GRID = np.linspace(0.0, 1600.0, 1601)


def leer_fino(nombre):
    mm, F = [], []
    with open(os.path.join(RES, nombre)) as f:
        for fila in csv.reader(l for l in f if not l.startswith("#")):
            if len(fila) >= 4 and fila[1] == "fino":
                mm.append(float(fila[2])); F.append(float(fila[3]))
    return np.array(mm), np.array(F)


def complianza(nombre, s=1.0, f_contacto=8.0):
    """delta(F) [mm] sobre F_GRID, delta(8 N) = 0. Devuelve (delta, info)."""
    mm, F = leer_fino(nombre)
    Fm = np.maximum.accumulate(F)
    keep = np.r_[True, np.diff(Fm) > 0]
    mm, Fm = mm[keep], Fm[keep]
    k_ini = np.polyfit(mm[:4], Fm[:4], 1)[0]
    f_end = Fm[-1]
    sel = Fm >= 0.7 * f_end
    k_end = np.polyfit(mm[sel], Fm[sel], 1)[0]
    # punto de 8 N
    if Fm[0] > f_contacto:
        d8 = mm[0] - (Fm[0] - f_contacto) / k_ini
    else:
        d8 = np.interp(f_contacto, Fm, mm)
    delta = np.empty_like(F_GRID)
    lo = F_GRID < Fm[0]
    delta[lo] = mm[0] - (Fm[0] - F_GRID[lo]) / k_ini
    med = (F_GRID >= Fm[0]) & (F_GRID <= f_end)
    delta[med] = np.interp(F_GRID[med], Fm, mm)
    hi = F_GRID > f_end
    r_end = np.interp(f_end, TAB_F, TAB37)
    k_hi = k_end * np.interp(F_GRID[hi], TAB_F, TAB37) / r_end * (1 + (s - 1) * np.minimum(1.0, (F_GRID[hi] - f_end) / 300.0))
    dF = F_GRID[1] - F_GRID[0]
    delta[hi] = mm[-1] + np.cumsum(dF / k_hi)
    delta -= d8
    return delta, {"k_ini": float(k_ini), "k_end": float(k_end), "F_end": float(f_end)}


def trayectoria(montaje, talla=174):
    d = np.genfromtxt(os.path.join(TRAY, f"Control_apoyo_talla{talla}_montaje{montaje}.csv"), delimiter=";",
                      skip_header=1, usecols=(0, 1, 2, 3))
    return d[:, 0], d[:, 2] * 10.0, d[:, 3]          # t [s], Y [mm], ángulo [deg]


class Planta:
    def __init__(self, montaje, s=1.0, geo="sin", talla=174):
        self.curvas = {}
        self.info = {}
        for c, (nombre, ang) in ENSAYOS[montaje].items():
            self.curvas[c], self.info[c] = complianza(nombre, s)
            self.info[c]["ang"] = ang
        self.ang_t = ENSAYOS[montaje]["talon"][1]
        self.ang_p = ENSAYOS[montaje]["punta"][1]
        self.tt, self.ytraj, self.ang = trayectoria(montaje, talla)
        self.geo = geo

    def delta_grid(self, th):
        if th >= 0:
            w = min(1.0, th / self.ang_t)
            return (1 - w) * self.curvas["plano"] + w * self.curvas["talon"]
        w = min(1.0, th / self.ang_p)
        return (1 - w) * self.curvas["plano"] + w * self.curvas["punta"]

    def angulo(self, frac):
        return float(np.interp(frac * self.tt[-1], self.tt, self.ang))

    def geo_mm(self, frac):
        """Bajada geométrica adicional que necesita el eje Y (mm, + = bajar) respecto del inicio."""
        if self.geo == "sin":
            return 0.0
        return -float(np.interp(frac * self.tt[-1], self.tt, self.ytraj))

    def fuerza(self, frac, descenso):
        dg = self.delta_grid(self.angulo(frac))
        d = descenso - self.geo_mm(frac)
        if d <= dg[0]:
            return 0.0
        return float(np.interp(d, dg, F_GRID))

    def descenso_req(self, frac, F):
        return float(np.interp(max(F, 0.0), F_GRID, self.delta_grid(self.angulo(frac)))) + self.geo_mm(frac)

    def k_tan(self, frac, F):
        dg = self.delta_grid(self.angulo(frac))
        i = int(np.clip(np.searchsorted(F_GRID, F), 1, len(F_GRID) - 1))
        return (F_GRID[i] - F_GRID[i - 1]) / max(dg[i] - dg[i - 1], 1e-9)


# ------------------------------------------------------------------ MODELO B: calibrado con pisadas REALES de montaje 37
SERIES37 = {40: ("20261119_111244_Control_apoyo_talla170_montaje37", 5), 60: ("20261119_112242_Control_apoyo_talla170_montaje37", 5),
            75: ("20261119_112547_Control_apoyo_talla170_montaje37", 5), 80: ("20261119_113006_Control_apoyo_talla170_montaje37", 10),
            "80b": ("20261119_113607_Control_apoyo_talla174_montaje37", 6)}
LOGS = os.path.expanduser("~/Projects/gaitsim-control/logs/fz")
_dF = F_GRID[1] - F_GRID[0]
DELTA_TAB = np.r_[0.0, np.cumsum(_dF / np.interp(F_GRID[1:], TAB_F, TAB37))]   # integral dF/Ktabla37(F), mm
# relación de complianza montaje31/montaje37 por condición = k37/k31 ("todo >= 8 N" del Ensayo A; reportes/2026-12-01_ensayo_A_montaje31.md)
RHO = {"talon": 26.4 / 8.1, "plano": 23.0 / 15.3, "punta": 2.4 / 1.9}


def calibrar_b(n_bins=50, ultimas=2, suav=5):
    """Por cada tramo del apoyo: descenso_ordenado = g(f) + a(f) * DELTA_TAB(F) (mínimos cuadrados con las últimas pisadas
    de 40/60/75/80/80 kg de montaje 37). g = parte geométrica (no depende de la carga), a = complianza relativa a la tabla."""
    filas = []
    for kg, (pref, n) in SERIES37.items():
        for p in range(n - ultimas + 1, n + 1):
            d = np.genfromtxt(os.path.join(LOGS, f"{pref}_p{p}.csv"), delimiter=",", names=True)
            dt = np.diff(np.r_[0, d["t_s"]])
            comp = np.cumsum(-d["vel_pasos_s"] * dt) / PASOS_MM
            fr = d["t_s"] / d["t_s"][-1]
            filas.append(np.c_[fr, np.maximum(d["Fz_N"], 0), comp])
    X = np.vstack(filas)
    bins = np.linspace(0, 1, n_bins + 1)
    g, a, res, fc = [], [], [], []
    for i in range(n_bins):
        m = (X[:, 0] >= bins[i]) & (X[:, 0] < bins[i + 1])
        A = np.c_[np.ones(m.sum()), np.interp(X[m, 1], F_GRID, DELTA_TAB)]
        coef, *_ = np.linalg.lstsq(A, X[m, 2], rcond=None)
        g.append(coef[0]); a.append(max(coef[1], 0.2)); fc.append((bins[i] + bins[i + 1]) / 2)
        res.append(float(np.sqrt(np.mean((A @ coef - X[m, 2]) ** 2))))
    w = np.ones(suav) / suav
    lisa = lambda x: np.convolve(np.r_[[x[0]] * (suav // 2), x, [x[-1]] * (suav // 2)], w, "valid")
    return np.array(fc), lisa(np.array(g)), lisa(np.array(a)), np.array(res)


class PlantaB:
    """descenso = g(f) + a37(f) * rho(angulo)/s * DELTA_TAB(F).  s = factor de rigidez (0.7 / 1 / 1.3); montaje 37: rho = 1."""
    def __init__(self, montaje=31, s=1.0, geo=1.0, talla=174, calib=None):
        self.fc, self.g, self.a, self.res = calib if calib is not None else calibrar_b()
        self.tt, _, self.ang = trayectoria(montaje, talla)
        self.m, self.s, self.geo = montaje, s, geo
        self.ang_t, self.ang_p = ENSAYOS[31]["talon"][1], ENSAYOS[31]["punta"][1]
        n = 400
        self._fr = np.linspace(0, 1, n)
        self._g = np.interp(self._fr, self.fc, self.g) * geo
        self._a = np.array([np.interp(f, self.fc, self.a) * self.rho(self.angulo(f)) / s for f in self._fr])

    def rho(self, th):
        if self.m == 37:
            return 1.0
        if th >= 0:
            w = min(1.0, th / self.ang_t); return (1 - w) * RHO["plano"] + w * RHO["talon"]
        w = min(1.0, th / self.ang_p); return (1 - w) * RHO["plano"] + w * RHO["punta"]

    def angulo(self, frac):
        return float(np.interp(frac * self.tt[-1], self.tt, self.ang))

    def _ga(self, frac):
        return float(np.interp(frac, self._fr, self._g)), float(np.interp(frac, self._fr, self._a))

    def fuerza(self, frac, descenso):
        g, a = self._ga(frac)
        x = (descenso - g) / a
        return 0.0 if x <= 0 else float(np.interp(x, DELTA_TAB, F_GRID))

    def descenso_req(self, frac, F):
        g, a = self._ga(frac)
        return g + a * float(np.interp(max(F, 0.0), F_GRID, DELTA_TAB))

    def k_tan(self, frac, F):
        _, a = self._ga(frac)
        return float(np.interp(max(F, 0.0), TAB_F, TAB37)) / a


# ------------------------------------------------------------------ lazo (copia de FzLoop.pisada, en tiempo simulado)
def kp_prog(kp, f, k_as, tab):
    f = max(f, 0.0)
    k = float(np.interp(f, TAB_F, tab))
    return kp * min(1.0, k_as / k)


def kp_sugerido(kg):
    return 8.0 if kg <= 65 else 5.0                       # fz_control_screen.py


def simular(planta, peso_kg, k_as, tab, n_pisadas=10, ff=0.7, adel_ms=30.0, kp=None, v_max=9000, escala=10.0,
            tc=0.013, d_act=0.012, d_med=0.007, tau=0.010, sigma=2.0, semilla=0):
    rng = np.random.default_rng(semilla)
    kp = kp_sugerido(peso_kg) if kp is None else kp
    dur = planta.tt[-1] * escala
    W = peso_kg * G
    ctrl = ControlFzILC(W, duracion_s=dur, rigidez_n_por_mm=k_as)
    ctrl.ilc.m = int(round(adel_ms / 1000.0 / (dur / ctrl.n)))
    dtp = 0.001
    n_pl = int(round(dur / dtp))
    out = []
    for p in range(n_pisadas):
        r_corr = ctrl.ref_bw / 100.0 * W + ctrl.ilc.delta
        dr_corr = np.gradient(r_corr, dur / ctrl.n)
        y = 0.0; v = 0.0                          # y = descenso real desde el contacto (mm), v en mm/s (+ = bajar)
        hist_cmd = []                              # (t, v_cmd mm/s bajar)
        F_hist = np.zeros(n_pl + 1)
        T, R, Fm, U, COMP, FT = [], [], [], [], [], []
        comp = 0.0
        t_sig = 0.0
        v_cmd_act = 0.0
        ic = 0
        for j in range(n_pl + 1):
            t = j * dtp
            frac = t / dur
            F_hist[j] = planta.fuerza(min(frac, 1.0), y)
            if t >= t_sig - 1e-12 and t < dur:
                jm = max(0, j - int(round(d_med / dtp)))
                f = F_hist[jm] + rng.normal(0, sigma)
                idx = min(ctrl.n - 1, int(t / dur * ctrl.n))
                r = ctrl.ref_bw[idx] / 100.0 * W
                d = ctrl.ilc.delta[idx]
                e = (r + d) - f
                u = -kp_prog(kp, f, k_as, tab) * e * PASOS_MM / k_as
                if ff > 0:
                    k_r = float(np.interp(max(r + d, 0.0), TAB_F, tab))
                    u += -ff * dr_corr[idx] * PASOS_MM / k_r
                u = int(round(max(-v_max, min(v_max, u))))
                comp += -u * tc / PASOS_MM
                hist_cmd.append((t, -u / PASOS_MM))
                T.append(t); R.append(r); Fm.append(f); U.append(u); COMP.append(comp); FT.append(F_hist[j])
                ic += 1
                t_sig = ic * tc
            # actuador: comando vigente con retardo d_act, primer orden
            t_ef = t - d_act
            while hist_cmd and len(hist_cmd) > 1 and hist_cmd[1][0] <= t_ef:
                hist_cmd.pop(0)
            v_obj = hist_cmd[0][1] if (hist_cmd and hist_cmd[0][0] <= t_ef) else 0.0
            if t >= dur:
                v_obj = 0.0
            v += (v_obj - v) * dtp / tau
            y += v * dtp
        T, R, Fm, U, COMP, FT = map(np.array, (T, R, Fm, U, COMP, FT))
        ctrl.registrar_medicion(T, Fm)
        err = R - FT
        out.append({"pisada": p + 1, "t": T, "r": R, "F": FT, "u": U, "comp": COMP,
                    "rmse_n": float(np.sqrt(np.mean(err ** 2))), "rmse_bw": float(np.sqrt(np.mean(err ** 2)) / W * 100),
                    "r_pearson": float(np.corrcoef(R, FT)[0, 1]), "comp_max": float(COMP.max()),
                    "t_comp_max": float(T[np.argmax(COMP)] / dur * 100),
                    "vmax_bajar": float(max(0, -U.min())), "vmax_subir": float(max(0, U.max())),
                    "n_sat": int(np.sum(np.abs(U) >= v_max - 1)),
                    "osc_hf_n": float(np.std(np.diff(FT, 2)))})
    return out


def demanda(planta, peso_kg, escala=10.0, n=2000):
    """Descenso y velocidad de Y que exige la referencia (seguimiento perfecto, sin lazo)."""
    from src.fz.fz_ilc import curva_objetivo_fz
    ref = curva_objetivo_fz("gutenberg", 200)
    W = peso_kg * G
    dur = planta.tt[-1] * escala
    fr = np.linspace(0, 1, n, endpoint=False)
    r = np.interp(fr, np.arange(200) / 200, ref) / 100 * W
    D = np.array([planta.descenso_req(f, max(x, 8.0)) for f, x in zip(fr, r)])
    D -= D[0]
    vel = np.gradient(D, dur / n)
    return fr, r, D, vel


def estabilidad(planta, peso_kg, k_as, tab, escala=10.0, retardo=0.019 + 0.0065, tau=0.010):
    """Ganancia de lazo L = Kp_eff * k_real/k_as y margen de fase (servo integrador + retardo + primer orden) a lo largo
    del apoyo, con F = referencia."""
    fr, r, _, _ = demanda(planta, peso_kg, escala, n=400)
    kp = kp_sugerido(peso_kg)
    wc, mf, ratio = [], [], []
    for f, F in zip(fr, r):
        F = max(F, 8.0)
        kr = planta.k_tan(f, F)
        L = kp_prog(kp, F, k_as, tab) * kr / k_as
        wc.append(L); ratio.append(kr / k_as)
        mf.append(90 - np.degrees(L * retardo) - np.degrees(np.arctan(L * tau)))
    return fr, np.array(wc), np.array(mf), np.array(ratio)


def _limpio(sim):
    return [{k: v for k, v in x.items() if not isinstance(v, np.ndarray)} for x in sim]


def _linea(sim):
    return (f"rmse%BW p1 {sim[0]['rmse_bw']:.2f} p5 {sim[min(4, len(sim)-1)]['rmse_bw']:.2f} pN {sim[-1]['rmse_bw']:.2f} "
            f"rN {sim[-1]['r_pearson']:.4f} comp_max {max(x['comp_max'] for x in sim):.1f} "
            f"v {max(x['vmax_bajar'] for x in sim):.0f}/{max(x['vmax_subir'] for x in sim):.0f} sat {sum(x['n_sat'] for x in sim)} "
            f"osc {sim[-1]['osc_hf_n']:.2f}")


if __name__ == "__main__":
    import time
    t0 = time.time()
    R = {"modeloA": {}, "modeloB": {}}
    calib = calibrar_b()
    R["calibB"] = {"f": calib[0].tolist(), "g": calib[1].tolist(), "a": calib[2].tolist(), "res_mm": calib[3].tolist()}
    print("calib B: residuo mm mediana %.2f max %.2f" % (np.median(calib[3]), calib[3].max()))
    # ============ VALIDACIÓN con pisadas reales de montaje 37 (ff 0, adelanto 0, k_as 26.4, tabla 37: como el 2026-11-19)
    reales = {40: ("20261119_111244_Control_apoyo_talla170_montaje37", 170, 5),
              60: ("20261119_112242_Control_apoyo_talla170_montaje37", 170, 5),
              80: ("20261119_113607_Control_apoyo_talla174_montaje37", 174, 6)}
    R["validacion37"] = {}
    for kg, (pref, talla, npis) in reales.items():
        real = []
        for p in range(1, npis + 1):
            d = np.genfromtxt(os.path.join(LOGS, f"{pref}_p{p}.csv"), delimiter=",", names=True)
            dt = np.diff(np.r_[0, d["t_s"]]); comp = np.cumsum(-d["vel_pasos_s"] * dt) / PASOS_MM
            err = d["objetivo_N"] - d["Fz_N"]
            real.append({"rmse_bw": float(np.sqrt(np.mean(err ** 2)) / (kg * G) * 100),
                         "r": float(np.corrcoef(d["objetivo_N"], d["Fz_N"])[0, 1]), "comp_max": float(comp.max()),
                         "vmax_bajar": float(-d["vel_pasos_s"].min()), "vmax_subir": float(d["vel_pasos_s"].max())})
        np.savez(os.path.join(SALIDA, f"real37_{kg}.npz"), t=d["t_s"], comp=comp, F=d["Fz_N"], r=d["objetivo_N"])
        v = {"real": real}
        simA = simular(Planta(37, 1.0, "sin", talla), kg, 26.4, TAB37, n_pisadas=npis, ff=0.0, adel_ms=0.0)
        simB = simular(PlantaB(37, 1.0, 1.0, talla, calib), kg, 26.4, TAB37, n_pisadas=npis, ff=0.0, adel_ms=0.0)
        v["A"], v["B"] = _limpio(simA), _limpio(simB)
        np.savez(os.path.join(SALIDA, f"val37_{kg}.npz"), tA=simA[-1]["t"], cA=simA[-1]["comp"], tB=simB[-1]["t"], cB=simB[-1]["comp"],
                 FB=simB[-1]["F"], rB=simB[-1]["r"])
        R["validacion37"][kg] = v
        print(f"VALID 37 {kg} kg  REAL: rmse%BW p1 {real[0]['rmse_bw']:.2f} pN {real[-1]['rmse_bw']:.2f} r {real[-1]['r']:.4f} "
              f"comp {real[-1]['comp_max']:.1f} v {real[-1]['vmax_bajar']:.0f}/{real[-1]['vmax_subir']:.0f}")
        print(f"   A: {_linea(simA)}\n   B: {_linea(simB)}", flush=True)
    # ============ PREGUNTAS 1-2: demanda de la referencia (seguimiento perfecto)
    for nombre, mk in (("A", lambda s: Planta(31, s, "sin")), ("B", lambda s: PlantaB(31, s, 1.0, 174, calib)),
                       ("B_g0", lambda s: PlantaB(31, s, 0.0, 174, calib))):
        for s in (0.7, 1.0, 1.3):
            pl = mk(s)
            for kg in (40, 60, 80):
                fr, r, D, vel = demanda(pl, kg)
                key = f"{nombre}_s{s}_{kg}"
                R.setdefault("demanda", {})[key] = {"vmax_bajar_mm_s": float(vel.max()), "vmax_subir_mm_s": float(-vel.min()),
                                                    "vmax_pasos_s": float(np.abs(vel).max() * PASOS_MM), "Dmax_mm": float(D.max()),
                                                    "pct_Dmax": float(fr[np.argmax(D)] * 100)}
                if s == 1.0 or nombre == "B":
                    np.savez(os.path.join(SALIDA, f"demanda_{key}.npz"), fr=fr, r=r, D=D, vel=vel)
                print("demanda", key, {k: round(v, 1) for k, v in R["demanda"][key].items()})
    # ============ PREGUNTA 4: ganancia de lazo y margen de fase a lo largo del apoyo
    R["estabilidad"] = {}
    for nombre, k_as, tab in (("A_vigente", 15.3, TAB31), ("param37", 26.4, TAB37)):
        for s in (0.7, 1.0, 1.3):
            for kg in (40, 60, 80):
                for mod, pl in (("B", PlantaB(31, s, 1.0, 174, calib)), ("A", Planta(31, s, "sin"))):
                    fr, L, mf, ratio = estabilidad(pl, kg, k_as, tab)
                    R["estabilidad"][f"{mod}_{nombre}_s{s}_{kg}"] = {"L_max": float(L.max()), "L_min": float(L.min()),
                                                                    "pct_Lmax": float(fr[np.argmax(L)] * 100), "MF_min": float(mf.min())}
                    if s == 1.0 and mod == "B":
                        np.savez(os.path.join(SALIDA, f"estab_{nombre}_{kg}.npz"), fr=fr, L=L, mf=mf)
    for kg in (40, 60, 80):
        fr, L, mf, ratio = estabilidad(PlantaB(37, 1.0, 1.0, 174, calib), kg, 26.4, TAB37)
        R["estabilidad"][f"B_montaje37_hw_{kg}"] = {"L_max": float(L.max()), "L_min": float(L.min()),
                                                    "pct_Lmax": float(fr[np.argmax(L)] * 100), "MF_min": float(mf.min())}
        np.savez(os.path.join(SALIDA, f"estab_m37hw_{kg}.npz"), fr=fr, L=L, mf=mf)
    for k, v in R["estabilidad"].items():
        print("estab", k, {a: round(b, 2) for a, b in v.items()})
    # ============ PREGUNTA 3: lazo cerrado montaje 31, 10 pisadas (parámetros vigentes de la pantalla de Fz)
    R["lazo"] = {}
    casos = [("B", s, kg) for s in (0.7, 1.0, 1.3) for kg in (40, 60, 80)] + [("A", 1.0, kg) for kg in (40, 60, 80)]
    for mod, s, kg in casos:
        pl = PlantaB(31, s, 1.0, 174, calib) if mod == "B" else Planta(31, s, "sin")
        for nombre, k_as, tab in (("A_vigente", 15.3, TAB31), ("param37", 26.4, TAB37)):
            sim = simular(pl, kg, k_as, tab)
            key = f"{mod}_s{s}_{kg}_{nombre}"
            R["lazo"][key] = _limpio(sim)
            if s == 1.0:
                np.savez(os.path.join(SALIDA, f"lazo_{key}.npz"), **{f"{a}_{i}": x[a] for i, x in enumerate(sim)
                                                                     for a in ("t", "r", "F", "u", "comp")})
            print(f"lazo {key}: {_linea(sim)}", flush=True)
    # sensibilidad a la latencia (modelo B, s=1, 80 kg, parámetros vigentes)
    for d_act, tau in ((0.008, 0.003), (0.016, 0.014)):
        sim = simular(PlantaB(31, 1.0, 1.0, 174, calib), 80, 15.3, TAB31, d_act=d_act, tau=tau)
        R["lazo"][f"B_s1.0_80_A_vigente_dact{d_act}_tau{tau}"] = _limpio(sim)
        print(f"latencia d_act {d_act} tau {tau}: {_linea(sim)}", flush=True)
    with open(os.path.join(SALIDA, "resumen.json"), "w") as f:
        json.dump(R, f, indent=1, default=float)
    print(f"listo en {time.time() - t0:.0f} s -> {SALIDA}/resumen.json")
