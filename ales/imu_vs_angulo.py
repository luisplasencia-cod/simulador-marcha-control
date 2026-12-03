"""Compara el ROLL del IMU (BNO055, ESP32 de Ales) con el angulo que la Pi ordena al eje sagital K (plataforma).

Metodo de movimiento (el mismo de control/identificacion/rotar_sagital.py, que ya usa la Pi):
  <MANUAL:2:<pasos>>  al ESP32 de MOTORES, eje 2 = K (entero, nunca texto), 111.11 pasos/grado
  (gaitsim STEPS_PER_DEG_ANGLE = 50*800/360), paso + = angulo +, tramos de <=600 pasos, cada uno con ack OK.
  Es RELATIVO: el ESP32 no sabe en que angulo esta. Por eso hay que dar --angulo_inicial (angulo fisico actual).

Lectura: lineas  I,n,t_us,dur_us,ok,roll,pitch,heading,sys,gyr,acc,mag  (solo ok=1). Lineas H (celda) se ignoran.
En cada angulo: espera roll estable (max-min <= 0.2 deg, es decir +-0.1, durante 2 s; maximo --t_estable_max s),
luego promedia el roll 5 s. CSV en ales/datos/imu_vs_angulo_<fecha>.csv. Al final: tabla, desfase en 0 y
regresion de la diferencia contra el angulo.

Seguridad: sin --ejecutar no abre el puerto de motores (solo imprime el plan). Se niega si otro proceso
(p. ej. la interfaz GAITSIM) tiene abierto el puerto de motores, si un angulo sale de [-lim, +lim], si un salto
supera --max_salto, o si el IMU no manda ok=1 antes de mover. Ctrl-C: MANUAL_STOP y vuelve al angulo inicial.
Nunca manda HOME. Abrir el puerto de motores REINICIA ese ESP32 (pierde el HOME de la interfaz).

  python ales/imu_vs_angulo.py --angulo_inicial 0                       # plan, no mueve
  python ales/imu_vs_angulo.py --angulo_inicial 0 --signo_k 1 --simulado             # prueba sin hardware
  python ales/imu_vs_angulo.py --angulo_inicial 0 --signo_k 1 --ejecutar             # MUEVE (con OK de Luis)

Modo --sin_imu (IMU grabado aparte en la laptop a bateria, sin lazo de tierra): la Pi NO abre el puerto del IMU;
en cada angulo mueve, espera --t_asentar s y se queda QUIETA --t_quieto s, guardando la hora de inicio y fin de
cada tramo quieto. Despues se emparejan EN ORDEN los tramos quietos del registro de la laptop con los de este CSV
(no hace falta sincronizar relojes; la secuencia por defecto alterna angulos distintos, asi se reconocen).
  python ales/imu_vs_angulo.py --angulo_inicial <medido> --signo_k <medido> --sin_imu --simulado
  python ales/imu_vs_angulo.py --angulo_inicial <medido> --signo_k <medido> --sin_imu --ejecutar   # MUEVE (con OK de Luis)
"""
import argparse, csv, os, random, statistics as st, sys, threading, time
from collections import deque
from datetime import datetime
from pathlib import Path

PASOS_DEG = 50 * 800 / 360          # 111.11
EJE_K = 2
TRAMO = 600
P_MOTORES = "/dev/serial/by-path/platform-xhci-hcd.1-usb-0:1:1.0-port0"   # ESP32 de motores (azul, usb-0:1)
P_IMU = "/dev/serial/by-path/platform-xhci-hcd.1-usb-0:2:1.0-port0"       # ESP32 de Ales (negro, usb-0:2)
LIM_FIS = (-45.0, 48.6)

ap = argparse.ArgumentParser()
ap.add_argument("--angulos", default="0,5,10,0,-5,-10,-15,0")
ap.add_argument("--angulo_inicial", type=float, required=True, help="angulo fisico actual de la plataforma [deg]")
ap.add_argument("--limite", type=float, default=20.0, help="|angulo| maximo permitido [deg]")
ap.add_argument("--max_salto", type=float, default=15.0, help="salto maximo entre angulos seguidos [deg]")
ap.add_argument("--banda", type=float, default=0.1, help="estable = roll dentro de +-banda")
ap.add_argument("--t_estable", type=float, default=2.0)
ap.add_argument("--t_estable_max", type=float, default=30.0)
ap.add_argument("--t_promedio", type=float, default=5.0)
ap.add_argument("--vel_pasos_s", type=float, default=3200.0, help="solo para estimar la espera tras cada tramo")
ap.add_argument("--puerto_motores", default=P_MOTORES)
ap.add_argument("--puerto_imu", default=P_IMU)
ap.add_argument("--ejecutar", action="store_true")
ap.add_argument("--simulado", action="store_true")
ap.add_argument("--signo_k", type=int, choices=(1, -1), required=True,
                help="+1 si paso + = angulo + (medido); -1 si paso + = angulo -. Medirlo con un giro chico, no suponerlo")
