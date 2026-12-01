"""R6: calibracion de Fz con pesas conocidas, contra m*g y contra NetForce.

Cadena VIGENTE (desde 2026-11-18): AMTI -> ADS1256 (diferencial AIN1/AIN0) -> ESP32 de lectura -> UART2 ->
RPi `/dev/ttyAMA0`. El firmware ya entrega NEWTONS (escala 1.7665 mV/N dentro del ESP32), asi que aqui se
ajusta  F_medida = a * F_ref + b  y se compara la GANANCIA `a` con 1 (error de escala en %).
  - F_ref = m * g de cada masa (g = 9.80665; la interfaz usa 9.81, diferencia 0.03 %).
  - Opcional: en cada paso Luis escribe lo que muestra NetForce (N); se ajusta tambien NetForce vs m*g y
    se reporta F_medida - NetForce. Asi se separa "el AMTI mide bien" de "nuestra cadena mide bien".
Reescrito 2026-12-01 (antes leia el ADS1256 por SPI directo, cableado que ya no existe). La ruta vieja se
conserva con --fuente spi solo por referencia historica.

PROBADO SOLO CON UN PTY FALSO (2026-12-01), NUNCA CON EL ESP32 REAL.

Antes de correr: que NINGUN otro proceso tenga abierto /dev/ttyAMA0 (`fuser /dev/ttyAMA0` vacio). Si la interfaz
o el lazo lo estan leyendo, los dos procesos se reparten los bytes y ambos leen mal. No mueve ningun motor y no
abre los ESP32 de motores (/dev/ttyUSB*).

Uso (interactivo, cada paso espera Enter; si stdin no es terminal, cuenta regresiva --espera):
    .venv/bin/python pruebas/calibracion_pesas.py --masas 0 5 10 20 0 [--seg 3] [--netforce]
Masas en kg, en el orden en que se ponen. Empezar Y terminar en 0 (plato vacio) para ver deriva.
"""
import argparse
import csv
import os
import statistics as st
import sys
import time
from datetime import datetime

G = 9.80665
AQUI = os.path.dirname(os.path.abspath(__file__))


def abrir_lector(a):
    if a.fuente == "uart":
        sys.path.insert(0, os.path.join(AQUI, "..", "control"))
        from lazo_fz_tiempo_real import LectorFzUART
        lec = LectorFzUART(a.puerto, signo=a.signo, filtro_60hz=True)
        return lec.leer_n, lec.cerrar
    from leer_ads1256_fz import ADS1256, N_PER_1000N   # ruta historica SPI (cableado retirado 2026-11-17)
    adc = ADS1256()
    return (lambda: adc.leer_volts() * 1000.0 / N_PER_1000N), adc.cerrar   # mV / (mV/N) = N


def ajuste(x, y):
    mx, my = st.mean(x), st.mean(y)
    sxx = sum((xi - mx) ** 2 for xi in x)
    a = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / sxx
    b = my - a * mx
    res = [yi - (a * xi + b) for xi, yi in zip(x, y)]
    ss = sum((yi - my) ** 2 for yi in y)
    r2 = 1 - sum(r * r for r in res) / ss if ss else float("nan")
    return a, b, r2, max(abs(r) for r in res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--masas", type=float, nargs="+", required=True, help="kg, en orden (incluir 0 al inicio y al final)")
    ap.add_argument("--seg", type=float, default=3.0, help="segundos de captura por paso")
    ap.add_argument("--espera", type=float, default=20.0, help="s de cuenta regresiva por paso si no hay teclado")
    ap.add_argument("--fuente", choices=("uart", "spi"), default="uart")
    ap.add_argument("--puerto", default="/dev/ttyAMA0", help="ESP32 de LECTURA (no el de motores)")
    ap.add_argument("--signo", type=float, default=1.0, help="+1 = carga sube Fz (confirmado en L3 2026-11-18)")
    ap.add_argument("--netforce", action="store_true", help="pedir en cada paso la lectura de NetForce (N)")
    ap.add_argument("--salida", default=None,
                    help="CSV (defecto pruebas/resultados/calibracion_pesas_uart_<fecha>.csv)")
    a = ap.parse_args()
    salida = a.salida or os.path.join(AQUI, "resultados",
                                      f"calibracion_pesas_{a.fuente}_{datetime.now():%Y%m%d_%H%M%S}.csv")
    interactivo = sys.stdin.isatty()
    leer, cerrar = abrir_lector(a)
    filas = []
    try:
        for m in a.masas:
            msg = f"\nPon {m:g} kg ({m * G:.2f} N) en el AMTI (simulador sin contacto con la plataforma)"
            if interactivo:
                input(msg + ", espera que se asiente y presiona Enter... ")
            else:
                print(msg + f" - mido en {a.espera:g} s...", flush=True)
                time.sleep(a.espera)
            v, t0 = [], time.monotonic()
            while time.monotonic() - t0 < a.seg:
                v.append(leer())
            media, sd = st.mean(v), st.pstdev(v)
            nf = None
            if a.netforce:
                txt = input("  Valor de NetForce Fz [N] (Enter si no lo leíste): ") if interactivo else ""
                nf = float(txt.replace(",", ".")) if txt.strip() else None
            print(f"  {len(v)} lecturas: Fz {media:+.2f} N (sigma {sd:.2f} N)" + (f", NetForce {nf:+.2f} N" if nf is not None else ""))
            filas.append({"masa_kg": m, "F_ref_N": m * G, "Fz_media_N": media, "Fz_sigma_N": sd, "n": len(v),
                          "netforce_N": "" if nf is None else nf, "hora": datetime.now().strftime("%H:%M:%S")})
    finally:
        cerrar()

    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", newline="") as f:
        f.write(f"# fuente={a.fuente} puerto={a.puerto} signo={a.signo} seg={a.seg} g={G}\n")
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    print(f"\nGuardado: {salida}")

    ceros = [r["Fz_media_N"] for r in filas if r["masa_kg"] == 0]
    if len(ceros) >= 2:
        print(f"Deriva plato vacío (último − primero): {ceros[-1] - ceros[0]:+.2f} N")
    if len({r["masa_kg"] for r in filas}) >= 2:
        x = [r["F_ref_N"] for r in filas]
        g_, b, r2, rmax = ajuste(x, [r["Fz_media_N"] for r in filas])
        print(f"Cadena (ADC por UART) vs m*g: ganancia {g_:.4f} (error de escala {100 * (g_ - 1):+.2f} %), "
              f"offset {b:+.2f} N, R² {r2:.5f}, residuo máx {rmax:.2f} N")
        print("Signo: " + ("OK (más masa = más Fz)" if g_ > 0 else "INVERTIDO: usar --signo_fz -1 en el lazo"))
        con_nf = [r for r in filas if r["netforce_N"] != ""]
        if len({r["masa_kg"] for r in con_nf}) >= 2:
            gn, bn, r2n, rmaxn = ajuste([r["F_ref_N"] for r in con_nf], [r["netforce_N"] for r in con_nf])
            print(f"NetForce vs m*g: ganancia {gn:.4f} ({100 * (gn - 1):+.2f} %), offset {bn:+.2f} N, R² {r2n:.5f}")
            for r in con_nf:
                print(f"  {r['masa_kg']:6.2f} kg: ADC − NetForce = {r['Fz_media_N'] - r['netforce_N']:+.2f} N")


if __name__ == "__main__":
    main()
