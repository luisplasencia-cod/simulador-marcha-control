#!/usr/bin/env python3
"""Visor en vivo de los sensores del ESP32 de Ales (por USB, firmware test_integracion_sensores 2026-12-03).

Lee el puerto USB del ESP32 de Ales (115200 8N1) las lineas CSV del firmware (NO se envia nada al ESP32).
Puerto por defecto = conector NEGRO de la Pi (by-path usb-0:2). OJO: en esta Pi /dev/ttyUSB0 suele ser el ESP32
de MOTORES (conector azul usb-0:1): abrirlo lo reinicia y pierde el HOME -> el visor se niega a abrirlo.
Al abrir el puerto el ESP32 de Ales se reinicia (normal).
  H,n,t_us,raw,force_N                                   (5 campos)
  T,n,t_us,sensor,dist_mm,status                         (6)  sensor 1|2, status 0 = valido
  I,n,t_us,dur_us,ok,roll,pitch,heading,sys,gyr,acc,mag  (12) ok 1 = valido
  S,n,t_us,cntH,cntT1,cntT2,cntI,errH,errT1,errT2,errI,loopMax_us,serialBloq (13)
  E,n,t_us,sensor,motivo,detalle                         (6)
'#' = mensaje del firmware: se guarda en el CSV. Los de recuperacion automatica
  '# ToF|BNO055 RECUPERANDO / RECUPERADO / SIGUE_FALLANDO ...' se cuentan con su hora y se avisan en pantalla.
Tipo desconocido o n.o de campos distinto = corrupta (se cuenta). Lineas vacias: se ignoran y se cuentan.
Celda: NO conectada desde 2026-12-03 (quedo deformada por un peso excesivo y no se volvera a conectar). Por defecto
  el visor muestra "SIN CELDA", no grafica la fuerza ni tara (las lineas H se siguen contando y grabando tal cual,
  su valor es la entrada del ADC sin celda, no una medicion). --con_celda vuelve a mostrarla si algun dia hay celda;
  aun asi, raw 8388607 / -8388608 = "CELDA SATURADA / SIN CELDA" y no se grafica.
Tras '# BNO055 RECUPERADO' no llegan I por ~0.6 s (normal). El angulo que importa del BNO055 es el ROLL.

Ventana: fuerza (N, menos el offset de tara) y roll (deg) + ToF1/ToF2 (mm) aparte, panel de
ultimos valores, botones TARAR y GRABAR/DETENER, avisos SIN DATOS (>1 s sin H) y SIN IMU
(>1 s sin I con ok=1).
  TARAR: promedia force_N de las H durante 2 s (celda sin carga) -> offset. Todo en la Pi.
  GRABAR: un CSV nuevo por grabacion en ales/datos/sensores_<fecha_hora>.csv con columnas
    t_pi_iso,t_pi_unix,offset_N,<linea original del ESP32>
  y cada tara como comentario "# TARA offset_N=<valor> hora=<hora>". Corruptas: "# CORRUPTA ...".

Uso (venv del repo):
  .venv/bin/python ales/visor_sensores_esp32.py                       # ventana en la pantalla de la Pi
  .venv/bin/python ales/visor_sensores_esp32.py --sin_grafica --grabar --tarar_al_inicio
Opciones: --puerto <by-path del conector negro> --baud 115200 --ventana_s 20 --carpeta ales/datos --duracion_s N
"""
import argparse
import collections
import datetime as dt
import os
import sys
import threading
import time

import serial

CAMPOS = {"H": 5, "T": 6, "I": 12, "S": 13, "E": 6}
TARA_S = 2.0          # duracion de la tara
TARA_VIEJA_S = 120.0  # despues de esto el offset se muestra en rojo
SIN_DATOS_S = 1.0     # aviso si no llegan H / I validas en este tiempo
RAW_SATURADO = (8388607, -8388608)   # extremos del ADC de 24 bits de la celda
AVISO_RECUP_S = 5.0   # cuanto queda visible el aviso de un RECUPERANDO/RECUPERADO
PUERTO_ALES = "/dev/serial/by-path/platform-xhci-hcd.1-usb-0:2:1.0-port0"     # conector negro
PUERTO_MOTORES = "/dev/serial/by-path/platform-xhci-hcd.1-usb-0:1:1.0-port0"  # conector azul: NO abrir


def ahora_iso(t=None):
    return dt.datetime.fromtimestamp(t or time.time()).isoformat(timespec="milliseconds")