ap.add_argument("--sin_imu", action="store_true", help="no lee el IMU: mueve, espera y se queda quieto; guarda horas")
ap.add_argument("--t_asentar", type=float, default=3.0, help="[--sin_imu] espera tras llegar, antes del tramo quieto [s]")
ap.add_argument("--t_quieto_por_tramo", default="", help="[--sin_imu] lista de s quietos por tramo (p. ej. 10,40,0); si no, --t_quieto en todos")
ap.add_argument("--sufijo", default="", help="[--sin_imu] sufijo del CSV (p. ej. r3) en vez de la hora")
ap.add_argument("--t_quieto", type=float, default=15.0, help="[--sin_imu] duracion del tramo quieto [s]")
a = ap.parse_args()

angs = [float(x) for x in a.angulos.split(",")]
tq = [float(x) for x in a.t_quieto_por_tramo.split(",")] if a.t_quieto_por_tramo else [a.t_quieto] * len(angs)
if len(tq) != len(angs): sys.exit("ABORTADO: --t_quieto_por_tramo debe tener tantos valores como --angulos")
# ---------- comprobaciones del plan (antes de abrir nada) ----------
errores = []
for i, g in enumerate(angs):
    if abs(g) > a.limite or not (LIM_FIS[0] + 1 <= g <= LIM_FIS[1] - 1):
        errores.append(f"angulo {g} fuera de +-{a.limite} o del rango fisico {LIM_FIS}")
    prev = a.angulo_inicial if i == 0 else angs[i - 1]
    if abs(g - prev) > a.max_salto:
        errores.append(f"salto {prev}->{g} = {abs(g-prev):.1f} deg > {a.max_salto}")
print(f"Angulo inicial declarado: {a.angulo_inicial:+.2f} deg   limite +-{a.limite} deg   salto max {a.max_salto} deg")
pasos_acum, plan = 0, []
for g in angs:
    objetivo = a.signo_k * round((g - a.angulo_inicial) * PASOS_DEG)
    plan.append((g, objetivo - pasos_acum)); pasos_acum = objetivo
for g, d in plan:
    print(f"  -> {g:+6.1f} deg : MANUAL:{EJE_K}:{d:+d} pasos ({a.signo_k*d/PASOS_DEG:+.2f} deg)")
if errores:
    sys.exit("ABORTADO (no se movio nada):\n  " + "\n  ".join(errores))
if not (a.ejecutar or a.simulado):
    sys.exit("Solo plan. Para mover: --ejecutar (con OK de Luis). Para probar sin hardware: --simulado.")


def puerto_ocupado(dev):
    real = os.path.realpath(dev)
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir(f"/proc/{pid}/fd"):
                if os.path.realpath(f"/proc/{pid}/fd/{fd}") == real and int(pid) != os.getpid():
                    return pid
        except OSError:
            pass
    return None


# ---------- IMU: hilo lector ----------
class IMU:
    def __init__(self):
        self.lock = threading.Lock(); self.buf = deque(); self.ultimo = 0.0; self.vivo = True
        self.n_malas = 0

    def push(self, t, roll):
        with self.lock:
            self.buf.append((t, roll)); self.ultimo = t
            while self.buf and t - self.buf[0][0] > 60: self.buf.popleft()

    def ventana(self, seg):
        now = time.monotonic()
        with self.lock:
            return [r for t, r in self.buf if now - t <= seg]

    def leer_serial(self, ser):
        resto = b""
        while self.vivo:
            resto += ser.read(ser.in_waiting or 1)
            *lineas, resto = resto.split(b"\n")
            for l in lineas:
                c = l.decode(errors="replace").strip().split(",")
                if c[0] != "I": continue
                if len(c) != 12: self.n_malas += 1; continue
                try:
                    if c[4] == "1": self.push(time.monotonic(), float(c[5]))
                except ValueError:
                    self.n_malas += 1


class SimRig:  # plataforma + IMU falsos: roll = 0.98*angulo + 0.7 + ruido, con asentamiento
    def __init__(self, imu, ang0):
        self.imu, self.ang = imu, ang0; self.roll = 0.98 * ang0 + 0.7
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.imu.vivo:
            obj = 0.98 * self.ang + 0.7
            self.roll += 0.25 * (obj - self.roll)
            self.imu.push(time.monotonic(), self.roll + random.gauss(0, 0.03)); time.sleep(0.1)

    def write(self, b):
        s = b.decode()
        if s.startswith("<MANUAL:"): self.ang += a.signo_k * int(s.strip("<>").split(":")[2]) / PASOS_DEG
        self._r = b"OK\n"

    def readline(self): return self._r
    def reset_input_buffer(self): pass
    def close(self): pass


