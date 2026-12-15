r"""Diagrama de bloques del control de presion de la camara (bomba + valvula + sensor): el caso grande del proyecto NEMA.
Es la UNICA copia de esta definicion; el lanzador C:\NEMA\esquema\generar_diagrama_bloques.py solo llama a este archivo.

Version del 2026-11-24: refleja el firmware CON PROTECCIONES que corre en el ESP32 desde el 23-11
(rampa del objetivo RAMP, tope de integral IMAX y retrocalculo AWT, limite blando SOFT, subida rapida RISE, falla 3 STALLT).
La version anterior esta en C:\NEMA\respaldo\control_presion_completo_antes_protecciones_2026-11-24.py.

Usa la biblioteca scripts/bloques.py (estilo en blanco y negro, matematica LaTeX, ecuaciones y variables en la leyenda).
Escribe diagrama_control, leyenda_variables y ecuaciones (.svg y .png) en --salida y, si se da --pagina,
reemplaza la tarjeta 7 de esa pagina HTML (figura en linea para marcar el bloque al elegir un campo). Se puede volver a correr.

Convencion sin color:  borde doble = bloque agregado o modificado el 23-11 (firmware con protecciones);
                       borde simple = ya existia; linea punteada = correccion interna del PID (anti-windup).

Uso:
  python control_presion_completo.py --salida DIR                 solo las imagenes
  python control_presion_completo.py --salida DIR --pagina X.html imagenes y tarjeta 7 de la pagina
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from bloques import LW, Lienzo, guardar, svg_en_linea, tabla_ecuaciones, tabla_variables  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402


def bloque_nuevo(d, gid, x, y, w, h, nombre, sub=""):
    """Bloque con borde doble: agregado o modificado en el firmware con protecciones."""
    d.bloque(gid, x, y, w, h, nombre, sub)
    d.ax.add_patch(Rectangle((x + 5, y + 5), w - 10, h - 10, fc="none", ec="black", lw=LW * 0.6, zorder=3.5))


def diagrama():
    W, H = 1640, 1130
    FY = 270          # eje del camino de adelante
    FB = 810          # fila de la realimentacion
    XC = 1450         # columna de la planta
    d = Lienzo(W, H)

    # --- objetivo y rampa del objetivo (1)
    d.segs([(4, FY), (28, FY)]); d.txt(8, FY - 26, r"$r$", 21, ha="left")
    bloque_nuevo(d, "blk_rref", 30, FY - 30, 218, 60, "Rampa del objetivo", r"$\mathrm{RAMP}$   (1)")
    d.segs([(248, FY), (299, FY)]); d.txt(272, FY - 26, r"$r_f$", 21)
    d.suma("blk_sum", 325, FY, 26)
    d.txt(292, FY + 24, "+", 20); d.txt(306, FY + 60, "−", 24)

    # --- error y PID (2): I arriba, P al centro, D abajo (D sobre la medida y)
    d.segs([(351, FY), (386, FY)]); d.txt(368, FY - 26, r"$e$", 21)
    d.punto(392, FY)
    d.recuadro_punteado(420, 135, 320, 270)
    d.txt(652, 116, "Controlador PID", 21)
    bloque_nuevo(d, "blk_ki", 450, FY - 118, 160, 56, "Integral", r"$K_i,\ T_t,\ I_{\max}$   (2)")
    d.bloque("blk_kp", 450, FY - 28, 160, 56, "Proporcional", r"$K_p$   (2)")
    d.bloque("blk_kd", 450, FY + 62, 160, 56, "Derivativo", r"$K_d$   (2)")
    d.segs([(392, FY), (392, FY - 90), (448, FY - 90)])
    d.segs([(392, FY), (448, FY)])
    d.suma("blk_sum2", 690, FY, 22)
    d.segs([(610, FY - 90), (690, FY - 90), (690, FY - 24)])
    d.segs([(610, FY), (666, FY)])
    d.segs([(610, FY + 90), (690, FY + 90), (690, FY + 24)])
    d.txt(710, FY - 46, "+", 20); d.txt(650, FY - 14, "+", 20); d.txt(712, FY + 46, "−", 24)
    # derivada sobre la medida: y sube desde la realimentacion
    d.segs([(530, FB), (530, FY + 120)]); d.txt(544, 560, r"$y$", 21, ha="left")

    # --- camino de adelante: saturacion, zona muerta, rampa de PWM, bomba
    d.segs([(712, FY), (883, FY)]); d.txt(800, FY - 30, r"$u_c$", 20)
    d.bloque("blk_sat", 885, FY - 30, 120, 60, "Saturación", "0–100 %   (3)")
    # anti-windup por retrocalculo: de la saturacion al integrador (punteada)
    d.segs([(945, FY - 30), (945, 95), (475, 95), (475, FY - 120)], punteada=True)
    d.txt(958, 160, r"$u_s - u_c$", 20, ha="left")
    d.segs([(1005, FY), (1045, FY)]); d.txt(1025, FY - 46, r"$u_s$", 20)
    d.bloque("blk_dz", 1047, FY - 30, 140, 60, "Zona muerta", r"$\mathrm{MIN}$   (4)")
    d.segs([(1187, FY), (1225, FY)]); d.txt(1206, FY - 52, r"$\mathrm{PWM}^{*}$", 19)
    d.bloque("blk_rp", 1227, FY - 30, 140, 60, "Rampa PWM", r"$\mathrm{SLEW}$   (5)")
    d.segs([(1367, FY), (XC, FY), (XC, 328)]); d.txt(1408, FY - 26, r"$\mathrm{PWM}$", 19)

    # --- planta en columna: bomba, suma de caudales (con la fuga), camara
    d.bloque("blk_bo", XC - 50, 330, 100, 60, "Bomba", "(M1)")
    d.segs([(XC, 390), (XC, 556)]); d.txt(XC + 14, 470, r"$F$", 21, ha="left")
    d.suma("blk_sumq", XC, 580, 22)
    d.txt(XC - 16, 548, "+", 20)
    d.segs([(1560, 580), (XC + 24, 580)]); d.txt(1520, 556, r"fuga $q_\ell$", 17)
    d.txt(XC + 34, 604, "−", 24)
    d.segs([(XC, 602), (XC, 638)]); d.txt(XC + 14, 620, r"$q$", 21, ha="left")
    d.bloque("blk_ca", XC - 50, 640, 100, 60, "Cámara", "(M2)")
    d.segs([(XC, 700), (XC, FB), (1372, FB)]); d.txt(XC + 14, 722, r"$p$", 21, ha="left")

    # --- realimentacion: sensor, ruido, filtro
    d.bloque("blk_se", 1250, FB - 30, 120, 60, "Sensor", "(M3)")
    d.suma("blk_sumn", 1190, FB, 20)
    d.segs([(1250, FB), (1212, FB)])
    d.txt(1226, FB - 20, "+", 18)
    d.segs([(1190, FB + 72), (1190, FB + 22)]); d.txt(1190, FB + 88, r"$n$", 21); d.txt(1208, FB + 38, "+", 18)
    d.segs([(1170, FB), (742, FB)]); d.txt(1086, FB - 26, r"$p_m$", 20)
    d.punto(1140, FB)
    d.punto(790, FB)
    d.bloque("blk_fi", 590, FB - 30, 150, 60, "Filtro", r"$\mathrm{TAU}$   (6)")
    d.segs([(590, FB), (325, FB), (325, FY + 28)]); d.txt(560, FB - 26, r"$y$", 21)
    d.punto(530, FB)

    # --- protecciones con y_s (fila 1): falla a la izquierda, limite blando y subida rapida a la derecha
    BY1, BY2 = 920, 1030
    XM = 790
    d.segs([(XM, FB), (XM, BY2 - 32)])
    d.punto(XM, BY1)
    d.segs([(XM, BY1), (XM - 58, BY1)])
    bloque_nuevo(d, "blk_fa", XM - 260, BY1 - 30, 200, 60, "Falla de bomba", r"$T_f,\ d_s$   (10)")
    d.segs([(XM - 260, BY1), (XM - 320, BY1)]); d.txt(XM - 290, BY1 - 22, "OFF", 16)
    d.segs([(XM, BY1), (XM + 58, BY1)])
    bloque_nuevo(d, "blk_lb", XM + 60, BY1 - 30, 230, 60, "Límite blando", r"$\mathrm{SOFT},\ \mathrm{RISE}$   (8)")
    d.segs([(XM + 290, BY1), (XM + 372, BY1)]); d.txt(XM + 331, BY1 - 34, "PWM 0", 16)
    # corte duro con p_m (existente)
    d.segs([(1140, FB), (1140, BY2 - 32)])
    d.bloque("blk_mx", 1060, BY2 - 30, 160, 60, "Corte duro", r"$\mathrm{MAX}$   (9)")
    d.segs([(1220, BY2), (1280, BY2)]); d.txt(1250, BY2 - 22, "OFF", 16)

    # --- ventilacion (fila 2): decision con y, pulso, valvula sobre la camara
    d.bloque("blk_vt", XM - 140, BY2 - 30, 280, 60, r"¿$y > r_f + \mathrm{BAND}$?", "(7)")
    d.segs([(XM - 140, BY2), (XM - 198, BY2)]); d.txt(XM - 169, BY2 - 20, "sí", 17)
    d.bloque("blk_pu", XM - 440, BY2 - 30, 240, 60, "Pulso de válvula", r"$\mathrm{VTAU}$   (7)")
    d.segs([(XM - 320, BY2 + 30), (XM - 320, 1105), (1605, 1105), (1605, 670), (XC + 52, 670)])
    d.txt(1000, 1089, "válvula sin energía: vacía la cámara", 15)
    return d.fig


VARIABLES = [
    ("", "borde doble: agregado o modificado el 23-11 (firmware con protecciones)"),
    ("", "borde simple: ya existía"),
    ("", "línea punteada: corrección interna del PID (anti-windup)"),
    None,
    (r"$r$", r"objetivo (mbar); la página lo pide en mmHg: $r = 1{,}333\ r_{\mathrm{mmHg}}$"),
    (r"$r_f$", "objetivo después de la rampa (mbar); el que usa todo el lazo"),
    (r"$e$", "error: $r_f - y$ (mbar)"),
    (r"$u_c$", r"salida del PID: $K_p e + I - K_d \dot{y}$ (%)"),
    (r"$u_s$", "salida saturada a 0–100 % (%)"),
    (r"$I$", r"integral del PID, con tope $I_{\max}$ y retrocálculo (%)"),
    (r"$\mathrm{PWM}^{*},\ \mathrm{PWM}$", "potencia tras la zona muerta y tras la rampa (%)"),
    (r"$F$", "presión por segundo que aporta la bomba (mbar/s)"),
    (r"$q_\ell,\ q$", "salida por fuga y aporte neto a la cámara (mbar/s)"),
    (r"$p$", "presión real en la cámara (mbar)"),
    (r"$n,\ p_m$", "ruido del sensor y lectura cruda: $p + n$ (mbar)"),
    (r"$y,\ \dot{y}$", "presión filtrada y su derivada (mbar, mbar/s); la que ve el control"),
    (r"$y_s$", "presión con filtro corto (~20 ms): la usan los bloques (8) y (10)"),
    None,
    (r"$\Delta t$", "paso de cálculo: 10 ms (100 Hz)"),
    (r"$\mathrm{RAMP}$", "velocidad máxima de la rampa del objetivo (mbar/s); 0 = salto"),
    (r"$K_p,\ K_i,\ K_d$", "ganancias proporcional, integral y derivativa"),
    (r"$T_t,\ I_{\max}$", "retrocálculo AWT (s) y tope de la integral IMAX (%)"),
    (r"$\mathrm{MIN},\ \mathrm{SLEW}$", "zona muerta de la bomba (%) y subida máxima del PWM (%/s)"),
    (r"$\mathrm{TAU}$", "constante de tiempo del filtro (s)"),
    (r"$\mathrm{BAND},\ \mathrm{VTAU}$", "margen antes de ventilar (mbar) y constante del pulso (s)"),
    (r"$\mathrm{SOFT},\ \mathrm{RISE}$", "margen del límite blando bajo MAX (mbar) y umbral de subida rápida (mbar/s)"),
    (r"$\mathrm{MAX}$", "corte duro (mbar); el firmware no deja pasar de 95"),
    (r"$T_f,\ d_s$", "STALLT (s) y STALLD (%): bomba casi al máximo sin respuesta → falla 3"),
    (r"$\tau_\ell,\ \tau_v,\ F_0,\ b,\ d_{\min}$", "modelo de la cámara y la bomba (M1, M2); se miden con la calibración"),
]


def leyenda():
    fig = tabla_variables(VARIABLES, titulo="Variables y parámetros", ancho=1020, col2=300)
    ax = fig.axes[0]
    y0, paso = 58, 31
    x, w, h = 20, 120, 22
    yc = y0
    ax.add_patch(Rectangle((x, yc - h / 2), w, h, fc="white", ec="black", lw=LW))
    ax.add_patch(Rectangle((x + 4, yc - h / 2 + 4), w - 8, h - 8, fc="none", ec="black", lw=LW * 0.6))
    yc = y0 + paso
    ax.add_patch(Rectangle((x, yc - h / 2), w, h, fc="white", ec="black", lw=LW))
    yc = y0 + 2 * paso
    ax.plot([x, x + w - 14], [yc, yc], color="black", lw=LW, ls=(0, (5, 3.5)))
    ax.annotate("", xy=(x + w, yc), xytext=(x + w - 16, yc),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=LW, mutation_scale=18, shrinkA=0, shrinkB=0))
    return fig


ECUACIONES = [
    ("(1)", r"$r_f[k] = r_f[k-1] + \mathrm{sat}_{\pm R\,\Delta t}\left(r - r_f[k-1]\right),\qquad R = \mathrm{RAMP}$",
     "Rampa del objetivo", 40, "RAMP = 0: $r_f = r$"),
    ("", r"$\mathrm{sat}_{\pm a}(x) = \min(a,\ \max(-a,\ x))$", "", 40),
    ("(2)", r"$e[k] = r_f[k] - y[k]$", "PID con anti-windup", 38),
    ("", r"$u_c = K_p\,e + I - K_d\,\dot{y},\qquad \dot{y}[k] = \dfrac{y[k] - y[k-1]}{\Delta t}$", "", 62),
    ("", r"$I[k+1] = \min\left(I_{\max},\ I[k] + K_i\,\Delta t\,e[k] + \dfrac{\Delta t}{T_t}\left(u_s[k] - u_c[k]\right)\right),\quad I \geq 0$",
     "", 62, "retrocálculo si $T_t > 0$"),
    ("(3)", r"$u_s = \min\left(100,\ \max\left(0,\ u_c\right)\right)$", "Saturación", 40),
    ("(4)", r"$\mathrm{PWM}^{*} = \mathrm{MIN} + u_s\,\dfrac{100 - \mathrm{MIN}}{100}\quad (u_s > 0{,}5)\qquad \mathrm{PWM}^{*} = 0\quad (u_s \leq 0{,}5)$",
     "Zona muerta", 62),
    ("(5)", r"$\mathrm{PWM}[k] = \min\left(\mathrm{PWM}^{*},\ \mathrm{PWM}[k-1] + \mathrm{SLEW}\,\Delta t\right)$", "Rampa de PWM", 40),
    ("(6)", r"$y[k] = y[k-1] + \dfrac{\Delta t}{\mathrm{TAU} + \Delta t}\,\left(p_m[k] - y[k-1]\right)$", "Filtro de la medición", 62),
    ("(7)", r"$y > r_f + \mathrm{BAND}\ \Rightarrow\ T_v = \mathrm{VTAU}\,\ln\dfrac{y}{r_f}\ ,\quad 10\ \mathrm{ms} \leq T_v \leq 100\ \mathrm{ms}$",
     "Ventilación", 62, "BAND grande = sin ventilación"),
    ("(8)", r"$y_s \geq \max\left(\mathrm{MAX} - \mathrm{SOFT},\ r_f + \frac{\mathrm{BAND}}{2}\right)\ \Rightarrow\ \mathrm{PWM} = 0$",
     "Límite blando", 62, "y pulso de válvula; SOFT = 0: apagado"),
    ("", r"$\dot{y}_s > \mathrm{RISE}\ \ \mathrm{y}\ \ y_s + 0{,}2\,\dot{y}_s > r_f + \mathrm{BAND}\ \Rightarrow\ \mathrm{PWM} = 0$",
     "Subida rápida", 62, "sin integrar; RISE = 0: apagada"),
    ("(9)", r"$p_m \geq \mathrm{MAX}\ \Rightarrow\ \mathrm{OFF}$", "Corte duro", 40, "falla 2"),
    ("(10)", r"$\mathrm{PWM} \geq d_s\ \ \mathrm{y}\ \ \Delta y_s < 2\ \mathrm{mbar}\ \mathrm{en}\ T_f\ \Rightarrow\ \mathrm{OFF}$",
     "Falla: bomba sin respuesta", 40, "falla 3; $T_f$ = STALLT, 0 = apagada"),
    ("(M1)", r"$F = F_0 - b\,p\quad (\mathrm{PWM} \geq d_{\min}) \qquad F = 0\quad (\mathrm{PWM} < d_{\min})$", "Bomba (modelo)", 40),
    ("(M2)", r"$q = F - q_\ell,\quad q_\ell = \dfrac{p}{\tau_\ell};\qquad \dfrac{dp}{dt} = q;\qquad \dfrac{dp}{dt} = -\dfrac{p}{\tau_v}$",
     "Cámara (modelo)", 62, "la segunda con la válvula abierta"),
    ("(M3)", r"$p_m = p + n$", "Sensor (modelo)", 40),
]


# ---------------------------------------------------------------- integracion con la pagina de NEMA (opcional)
def tarjeta(svg, web):
    return f'''<!-- 7. DIAGRAMA DE BLOQUES -->
<div class="card" id="cardDiag">
  <h2><span class="num">7</span>Diagrama de bloques</h2>
  <div class="help">Al hacer clic en un campo de la tarjeta 5, su bloque se marca en rojo. Las variables y las ecuaciones están en la leyenda de la figura.
    Tipografía de ecuación LaTeX y estilo de libro de texto (Åström y Murray, <i>Feedback Systems</i>); referencias en el documento "Control PID".</div>
  {svg}
  <div class="cap">
    <p><b>Figura 1.</b> Lazo de control de presión de la cámara con el firmware de protecciones (flasheado el 23-11); se calcula cada Δt = 10 ms en el ESP32.
      Cada círculo suma las señales con su signo, un punto es una derivación de la misma señal, el recuadro punteado es el controlador PID,
      el borde doble marca lo agregado el 23-11 y (n) remite a la ecuación del mismo número.
      Con el equipo conectado manda lo medido; los bloques (M1) a (M3) son el modelo de la simulación, no el firmware.</p>
    <div class="capimgs">
      <img src="{web}/leyenda_variables.svg" alt="Variables y parámetros de la figura 1">
      <img src="{web}/ecuaciones.svg" alt="Ecuaciones de la figura 1">
    </div>
    <div class="capvals"><b>Valores ahora (tarjeta 5):</b> r = <span id="cv_sp"></span> mmHg · Kp = <span id="cv_kp"></span> · Ki = <span id="cv_ki"></span> · Kd = <span id="cv_kd"></span> ·
      TAU = <span id="cv_tau"></span> s · MIN = <span id="cv_min"></span> % · SLEW = <span id="cv_slew"></span> %/s ·
      BAND = <span id="cv_band"></span> mmHg · VTAU = <span id="cv_vtau"></span> s · MAX = <span id="cv_max"></span> mmHg ·
      modelo: τℓ = <span id="cv_tauL"></span> s · τv = <span id="cv_tauV"></span> s · F0 = <span id="cv_F0"></span> · b = <span id="cv_b"></span> · dmin = <span id="cv_dmin"></span> %</div>
  </div>
  <div class="row">
    <a class="dl" href="{web}/diagrama_control.png" download>Descargar la figura (PNG)</a>
    <a class="dl" href="{web}/leyenda_variables.png" download>Variables (PNG)</a>
    <a class="dl" href="{web}/ecuaciones.png" download>Ecuaciones (PNG)</a>
  </div>
</div>

'''


CSS = '''
  .cap { margin-top: 12px; font-size: 0.85rem; }
  .cap p { margin: 0 0 10px; color: var(--text); }
  .capimgs { display: grid; grid-template-columns: 1fr 1.2fr; gap: 12px; align-items: start; }
  @media (max-width: 900px) { .capimgs { grid-template-columns: 1fr; } }
  .capimgs img { width: 100%; height: auto; background: #fff; border-radius: 10px; }
  .capvals { margin-top: 10px; color: var(--muted); }
  .capvals span { color: var(--text); font-weight: 600; }
  a.dl { display: block; text-align: center; background: #2c313c; color: #fff; text-decoration: none; border-radius: 8px; padding: 9px 12px; margin-top: 8px; font-size: 0.9rem; }
  #diagSvg.hl, #diagSvg .hl path { stroke: #e11d48 !important; stroke-width: 4px !important; }
'''

JS = r'''// ---------- diagrama de bloques (tarjeta 7): valores de la leyenda y bloque marcado ----------
(function () {
  const $ = id => document.getElementById(id), set = (id, t) => { const e = $(id); if (e) e.textContent = t; };
  const BLK = { pumpSp: ["blk_sum"], pumpKp: ["blk_kp"], pumpKi: ["blk_ki"], pumpKd: ["blk_kd"], pumpTau: ["blk_fi"], pumpMin: ["blk_dz"],
                pumpSlew: ["blk_rp"], pumpBand: ["blk_vt"], pumpVtau: ["blk_pu"], pumpMax: ["blk_mx"] };
  function diagUpdate() {
    const P = (typeof simPlant === "object") ? simPlant : {};
    for (const [cv, f] of [["sp", "pumpSp"], ["kp", "pumpKp"], ["ki", "pumpKi"], ["kd", "pumpKd"], ["tau", "pumpTau"], ["min", "pumpMin"],
                           ["slew", "pumpSlew"], ["band", "pumpBand"], ["vtau", "pumpVtau"], ["max", "pumpMax"]]) set("cv_" + cv, $(f).value);
    if (P.tauL !== undefined) { set("cv_F0", P.F0); set("cv_b", P.b); set("cv_dmin", P.dmin); set("cv_tauL", P.tauL); set("cv_tauV", P.tauV); }
  }
  window.diagUpdate = diagUpdate;
  function mark(id, on) {
    document.querySelectorAll("#diagSvg .hl").forEach(g => g.classList.remove("hl"));
    if (on) for (const b of BLK[id] || []) { const g = document.getElementById(b); if (g) g.classList.add("hl"); }
  }
  for (const id of Object.keys(BLK)) {
    const el = $(id);
    el.addEventListener("focus", () => mark(id, true));
    el.addEventListener("blur", () => mark(id, false));
    el.addEventListener("input", diagUpdate);
  }
  diagUpdate();
})();
'''


def parchar_pagina(pagina, svg, web):
    s = open(pagina, encoding="utf-8").read()
    a = s.index("<!-- 7. DIAGRAMA DE BLOQUES -->"); b = s.index("<!-- 1. MOTOR -->")
    s = s[:a] + tarjeta(svg, web) + s[b:]
    s = re.sub(r"\n  \.cap \{.*?#diagSvg \.hl path \{[^}]*\}\n", "\n", s, flags=re.S)   # CSS de una corrida anterior
    s = re.sub(r"\n  \.cap \{.*?\.capvals span \{[^}]*\}\n", "\n", s, flags=re.S)
    s = s.replace("</style>", CSS + "</style>", 1)
    a = s.index("// ---------- diagrama de bloques (tarjeta 7)")
    b = s.index('simPreset("guardado");', a)
    s = s[:a] + JS + s[b:]
    open(pagina, "w", encoding="utf-8").write(s)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default="salida_control_presion", help="carpeta donde se escriben las imagenes")
    ap.add_argument("--pagina", help="ble_control.html: si se da, se reemplaza su tarjeta 7")
    ap.add_argument("--web", default="esquema", help="ruta, vista desde la pagina, de la carpeta de imagenes")
    a = ap.parse_args()
    guardar(tabla_variables(VARIABLES), a.salida, "leyenda_variables")
    guardar(tabla_ecuaciones(ECUACIONES), a.salida, "ecuaciones")
    fig = diagrama()
    svg = svg_en_linea(fig, "diagSvg", "Diagrama de bloques del control de presión", "border-radius:10px")
    guardar(fig, a.salida, "diagrama_control")
    if a.pagina:
        parchar_pagina(a.pagina, svg, a.web)
    print("listo:", os.path.abspath(a.salida), "| pagina:", a.pagina or "(sin tocar)")


main()
