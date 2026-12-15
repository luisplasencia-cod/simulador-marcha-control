r"""PROPUESTA de control de presion mejorado para la camara del proyecto NEMA (bomba + valvula + sensor).

NO es el diagrama vigente: el ESP32 todavia corre el lazo de ejemplos/control_presion_completo.py, que no se toca.
Este archivo solo dibuja la propuesta, con la misma biblioteca (scripts/bloques.py) y el mismo estilo:
blanco y negro, libro de texto, nombres en Arial, matematica LaTeX (mathtext Computer Modern), ecuaciones y
variables en la leyenda, cada bloque con su numero (n) y (M#) para lo que es modelo fisico.

Convencion para marcar lo nuevo sin color:
  borde doble     = nuevo o modificado en el firmware
  borde punteado  = cambio fisico (equipo; no depende del firmware)
  borde simple    = ya existe hoy (firmware actual o modelo de la planta)

Uso:
  python control_presion_mejorado.py --salida C:\NEMA\esquema\propuesta
Escribe diagrama_mejorado, leyenda_mejorada y ecuaciones_mejoradas (.svg y .png). No toca ninguna pagina.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from bloques import LW, PX, Lienzo, guardar, tabla_ecuaciones, tabla_variables  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

PUNTEADO_FISICO = (0, (1.6, 1.6))   # mas fino que el del recuadro del PID (5, 3.5), para no confundirlos


# ---------------------------------------------------------------- variantes de bloque (marcan lo nuevo)
def bloque_nuevo(d, gid, x, y, w, h, nombre, sub=""):
    """Bloque con borde doble: nuevo o modificado en el firmware."""
    d.bloque(gid, x, y, w, h, nombre, sub)
    d.ax.add_patch(Rectangle((x + 5, y + 5), w - 10, h - 10, fc="none", ec="black", lw=LW * 0.6, zorder=3.5))


def bloque_fisico(d, gid, x, y, w, h, lineas, sub=""):
    """Bloque con borde punteado: cambio fisico. lineas = nombre en una o dos lineas."""
    r = Rectangle((x, y), w, h, fc="white", ec="black", lw=LW, ls=PUNTEADO_FISICO, zorder=3)
    r.set_gid(gid); d.ax.add_patch(r)
    n = len(lineas) + (1 if sub else 0)
    paso = 25
    y0 = y + h / 2 - paso * (n - 1) / 2
    for i, t in enumerate(lineas):
        d.txt(x + w / 2, y0 + i * paso, t, 21, zorder=4)
    if sub:
        d.txt(x + w / 2, y0 + len(lineas) * paso, sub, 15, zorder=4)


# ---------------------------------------------------------------- figura
def diagrama():
    W, H = 1640, 1130
    FY = 270          # eje del camino de adelante
    FB = 810          # fila de la realimentacion
    XC = 1450         # columna de la planta
    d = Lienzo(W, H)

    # --- objetivo y rampa del objetivo (1)
    d.segs([(4, FY), (28, FY)]); d.txt(8, FY - 26, r"$r$", 21, ha="left")
    bloque_nuevo(d, "blk_rref", 30, FY - 30, 218, 60, "Rampa del objetivo", r"$R,\ m$   (1)")
    d.segs([(248, FY), (297, FY)])
    d.punto(264, FY)
    d.suma("blk_sum", 325, FY, 26)
    d.txt(292, FY + 24, "+", 20); d.txt(306, FY + 60, "−", 24)
    # r_f sube y va a la prealimentacion (2)
    d.segs([(264, FY), (264, 40), (713, 40)]); d.txt(420, 18, r"$r_f$", 21)
    bloque_nuevo(d, "blk_ff", 715, 12, 200, 56, "Prealimentación", r"$f(r_f)$   (2)")
    d.segs([(815, 68), (815, FY - 24)]); d.txt(800, 170, r"$u_{ff}$", 20, ha="right")

    # --- error y PID (3): I arriba, P al centro, D abajo (D sobre la medida y)
    d.segs([(351, FY), (386, FY)]); d.txt(368, FY - 26, r"$e$", 21)
    d.punto(392, FY)
    d.recuadro_punteado(420, 135, 320, 270)
    d.txt(652, 116, "Controlador PID", 21)
    bloque_nuevo(d, "blk_ki", 450, FY - 118, 160, 56, "Integral", r"$K_i,\ T_t$   (3)")
    d.bloque("blk_kp", 450, FY - 28, 160, 56, "Proporcional", r"$K_p$   (3)")
    d.bloque("blk_kd", 450, FY + 62, 160, 56, "Derivativo", r"$K_d$   (3)")
    d.segs([(392, FY), (392, FY - 90), (448, FY - 90)])
    d.segs([(392, FY), (448, FY)])
    d.suma("blk_sum2", 690, FY, 22)
    d.segs([(610, FY - 90), (690, FY - 90), (690, FY - 24)])
    d.segs([(610, FY), (666, FY)])
    d.segs([(610, FY + 90), (690, FY + 90), (690, FY + 24)])
    d.txt(710, FY - 46, "+", 20); d.txt(650, FY - 14, "+", 20); d.txt(712, FY + 46, "−", 24)
    # derivada sobre la medida: y sube desde la realimentacion
    d.segs([(530, FB), (530, FY + 120)]); d.txt(544, 560, r"$y$", 21, ha="left")

    # --- suma de la prealimentacion y camino de adelante
    d.segs([(712, FY), (791, FY)]); d.txt(766, FY - 26, r"$u_c$", 20)
    d.suma("blk_sum3", 815, FY, 22)
    d.txt(778, FY + 20, "+", 20); d.txt(834, FY - 44, "+", 20)
    d.segs([(837, FY), (883, FY)]); d.txt(861, FY - 30, r"$u_v$", 20)
    d.bloque("blk_sat", 885, FY - 30, 120, 60, "Saturación", "0–100 %   (4)")
    # anti-windup por retrocalculo: de la saturacion al integrador (punteada)
    d.segs([(945, FY - 30), (945, 95), (475, 95), (475, FY - 120)], punteada=True)
    d.txt(958, 160, r"$u_s - u_v$", 20, ha="left")
    d.segs([(1005, FY), (1045, FY)]); d.txt(1025, FY - 46, r"$u_s$", 20)
    d.bloque("blk_dz", 1047, FY - 30, 140, 60, "Zona muerta", r"$\mathrm{MIN}$   (5)")
    d.segs([(1187, FY), (1225, FY)]); d.txt(1206, FY - 48, r"$\mathrm{PWM}^{*}$", 19)
    d.bloque("blk_rp", 1227, FY - 30, 140, 60, "Rampa PWM", r"$\mathrm{SLEW}$   (6)")
    d.segs([(1367, FY), (XC, FY), (XC, 328)]); d.txt(1408, FY - 26, r"$\mathrm{PWM}$", 19)

    # --- planta en columna: bomba, volumen + antirretorno, suma de caudales, camara
    d.bloque("blk_bo", XC - 50, 330, 100, 60, "Bomba", "(M1)")
    d.segs([(XC, 390), (XC, 428)]); d.txt(XC + 14, 409, r"$F$", 21, ha="left")
    bloque_fisico(d, "blk_vol", XC - 80, 430, 160, 92, ["Volumen +", "antirretorno"], "(M2)")
    d.segs([(XC, 522), (XC, 556)]); d.txt(XC + 14, 539, r"$F_a$", 20, ha="left")
    d.suma("blk_sumq", XC, 580, 22)
    d.txt(XC - 16, 548, "+", 20)
    # fuga: perturbacion que entra por la derecha
    d.segs([(1560, 580), (XC + 24, 580)]); d.txt(1520, 556, r"fuga $q_\ell$", 17)
    d.txt(XC + 34, 604, "−", 24)
    d.segs([(XC, 602), (XC, 638)]); d.txt(XC + 14, 620, r"$q$", 21, ha="left")
    d.bloque("blk_ca", XC - 50, 640, 100, 60, "Cámara", "(M3)")
    d.segs([(XC, 700), (XC, FB), (1372, FB)]); d.txt(XC + 14, 722, r"$p$", 21, ha="left")
    d.punto(XC, 742)
    # alivio mecanico (fisico): lee p y descarga en la suma de caudales
    d.segs([(XC, 742), (1265, 742), (1265, 612)])
    bloque_fisico(d, "blk_al", 1170, 550, 190, 60, ["Alivio mecánico"], r"$P_{\mathrm{al}}$   (M5)")
    d.segs([(1360, 580), (XC - 24, 580)]); d.txt(1394, 556, r"$q_a$", 20)
    d.txt(XC - 36, 604, "−", 24)

    # --- realimentacion: sensor, ruido, sobremuestreo, filtro
    d.bloque("blk_se", 1250, FB - 30, 120, 60, "Sensor", "(M4)")
    d.suma("blk_sumn", 1190, FB, 20)
    d.segs([(1250, FB), (1212, FB)])
    d.txt(1226, FB - 20, "+", 18)
    d.segs([(1190, FB + 72), (1190, FB + 22)]); d.txt(1190, FB + 88, r"$n$", 21); d.txt(1208, FB + 38, "+", 18)
    d.segs([(1170, FB), (1032, FB)]); d.txt(1086, FB - 26, r"$y_{\mathrm{raw}}$", 20)
    d.punto(1140, FB)
    bloque_nuevo(d, "blk_os", 830, FB - 30, 200, 60, "Sobremuestreo", r"$1\ \mathrm{kHz},\ N$   (7)")
    d.segs([(830, FB), (742, FB)]); d.txt(810, FB - 26, r"$y_m$", 20)
    d.punto(790, FB)
    d.bloque("blk_fi", 590, FB - 30, 150, 60, "Filtro", r"$\mathrm{TAU}$   (8)")
    d.segs([(590, FB), (325, FB), (325, FY + 28)]); d.txt(560, FB - 26, r"$y$", 21)
    d.punto(530, FB)

    # --- protecciones con y_m (fila 1): falla a la izquierda, limite blando a la derecha
    BY1, BY2 = 920, 1030
    XM = 790
    d.segs([(XM, FB), (XM, BY2 - 32)])
    d.punto(XM, BY1)
    d.segs([(XM, BY1), (XM - 58, BY1)])
    bloque_nuevo(d, "blk_fa", XM - 260, BY1 - 30, 200, 60, "Falla de bomba", r"$T_f,\ \Delta P_{\min}$   (12)")
    d.segs([(XM - 260, BY1), (XM - 320, BY1)]); d.txt(XM - 290, BY1 - 22, "OFF", 16)
    d.segs([(XM, BY1), (XM + 58, BY1)])
    bloque_nuevo(d, "blk_lb", XM + 60, BY1 - 30, 170, 60, "Límite blando", r"$P_{\mathrm{blando}}$   (10)")
    d.segs([(XM + 230, BY1), (XM + 312, BY1)]); d.txt(XM + 271, BY1 - 22, "PWM 0", 16)
    # corte duro con y_raw (existente)
    d.segs([(1140, FB), (1140, BY2 - 32)])
    d.bloque("blk_mx", 1060, BY2 - 30, 160, 60, "Corte duro", r"$\mathrm{MAX}$   (11)")
    d.segs([(1220, BY2), (1280, BY2)]); d.txt(1250, BY2 - 22, "OFF", 16)

    # --- ventilacion (fila 2): decision con y_m, pulso, valvula sobre la camara
    bloque_nuevo(d, "blk_vt", XM - 140, BY2 - 30, 280, 60, r"¿$y_m > r_f + \mathrm{BAND}$?", "(9)")
    d.segs([(XM - 140, BY2), (XM - 198, BY2)]); d.txt(XM - 169, BY2 - 20, "sí", 17)
    d.bloque("blk_pu", XM - 440, BY2 - 30, 240, 60, "Pulso de válvula", r"$\mathrm{VTAU}$   (9)")
    d.segs([(XM - 320, BY2 + 30), (XM - 320, 1105), (1605, 1105), (1605, 670), (XC + 52, 670)])
    d.txt(1000, 1089, "válvula sin energía: vacía la cámara", 15)
    return d.fig


# ---------------------------------------------------------------- leyenda de variables
VARIABLES = [
    ("", "borde doble: bloque nuevo o modificado en el firmware"),
    ("", "borde punteado: cambio físico en el equipo (no es firmware)"),
    ("", "borde simple: ya existe hoy (firmware actual o modelo)"),
    ("", "línea punteada: corrección interna del PID (anti-windup)"),
    None,
    (r"$r$", r"objetivo (mbar); la página lo pide en mmHg: $r = 1{,}333\ r_{\mathrm{mmHg}}$"),
    (r"$r_f$", "objetivo después de la rampa (mbar); el que usa todo el lazo"),
    (r"$e$", "error: $r_f - y$ (mbar)"),
    (r"$u_{ff}$", "prealimentación: PWM que sostiene $r_f$ en régimen (%)"),
    (r"$u_c$", r"salida del PID: $K_p e + I - K_d \dot{y}$ (%)"),
    (r"$u_v$", "pedido total antes de saturar: $u_{ff} + u_c$ (%)"),
    (r"$u_s$", "pedido saturado a 0–100 % (%)"),
    (r"$I$", "integral del PID, con corrección por retrocálculo (%)"),
    (r"$\mathrm{PWM}^{*},\ \mathrm{PWM}$", "potencia tras la zona muerta y tras la rampa (%)"),
    (r"$F,\ F_a$", "aporte de la bomba, antes y después del volumen (mbar/s)"),
    (r"$q_\ell,\ q_a,\ q_v$", "salidas por fuga, alivio y válvula (mbar/s)"),
    (r"$q$", "aporte neto que llega a la cámara (mbar/s)"),
    (r"$p$", "presión real en la cámara (mbar)"),
    (r"$n$", "ruido del sensor (mbar)"),
    (r"$y_{\mathrm{raw}}$", "lectura cruda del sensor a 1 kHz: $p + n$ (mbar)"),
    (r"$y_m$", "promedio de $N$ lecturas, una por paso $T_s$ (mbar)"),
    (r"$y,\ \dot{y}$", "presión filtrada y su derivada (mbar, mbar/s)"),
    (r"$T_v$", "largo del pulso de válvula (s)"),
    None,
    (r"$T_s$", "paso del control: 10 ms (100 Hz)"),
    (r"$R,\ m$", "rampa máxima del objetivo (mbar/s) y margen bajo el límite blando (mbar)"),
    (r"$f(\cdot)$", "tabla PWM de régimen contra presión, medida con el equipo"),
    (r"$K_p,\ K_i,\ K_d$", "ganancias proporcional, integral y derivativa"),
    (r"$T_t$", "constante de tiempo del retrocálculo (s)"),
    (r"$\mathrm{MIN},\ \mathrm{SLEW}$", "zona muerta de la bomba (%) y subida máxima del PWM (%/s)"),
    (r"$N$", "lecturas por paso: 1 kHz / 100 Hz = 10"),
    (r"$\mathrm{TAU}$", "constante de tiempo del filtro (s)"),
    (r"$\mathrm{BAND},\ \mathrm{VTAU}$", "margen antes de ventilar (mbar) y constante del pulso (s)"),
    (r"$P_{\mathrm{blando}}$", "límite blando (mbar), menor que MAX"),
    (r"$\mathrm{MAX}$", "corte duro (mbar), hoy 90 como tope"),
    (r"$T_f,\ \Delta P_{\min}$", "ventana (s) y subida mínima (mbar) de la falla de bomba"),
    (r"$\tau_\ell,\ \tau_v,\ \tau_a,\ F_0,\ b,\ d_{\min}$", "modelo de cámara, válvula, volumen y bomba; se miden"),
    (r"$P_{\mathrm{al}},\ R_a$", "apertura y resistencia del alivio mecánico (M5)"),
]


def leyenda():
    fig = tabla_variables(VARIABLES, titulo="Variables y parámetros (propuesta)", ancho=1020, col2=300)
    ax = fig.axes[0]
    y0, paso = 58, 31
    # muestras de la convencion de bordes, en la columna de simbolos
    x, w, h = 20, 120, 22
    yc = y0
    ax.add_patch(Rectangle((x, yc - h / 2), w, h, fc="white", ec="black", lw=LW))
    ax.add_patch(Rectangle((x + 4, yc - h / 2 + 4), w - 8, h - 8, fc="none", ec="black", lw=LW * 0.6))
    yc = y0 + paso
    ax.add_patch(Rectangle((x, yc - h / 2), w, h, fc="white", ec="black", lw=LW, ls=PUNTEADO_FISICO))
    yc = y0 + 2 * paso
    ax.add_patch(Rectangle((x, yc - h / 2), w, h, fc="white", ec="black", lw=LW))
    yc = y0 + 3 * paso
    ax.plot([x, x + w - 14], [yc, yc], color="black", lw=LW, ls=(0, (5, 3.5)))
    ax.annotate("", xy=(x + w, yc), xytext=(x + w - 16, yc),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=LW, mutation_scale=18, shrinkA=0, shrinkB=0))
    return fig


# ---------------------------------------------------------------- ecuaciones
ECUACIONES = [
    ("(1)", r"$r_f[k] = r_f[k-1] + \mathrm{sat}_{\pm R\,T_s}\left(r - r_f[k-1]\right),\qquad r_f \leq P_{\mathrm{blando}} - m$",
     "Rampa del objetivo", 40),
    ("", r"$\mathrm{sat}_{\pm a}(x) = \min(a,\ \max(-a,\ x))$", "", 40),
    ("(2)", r"$u_{ff} = f(r_f)$", "Prealimentación", 40, "tabla del PWM medido en régimen, interpolada"),
    ("(3)", r"$e[k] = r_f[k] - y[k]$", "PID con anti-windup", 38),
    ("", r"$u_c = K_p\,e + I - K_d\,\dot{y},\qquad \dot{y}[k] = \dfrac{y[k] - y[k-1]}{T_s},\qquad u_v = u_{ff} + u_c$", "", 62),
    ("", r"$I[k+1] = I[k] + K_i\,T_s\,e[k] + \dfrac{T_s}{T_t}\left(u_s[k] - u_v[k]\right)$", "", 62, "retrocálculo"),
    ("(4)", r"$u_s = \min\left(100,\ \max\left(0,\ u_v\right)\right)$", "Saturación", 40),
    ("(5)", r"$\mathrm{PWM}^{*} = \mathrm{MIN} + u_s\,\dfrac{100 - \mathrm{MIN}}{100}\quad (u_s > 0{,}5)\qquad \mathrm{PWM}^{*} = 0\quad (u_s \leq 0{,}5)$",
     "Zona muerta", 62),
    ("(6)", r"$\mathrm{PWM}[k] = \min\left(\mathrm{PWM}^{*},\ \mathrm{PWM}[k-1] + \mathrm{SLEW}\,T_s\right)$", "Rampa de PWM", 40),
    ("(7)", r"$y_m[k] = \dfrac{1}{N}\,\sum_{j=0}^{N-1}\,y_{\mathrm{raw}}[kN - j],\qquad N = 10$", "Sobremuestreo y promedio", 66,
     "lecturas a 1 kHz"),
    ("(8)", r"$y[k] = y[k-1] + \dfrac{T_s}{\mathrm{TAU} + T_s}\,\left(y_m[k] - y[k-1]\right)$", "Filtro", 62),
    ("(9)", r"$y_m > r_f + \mathrm{BAND}\ \Rightarrow\ T_v = \mathrm{VTAU}\,\ln\dfrac{y}{r_f}\ ,\quad 10\ \mathrm{ms} \leq T_v \leq 100\ \mathrm{ms}$",
     "Ventilación", 62),
    ("(10)", r"$y_m \geq P_{\mathrm{blando}}\ \Rightarrow\ \mathrm{PWM} = 0,\quad I[k+1] = I[k]$", "Límite blando", 40,
     "y pulso de válvula, ec. 9"),
    ("(11)", r"$y_{\mathrm{raw}} \geq \mathrm{MAX}\ \Rightarrow\ \mathrm{OFF}$", "Corte duro", 40),
    ("(12)", r"$u_s \geq 95\,\%\ \ \mathrm{y}\ \ \Delta y_m < \Delta P_{\min}\ \ \Rightarrow\ \mathrm{OFF},\qquad \Delta y_m = y_m(t) - y_m(t - T_f)$",
     "Falla: bomba sin respuesta", 40, "durante $T_f$ seguidos"),
    ("", r"$P_{\mathrm{blando}} - m\ <\ P_{\mathrm{blando}}\ <\ \mathrm{MAX}\ <\ P_{\mathrm{al}}$", "Orden de los límites", 40),
    ("(M1)", r"$F = F_0 - b\,p\quad (\mathrm{PWM} \geq d_{\min}) \qquad F = 0\quad (\mathrm{PWM} < d_{\min})$", "Bomba (modelo)", 40),
    ("(M2)", r"$\tau_a\,\dfrac{dF_a}{dt} = F - F_a,\qquad F_a \geq 0$", "Volumen + antirretorno (modelo)", 62,
     "el antirretorno impide el flujo de vuelta"),
    ("(M3)", r"$q = F_a - q_\ell - q_a,\qquad q_\ell = \dfrac{p}{\tau_\ell}$", "Cámara con fuga (modelo)", 62),
    ("", r"$\dfrac{dp}{dt} = q - q_v,\qquad q_v = \dfrac{p}{\tau_v}$", "", 62, "$q_v = 0$ con la válvula cerrada"),
    ("(M4)", r"$y_{\mathrm{raw}} = p + n$", "Sensor (modelo)", 40),
    ("(M5)", r"$q_a = 0\quad (p < P_{\mathrm{al}})\qquad q_a = \dfrac{p - P_{\mathrm{al}}}{R_a}\quad (p \geq P_{\mathrm{al}})$",
     "Alivio mecánico (modelo)", 62, "no depende del ESP32"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default="salida_control_mejorado", help="carpeta donde se escriben las imagenes")
    a = ap.parse_args()
    guardar(leyenda(), a.salida, "leyenda_mejorada")
    guardar(tabla_ecuaciones(ECUACIONES, ancho=1400), a.salida, "ecuaciones_mejoradas")
    guardar(diagrama(), a.salida, "diagrama_mejorado")
    print("listo:", os.path.abspath(a.salida))


main()
