"""NEMA, sistema del 2026-12-10: generador de pulsos NIBP con un tensiometro de casa (Jumper JPD-HA121).
Sin EDAN, sin ProSim, sin bomba ni valvula. Comprobado contra pio_nibp_generador/src (main.cpp, nibp_modo.h,
generador_v3.h, finales.h) y fase2_nibp/herramientas (tensiometro.py, gv_desde_caln.py, analisis_latidos.py).

Figura 1 (sistema_diagrama): el sistema mientras genera. Figura 2 (sistema_calibracion): lo que hace la PC antes
(tabla GV) y en cada medida. El sistema anterior (EDAN + bomba) sigue en generador_sistema_completo.py.

Uso: python generador_tensiometro.py C:\\NEMA\\fase2_nibp\\generador\\assets
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from matplotlib.patches import Circle
from bloques import Lienzo, guardar, tabla_ecuaciones, tabla_variables

SALIDA = sys.argv[1] if len(sys.argv) > 1 else "salida"


def conector(d, x, y, letra):
    d.ax.add_patch(Circle((x, y), 17, fc="white", ec="black", lw=1.8, zorder=3))
    d.txt(x, y, letra, 17, zorder=4)


# =================================================================================================
# FIGURA 1: el sistema mientras genera
# =================================================================================================
W, H = 1600, 860
d = Lienzo(W, H)
F1, F2, F3 = 285, 545, 740          # ejes: calculo en el ESP32 / motor, aire y sensor / tensiometro
BW, BH = 170, 68

# ---- PC ----
d.bloque("pc", 110, 30, 1395, 62, "PC: ble_control.html + servidor_latido.py", "manda las órdenes y registra (Bluetooth)")

# ---- fila 1: firmware ----
d.recuadro_punteado(92, 170, 1431, 165, None)
d.txt(110, 152, "ESP32: cálculo, una vez por latido", 19, ha="left")
X = [110, 355, 600, 845, 1090, 1335]
nombres = [("b1", "Pie del latido", "(1)"), ("b2", "Posición", r"$x$   (2)"), ("b3", "Curva común", r"$E(x)$   (3)"),
           ("b4", "Tabla GV", r"$n_0,\ v_s$   (4)"), ("b5", "Tope", r"$\mathrm{NMAX}$   (5)"), ("b6", "Forma y pasos", r"$F(\theta)$   (6)")]
for x, (gid, nom, sub) in zip(X, nombres):
    d.bloque(gid, x, F1 - BH / 2, BW, BH, nom, sub)
for i, s in enumerate([r"$p_k$", r"$x_k$", r"$V_k$", r"$N_k$", r"$N_k^{*}$"]):
    d.segs([(X[i] + BW, F1), (X[i + 1] - 2, F1)])
    d.txt((X[i] + BW + X[i + 1]) / 2, F1 - 46, s, 21)
# ordenes de la PC
for cx, s in [(440, r"$\mathrm{SYS},\ \mathrm{DIA},\ \mathrm{onda}$"), (685, r"$\mathrm{mL}$"),
              (930, "tabla GV (fig. 2)"), (1175, r"$\mathrm{NMAX},\ \mathrm{lpm}$"), (1420, r"$\mathrm{lpm}$")]:
    d.segs([(cx, 92), (cx, F1 - BH / 2 - 2)])
    d.txt(cx + 12, 124, s, 18, ha="left")
# la presion al pie tambien elige la fila de la tabla GV
d.punto(317, F1); d.segs([(317, F1), (317, 362), (930, 362), (930, F1 + BH / 2 + 2)])
d.txt(620, 386, r"$p_k$", 21)
# bajada al driver
d.segs([(1505, F1), (1560, F1), (1560, F2), (1522, F2)])
d.txt(1548, 458, r"$\mathrm{STEP},\ \mathrm{DIR}$", 18, ha="right")

# ---- fila 2: motor, aire y medida (de derecha a izquierda) ----
d.bloque("drv", 1350, F2 - BH / 2, BW, BH, "Driver DM556D", "(7)")
d.segs([(1350, F2), (1292, F2)]); d.txt(1321, F2 - 46, r"$i(t)$", 21)
d.bloque("mot", 1120, F2 - BH / 2, BW, BH, "Motor y husillo", "(M1)")
d.segs([(1120, F2), (1062, F2)]); d.txt(1091, F2 - 46, r"$q_r(t)$", 21)
d.bloque("sil", 880, F2 - BH / 2, 180, BH, "Émbolo y silicona", "(M2)")
d.segs([(880, F2), (822, F2)]); d.txt(851, F2 - 46, r"$\Delta V(t)$", 21)
d.bloque("air", 650, F2 - BH / 2, BW, BH, "Aire y brazalete", "(M3)")
d.suma("sum", 570, F2, 24)
d.segs([(650, F2), (596, F2)]); d.txt(622, F2 - 46, r"$\Delta p(t)$", 21)
d.txt(607, F2 + 20, "+", 20); d.txt(589, F2 + 45, "+", 20)
d.segs([(546, F2), (452, F2)]); d.txt(500, F2 - 46, r"$p(t)$", 21)
d.bloque("sen", 300, F2 - BH / 2, 150, BH, "MP3V5050GP", "sensor   (8)")
d.segs([(300, F2), (252, F2)]); d.txt(276, F2 - 46, r"$V_{\mathrm{out}}$", 19)
d.bloque("adc", 100, F2 - BH / 2, 150, BH, "ADC y media", "GPIO34   (9)")
# vuelta de la presion: al calculo y a la PC
d.segs([(100, F2), (50, F2), (50, F1), (108, F1)]); d.txt(62, 420, r"$p_n$", 21, ha="left")
d.punto(50, F1); d.segs([(50, F1), (50, 61), (108, 61)])
d.txt(62, 112, r"$p_n$" + " y posición", 18, ha="left")

# ---- fila 3: tensiometro y sensores de posicion ----
d.punto(500, F2); d.segs([(500, F2), (500, F3 - BH / 2 - 2)])
d.txt(488, 640, "mide", 17, ha="right")
d.bloque("ten", 465, F3 - BH / 2, 210, BH, "Tensiómetro", "Jumper JPD-HA121   (M4)")
d.segs([(570, F3 - BH / 2), (570, F2 + 26)])
d.txt(584, 640, r"$p_f(t)$: infla y desinfla", 18, ha="left")
d.segs([(465, F3), (330, F3)])
d.txt(318, F3 - 12, "SYS, DIA, FC", 19, ha="right"); d.txt(318, F3 + 14, "en su pantalla", 17, ha="right")

d.bloque("fc", 1105, F3 - BH / 2, 200, BH, "FC-51: D4 y D22", "HOME y topes   (10)")
d.segs([(1205, F2 + BH / 2), (1205, F3 - BH / 2 - 2)], punteada=True)
d.txt(1217, 640, "ven la placa", 17, ha="left")
d.segs([(1305, F3), (1380, F3)], flecha=False, punteada=True); conector(d, 1397, F3, "B")
conector(d, 1420, 408, "B"); d.segs([(1420, 391), (1420, F1 + BH / 2 + 2)], punteada=True)

d.txt(800, 825, "Conector B: las señales de D4 y D22 llegan al ESP32 y detienen los pasos.", 17)
guardar(d.fig, SALIDA, "sistema_diagrama")

# =================================================================================================
# FIGURA 2: lo que hace la PC (calibrar una vez; despues, cada medida)
# =================================================================================================
d = Lienzo(1600, 430)
Y1, Y2 = 125, 325

d.txt(30, 40, "A. Calibrar: una vez por montaje (llena la tabla GV)", 20, ha="left")
a = [(30, 190, "HOME y ZERO", "referencia y cero"), (290, 220, "CALN 600 60", "golpe fijo, con tensiómetro"),
     (580, 210, "Ajuste por latido", "(11)"), (860, 230, "Pulso por paso", r"$g(p),\ v_s(p)$   (12) (13)"),
     (1160, 190, "Tabla GV", "se guarda en el ESP32")]
for x, w, n, s in a:
    d.bloque("a", x, Y1 - 34, w, 68, n, s)
for i, s in enumerate(["", r"$p,\ q$", r"$A_j,\ p_j$", r"$v_s(p)$"]):
    x0, x1 = a[i][0] + a[i][1], a[i + 1][0]
    d.segs([(x0, Y1), (x1 - 2, Y1)])
    if s:
        d.txt((x0 + x1) / 2, Y1 - 50, s, 19)
d.segs([(1350, Y1), (1410, Y1)])
d.txt(1420, Y1 - 12, "al bloque (4)", 18, ha="left"); d.txt(1420, Y1 + 14, "de la figura 1", 18, ha="left")

d.txt(30, 240, "B. Cada medida: herramientas/tensiometro.py (serie.py la repite para cada valor de la matriz)", 20, ha="left")
b = [(30, 190, "HOME y ZERO", "placa en reposo"), (280, 210, "Armar NIBP", "antes de inflar"),
     (550, 220, "Pulsar START", "lo hace el usuario"), (830, 190, "Grabar", r"$p$" + " y posición"),
     (1080, 220, "NIBPOFF", "y apartar la placa"), (1360, 210, "Comparar", "pedido / leído")]
for x, w, n, s in b:
    d.bloque("b", x, Y2 - 34, w, 68, n, s)
for i in range(len(b) - 1):
    d.segs([(b[i][0] + b[i][1], Y2), (b[i + 1][0] - 2, Y2)])
d.txt(800, 400, "Aquí las flechas indican el orden de los pasos, no señales.", 17)
guardar(d.fig, SALIDA, "sistema_calibracion")

# =================================================================================================
# LEYENDAS
# =================================================================================================
hoja = [
    (r"$p(t)$", "presión en la línea y el brazalete (mmHg)"),
    (r"$p_f(t)$", "presión que pone el tensiómetro: inflado y desinflado (mmHg)"),
    (r"$\Delta p(t)$", "pulso que añade el NEMA (mmHg)"),
    (r"$V_{\mathrm{out}}$", "tensión de salida del sensor (V)"),
    (r"$p_n$", "presión digital, una muestra cada 10 ms (mmHg)"),
    (r"$p_k$", "presión al pie del latido " + r"$k$" + ", justo antes del golpe (mmHg)"),
    (r"$x_k$", "posición en la curva: 0 = DIA, 1 = SYS (sin unidad)"),
    (r"$V_k$", "volumen que pide el latido " + r"$k$" + " (mL equivalentes del ProSim)"),
    (r"$N_k,\ N_k^{*}$", "largo del golpe en pasos; con * ya tiene el tope"),
    (r"$q(t),\ q_r(t)$", "posición ordenada y real de la placa (pasos; la real no se mide)"),
    (r"$i(t)$", "corriente del motor (la fija el driver)"),
    (r"$\Delta V(t)$", "aire que desplaza la silicona (no se mide por separado)"),
    (r"$A_j$", "amplitud medida del latido " + r"$j$" + " en la calibración (mmHg)"),
    (r"$c_0,\ c_1,\ t_d$", "línea base y retardo que ajusta cada latido en la ecuación (11)"),
    (r"$c,\ \delta$", "corrección de la posición (mmHg) y presión referida a 90 mmHg"),
    (r"$T,\ N_{\mathrm{lim}}$", "duración de un latido (s) y golpe máximo que cabe en ese tiempo"),
    None,
    (r"$\mathrm{SYS},\ \mathrm{DIA}$", "presiones que se quieren simular (mmHg); primera prueba: 120 y 80"),
    (r"$\mathrm{lpm},\ \mathrm{mL},\ \mathrm{onda}$", "latidos por minuto, volumen y onda; primera prueba: 60, 1 y −3"),
    (r"$E(x),\ F(\theta)$", "curva común y forma del pulso (tablas del algoritmo v3, del ProSim)"),
    (r"$n_0(p),\ v_s(p)$", "tabla GV: 6 puntos de 45 a 160 mmHg, " + r"$n_0 = 0$"),
    (r"$g(p)$", "mmHg de pulso por cada paso, medido con el tensiómetro"),
    (r"$k(p)$", "cuánto cambia el pulso con la presión de fondo (algoritmo v3)"),
    (r"$\mathrm{NMAX}$", "golpe máximo permitido: 640 pasos (guardado en el ESP32)"),
    (r"$V_S,\ \mathrm{tara},\ \mathrm{PGAIN}$", "alimentación, cero y ganancia del sensor"),
    (r"$b_{D4},\ b_{\mathrm{ref}}$", "borde donde D4 ve la placa: medido ahora y guardado (pasos)"),
]
ecs = [
    ("(1)", r"$p_k = \dfrac{1}{10}\,\sum_{i=0}^{9}\, p_{n-i}$", "Pie: media de 100 ms", 78),
    ("", r"$p_k = \bar{p}_3$", "", 38, "en su lugar, si las 3 muestras nuevas están más de 3 mmHg bajo las de unos 80 ms antes"),
    ("(2)", r"$x_k = \dfrac{p_k - \mathrm{DIA} - c}{\mathrm{SYS} - \mathrm{DIA}},\quad c = 1{,}09\,(\mathrm{onda} + 3) + 0{,}09\,(\mathrm{SYS} - \mathrm{DIA} - 45)$", "Posición", 66),
    ("(3)", r"$V_k = \mathrm{mL}\cdot E(x_k) \qquad (V_k = 0\ \ \mathrm{si}\ \ p_k < 10\ \mathrm{mmHg})$", "Curva común (11 puntos)", 40),
    ("(4)", r"$N_k = n_0(p_k) + \dfrac{V_k}{v_s(p_k)}$", "Tabla GV, interpolada", 66),
    ("(5)", r"$N_k^{*} = \min\,(N_k,\ \mathrm{NMAX},\ N_{\mathrm{lim}}),\quad N_{\mathrm{lim}} = \dfrac{T}{160\ \mu\mathrm{s}\cdot 5{,}82},\quad T = \dfrac{60}{\mathrm{lpm}}$", "Topes", 66),
    ("(6)", r"$q(t) = N_k^{*}\,F(t/T)$", "Golpe y vuelta", 40, "redondeado a pasos; mínimo 160 µs entre pasos"),
    ("(7)", r"$1\ \mathrm{vuelta} = 1600\ \mathrm{pasos}$", "Driver", 40),
    ("(8)", r"$V_{\mathrm{out}} = V_S\,(0{,}018\,P_{\mathrm{kPa}} + 0{,}04)$", "Sensor (hoja ST)", 40),
    ("(9)", r"$p_n = 0{,}750062\cdot \mathrm{PGAIN}\cdot (10\,P_{\mathrm{kPa}} - \mathrm{tara})$", "ADC a 1 kHz", 40, "media de 10 ms"),
    ("(10)", r"$q \leftarrow q - (b_{D4} - b_{\mathrm{ref}}),\ \ \mathrm{y\ vuelve\ a}\ q = 0$", "HOME", 40, "solo con menos de 5 mmHg"),
    ("(11)", r"$p(t) \approx c_0 + c_1 t + A_j\,\dfrac{|q(t - t_d)|}{N}$", "Un ajuste por latido (N = 600)", 66),
    ("(12)", r"$g(p) = \dfrac{\mathrm{mediana}(A_j)}{N},\qquad v_s(p) = \dfrac{g(p)}{2{,}673\,k(p)},\qquad n_0 = 0$", "Tabla GV", 66),
    ("(13)", r"$k(p) = e^{\,0{,}2547\,\delta\, -\, 0{,}2277\,\delta^{2}},\qquad \delta = (p - 90)/100$", "p limitada a 30–220", 40),
    ("(M1)", r"$q_r(t) \approx q(t)$", "Supuesto: no pierde pasos", 40),
    ("(M2)", r"$\Delta V(t) \propto q_r(t)$", "Supuesto", 40),
    ("(M3)", r"$\Delta p(t) \approx g(p)\,q_r(t), \qquad p(t) = p_f(t) + \Delta p(t)$", "Solo se mide el conjunto", 40),
    ("(M4)", r"$\dfrac{dp_f}{dt} \approx -0{,}06\,p_f\quad \mathrm{(de\ 200\ a\ 50\ mmHg)}$", "Medido el 10-12, un ciclo", 66, "infla a unos 27 mmHg/s"),
]
guardar(tabla_variables(hoja, ancho=1050, col2=250), SALIDA, "sistema_leyenda_variables")
guardar(tabla_ecuaciones(ecs, ancho=1250), SALIDA, "sistema_ecuaciones")
print("listo:", os.path.abspath(SALIDA))
