"""Generador de pulsos NIBP del NEMA: SISTEMA COMPLETO (2026-12-08).
Entradas del usuario -> calculo por latido (firmware) -> motor -> silicona/camara -> sensor -> ADC -> de vuelta al calculo,
mas el lazo APARTE de la bomba (solo calibracion) y la cadena de calibracion que escribe la tabla GV.
Extiende generador_nibp_nema.py (la figura corta de la pagina). Uso: python generador_sistema_completo.py [carpeta_de_salida]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from matplotlib.patches import Circle
from bloques import Lienzo, guardar, tabla_ecuaciones, tabla_variables

SALIDA = sys.argv[1] if len(sys.argv) > 1 else "salida"
W, H = 1560, 1240
F1, F2, F3, F4 = 175, 430, 830, 1100     # ejes: calculo por latido / mecanica y aire / lazo de la bomba / calibracion

d = Lienzo(W, H)

# ======================= FILA 1: calculo por latido (firmware) =======================
d.txt(1262, 70, "Firmware: una vez por latido", 20)
d.recuadro_punteado(90, 100, 1285, 140)
d.segs([(70, F1), (108, F1)]); d.txt(40, 212, r"$p_k$", 21)
d.bloque("s_pos", 110, F1 - 32, 150, 64, "Posición", r"$x(p)$   (1)")
d.segs([(260, F1), (308, F1)]); d.txt(284, F1 - 46, r"$x_k$", 21)
d.bloque("s_env", 310, F1 - 32, 150, 64, "Envolvente", r"$E(x)$   (2)")
d.segs([(460, F1), (508, F1)]); d.txt(484, F1 - 46, r"$V_k$", 21)
d.bloque("s_gv", 510, F1 - 32, 190, 64, "Tabla GV", r"$n_0(p),\ v_s(p)$   (3)")
d.segs([(700, F1), (748, F1)]); d.txt(724, F1 - 46, r"$N_k$", 21)
d.bloque("s_top", 750, F1 - 32, 170, 64, "Tope y escalón", "(4)")
d.segs([(920, F1), (968, F1)]); d.txt(944, F1 - 46, r"$N_k^{*}$", 21)
d.bloque("s_for", 970, F1 - 32, 170, 64, "Forma del pulso", r"$F(\theta)$   (5)")
d.segs([(1140, F1), (1188, F1)]); d.txt(1164, F1 - 46, r"$q(t)$", 21)
d.bloque("s_pas", 1190, F1 - 32, 160, 64, "Perfil de pasos", "(6)")
# entradas por arriba
d.txt(185, 40, r"$\mathrm{SYS},\ \mathrm{DIA},\ \mathrm{onda}$", 18); d.segs([(185, 54), (185, F1 - 34)])
d.txt(385, 40, r"$\mathrm{mL}$", 18); d.segs([(385, 54), (385, F1 - 34)])
d.ax.add_patch(Circle((605, 40), 16, fc="white", ec="black", lw=1.8, zorder=3)); d.txt(605, 40, "A", 17)
d.segs([(605, 56), (605, 100), (605, F1 - 34)], punteada=True)
d.txt(835, 40, r"$\mathrm{NMAX},\ \mathrm{lpm}$", 18); d.segs([(835, 54), (835, F1 - 34)])
d.txt(1055, 40, r"$\mathrm{lpm}$", 18); d.segs([(1055, 54), (1055, F1 - 34)])
# la presion al pie llega a (1), a la tabla y al tope/escalon
d.punto(70, 262)
d.segs([(70, 262), (835, 262), (835, F1 + 34)])
d.punto(605, 262); d.segs([(605, 262), (605, F1 + 34)])
d.txt(330, 286, r"$p_k$", 21)
# bajada a la fila 2
d.segs([(1350, F1), (1420, F1), (1420, F2), (1342, F2)]); d.txt(1440, 300, r"$\mathrm{STEP},\ \mathrm{DIR}$", 18, ha="left")

# ======================= FILA 2: mecanica, aire y medicion (de derecha a izquierda) =======================
d.bloque("s_drv", 1160, F2 - 32, 180, 64, "Driver DM556D", "(7)")
d.segs([(1160, F2), (1112, F2)]); d.txt(1136, F2 - 46, r"$i(t)$", 21)
d.bloque("s_mot", 930, F2 - 32, 180, 64, "Motor y husillo", "(M1)")
d.segs([(930, F2), (882, F2)]); d.txt(906, F2 - 46, r"$q_r(t)$", 21)
d.bloque("s_cam", 700, F2 - 32, 180, 64, "Émbolo y silicona", "(M2)")
d.segs([(700, F2), (666, F2)]); d.txt(683, F2 - 46, r"$\Delta p$", 21)
d.suma("s_sum", 640, F2, 24)
d.txt(684, F2 + 26, "+", 20); d.txt(662, F2 + 52, "+", 20)
d.segs([(616, F2), (572, F2)]); d.txt(594, F2 - 46, r"$p(t)$", 21)
d.bloque("s_sen", 400, F2 - 32, 170, 64, "MP3V5050GP", "sensor   (8)")
d.segs([(400, F2), (342, F2)]); d.txt(371, F2 - 46, r"$V_{\mathrm{out}}$", 19)
d.bloque("s_adc", 172, F2 - 32, 170, 64, "ADC y media", "(9)")
d.segs([(172, F2), (70, F2)], flecha=False)
d.segs([(70, F2), (70, 262)], flecha=False)
d.segs([(70, 262), (70, F1)], flecha=False)
d.punto(70, F2); d.txt(122, F2 + 28, r"$p_k$", 21)
# parametros del sensor
d.txt(257, 548, r"$V_S,\ \mathrm{tara},\ \mathrm{PGAIN},\ \mathrm{VOFF}$", 17); d.segs([(257, 530), (257, F2 + 34)])
# presion de fondo: EDAN (producto final) o bomba (calibracion)
d.recuadro_punteado(590, 510, 270, 82, None)
d.txt(725, 535, "Presión de fondo", 19); d.txt(725, 558, "EDAN (producto final)", 15); d.txt(725, 577, "o bomba + válvula (calibración)", 15)
d.segs([(640, 510), (640, F2 + 26)]); d.txt(612, 490, r"$P_{\mathrm{fondo}}(t)$", 18, ha="right")
# finales de carrera
d.bloque("s_fc", 930, 510, 180, 64, "FC-51 y HOME", "(10)")
d.segs([(1020, 510), (1020, 480), (1020, F2 + 34)], punteada=True); d.txt(1032, 486, "posición, límite", 14, ha="left")

# ======================= FILA 3: lazo aparte de la bomba (solo calibracion) =======================
d.recuadro_punteado(40, 690, 850, 270, None)
d.txt(400, 668, "Lazo aparte: bomba (solo calibración)", 20)
d.segs([(70, F2), (70, F3), (126, F3)], flecha=True)
d.punto(70, F2)   # derivacion de p_k hacia abajo
d.suma("s_sum2", 150, F3, 24)
d.txt(104, F3 - 24, "−", 20); d.txt(176, F3 - 52, "+", 20)
d.txt(150, 722, r"$p^{*}$", 20); d.segs([(150, 740), (150, F3 - 26)])
d.segs([(174, F3), (214, F3)]); d.txt(194, F3 + 30, r"$e$", 19)
d.bloque("s_pid", 214, F3 - 32, 180, 64, "PID de presión", r"$K_p,\ K_i$   (11)")
d.segs([(394, F3), (434, F3)]); d.txt(414, F3 - 46, r"$u$", 19)
d.bloque("s_pwm", 434, F3 - 32, 180, 64, "PWM bomba", r"$\mathrm{MIN},\ \mathrm{DHI}$   (12)")
d.segs([(614, F3), (654, F3)]); d.txt(634, F3 - 46, r"$d$", 19)
d.bloque("s_bom", 654, F3 - 32, 180, 64, "Bomba y válvula", "(M3)")
d.segs([(744, F3 - 32), (744, 592)]); d.txt(762, 655, "caudal de aire", 15, ha="left")

# ======================= FILA 4: calibracion (offline) =======================
d.recuadro_punteado(40, 1010, 1480, 190, "Calibración: se hace antes y escribe la tabla que lee el bloque (3)")
d.bloque("c1", 90, F4 - 32, 180, 64, "HOME y ZERO", "referencia y cero")
d.segs([(270, F4), (320, F4)])
d.bloque("c2", 320, F4 - 32, 200, 64, "Cámara cerrada 4C", r"$N \times p$")
d.segs([(520, F4), (570, F4)])
d.bloque("c3", 570, F4 - 32, 220, 64, "Modelo de la silicona", "(M4)")
d.segs([(790, F4), (840, F4)])
d.bloque("c4", 840, F4 - 32, 180, 64, "Tabla GV", "se guarda en la NVS")
d.segs([(1020, F4), (1070, F4)])
d.bloque("c5", 1070, F4 - 32, 230, 64, "Validación", "EDAN + ProSim (día final)")
d.segs([(930, F4 + 32), (930, 1170)])
d.ax.add_patch(Circle((930, 1170), 16, fc="white", ec="black", lw=1.8, zorder=3)); d.txt(930, 1170, "A", 17)
d.txt(1010, 1170, "= la tabla que entra al bloque (3)", 15, ha="left")

hoja = [
    (r"$p(t)$", "presión en la cámara o el brazalete (mmHg)"),
    (r"$p_k$", "presión al pie del latido k: media de 5 muestras de 10 ms (mmHg)"),
    (r"$x_k$", "posición en la envolvente: 0 = DIA, 1 = SYS"),
    (r"$V_k$", "volumen que debe empujar el latido k (mL equivalentes del ProSim)"),
    (r"$N_k,\ N_k^{*}$", "recorrido del latido en pasos; * = después del tope y del escalón"),
    (r"$q(t),\ q_r(t)$", "posición ordenada y real del émbolo (pasos; la real no se mide)"),
    (r"$i(t)$", "corriente de fase del motor (la fija el driver; no se mide)"),
    (r"$\Delta p$", "pulso de presión que produce el émbolo (mmHg)"),
    (r"$P_{\mathrm{fondo}}$", "presión de fondo: inflado y escalones del EDAN, o la bomba"),
    (r"$V_{\mathrm{out}}$", "tensión de salida del sensor (V)"),
    (r"$p^{*},\ e,\ u,\ d$", "objetivo, error, salida del PID (%) y PWM aplicado (%)"),
    None,
    (r"$n_0(p),\ v_s(p)$", "tabla GV: pasos de holgura y mL por paso a la presión p"),
    (r"$E(x),\ F(\theta)$", "envolvente y forma del pulso (tablas del algoritmo v3)"),
    (r"$\mathrm{SYS},\ \mathrm{DIA},\ \mathrm{mL},\ \mathrm{onda},\ \mathrm{lpm}$", "valores que se quieren simular"),
    (r"$\mathrm{NMAX}$", "recorrido máximo seguro del émbolo (pasos), guardado en la NVS"),
    (r"$V_S,\ \mathrm{tara},\ \mathrm{PGAIN},\ \mathrm{VOFF}$", "calibración del sensor (NVS)"),
    (r"$K_p,\ K_i,\ \mathrm{MIN},\ \mathrm{DHI}$", "sintonía de la bomba (NVS)"),
]
ecs = [
    ("(1)", r"$x_k = \dfrac{p_k - \mathrm{DIA} - c}{\mathrm{SYS} - \mathrm{DIA}},\quad c = 1{,}09\,(\mathrm{onda} + 3) + 0{,}09\,(\mathrm{SYS} - \mathrm{DIA} - 45)$", "Posición (v3)", 62),
    ("(2)", r"$V_k = \mathrm{mL}\cdot E(x_k)$,   $V_k = 0$ si $p_k < 10$ mmHg", "Envolvente (tabla de 11 puntos)", 40),
    ("(3)", r"$N_k = n_0(p_k) + \dfrac{V_k}{v_s(p_k)}$", "Tabla GV: interpolación lineal en p", 62),
    ("(4)", r"$N_k^{*} = \min(N_k,\ \mathrm{NMAX},\ N_{max}(\mathrm{lpm}))$;   si $\max - \min > 2$ mmHg: $N_k^{*} = N_{k-1}^{*}$", "Tope y escalón en curso", 40),
    ("(5)", r"$q(t) = \mathrm{round}\!\left[N_k^{*}\,F(\theta)\right],\quad \theta = t/T,\quad T = 60/\mathrm{lpm}$", "Forma del pulso (hacia la cámara y vuelta)", 40),
    ("(6)", r"$N_{max}(\mathrm{lpm}) = \dfrac{T}{160\ \mu\mathrm{s}\cdot 5{,}82}$", "Perfil de pasos: 160 µs mínimo entre pasos", 62),
    ("(7)", r"$1\ \mathrm{vuelta} = 1600\ \mathrm{pasos}$   (STEP de 5 µs, DIR con 10 µs de espera)", "Driver: según la etiqueta del DM556D", 40),
    ("(8)", r"$V_{\mathrm{out}} = V_S\,(0{,}018\,P_{\mathrm{kPa}} + 0{,}04)$", "Sensor (hoja ST DS15210, Fig. 6)", 40),
    ("(9)", r"$p_k = 0{,}750062\cdot \mathrm{PGAIN}\cdot\left(P_{\mathrm{mbar}} - \mathrm{tara} - \mathrm{VOFF}\right)$,   media de 5 muestras", "ADC a 1 kHz y media de 10 ms", 40),
    ("(10)", r"$d = b_{D4} - b_{\mathrm{ref}}$;   $q \leftarrow q - d$ y vuelve al reposo", "HOME: corrige los pasos perdidos", 40),
    ("(11)", r"$u = K_p\,e + K_i\!\int e\,dt,\qquad e = p^{*} - p$", "PID de la bomba", 40),
    ("(12)", r"$d = \mathrm{MIN} + u\,\dfrac{\mathrm{DHI} - \mathrm{MIN}}{100}$   (0 si $u < 0{,}5$)", "Zona muerta de la bomba", 62),
    ("(M1)", r"$q_r(t) \approx q(t)\ \ \mathrm{si\ no\ se\ pierden\ pasos}$", "Se supone (se comprueba con HOME)", 40),
    ("(M2)", r"$r = \dfrac{\Delta p}{P_{abs}} = (aN + bN^{2})\,\left[1 + g\,(p - 100)\right]$   (cámara sola)", "Boyle + silicona (propuesta, 3 constantes)", 62),
    ("(M3)", r"$P_{abs} = p + 760\ \mathrm{mmHg}$;  con brazalete: $\Delta p = G\cdot 2{,}673\cdot k(p)\cdot V$", "Aire", 40),
    ("(M4)", r"$N = \dfrac{-a + \sqrt{a^{2} + 4\,b\,r^{*}/w(p)}}{2b},\quad w(p) = 1 + g\,(p - 100)$", "Inversa del modelo cuadrático", 62),
]
guardar(d.fig, SALIDA, "sistema_diagrama")
guardar(tabla_variables(hoja, ancho=1250, col2=420), SALIDA, "sistema_leyenda_variables")
guardar(tabla_ecuaciones(ecs, ancho=1400), SALIDA, "sistema_ecuaciones")
print("listo:", os.path.abspath(SALIDA))
