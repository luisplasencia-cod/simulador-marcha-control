"""T-ToF6: seguimiento dinamico de los ToF. La Pi mueve X e Y por escalones (10 s quietos) y un vaiven en X,
y registra la hora de la Pi de cada tramo + el contador de pasos del ESP32 de motores durante todo el ensayo.
El IMU/ToF se graba aparte en la laptop (ESP32 de Ales): los tramos quietos se emparejan EN ORDEN.

Seguridad (ales/AVISO_DE_LUIS.md): solo con Luis presente; Y SOLO sube respecto de su posicion inicial (nunca baja
de ella); K no se mueve; nunca HOME. Ejes como ENTERO (0=X, 1=Y). MANUAL responde OK al EMPEZAR: la llegada se
detecta leyendo GET_POSITION. Ctrl-C: MANUAL_STOP y vuelve X/Y a la posicion inicial (Y bajando solo hasta su inicio).

Pasos/mm: X = 40 (interfaz: 400 pasos/rev, husillo 10 mm/rev; NO medido con regla); Y = 80 (medido con regla 2026-11-05).
Signo: + = valor positivo del contador (Y + = sube, medido; X + = sentido fisico sin verificar).

  python ales/tof_trayectoria.py                 # solo plan
  python ales/tof_trayectoria.py --simulado      # sin hardware
  python ales/tof_trayectoria.py --ejecutar      # MUEVE (con Luis presente)
"""
import argparse, csv, os, sys, threading, time
from datetime import datetime
from pathlib import Path

PASOS_MM = {0: 40.0, 1: 80.0}
VEL = {0: 1600.0, 1: 1600.0}          # pasos/s de MANUAL (HOMING_SPEED del firmware)
P_MOTORES = "/dev/serial/by-path/platform-xhci-hcd.1-usb-0:1:1.0-port0"

ap = argparse.ArgumentParser()
ap.add_argument("--x_mm", default="0,25,50,75,100,50,0")
ap.add_argument("--y_mm", default="0,10,20,30,0")
ap.add_argument("--vaiven_mm", type=float, default=100.0)
ap.add_argument("--vaiven_n", type=int, default=2)
ap.add_argument("--t_quieto", type=float, default=10.0)
ap.add_argument("--x_max", type=float, default=100.0)
ap.add_argument("--y_max", type=float, default=30.0)
ap.add_argument("--sufijo", default="tof_trayectoria")
ap.add_argument("--puerto_motores", default=P_MOTORES)
ap.add_argument("--ejecutar", action="store_true")
ap.add_argument("--simulado", action="store_true")
a = ap.parse_args()

xs = [float(v) for v in a.x_mm.split(",")]
ys = [float(v) for v in a.y_mm.split(",")]
err = []
if xs[0] != 0 or xs[-1] != 0 or ys[0] != 0 or ys[-1] != 0: err.append("X e Y deben empezar y terminar en 0")
if any(not (0 <= v <= a.x_max) for v in xs) or not (0 < a.vaiven_mm <= a.x_max): err.append(f"X fuera de [0, {a.x_max}] mm")
if any(not (0 <= v <= a.y_max) for v in ys): err.append(f"Y fuera de [0, {a.y_max}] mm (Y nunca baja de su inicio)")

plan = []   # (tipo, eje, destino_mm, quieto_s)
for v in xs[1:]: plan.append(("escalon", 0, v, a.t_quieto))
for v in ys[1:]: plan.append(("escalon", 1, v, a.t_quieto))
for _ in range(a.vaiven_n):
    plan += [("vaiven", 0, a.vaiven_mm, 0.0), ("vaiven", 0, 0.0, 0.0)]
print(f"Pasos/mm: X={PASOS_MM[0]:.0f} (no medido), Y={PASOS_MM[1]:.0f} (medido). Vel MANUAL: X {VEL[0]/PASOS_MM[0]:.0f} mm/s, Y {VEL[1]/PASOS_MM[1]:.0f} mm/s")
print(f"Primero quieto {a.t_quieto:.0f} s en la posicion inicial (referencia 0).")
for t, e, d, q in plan:
    print(f"  {t:7s} {'XY'[e]} -> {d:+6.1f} mm ({round(d*PASOS_MM[e]):+d} pasos abs.)  quieto {q:.0f} s")