class Visor:
    """Estado compartido entre el hilo lector y la ventana. Toda la logica vive aqui."""

    def __init__(self, ventana_s, carpeta, con_celda=False):
        self.lock = threading.Lock()
        self.con_celda = con_celda
        n = int(ventana_s * 60) + 100
        self.fuerza = collections.deque(maxlen=n)   # (t_rel, force_N crudo del ESP32)
        self.roll = collections.deque(maxlen=n)     # (t_rel, deg o nan)
        self.tof = {1: collections.deque(maxlen=n), 2: collections.deque(maxlen=n)}
        self.ultimo = {}
        self.cuenta = collections.Counter()
        self.corruptas = 0
        self.vacias = 0
        self.celda_saturada = False
        self.recup = collections.Counter()   # ('ToF'|'BNO055', 'RECUPERANDO'|'RECUPERADO'|'SIGUE_FALLANDO') -> n
        self.recup_eventos = []              # (hora_iso, t_mono, linea)
        self.falla_activa = {}               # 'ToF'|'BNO055' -> True si el ultimo estado fue RECUPERANDO/SIGUE_FALLANDO
        self.ultimo_error = ""
        self.t0 = time.monotonic()
        self.t_ult_h = None        # monotonic de la ultima H
        self.t_ult_imu_ok = None   # monotonic de la ultima I con ok=1
        # tara
        self.offset = 0.0
        self.t_tara = None         # monotonic de la ultima tara
        self.hora_tara = ""
        self.tarando_hasta = None
        self.tara_muestras = []
        self.msg_tara = ""
        # grabacion
        self.carpeta = carpeta
        self.f = None
        self.ruta = ""
        self.lineas_grabadas = 0

    # ---------- tara ----------
    def tarar(self):
        if not self.con_celda:
            self.msg_tara = "SIN CELDA: no se tara"
            return
        with self.lock:
            if self.tarando_hasta is None:
                self.tara_muestras = []
                self.tarando_hasta = time.monotonic() + TARA_S
                self.msg_tara = ""

    def _cerrar_tara(self):  # con lock tomado
        self.tarando_hasta = None
        if not self.tara_muestras:
            self.msg_tara = "TARA FALLO: no llegaron lineas H"
            return
        self.offset = sum(self.tara_muestras) / len(self.tara_muestras)
        self.t_tara = time.monotonic()
        self.hora_tara = ahora_iso()
        self.msg_tara = "Tara OK (%d muestras)" % len(self.tara_muestras)
        self._escribir("# TARA offset_N=%.4f hora=%s\n" % (self.offset, self.hora_tara))

    # ---------- grabacion ----------
    def alternar_grabacion(self):
        with self.lock:
            if self.f is None:
                os.makedirs(self.carpeta, exist_ok=True)
                base = os.path.join(self.carpeta, "sensores_%s"
                                    % dt.datetime.now().strftime("%Y-%m-%d_%H%M%S"))
                self.ruta, k = base + ".csv", 2
                while os.path.exists(self.ruta):  # nunca sobrescribir una grabacion
                    self.ruta, k = "%s_%d.csv" % (base, k), k + 1
                self.f = open(self.ruta, "w", buffering=1)
                self.lineas_grabadas = 0
                self.f.write("# inicio=%s\n" % ahora_iso())
                if self.t_tara is not None:
                    self.f.write("# TARA offset_N=%.4f hora=%s\n" % (self.offset, self.hora_tara))
                else:
                    self.f.write("# SIN TARA (offset_N=0)\n" if self.con_celda else
                                 "# SIN CELDA (no conectada; las H no son medicion)\n")
                self.f.write("t_pi_iso,t_pi_unix,offset_N,linea_esp32\n")
            else:
                self.f.write("# fin=%s lineas=%d\n" % (ahora_iso(), self.lineas_grabadas))
                self.f.close()
                self.f = None

    def grabando(self):
        return self.f is not None

    def _escribir(self, texto):  # con lock tomado
        if self.f is not None:
            self.f.write(texto)

    # ---------- lineas ----------
    def procesar(self, linea):
        t_unix = time.time()
        t_mono = time.monotonic()
        t_rel = t_mono - self.t0
        campos = linea.split(",")
        tipo = campos[0]
        with self.lock:
            if self.tarando_hasta is not None and t_mono >= self.tarando_hasta:
                self._cerrar_tara()
            if linea.startswith("#"):
                self.cuenta["#"] += 1
                pal = linea[1:].split()
                if len(pal) >= 2 and pal[0] in ("ToF", "BNO055") and \
                        pal[1] in ("RECUPERANDO", "RECUPERADO", "SIGUE_FALLANDO"):
                    self.recup[(pal[0], pal[1])] += 1
                    self.recup_eventos.append((ahora_iso(t_unix), t_mono, linea))
                    self.falla_activa[pal[0]] = pal[1] != "RECUPERADO"
                self._escribir("%s,%.3f,%.4f,%s\n" % (ahora_iso(t_unix), t_unix, self.offset, linea))
                return
            if tipo not in CAMPOS or len(campos) != CAMPOS[tipo]:
                self.corruptas += 1
                self._escribir("# CORRUPTA %s %s\n" % (ahora_iso(t_unix), linea))
                return
            try:
                if tipo == "H":
                    f = float(campos[4])
                    self.celda_saturada = (not self.con_celda) or int(campos[3]) in RAW_SATURADO
                    self.fuerza.append((t_rel, float("nan") if self.celda_saturada else f))
                    self.t_ult_h = t_mono
                    if self.tarando_hasta is not None and not self.celda_saturada:
                        self.tara_muestras.append(f)
                elif tipo == "T":
                    s, d, st = int(campos[3]), float(campos[4]), int(campos[5])
                    if s in self.tof:
                        self.tof[s].append((t_rel, d if st == 0 else float("nan")))
                    self.ultimo["T%d" % s] = campos
                    self.cuenta["T%d" % s] += 1
                elif tipo == "I":
                    ok = int(campos[4]) == 1
                    self.roll.append((t_rel, float(campos[5]) if ok else float("nan")))
                    if ok:
                        self.t_ult_imu_ok = t_mono
                elif tipo == "E":
                    self.ultimo_error = linea
            except ValueError:
                self.corruptas += 1
                self._escribir("# CORRUPTA %s %s\n" % (ahora_iso(t_unix), linea))
                return
            self.ultimo[tipo] = campos
            self.cuenta[tipo] += 1
            self._escribir("%s,%.3f,%.4f,%s\n" % (ahora_iso(t_unix), t_unix, self.offset, linea))
            if self.f is not None:
                self.lineas_grabadas += 1

    def revisar_tara(self):
        """Cierra la tara aunque no lleguen lineas (llamado desde la ventana/terminal)."""
        with self.lock:
            if self.tarando_hasta is not None and time.monotonic() >= self.tarando_hasta:
                self._cerrar_tara()

    # ---------- avisos y texto ----------
    def avisos(self):
        t = time.monotonic()
        a = []
        if self.t_ult_h is None or t - self.t_ult_h > SIN_DATOS_S:
            a.append("SIN DATOS")
        if self.t_ult_imu_ok is None or t - self.t_ult_imu_ok > SIN_DATOS_S:
            a.append("SIN IMU")
        if not self.con_celda:
            a.append("SIN CELDA")
        elif self.celda_saturada:
            a.append("CELDA SATURADA / SIN CELDA")
        with self.lock:
            for sensor, mal in self.falla_activa.items():
                if mal:
                    a.append("%s FALLANDO" % sensor)
            if self.recup_eventos and t - self.recup_eventos[-1][1] < AVISO_RECUP_S:
                a.append(self.recup_eventos[-1][2].lstrip("# ")[:60])
        return a

    def texto_tara(self):
        """(texto, rojo?)"""
        if self.tarando_hasta is not None:
            return "TARANDO… no toques la celda", True
        if self.t_tara is None:
            if not self.con_celda:
                return "SIN CELDA (no se tara)", False
            return "Offset: SIN TARA (0 N)  %s" % self.msg_tara, True
        edad = time.monotonic() - self.t_tara
        return ("Offset: %.3f N  (hace %.0f s, %s)  %s"
                % (self.offset, edad, self.hora_tara[11:19], self.msg_tara), edad > TARA_VIEJA_S)

    def texto_panel(self):
        with self.lock:
            u = dict(self.ultimo)
            c = dict(self.cuenta)
            corr, err, off = self.corruptas, self.ultimo_error, self.offset
            rec = dict(self.recup)
            ev = list(self.recup_eventos[-3:])
            vac = self.vacias
        L = ["Lineas: H %d  T %d (ToF1 %d, ToF2 %d)  I %d  S %d  E %d  #%d   corruptas: %d  vacias: %d"
             % (c.get("H", 0), c.get("T", 0), c.get("T1", 0), c.get("T2", 0), c.get("I", 0), c.get("S", 0),
                c.get("E", 0), c.get("#", 0), corr, vac)]
        if rec:
            L.append("Recuperaciones: " + "  ".join("%s %s %d" % (k[0], k[1], n) for k, n in sorted(rec.items())))
            for hora, _t, lin in ev:
                L.append("  %s %s" % (hora[11:23], lin[:90]))
        if "H" in u and not self.con_celda:
            L.append("Fuerza: SIN CELDA (no conectada; H llega con raw %s, no es medicion)" % u["H"][3])
        elif "H" in u and int(u["H"][3]) in RAW_SATURADO:
            L.append("Fuerza: CELDA SATURADA / SIN CELDA (raw %s)" % u["H"][3])
        elif "H" in u:
            L.append("Fuerza: %8.2f N  (force_N ESP32 %.2f − offset %.2f; raw %s)"
                     % (float(u["H"][4]) - off, float(u["H"][4]), off, u["H"][3]))
        if "I" in u:
            i = u["I"]
            L.append("IMU %s: roll %7.2f°  pitch %7.2f°  heading %7.2f°  calib sys/gyr/acc/mag %s/%s/%s/%s"
                     % ("OK" if i[4] == "1" else "NO VALIDO", float(i[5]), float(i[6]),
                        float(i[7]), i[8], i[9], i[10], i[11]))
        tofs = []
        for s in (1, 2):
            k = "T%d" % s
            if k in u:
                tofs.append("ToF%d %s mm (status %s)" % (s, u[k][4], u[k][5]))
        if tofs:
            L.append("   ".join(tofs))
        if "S" in u:
            L.append("ESP32 (1 s): cnt H/T1/T2/I %s/%s/%s/%s  err %s/%s/%s/%s  loopMax %s us  serialBloq %s"
                     % tuple(u["S"][3:13]))
        if err:
            L.append("Ultimo error: " + err)
        return "\n".join(L)