imu = IMU()
if a.simulado:
    rig = mot = SimRig(imu, a.angulo_inicial)
    a.t_estable_max = min(a.t_estable_max, 15)
else:
    import serial
    for dev in ((a.puerto_motores,) if a.sin_imu else (a.puerto_motores, a.puerto_imu)):
        pid = puerto_ocupado(dev)
        if pid:
            sys.exit(f"ABORTADO: {dev} lo tiene abierto el proceso {pid} (¿interfaz GAITSIM / app de sensores?). Cerrarlo antes.")
    if not a.sin_imu and os.path.realpath(a.puerto_motores) == os.path.realpath(a.puerto_imu):
        sys.exit("ABORTADO: puerto de motores = puerto del IMU")
    if a.sin_imu:
        print("Modo --sin_imu: no se abre el puerto del IMU.")
    else:
        s_imu = serial.Serial(a.puerto_imu, 115200, timeout=0.2); s_imu.dtr = False; s_imu.rts = False
        threading.Thread(target=imu.leer_serial, args=(s_imu,), daemon=True).start()
        print("Esperando IMU (ok=1)…")
        t0 = time.monotonic()
        while time.monotonic() - t0 < 10 and len(imu.ventana(2)) < 10: time.sleep(0.2)
        if len(imu.ventana(2)) < 10:
            imu.vivo = False; sys.exit("ABORTADO: el IMU no manda lineas I con ok=1 (¿BNO055 SIGUE_FALLANDO?). No se movio nada.")
    mot = serial.Serial(a.puerto_motores, 115200, timeout=2.0)
    time.sleep(3.0); mot.reset_input_buffer()      # el ESP32 se reinicia al abrir el puerto

pasos_hechos = 0


def mover(delta):
    global pasos_hechos
    hecho = 0
    while hecho != delta:
        d = max(-TRAMO, min(TRAMO, delta - hecho))
        mot.reset_input_buffer(); mot.write(f"<MANUAL:{EJE_K}:{d}>".encode())
        r = mot.readline().decode(errors="replace").strip()
        if not r.startswith("OK"): raise RuntimeError(f"ack del ESP32 = {r!r} (esperado OK)")
        hecho += d; pasos_hechos += d
        time.sleep(abs(d) / a.vel_pasos_s + 0.3)


def esperar_estable():
    t0 = time.monotonic()
    while time.monotonic() - t0 < a.t_estable_max:
        if time.monotonic() - imu.ultimo > 1.0: raise RuntimeError("IMU sin datos ok=1 por >1 s")
        w = imu.ventana(a.t_estable)
        if len(w) >= 0.8 * a.t_estable * 10 and time.monotonic() - t0 >= a.t_estable and max(w) - min(w) <= 2 * a.banda:
            return True, time.monotonic() - t0
        time.sleep(0.1)
    return False, a.t_estable_max


Path(__file__).with_name("datos").mkdir(exist_ok=True)
ruta = Path(__file__).with_name("datos") / (f"{'tramos_quietos_K' if a.sin_imu else 'imu_vs_angulo'}_"
                                           f"{datetime.now():%Y%m%d}_{a.sufijo or datetime.now().strftime('%H%M%S')}"
                                           f"{'_SIM' if a.simulado else ''}.csv")
if ruta.exists(): sys.exit(f"ABORTADO: {ruta} ya existe (cambia --sufijo). No se movio nada.")
filas = []


def hora(): return datetime.now().strftime("%H:%M:%S.%f")[:-3]


