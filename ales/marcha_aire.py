"""Marcha en el aire (fase de APOYO, solo X + angulo, Y fija) sin la GUI de GAITSIM.

Motivo (2026-12-03): la interfaz oculto la caja "Posicion inicial" (Luis, 15:17) y sin ella el joystick queda
bloqueado; el unico camino es "Preparar ensayo", que hace la tara automatica (baja Y buscando contacto): prohibido
por ales/AVISO_DE_LUIS.md. Este script usa EL MISMO codigo de la interfaz (~/Projects/gaitsim-control/src, solo se
IMPORTA, no se modifica): ESP32Controller, SystemStateMachine (conversion cm/deg -> pasos y topes de velocidad),
trajectory_loader, trajectory_generator (flatten_y, _interpolate). Protocolo: TRAJ_BEGIN/TRAJ_POINT/TRAJ_END + RUN.

Requisitos: HOME hecho HOY con la interfaz y el ESP32 SIN reiniciar desde entonces (sus contadores son la referencia
del HOME). El script lo comprueba: contadores != 0 y dentro del espacio del HOME (READY de gaitsim.log). GAITSIM
CERRADA (el puerto lo tendria ella). Sin protesis. Con Luis presente. Nunca HOME, nunca SET_VEL, Y nunca se mueve.

Secuencia: (1) ir a la posicion de partida (X_inicio, Y actual, angulo inicial del CSV) sin tiempo (como GOTO);
(2) apoyo con tiempo x escala (Y aplanada a la actual); (3) volver a la partida; repetir --n veces. Ctrl-C: PAUSE+ABORT.

  ~/Projects/gaitsim-control/venv/bin/python ales/marcha_aire.py                  # plan, no abre nada
  ~/Projects/gaitsim-control/venv/bin/python ales/marcha_aire.py --ejecutar       # MUEVE (Luis presente)
"""
import argparse, os, re, sys, threading, time
from datetime import datetime
from pathlib import Path

GS = Path.home() / "Projects" / "gaitsim-control"
sys.path.insert(0, str(GS))
from src.communication.esp32_controller import ESP32Controller                   # noqa: E402
from src.communication.protocol import Position, HomeLimits, TrajectoryPoint     # noqa: E402
from src.controllers.system_state import SystemStateMachine, SystemState         # noqa: E402
from src.utils import trajectory_generator as tg                                 # noqa: E402
from src.utils.trajectory_loader import load_trajectory                          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--csv", default=str(GS / "data/trajectories/Control_apoyo_talla174_montaje31.csv"))
ap.add_argument("--escala", type=float, default=30.0)
ap.add_argument("--x_inicio", type=float, default=20.0, help="X de partida [cm desde el HOME]")
ap.add_argument("--n", type=int, default=1, help="repeticiones del apoyo")
ap.add_argument("--pausa", type=float, default=5.0, help="s quieto en la partida antes de cada apoyo")
ap.add_argument("--puerto", default="/dev/esp32_motores")
ap.add_argument("--pos_actual", default="", help="solo plan: contadores X:Y:K a suponer (si no, el ultimo del log)")
ap.add_argument("--cuenta", type=int, default=0, help="cuenta regresiva visible antes de mover [s] (p. ej. 10 para grabar video)")
ap.add_argument("--home", default="", help="xmax:ymax:amin:amax del READY del HOME de hoy (si ya no esta en gaitsim.log)")
ap.add_argument("--ejecutar", action="store_true")
a = ap.parse_args()

LOG_GS = GS / "logs" / "gaitsim.log"
txt = LOG_GS.read_text(errors="replace") if LOG_GS.exists() else ""
ready = re.findall(r"<< READY:(-?\d+):(-?\d+):(-?\d+):(-?\d+)", txt)
if a.home: ready = [a.home.split(":")]
if not ready: sys.exit("ABORTADO: no hay READY (HOME) en gaitsim.log: pasar --home xmax:ymax:amin:amax")
lim = HomeLimits(*[int(v) for v in ready[-1]])
ult = re.findall(r"<< POSITION:(-?\d+):(-?\d+):(-?\d+)", txt)
print(f"HOME (ultimo READY del log): xmax={lim.x_max} ymax={lim.y_max} amin={lim.angle_min} amax={lim.angle_max}")