def lector(puerto, baud, v, parar):
    ser = serial.Serial(puerto, baud, timeout=0.05)
    ser.reset_input_buffer()
    buf = b""
    primera = True  # la primera linea puede llegar cortada al abrir: se descarta sin contarla
    try:
        while not parar.is_set():
            buf += ser.read(ser.in_waiting or 1)
            while b"\n" in buf:
                cruda, buf = buf.split(b"\n", 1)
                linea = cruda.decode("ascii", errors="replace").strip()
                if not linea:
                    with v.lock:
                        v.vacias += 1
                    continue
                if primera:
                    primera = False
                    c = linea.split(",")
                    if not linea.startswith("#") and (c[0] not in CAMPOS or len(c) != CAMPOS[c[0]]):
                        continue
                v.procesar(linea)
    finally:
        ser.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default=PUERTO_ALES)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--ventana_s", type=float, default=20.0)
    ap.add_argument("--carpeta", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos"))
    ap.add_argument("--sin_grafica", action="store_true", help="solo terminal")
    ap.add_argument("--grabar", action="store_true", help="empezar grabando")
    ap.add_argument("--tarar_al_inicio", action="store_true")
    ap.add_argument("--con_celda", action="store_true",
                    help="hay celda de carga conectada (por defecto NO: quedo deformada 2026-12-03)")
    ap.add_argument("--duracion_s", type=float, default=0, help="0 = hasta cerrar")
    args = ap.parse_args()
    if os.path.realpath(args.puerto) == os.path.realpath(PUERTO_MOTORES) and os.path.exists(PUERTO_MOTORES):
        sys.exit("ERROR: %s es el ESP32 de MOTORES (conector azul). Abrirlo lo reinicia y pierde el HOME. "
                 "El de Ales va en el conector negro: %s" % (args.puerto, PUERTO_ALES))

    v = Visor(args.ventana_s, args.carpeta, con_celda=args.con_celda)
    parar = threading.Event()
    hilo = threading.Thread(target=lector, args=(args.puerto, args.baud, v, parar), daemon=True)
    hilo.start()
    if args.tarar_al_inicio:
        time.sleep(0.3)
        v.tarar()
    if args.grabar:
        v.alternar_grabacion()
    t_fin = time.monotonic() + args.duracion_s if args.duracion_s > 0 else None

    try:
        if args.sin_grafica:
            while hilo.is_alive() and (t_fin is None or time.monotonic() < t_fin):
                time.sleep(1)
                v.revisar_tara()
                print(" | ".join(v.avisos() + [v.texto_tara()[0],
                                 "GRABANDO" if v.grabando() else "sin grabar"]))
                print(v.texto_panel(), "\n")
        else:
            ventana(args, v, hilo, t_fin)
    except KeyboardInterrupt:
        pass
    finally:
        parar.set()
        hilo.join(timeout=1)
        if v.grabando():
            v.alternar_grabacion()
        if v.ruta:
            print("Ultimo CSV:", v.ruta)


def ventana(args, v, hilo, t_fin):
    os.environ.setdefault("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid())
    os.environ.setdefault("WAYLAND_DISPLAY", "wayland-0")
    if not os.environ.get("DISPLAY"):
        os.environ["DISPLAY"] = ":1"
    import matplotlib
    if not os.environ.get("MPLBACKEND"):
        matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    from matplotlib.widgets import Button

    fig = plt.figure("Sensores ESP32 de Ales (USB)", figsize=(12, 8.5))
    gs = fig.add_gridspec(5, 1, height_ratios=[0.5, 3, 3, 2, 1.5], hspace=0.35)
    ax_av = fig.add_subplot(gs[0]); ax_av.axis("off")
    ax_f = fig.add_subplot(gs[1])
    ax_r = fig.add_subplot(gs[2], sharex=ax_f)
    ax_t = fig.add_subplot(gs[3], sharex=ax_f)
    ax_txt = fig.add_subplot(gs[4]); ax_txt.axis("off")
    l_f, = ax_f.plot([], [], lw=1.5)
    ax_f.set_ylabel("Fuerza − offset [N]" if v.con_celda else "Fuerza: SIN CELDA"); ax_f.grid(alpha=.3)
    l_r, = ax_r.plot([], [], lw=1.5, color="tab:orange"); ax_r.set_ylabel("Roll BNO055 [°]"); ax_r.grid(alpha=.3)
    l_t1, = ax_t.plot([], [], lw=1.2, label="ToF1")
    l_t2, = ax_t.plot([], [], lw=1.2, label="ToF2")
    ax_t.set_ylabel("Distancia [mm]"); ax_t.set_xlabel("Tiempo en la Pi [s]")
    ax_t.legend(loc="upper left"); ax_t.grid(alpha=.3)
    for ax in (ax_f, ax_r):
        ax.tick_params(labelbottom=False)
    t_aviso = ax_av.text(0, 0.5, "", va="center", fontsize=14, fontweight="bold", color="red")
    t_tara = ax_av.text(0.35, 0.5, "", va="center", fontsize=11)
    t_grab = ax_av.text(0.35, -0.4, "", va="center", fontsize=10)
    txt = ax_txt.text(0, 1, "", va="top", family="monospace", fontsize=9)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.97, bottom=0.03)

    ax_b1 = fig.add_axes([0.80, 0.93, 0.08, 0.045])
    ax_b2 = fig.add_axes([0.89, 0.93, 0.09, 0.045])
    b_tara = Button(ax_b1, "TARAR")
    b_grab = Button(ax_b2, "GRABAR")
    b_tara.on_clicked(lambda _e: v.tarar())

    def click_grabar(_e):
        v.alternar_grabacion()
        b_grab.label.set_text("DETENER" if v.grabando() else "GRABAR")
    b_grab.on_clicked(click_grabar)

    def poner(linea, datos, offset=0.0):
        if datos:
            x, y = zip(*datos)
            linea.set_data(x, [yy - offset for yy in y])
        else:
            linea.set_data([], [])

    def actualizar(_):
        if not hilo.is_alive() or (t_fin is not None and time.monotonic() >= t_fin):
            plt.close(fig)
            return
        v.revisar_tara()
        t = time.monotonic() - v.t0
        with v.lock:
            f, r = list(v.fuerza), list(v.roll)
            t1, t2 = list(v.tof[1]), list(v.tof[2])
            off = v.offset
        poner(l_f, f, off); poner(l_r, r); poner(l_t1, t1); poner(l_t2, t2)
        ax_f.set_xlim(max(0, t - args.ventana_s), max(args.ventana_s, t))
        for ax in (ax_f, ax_r, ax_t):
            ax.relim(); ax.autoscale_view(scalex=False)
        t_aviso.set_text("   ".join(v.avisos()))
        texto, rojo = v.texto_tara()
        t_tara.set_text(texto); t_tara.set_color("red" if rojo else "black")
        b_grab.label.set_text("DETENER" if v.grabando() else "GRABAR")
        if v.grabando():
            t_grab.set_text("● GRABANDO %s (%d lineas)" % (os.path.basename(v.ruta), v.lineas_grabadas))
            t_grab.set_color("red")
        else:
            t_grab.set_text("sin grabar"); t_grab.set_color("gray")
        txt.set_text(v.texto_panel())

    fig._anim = FuncAnimation(fig, actualizar, interval=200, cache_frame_data=False)
    fig._botones = (b_tara, b_grab)
    plt.show()


if __name__ == "__main__":
    sys.exit(main())