if err: sys.exit("ABORTADO (no se movio nada): " + "; ".join(err))
if not (a.ejecutar or a.simulado): sys.exit("Solo plan. --ejecutar (con Luis presente) o --simulado.")


class Sim:
    def __init__(self): self.pos = [16556, 26834, -383]; self.obj = list(self.pos); self.t = time.monotonic(); self.r = b""
    def _avanza(self):
        now = time.monotonic(); dt = now - self.t; self.t = now
        for e in (0, 1):
            d = self.obj[e] - self.pos[e]; paso = int(VEL[e] * dt) or (1 if d else 0)
            self.pos[e] += max(-paso, min(paso, d))
    def write(self, b):
        self._avanza(); s = b.decode().strip("<>")
        if s.startswith("MANUAL:"):
            _, e, n = s.split(":")
            if any(self.obj[i] != self.pos[i] for i in (0, 1)): self.r = b"BUSY\n"
            else: self.obj[int(e)] += int(n); self.r = b"OK\n"
        elif s == "GET_POSITION": self.r = f"POSITION:{self.pos[0]}:{self.pos[1]}:{self.pos[2]}\n".encode()
        elif s == "MANUAL_STOP": self.obj = list(self.pos); self.r = b"STOPPED\n"
    def readline(self): return self.r
    def reset_input_buffer(self): pass
    def close(self): pass


if a.simulado:
    mot = Sim()
else:
    import serial
    real = os.path.realpath(a.puerto_motores)
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if any(os.path.realpath(f"/proc/{pid}/fd/{fd}") == real for fd in os.listdir(f"/proc/{pid}/fd")):
                sys.exit(f"ABORTADO: el puerto de motores lo tiene abierto el proceso {pid} (¿GAITSIM?).")
        except OSError: pass
    mot = serial.Serial(a.puerto_motores, 115200, timeout=1.0)
    time.sleep(3.0); mot.reset_input_buffer()

lock = threading.Lock()


def cmd(s):
    with lock:
        mot.reset_input_buffer(); mot.write(f"<{s}>".encode())
        return mot.readline().decode(errors="replace").strip()


def pos():
    for _ in range(3):
        r = cmd("GET_POSITION")
        p = r.split(":")
        if p[0] == "POSITION" and len(p) == 4:
            try: return [int(v) for v in p[1:]]
            except ValueError: pass
    raise RuntimeError(f"GET_POSITION invalido: {r!r}")


def hora(): return datetime.now().strftime("%H:%M:%S.%f")[:-3]


p0 = pos(); print(f"Contador inicial: X={p0[0]} Y={p0[1]} K={p0[2]}")
Path(__file__).with_name("datos").mkdir(exist_ok=True)
base = Path(__file__).with_name("datos") / f"tof_trayectoria_K_{datetime.now():%Y%m%d}_{a.sufijo}{'_SIM' if a.simulado else ''}"
f_tr, f_pos = Path(f"{base}_tramos.csv"), Path(f"{base}_posicion.csv")
if f_tr.exists(): sys.exit(f"ABORTADO: {f_tr} ya existe (cambia --sufijo). No se movio nada.")

# registro continuo del contador (hora Pi), ~50 Hz
vivo = True; muestras = []
def registrar():
    while vivo:
        try:
            p = pos(); muestras.append((hora(), time.monotonic(), p[0], p[1], p[2]))
        except Exception: pass
        time.sleep(0.02)


