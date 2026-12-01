#!/usr/bin/env python3
"""Simula el ESP32 de Ales en un puerto serie FALSO (pty) para probar el visor sin hardware.

Uso:
  .venv/bin/python ales/simular_esp32.py            # imprime la ruta del puerto falso, p. ej. /dev/pts/5
  .venv/bin/python ales/visor_sensores_esp32.py --puerto /dev/pts/5
Manda H ~11 Hz, T1/T2 10 Hz, I 10 Hz, S 1 Hz, algunos errores E y lineas corruptas a proposito.
La celda tiene un offset de 12.3 N; carga 0 los primeros 4 s (para probar TARAR).
Cada 15 s: de 5 a 7 s el IMU manda ok=0 (-> SIN IMU) y de 10 a 12 s no hay H (-> SIN DATOS).
"""
import math
import os
import pty
import random
import time

maestro, esclavo = pty.openpty()
print("Puerto falso:", os.ttyname(esclavo), flush=True)
n = 0
t0 = time.monotonic()


def enviar(linea):
    global n
    os.write(maestro, (linea + "\n").encode())
    n += 1


enviar("# CONFIG simulador")
prox = {"H": 0, "T": 0, "I": 0, "S": 0}
while True:
    t = time.monotonic() - t0
    tus = int(t * 1e6)
    if t >= prox["H"]:
        carga = 0 if t < 4 else 400 * max(0, math.sin(2 * math.pi * 0.5 * t))
        f = 12.3 + carga + random.gauss(0, 0.5)
        if not (10 <= t % 15 < 12):
            enviar("H,%d,%d,%d,%.3f" % (n, tus, int(f / 0.00022598), f))
        prox["H"] += 1 / 11
    if t >= prox["T"]:
        for s in (1, 2):
            st = 0 if random.random() > 0.05 else 2
            enviar("T,%d,%d,%d,%d,%d" % (n, tus, s, 150 + 50 * s + 30 * math.sin(t), st))
        prox["T"] += 0.1
    if t >= prox["I"]:
        ok = 0 if 5 <= t % 15 < 7 else 1
        enviar("I,%d,%d,850,%d,%.2f,%.2f,%.2f,3,3,3,2" % (n, tus, ok, 20 * math.sin(t), 179.5, 90.0))
        prox["I"] += 0.1
    if t >= prox["S"]:
        enviar("S,%d,%d,11,10,10,10,0,0,0,0,1200,0" % (n, tus)); prox["S"] += 1
        if random.random() < 0.3:
            enviar("E,%d,%d,T1,timeout,sim" % (n, tus))
        if random.random() < 0.5:
            enviar("H,%d,%d,123" % (n, tus))  # corrupta a proposito (faltan campos)
    time.sleep(0.005)
