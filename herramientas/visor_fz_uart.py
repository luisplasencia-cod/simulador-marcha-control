"""Visor en vivo de Fz CRUDO del ADC (ESP32 de lectura por UART, /dev/ttyAMA0). Solo lee: no abre el ESP32 de motores.
Muestra el valor SIN tara (para ver si la salida analógica del AMTI está en rango) y la tensión equivalente en AIN
(1.7665 mV/N, configuración 10 V / ganancia 2000). Cerrar la ventana ANTES de usar la interfaz (comparten el puerto).
Uso: .venv/bin/python herramientas/visor_fz_uart.py   (2026-12-02, pedido de Luis)"""
import re
import threading
import time
from collections import deque

import matplotlib.pyplot as plt
import serial

PUERTO, MV_POR_N, VENTANA_S = "/dev/ttyAMA0", 1.7665, 10.0
datos = deque(maxlen=20000)
cont = {"n": 0}


def leer():
    s = serial.Serial(PUERTO, 115200, timeout=0.05)
    s.reset_input_buffer()
    buf = b""
    while True:
        buf += s.read(s.in_waiting or 1)
        vals = re.findall(rb"<(-?[\d.]+)>", buf)
        if vals:
            buf = buf[buf.rfind(b">") + 1:]
            t = time.monotonic()
            for v in vals:
                try:
                    datos.append((t, float(v)))
                    cont["n"] += 1
                except ValueError:
                    pass


threading.Thread(target=leer, daemon=True).start()
plt.rcParams["font.size"] = 14
fig, ax = plt.subplots(figsize=(12, 7))
fig.canvas.manager.set_window_title("Fz crudo del ADC (AMTI analógico)")
linea, = ax.plot([], [], lw=1)
txt = fig.text(0.5, 0.93, "", ha="center", fontsize=30, weight="bold")
ax.set_xlabel("tiempo (s)")
ax.set_ylabel("Fz crudo, sin tara (N)")
ax.grid(True)
n_prev, t_prev = 0, time.monotonic()
while plt.fignum_exists(fig.number):
    if datos:
        t_fin = datos[-1][0]
        xs = [t - t_fin for t, _ in datos if t_fin - t < VENTANA_S]
        ys = [v for t, v in datos if t_fin - t < VENTANA_S]
        linea.set_data(xs, ys)
        ax.set_xlim(-VENTANA_S, 0)
        lo, hi = min(ys), max(ys)
        ax.set_ylim(lo - 10 - 0.1 * (hi - lo), hi + 10 + 0.1 * (hi - lo))
        ahora = time.monotonic()
        tasa = (cont["n"] - n_prev) / max(1e-3, ahora - t_prev)
        n_prev, t_prev = cont["n"], ahora
        f = sorted(ys[-50:])[len(ys[-50:]) // 2]
        fuera = abs(f) > 2500
        txt.set_text(f"Fz = {f:8.1f} N   ({f * MV_POR_N / 1000:+.2f} V en AIN)   {tasa:4.0f} muestras/s"
                     + ("   ⚠ FUERA DE RANGO" if fuera else ""))
        txt.set_color("#c62828" if fuera or tasa < 500 else "#1b8a3a")
    plt.pause(0.25)