try:
    if a.sin_imu:
        with open(ruta, "w", newline="") as f:
            f.write(f"# MODO SIN IMU. angulo_inicial_declarado={a.angulo_inicial} signo_k={a.signo_k} pasos_por_grado={PASOS_DEG:.4f} eje=K(2) "
                    f"t_asentar={a.t_asentar}s t_quieto_por_tramo={tq} simulado={a.simulado} (horas = reloj de la Pi)\n")
            w = csv.writer(f); w.writerow(["tramo", "angulo_ordenado_deg", "pasos_netos_desde_inicio", "hora_fin_mov", "hora_ini_quieto", "hora_fin_quieto"])
            print(f"\n>>> SE VA A MOVER en 5 s (tramo 1). Manos fuera de la plataforma.", flush=True); time.sleep(5)
            for i, (g, d) in enumerate(plan, 1):
                print(f"\n== tramo {i}: moviendo a {g:+.1f} deg ({d:+d} pasos)…", flush=True)
                mover(d); h_mov = hora()
                time.sleep(a.t_asentar); h_ini = hora()
                t_q = tq[i - 1]
                print(f"TRAMO {i}: {g:+.1f} deg — QUIETO, MIDE AHORA  ({h_ini}; {t_q:.0f} s quieto)", flush=True)
                time.sleep(max(0.0, t_q - 3))
                print(f"TRAMO {i}: FIN, se va a mover en 3 s" if i < len(plan) else f"TRAMO {i}: FIN (ultimo tramo)", flush=True)
                time.sleep(min(3.0, t_q)); h_fin = hora()
                w.writerow([i, g, pasos_hechos, h_mov, h_ini, h_fin]); f.flush()
                print(f"   fin del tramo quieto {h_fin}")
        filas = []
    else:
     with open(ruta, "w", newline="") as f:
        f.write(f"# angulo_inicial_declarado={a.angulo_inicial} signo_k={a.signo_k} pasos_por_grado={PASOS_DEG:.4f} eje=K(2) "
                f"banda=+-{a.banda} t_estable={a.t_estable}s t_promedio={a.t_promedio}s simulado={a.simulado}\n")
        w = csv.writer(f); w.writerow(["hora", "angulo_ordenado_deg", "roll_medio_deg", "roll_sd_deg", "n_muestras", "estable", "t_asentar_s"])
        for g, d in plan:
            print(f"\n== {g:+.1f} deg: {d:+d} pasos", flush=True)
            mover(d)
            ok, tas = esperar_estable()
            print(f"   {'estable' if ok else 'NO estable (se promedia igual)'} tras {tas:.1f} s; promediando {a.t_promedio} s…", flush=True)
            time.sleep(a.t_promedio)
            v = imu.ventana(a.t_promedio)
            if len(v) < 2: raise RuntimeError("sin muestras de roll para promediar")
            fila = (datetime.now().strftime("%H:%M:%S"), g, st.mean(v), st.stdev(v), len(v), ok, round(tas, 1))
            w.writerow([fila[0], g, f"{fila[2]:.4f}", f"{fila[3]:.4f}", fila[4], int(ok), fila[6]]); f.flush()
            filas.append(fila)
            print(f"   roll = {fila[2]:+.3f} ± {fila[3]:.3f} deg (n={fila[4]})")
except (KeyboardInterrupt, RuntimeError) as e:
    print(f"\n!! INTERRUMPIDO: {e!r}")
    try:
        mot.write(b"<MANUAL_STOP>"); time.sleep(0.5)
        if pasos_hechos:
            print(f"Volviendo al angulo inicial ({-pasos_hechos:+d} pasos)…"); mover(-pasos_hechos)
    except Exception as e2:
        print(f"!! No se pudo volver: {e2!r}. Pasos netos desde el inicio: {pasos_hechos:+d}")
finally:
    imu.vivo = False
    try: mot.close()
    except Exception: pass
    print(f"\nPasos netos de K desde el inicio: {pasos_hechos:+d} ({a.signo_k*pasos_hechos/PASOS_DEG:+.2f} deg). CSV: {ruta}")

# ---------- resumen ----------
if filas:
    print("\n ordenado  roll medido   diferencia(roll-ord)   sd   n")
    for h, g, r, sd, n, ok, _ in filas:
        print(f" {g:+7.1f}   {r:+9.3f}   {r-g:+9.3f}            {sd:.3f}  {n}{'' if ok else '  (no estable)'}")
    ceros = [r for _, g, r, *_ in filas if g == 0]
    if ceros:
        print(f"\nDesfase en 0 deg: {st.mean(ceros):+.3f} deg (n={len(ceros)}; entre repeticiones max-min {max(ceros)-min(ceros):.3f} deg)")
    gs = [x[1] for x in filas]; ds = [x[2] - x[1] for x in filas]
    if len(set(gs)) >= 2:
        m, b = st.linear_regression(gs, ds)
        r = st.correlation(gs, ds) if st.pstdev(ds) > 0 else 0.0
        mr, br = st.linear_regression(gs, [x[2] for x in filas])
        print(f"Diferencia vs angulo: pendiente {m:+.4f} deg/deg ({m*10:+.3f} deg cada 10 deg), ordenada {b:+.3f} deg, r={r:+.3f}")
        print(f"Roll = {mr:.4f}·ordenado {br:+.3f}  (ganancia 1 y ordenada 0 = coinciden)")
        print("La diferencia " + ("SÍ cambia con el ángulo" if abs(m) * (max(gs) - min(gs)) > 0.5 else
              "casi no cambia con el ángulo (<0.5 deg en todo el rango)") + " — criterio 0.5 deg en el rango, elegido por mí, no un estándar.")
        if mr < 0: print("OJO: ganancia negativa → el roll tiene el signo opuesto al angulo ordenado (IMU montado invertido?).")