class _PlanCtl:  # controlador falso SOLO para el plan (get_position); no abre nada
    def __init__(self, p): self.p = p; self.on_trajectory_finished = self.on_trajectory_progress = None; \
        self.on_error = self.on_disconnected = self.on_device_reset = None
    def get_position(self): return self.p


def contadores(s): return Position(*[int(v) for v in s.split(":")])


if a.ejecutar:
    real = os.path.realpath(a.puerto)
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if any(os.path.realpath(f"/proc/{pid}/fd/{fd}") == real for fd in os.listdir(f"/proc/{pid}/fd")):
                sys.exit(f"ABORTADO: el puerto de motores lo tiene el proceso {pid} (¿GAITSIM abierta? cerrarla).")
        except OSError: pass
    ctl = ESP32Controller(a.puerto)
    ctl.connect(); time.sleep(2.0)
    if not ctl.ping(): sys.exit("ABORTADO: sin PONG")
else:
    p = a.pos_actual or (":".join(ult[-1]) if ult else "0:0:0")
    ctl = _PlanCtl(contadores(p))

sm = SystemStateMachine(ctl)
sm.last_calibration_space = sm._build_calibration_space(lim)
sm._homed = True
sm._set_state(SystemState.IDLE)
esp = sm.last_calibration_space
raw = ctl.get_position()
cur = sm.get_position()
print(f"Contadores ESP32: X={raw.x} Y={raw.y} K={raw.angle}  ->  X={cur.x:.2f} cm  Y={cur.y:.2f} cm  ang={cur.angle:.2f} deg")
if raw.x == 0 and raw.y == 0 and raw.angle == 0:
    sys.exit("ABORTADO: contadores en 0: el ESP32 se reinicio y perdio el HOME. Hay que repetir HOME (sin protesis).")
if not (0 < cur.x < esp.x_max and 0 < cur.y < esp.y_max and esp.angle_min < cur.angle < esp.angle_max):
    sys.exit("ABORTADO: la posicion actual no cae dentro del espacio del HOME: referencia no fiable.")

csv_pts = load_trajectory(a.csv)
ang0 = csv_pts[0].angle
partida = Position(a.x_inicio, cur.y, ang0)
ensayo = [TrajectoryPoint(t=p.t * a.escala, x=p.x - csv_pts[0].x + partida.x, y=cur.y, angle=p.angle)
          for p in csv_pts]
xs = [p.x for p in ensayo]; an = [p.angle for p in ensayo]
print(f"CSV: {Path(a.csv).name}, {len(csv_pts)} puntos, {csv_pts[-1].t:.2f} s -> x{a.escala:g} = {ensayo[-1].t:.1f} s")
print(f"Partida: X={partida.x:.1f} cm, Y={partida.y:.2f} cm (fija), ang={ang0:.2f} deg")
print(f"Apoyo: X {min(xs):.1f}..{max(xs):.1f} cm (espacio 0..{esp.x_max:.1f}), ang {max(an):.1f}..{min(an):.1f} "
      f"(espacio {esp.angle_min:.1f}..{esp.angle_max:.1f}), Y fija")
m = 1.0
if not (m <= min(xs) and max(xs) <= esp.x_max - m and esp.angle_min + m <= min(an) and max(an) <= esp.angle_max - m):
    sys.exit("ABORTADO: el apoyo se sale del espacio del HOME (margen 1 cm / 1 deg). Cambia --x_inicio.")
