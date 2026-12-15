"""Generador de pulsos NIBP del NEMA (modo NIBP de pio_nibp_generador, algoritmo v3), 2026-12-08.
Es un lazo ABIERTO por tabla (prealimentación): la presión medida elige cuánto volumen empujar en cada latido; el pulso no se realimenta.
La presión de fondo la pone el EDAN (o, en pruebas, nuestra bomba con su PID: ese lazo está en la otra figura).
Uso: python generador_nibp_nema.py [carpeta_de_salida]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from bloques import Lienzo, guardar, tabla_ecuaciones, tabla_variables

SALIDA = sys.argv[1] if len(sys.argv) > 1 else "salida"
W, H = 1400, 560
F1, F2 = 175, 440            # ejes de la fila de arriba (cálculo por latido) y de abajo (mecánica y aire)

d = Lienzo(W, H)
# ---- fila de arriba: cálculo por latido (firmware) ----
d.punto(70, F1)
d.segs([(70, F1), (128, F1)]); d.txt(92, F1 + 26, r"$p_k$", 21)
d.bloque("g_pos", 130, F1 - 32, 170, 64, "Posición", r"$x(p)$   (1)")
d.segs([(300, F1), (348, F1)]); d.txt(324, F1 - 46, r"$x_k$", 21)
d.bloque("g_env", 350, F1 - 32, 170, 64, "Envolvente", r"$E(x)$   (2)")
d.segs([(520, F1), (568, F1)]); d.txt(544, F1 - 46, r"$V_k$", 21)
d.bloque("g_tab", 570, F1 - 32, 190, 64, "Tabla del NEMA", r"$n_0(p),\ v_s(p)$   (3)")
d.segs([(760, F1), (808, F1)]); d.txt(784, F1 - 46, r"$N_k$", 21)
d.bloque("g_top", 810, F1 - 32, 170, 64, "Tope y escalón", "(4)")
d.segs([(980, F1), (1028, F1)]); d.txt(1004, F1 - 46, r"$N_k^{*}$", 21)
d.bloque("g_for", 1030, F1 - 32, 170, 64, "Forma del pulso", r"$F(\theta)$   (5)")
# parámetros que entran por arriba
d.txt(215, 52, r"$\mathrm{SYS},\ \mathrm{DIA},\ \mathrm{onda}$", 18); d.segs([(215, 66), (215, F1 - 34)])
d.txt(435, 52, r"$\mathrm{mL}$", 18); d.segs([(435, 66), (435, F1 - 34)])
d.txt(895, 52, r"$\mathrm{NMAX},\ \mathrm{lpm}$", 18); d.segs([(895, 66), (895, F1 - 34)])
d.recuadro_punteado(110, 92, 1110, 128, "Firmware (una vez por latido)")
# la tabla también necesita la presión: derivación por debajo de la fila de arriba
d.punto(70, 262); d.segs([(70, 262), (665, 262), (665, F1 + 34)])
# ---- bajada a la fila de abajo ----
d.segs([(1200, F1), (1300, F1), (1300, F2), (1232, F2)]); d.txt(1330, 300, r"$q(t)$", 21)
# ---- fila de abajo: mecánica y aire (modelo, M) ----
d.bloque("g_mot", 1060, F2 - 32, 170, 64, "Motor y émbolo", "(M1)")
d.segs([(1060, F2), (902, F2)]); d.txt(981, F2 - 46, r"$\Delta V(t)$", 21)
d.bloque("g_sil", 730, F2 - 32, 170, 64, "Silicona y aire", "(M2)")
d.segs([(730, F2), (646, F2)]); d.txt(688, F2 - 46, r"$\Delta p$", 21)
d.suma("g_sum", 620, F2, 24)
d.txt(662, F2 + 22, "+", 20); d.txt(640, F2 - 56, "+", 20)
d.recuadro_punteado(520, 300, 200, 60, None)
d.txt(620, 318, "EDAN", 18); d.txt(620, 342, "(pruebas: bomba + PID)", 13)
d.segs([(620, 360), (620, F2 - 26)]); d.txt(575, 392, r"$P_{\mathrm{EDAN}}(t)$", 19)
d.segs([(596, F2), (442, F2)]); d.txt(519, F2 + 32, r"$p(t)$", 21)
d.bloque("g_sen", 270, F2 - 32, 170, 64, "Sensor y media", "(6)")
d.segs([(270, F2), (70, F2), (70, F1)], flecha=False)
d.txt(160, F2 - 30, r"$p_k$", 21)

hoja = [
    (r"$p(t)$", "presión en el brazalete o la cámara (mmHg)"),
    (r"$p_k$", "presión al pie del latido k: media de 5 muestras (mmHg)"),
    (r"$x_k$", "posición en la envolvente: 0 = DIA, 1 = SYS"),
    (r"$V_k$", "volumen que debe empujar el latido k (mL)"),
    (r"$N_k,\ N_k^{*}$", "recorrido del latido en pasos; * = tras tope y escalón"),
    (r"$q(t)$", "posición del émbolo (pasos hacia la cámara)"),
    (r"$\Delta V,\ \Delta p$", "aire desplazado (mL) y pulso de presión (mmHg)"),
    (r"$P_{\mathrm{EDAN}}(t)$", "presión de fondo del monitor (inflado y escalones)"),
    None,
    (r"$n_0(p)$", "pasos muertos hasta mover aire (medido: paso 4C)"),
    (r"$v_s(p)$", "mL por paso a la presión p ($s(p)\\,V_0$)"),
    (r"$E(x),\ F(\theta)$", "tablas del algoritmo v3 (envolvente, forma)"),
    (r"$\mathrm{SYS},\ \mathrm{DIA},\ \mathrm{mL},\ \mathrm{onda}$", "valores que se quieren simular"),
]
ecs = [
    ("(1)", r"$x_k = \dfrac{p_k - \mathrm{DIA} - c}{\mathrm{SYS} - \mathrm{DIA}},\quad c = a_o(\mathrm{onda} - o_r) + 0{,}09(\mathrm{SYS} - \mathrm{DIA} - 45)$", "Posición (v3)", 62),
    ("(2)", r"$V_k = \mathrm{mL}\cdot E(x_k)$", "Envolvente (tabla v3, de 0 a 1)", 40),
    ("(3)", r"$N_k = n_0(p_k) + \dfrac{V_k}{v_s(p_k)}$", "Tabla GV: interpolación lineal en p", 62),
    ("(4)", r"$N_k^{*} = \min(N_k,\ \mathrm{NMAX},\ N_{max}(\mathrm{lpm}))$;   si $\max - \min > 2$ mmHg: $N_k^{*} = N_{k-1}^{*}$", "Tope y escalón en curso", 40),
    ("(5)", r"$q(t) = N_k^{*}\,F(\theta),\quad \theta = t/T,\quad T = 60/\mathrm{lpm}$", "Forma del pulso (hacia la cámara y vuelta)", 40),
    ("(6)", r"$p_k = \dfrac{1}{5}\sum_{i=1}^{5} p(t_i)$", "Sensor y media", 62),
    ("(M1)", r"$\Delta V(t) \approx v_s(p)\,\max(0,\ q(t) - n_0(p))$", "Émbolo contra la silicona (medido con el 4C)", 40),
    ("(M2)", r"$\Delta p \approx \dfrac{P_{abs}}{V}\,\Delta V$   (Boyle);   con brazalete: $\Delta p = G\,a_{90}\,k(p)\,\Delta V$", "Aire", 62),
]
guardar(d.fig, SALIDA, "generador_diagrama")
guardar(tabla_variables(hoja, ancho=1080, col2=330), SALIDA, "generador_leyenda_variables")
guardar(tabla_ecuaciones(ecs, ancho=1300), SALIDA, "generador_ecuaciones")
print("listo:", os.path.abspath(SALIDA))