def ir(eje, dest_mm):
    obj = (p0[0] if eje == 0 else p0[1]) + round(dest_mm * PASOS_MM[eje])
    act = pos()[eje]; d = obj - act
    if eje == 1 and obj < p0[1]: raise RuntimeError("Y bajaria de su inicio: prohibido")
    if d == 0: return hora(), 0
    r = cmd(f"MANUAL:{eje}:{d}")
    if not r.startswith("OK"): raise RuntimeError(f"MANUAL:{eje}:{d} -> {r!r}")
    h_cmd = hora(); t0 = time.monotonic(); lim = abs(d) / VEL[eje] * 1.5 + 3
    while pos()[eje] != obj:
        if time.monotonic() - t0 > lim:
            raise RuntimeError(f"{'XY'[eje]} no llego a {obj} en {lim:.1f} s (¿final de carrera?) pos={pos()}")
        time.sleep(0.01)
    return h_cmd, d


hilo = threading.Thread(target=registrar, daemon=True); hilo.start()
filas = []
try:
    print(f"\n>>> SE VA A MOVER X/Y en 5 s. Manos fuera.", flush=True); time.sleep(5)
    h = hora(); print(f"QUIETO REFERENCIA (X=0, Y=0)  {h}; {a.t_quieto:.0f} s", flush=True); time.sleep(a.t_quieto)
    filas.append(("referencia", "-", 0.0, 0, "", "", h, hora()))
    for i, (tipo, eje, d_mm, q) in enumerate(plan, 1):
        print(f"\n== {i}: {tipo} {'XY'[eje]} -> {d_mm:+.1f} mm", flush=True)
        h_cmd, dp = ir(eje, d_mm); h_lleg = hora()
        h_ini = hora()
        if q > 0:
            print(f"{i}: {'XY'[eje]} = {d_mm:+.1f} mm — QUIETO, MIDE AHORA ({h_ini}; {q:.0f} s)", flush=True)
            time.sleep(max(0, q - 3)); print(f"{i}: FIN, se va a mover en 3 s", flush=True); time.sleep(min(3, q))
        filas.append((tipo, "XY"[eje], d_mm, dp, h_cmd, h_lleg, h_ini if q > 0 else "", hora() if q > 0 else ""))
    h = hora(); print(f"\nQUIETO FINAL (X=0, Y=0)  {h}; {a.t_quieto:.0f} s", flush=True); time.sleep(a.t_quieto)
    filas.append(("final", "-", 0.0, 0, "", "", h, hora()))
except (KeyboardInterrupt, RuntimeError) as e:
    print(f"\n!! INTERRUMPIDO: {e!r}")
    try:
        print("MANUAL_STOP:", cmd("MANUAL_STOP")); time.sleep(0.5)
        for eje in (0, 1):
            try: ir(eje, 0.0)
            except Exception as e2: print(f"!! no se pudo volver {'XY'[eje]}: {e2!r}")
    except Exception as e3: print(f"!! {e3!r}")
finally:
    vivo = False; time.sleep(0.1)
    pf = pos(); mot.close()
    with open(f_tr, "w", newline="") as f:
        f.write(f"# T-ToF6. Horas = reloj de la Pi. pasos_mm X={PASOS_MM[0]} (no medido) Y={PASOS_MM[1]} (medido). "
                f"vel MANUAL X={VEL[0]} Y={VEL[1]} pasos/s. contador inicial {p0}, final {pf}. simulado={a.simulado}\n")
        w = csv.writer(f); w.writerow(["tipo", "eje", "destino_mm", "pasos_mov", "hora_cmd", "hora_llegada", "hora_ini_quieto", "hora_fin_quieto"])
        w.writerows(filas)
    with open(f_pos, "w", newline="") as f:
        f.write(f"# contador del ESP32 de motores (~50 Hz), hora Pi. X_mm/Y_mm relativos al inicio. contador inicial {p0}\n")
        w = csv.writer(f); w.writerow(["hora", "t_mono_s", "X_pasos", "Y_pasos", "K_pasos", "X_mm", "Y_mm"])
        for h, t, x, y, k in muestras:
            w.writerow([h, f"{t:.3f}", x, y, k, f"{(x-p0[0])/PASOS_MM[0]:.3f}", f"{(y-p0[1])/PASOS_MM[1]:.3f}"])
    print(f"\nContador final: {pf} (inicial {p0}). Tramos: {f_tr}\nPosicion: {f_pos}")