ida = tg.generate_synchronized_trajectory(partida, esp, start=cur)
# chequeo de velocidad del apoyo con el mismo codigo de la interfaz (sin enviar): deltas desde la partida
sm_chk = SystemStateMachine(_PlanCtl(Position(round(partida.x * sm.STEPS_PER_CM_X), raw.y,
                                              round(ang0 * sm.STEPS_PER_DEG_ANGLE))))
d = sm_chk._points_to_step_deltas(ensayo, timed=True)
vx, vy, va = sm_chk._last_trajectory_max_speeds
print(f"Vel. max del apoyo: X {vx:.1f} cm/s, Y {vy:.2f} cm/s, ang {va:.1f} deg/s (topes {sm.MAX_SPEED_X_CM_S}/"
      f"{sm.MAX_SPEED_Y_CM_S}/{sm.MAX_SPEED_ANGLE_DEG_S}); dY en todos los puntos = {sorted({x.dy_steps for x in d})}")
if any(x.dy_steps for x in d): sys.exit("ABORTADO: el apoyo tiene dY != 0")
print(f"Ir a la partida: {len(ida)} puntos (sin tiempo, como GOTO). Repeticiones: {a.n}.")
if not a.ejecutar:
    sys.exit("Solo plan. Para mover: cerrar GAITSIM y --ejecutar (con Luis presente).")

fin = threading.Event()
sm.on_trajectory_finished = fin.set
registro = []


def hora(): return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def correr(pts, timed, nombre, t_max):
    fin.clear()
    r = sm.send_trajectory(pts, timed=timed)
    if not r.success: raise RuntimeError(f"{nombre}: transferencia fallida: {r.error}")
    h0 = hora(); sm.run(); print(f"{h0}  RUN {nombre}", flush=True)
    if not fin.wait(t_max): raise RuntimeError(f"{nombre}: sin FINISHED en {t_max:.0f} s")
    h1 = hora(); print(f"{h1}  FIN {nombre}", flush=True); registro.append((nombre, h0, h1))


try:
    if a.cuenta > 0:
        print("\n>>> SE VA A MOVER (X y angulo). Manos fuera.", flush=True)
        for k in range(a.cuenta, 0, -1):
            print(f"    ARRANCA EN {k}…", flush=True); time.sleep(1)
        print(f"    ARRANCA ({hora()})", flush=True)
    else:
        print("\n>>> SE VA A MOVER (X y angulo) en 5 s. Manos fuera.", flush=True); time.sleep(5)
    if ida: correr(ida, False, "ir a la partida", 120)
    for i in range(1, a.n + 1):
        print(f"\nQUIETO en la partida {a.pausa:.0f} s…", flush=True); time.sleep(a.pausa)
        correr(ensayo, True, f"APOYO {i}", ensayo[-1].t + 30)
        vuelta = tg.generate_synchronized_trajectory(partida, esp, start=sm.get_position())
        if vuelta: correr(vuelta, False, f"volver a la partida {i}", 120)
except (KeyboardInterrupt, Exception) as e:
    print(f"\n!! INTERRUMPIDO: {e!r}")
    for f in (ctl.pause, ctl.abort):
        try: f()
        except Exception as e2: print(f"   {f.__name__}: {e2!r}")
finally:
    try: p = ctl.get_position(); print(f"\nContadores finales: X={p.x} Y={p.y} K={p.angle} (Y inicial {raw.y})")
    except Exception: pass
    ctl.disconnect()
    out = Path(__file__).with_name("datos") / f"marcha_aire_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with open(out, "w") as f:
        f.write(f"# marcha en el aire. Horas = reloj de la Pi. csv={Path(a.csv).name} escala={a.escala} "
                f"partida=({partida.x},{partida.y:.2f},{ang0}) Y fija. contadores iniciales {raw.x}:{raw.y}:{raw.angle}\n")
        f.write("tramo,hora_run,hora_finished\n")
        for n_, h0, h1 in registro: f.write(f"{n_},{h0},{h1}\n")
    print(f"Registro: {out}")
