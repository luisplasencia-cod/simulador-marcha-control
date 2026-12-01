#!/usr/bin/env python3
"""Prueba escalonada AUTOMATICA de la celda de Ales contra la Fz del AMTI, con el eje vertical del simulador.

Que hace (por trial, sin intervencion):
  1. Tara del AMTI y de la celda (pie en el aire, eje quieto).
  2. Baja el eje vertical (Y) hasta detectar contacto en el AMTI (Fz > 8 N, 5 lecturas seguidas).
  3. Escalones de FUERZA subiendo (p. ej. 100..700 N) y luego bajando (600..100 N): rampa a `rampa_n_s`
     hasta el objetivo, lo SOSTIENE `sostener_s` en lazo cerrado de Fz (AMTI) y promedia los ultimos `ventana_s`.
  4. Sube el eje al punto de partida, descansa y repite. Al final corre el analisis (analizar_escalones.py).

Archivos (carpeta ales/datos/escalones_<fecha_hora>/):
  config.txt          parametros de la sesion
  trial_NN.csv        todas las senales del trial a ~70-100 Hz (t, fase, objetivo, Fz AMTI, celda, Y, roll, ToF)
  sensores_*.csv      lineas CRUDAS del ESP32 de Ales durante cada trial (mismo formato que la app de sensores)
  resumen.csv         una fila por escalon y trial (medias y desviaciones de la ventana de medicion)
  analisis.txt / analisis_*.png  (al terminar)

Codigo de Luis que se USA SIN MODIFICARLO (control/lazo_fz_tiempo_real.py): ClienteVelocidadESP32 (SET_VEL,
guarda de eje entero, PING al abrir), LectorFzUART (AMTI por /dev/ttyAMA0 con filtro de 60 Hz), constantes de
aproximacion y la tabla de rigidez dinamica (K_DIN_TABLA_*), y la planta simulada para --simulado.

SEGURIDAD: nunca manda HOME. Aborta (detiene Y y lo sube al punto de partida) si: Fz AMTI > fmax_amti,
|celda| > fmax_celda, la celda deja de mandar datos > 1 s, lectura anomala del AMTI, descenso > limite,
el contador de pasos no sigue lo ordenado, o se pulsa ABORTAR.
"""
import csv
import datetime as dt
import os
import threading
import time
import sys
from dataclasses import asdict, dataclass, field

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(RAIZ, "control"))
import lazo_fz_tiempo_real as L  # noqa: E402  (codigo de Luis: solo se importa)

EJE_Y = 1                      # ENTERO (0=X, 1=Y, 2=K): un texto cae en X (error del 2026-11-10)
PASOS_MM = L.PASOS_MM          # 80 pasos/mm, medido
DT_S = 0.010
EDAD_MAX_CELDA_S = 1.0


@dataclass
class Config:
    hueco_mm: float                          # suela -> plataforma, MEDIDO antes de la sesion
    escalones_n: list = field(default_factory=lambda: [100, 200, 300, 400, 500, 600, 700])
    ida_y_vuelta: bool = True
    n_trials: int = 5
    sostener_s: float = 6.0
    ventana_s: float = 3.0                   # ultimos s del sostener que se promedian
    rampa_n_s: float = 50.0                  # velocidad de cambio del objetivo entre escalones
    kp: float = 5.0                          # 1/s (Luis uso 10 con carga dinamica; aqui basta menos)
    v_max: float = 800.0                     # pasos/s = 10 mm/s
    fmax_amti: float = 800.0
    fmax_celda: float = 800.0                # celda 220 lb ~ 979 N
    extra_mm: float = 20.0                   # aproximacion: sin contacto tras hueco+extra -> aborta
    compresion_max_mm: float = 50.0          # descenso maximo DESPUES del contacto
    descanso_s: float = 30.0
    umbral_contacto_n: float = 8.0
    signo_fz: float = 1.0

    def secuencia(self):
        sube = [float(x) for x in self.escalones_n]
        baja = sube[-2::-1] if self.ida_y_vuelta else []
        return [(f, "sube") for f in sube] + [(f, "baja") for f in baja]


class Abortado(Exception):
    pass


class PruebaEscalones(threading.Thread):
    """Corre la sesion en un hilo. `visor` = objeto Visor de visor_sensores_esp32 (ya alimentado por su lector).
    `abrir_hw()` devuelve (lector_fz, esp32). `estado` es un dict que la interfaz lee (no se bloquea)."""

    def __init__(self, cfg, visor, abrir_hw, carpeta_base=None, simulado=False):
        super().__init__(daemon=True)
        self.cfg, self.v, self.abrir_hw, self.simulado = cfg, visor, abrir_hw, simulado
        marca = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S") + ("_SIM" if simulado else "")
        self.carpeta = os.path.join(carpeta_base or os.path.join(AQUI, "datos"), "escalones_" + marca)
        self.abortar = threading.Event()
        self.lock = threading.Lock()
        self.fz_vivo = []                      # (t_rel del visor, Fz AMTI, objetivo) para graficar
        self.estado = dict(fase="preparando", trial=0, n_trials=cfg.n_trials, escalon=0,
                           n_escalones=len(cfg.secuencia()), sentido="", objetivo=0.0, fz=float("nan"),
                           celda=float("nan"), y_mm=0.0, mensaje="", terminado=False, motivo="", analisis="")
        self.salto_max = max(L.SALTO_MAX_N, 0.08 * cfg.fmax_amti)

    # ------------------------------------------------------------ utilidades
    def _msg(self, texto, **kw):
        with self.lock:
            self.estado.update(mensaje=texto, **kw)
        print(time.strftime("%H:%M:%S"), texto, flush=True)

    def _celda(self):
        """(fuerza - offset, edad s, n.o de H recibidas, roll, tof1, tof2) de la ultima linea del ESP32 de Ales."""
        v = self.v
        with v.lock:
            if not v.fuerza or v.t_ult_h is None:
                return float("nan"), float("inf"), 0, "", "", ""
            f = v.fuerza[-1][1] - v.offset
            edad = time.monotonic() - v.t_ult_h
            n = v.cuenta.get("H", 0)
            u = v.ultimo
            roll = u["I"][5] if "I" in u and u["I"][4] == "1" else ""
            t1 = u["T1"][4] if "T1" in u and u["T1"][5] == "0" else ""
            t2 = u["T2"][4] if "T2" in u and u["T2"][5] == "0" else ""
        return f, edad, n, roll, t1, t2

    def _esperar(self, s):
        t_fin = time.monotonic() + s
        while time.monotonic() < t_fin:
            if self.abortar.is_set():
                raise Abortado("ABORTAR pulsado")
            time.sleep(0.05)

    def _tarar_celda(self):
        self.v.tarar()
        t_fin = time.monotonic() + 4.0
        while self.v.tarando_hasta is not None:
            self.v.revisar_tara()
            if time.monotonic() > t_fin:
                raise RuntimeError("la tara de la celda no termino")
            time.sleep(0.05)
        if not self.v.msg_tara.startswith("Tara OK"):
            raise RuntimeError("tara de la celda: " + self.v.msg_tara)
        return self.v.offset

    # ------------------------------------------------------------ sesion
    def run(self):
        os.makedirs(self.carpeta, exist_ok=True)
        with open(os.path.join(self.carpeta, "config.txt"), "w") as f:
            f.write("inicio=%s simulado=%s\n" % (dt.datetime.now().isoformat(timespec="seconds"), self.simulado))
            for k, val in asdict(self.cfg).items():
                f.write("%s=%s\n" % (k, val))
            f.write("secuencia=%s\n" % self.cfg.secuencia())
            f.write("tabla_k_din_F=%s tabla_k_din_k=%s (pie_pasivo_1, Luis 2026-11-19; solo fija la ganancia)\n"
                    % (L.K_DIN_TABLA_F, L.K_DIN_TABLA_K))
        self.f_res = open(os.path.join(self.carpeta, "resumen.csv"), "w", newline="")
        self.w_res = csv.writer(self.f_res)
        self.w_res.writerow(["trial", "escalon", "sentido", "objetivo_N", "fz_amti_media_N", "fz_amti_sd_N", "n_fz",
                             "celda_media_N", "celda_sd_N", "n_celda", "y_mm_media", "roll_media_deg",
                             "offset_celda_N", "hora"])
        lector = esp32 = None
        motivo = "completado"
        try:
            f, edad, *_ = self._celda()
            if edad > EDAD_MAX_CELDA_S:
                raise RuntimeError("no llegan datos de la celda (ESP32 de Ales) antes de empezar")
            self._msg("Abriendo AMTI y ESP32 de motores (el ESP32 de motores se reinicia al abrir: ~6 s)…")
            lector, esp32 = self.abrir_hw()
            self.y_inicio = esp32.pos_y_rel()
            for k in range(1, self.cfg.n_trials + 1):
                self._trial(k, lector, esp32)
                if k < self.cfg.n_trials:
                    self._msg("Descanso %.0f s antes del trial %d (eje arriba, quieto)" % (self.cfg.descanso_s, k + 1),
                              fase="descanso")
                    self._esperar(self.cfg.descanso_s)
        except BaseException as e:  # noqa: BLE001  (incluye Abortado y KeyboardInterrupt)
            motivo = "ABORTADO: %s" % e
            self._msg(motivo, fase="abortado")
        finally:
            if esp32 is not None:
                self._retornar(esp32)
            for o in (esp32, lector):
                try:
                    o and o.cerrar()
                except Exception:
                    pass
            if self.v.grabando():
                self.v.alternar_grabacion()
            self.f_res.close()
            with open(os.path.join(self.carpeta, "config.txt"), "a") as f:
                f.write("fin=%s motivo=%s\n" % (dt.datetime.now().isoformat(timespec="seconds"), motivo))
            analisis = self._analizar()
            with self.lock:
                self.estado.update(terminado=True, motivo=motivo, analisis=analisis,
                                   fase="terminado" if motivo == "completado" else "abortado")
            print("Motivo de cierre:", motivo, "| carpeta:", self.carpeta, flush=True)

    def _retornar(self, esp32):
        try:
            esp32.detener(EJE_Y)
            neto = esp32.pos_y_rel() - self.y_inicio
            if neto < 0:
                self._msg("Subiendo el eje %d pasos al punto de partida…" % -neto)
                esp32.subir_pasos(-neto)
            self._msg("Eje Y respecto del inicio: %d pasos (debe ser ~0)" % (esp32.pos_y_rel() - self.y_inicio))
        except BaseException as e:  # noqa: BLE001
            self._msg("!!! NO SE PUDO SUBIR EL EJE SOLO (%r): subirlo a mano con MANUAL" % e)

    def _analizar(self):
        try:
            import analizar_escalones
            return analizar_escalones.analizar(self.carpeta)
        except Exception as e:  # noqa: BLE001
            return "Analisis no disponible: %r" % e

    # ------------------------------------------------------------ un trial
    def _trial(self, k, lector, esp32):
        cfg = self.cfg
        self._msg("Trial %d/%d: tara (pie en el aire, no tocar)" % (k, cfg.n_trials), fase="tara", trial=k,
                  escalon=0, objetivo=0.0)
        self._esperar(1.0)
        f0, p5, p95 = lector.tarar()
        if p95 - p5 > 15.0:
            raise RuntimeError("tara del AMTI inestable (p5-p95 = %.1f N)" % (p95 - p5))
        offset = self._tarar_celda()
        # lineas crudas de la celda, un archivo por trial, dentro de la carpeta de la sesion
        self.v.carpeta = self.carpeta
        if not self.v.grabando():
            self.v.alternar_grabacion()
        crudo = os.path.basename(self.v.ruta)

        self.descenso = -(esp32.pos_y_rel()) / PASOS_MM  # desde el y0 del cliente
        self.y0_trial_mm = self.descenso
        ruta = os.path.join(self.carpeta, "trial_%02d.csv" % k)
        with open(ruta, "w", newline="") as fcsv:
            fcsv.write("# trial=%d tara_amti_N=%.3f offset_celda_N=%.4f crudo_celda=%s\n" % (k, f0, offset, crudo))
            w = csv.writer(fcsv)
            w.writerow(["t_unix", "t_rel_s", "fase", "escalon", "sentido", "objetivo_N", "fz_amti_N", "celda_N",
                        "celda_edad_s", "celda_n", "y_mm", "v_pasos_s", "roll_deg", "tof1_mm", "tof2_mm"])
            self.w, self.fcsv, self.t_trial0 = w, fcsv, time.monotonic()
            self.chk_t = time.monotonic()
            esp32_ = esp32

            # ---- aproximacion (misma logica y velocidades que el lazo de Luis) ----
            self._msg("Trial %d: bajando hasta contacto" % k, fase="aproximacion")
            limite = self.y0_trial_mm + cfg.hueco_mm + cfg.extra_mm
            previa, seguidas, t_prev = 0.0, 0, time.monotonic()
            while True:
                if self.abortar.is_set():
                    raise Abortado("ABORTAR pulsado")
                if self.descenso >= limite:
                    raise RuntimeError("sin contacto tras hueco + %.0f mm" % cfg.extra_mm)
                lejos = self.descenso - self.y0_trial_mm < cfg.hueco_mm - L.ZONA_LENTA_MM
                v = L.V_RAPIDA if lejos else L.V_LENTA
                esp32_.set_vel(EJE_Y, -v)
                ahora = time.monotonic()
                self.descenso += v * (ahora - t_prev) / PASOS_MM
                t_prev = ahora
                f = lector.leer_n()
                if f < L.F_NEG_MAX_N or abs(f - previa) > self.salto_max:
                    raise RuntimeError("lectura anomala del AMTI en la aproximacion (%.1f N, previa %.1f)" % (f, previa))
                previa = f
                self._verificar_contador(esp32_)
                self._fila("aproximacion", 0, "", 0.0, f, -v)
                seguidas = seguidas + 1 if f > cfg.umbral_contacto_n else 0
                if seguidas >= 5:
                    esp32_.detener(EJE_Y)
                    break
                time.sleep(DT_S)
            self.contacto_mm = self.descenso
            self.t_u, self.u_prev = time.monotonic(), 0.0
            self._msg("Trial %d: contacto a %.1f mm de descenso" % (k, self.contacto_mm - self.y0_trial_mm))
            time.sleep(0.3)

            # ---- escalones ----
            self.previa = lector.leer_n()
            objetivo = max(self.previa, 0.0)
            for i, (meta, sentido) in enumerate(cfg.secuencia(), start=1):
                with self.lock:
                    self.estado.update(escalon=i, sentido=sentido)
                self._msg("Trial %d · escalón %d/%d (%s): rampa a %.0f N" % (k, i, len(cfg.secuencia()), sentido, meta),
                          fase="rampa")
                t_prev = time.monotonic()
                while abs(objetivo - meta) > 1e-6:
                    ahora = time.monotonic()
                    paso = cfg.rampa_n_s * min(ahora - t_prev, 0.05)
                    t_prev = ahora
                    objetivo = min(meta, objetivo + paso) if meta > objetivo else max(meta, objetivo - paso)
                    self._paso_control(lector, esp32_, objetivo, "rampa", i, sentido)
                self._msg("Trial %d · escalón %d/%d (%s): sosteniendo %.0f N" % (k, i, len(cfg.secuencia()), sentido, meta),
                          fase="sostener")
                t_h0 = time.monotonic()
                fz_v, y_v, roll_v, celda = [], [], [], {}
                while time.monotonic() - t_h0 < cfg.sostener_s:
                    f, fc, n, roll = self._paso_control(lector, esp32_, meta, "sostener", i, sentido)
                    if time.monotonic() - t_h0 >= cfg.sostener_s - cfg.ventana_s:
                        fz_v.append(f)
                        y_v.append(self.contacto_mm - self.descenso)
                        celda[n] = fc            # una muestra por linea H distinta (la celda va a ~11 Hz)
                        if roll != "":
                            roll_v.append(float(roll))
                c = np.array(list(celda.values()), dtype=float)
                self.w_res.writerow([k, i, sentido, "%.1f" % meta, "%.3f" % np.mean(fz_v), "%.3f" % np.std(fz_v, ddof=1),
                                     len(fz_v), "%.3f" % c.mean(), "%.3f" % (c.std(ddof=1) if c.size > 1 else float("nan")),
                                     c.size, "%.3f" % np.mean(y_v), "%.2f" % np.mean(roll_v) if roll_v else "",
                                     "%.4f" % offset, dt.datetime.now().isoformat(timespec="seconds")])
                self.f_res.flush()
            esp32_.detener(EJE_Y)
        self.v.alternar_grabacion()   # cierra el crudo de la celda de este trial
        self._msg("Trial %d completo: subiendo al punto de partida" % k, fase="retorno")
        self._retornar(esp32)

    def _verificar_contador(self, esp32):
        if time.monotonic() - self.chk_t < 0.5:
            return
        esperado = -self.descenso * PASOS_MM
        real = esp32.pos_y_rel()
        movido = abs(self.descenso - self.y0_trial_mm) * PASOS_MM
        if abs(real - esperado) > 0.25 * movido + 150:
            raise RuntimeError("el contador de pasos (%d) no sigue lo ordenado (%.0f)" % (real, esperado))
        self.chk_t = time.monotonic()

    def _paso_control(self, lector, esp32, objetivo, fase, i, sentido):
        cfg = self.cfg
        if self.abortar.is_set():
            raise Abortado("ABORTAR pulsado")
        t_ini = time.monotonic()
        f = lector.leer_n()
        if f > cfg.fmax_amti:
            raise RuntimeError("Fz AMTI %.1f N > tope %.0f N" % (f, cfg.fmax_amti))
        if f < L.F_NEG_MAX_N or abs(f - self.previa) > self.salto_max:
            raise RuntimeError("lectura anomala del AMTI (%.1f N, previa %.1f N)" % (f, self.previa))
        self.previa = f
        fc, edad, n, roll, t1, t2 = self._celda()
        if edad > EDAD_MAX_CELDA_S:
            raise RuntimeError("la celda no manda datos hace %.1f s" % edad)
        if abs(fc) > cfg.fmax_celda:
            raise RuntimeError("celda %.1f N > tope %.0f N" % (fc, cfg.fmax_celda))
        # P sobre la velocidad de Y; ganancia en pasos/N con la rigidez dinamica medida por Luis (conservador:
        # la celda en serie hace el conjunto mas blando -> el lazo real queda MAS lento, no mas agresivo).
        k = float(np.interp(max(f, 0.0), L.K_DIN_TABLA_F, L.K_DIN_TABLA_K))
        u = L.SIGNO_ERROR_A_VELOCIDAD * cfg.kp * (objetivo - f) * PASOS_MM / k
        u = max(-cfg.v_max, min(cfg.v_max, u))
        ahora = time.monotonic()
        self.descenso += -self.u_prev * (ahora - self.t_u) / PASOS_MM   # lo que se movio con la orden anterior
        self.t_u, self.u_prev = ahora, u
        esp32.set_vel(EJE_Y, u)
        if self.descenso - self.contacto_mm > cfg.compresion_max_mm:
            raise RuntimeError("descenso tras el contacto > %.0f mm" % cfg.compresion_max_mm)
        self._verificar_contador(esp32)
        self._fila(fase, i, sentido, objetivo, f, u, (fc, edad, n, roll, t1, t2))
        espera = t_ini + DT_S - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        return f, fc, n, roll

    def _fila(self, fase, i, sentido, objetivo, f, u, celda=None):
        fc, edad, n, roll, t1, t2 = celda or self._celda()
        t_rel_visor = time.monotonic() - self.v.t0
        y_mm = -(self.descenso - self.y0_trial_mm)
        self.w.writerow(["%.3f" % time.time(), "%.3f" % (time.monotonic() - self.t_trial0), fase, i, sentido,
                         "%.1f" % objetivo, "%.2f" % f, "%.3f" % fc, "%.3f" % edad, n, "%.3f" % y_mm, "%.0f" % u,
                         roll, t1, t2])
        with self.lock:
            self.fz_vivo.append((t_rel_visor, f, objetivo if fase in ("rampa", "sostener") else float("nan")))
            if len(self.fz_vivo) > 20000:
                del self.fz_vivo[:5000]
            self.estado.update(fz=f, celda=fc, y_mm=y_mm, objetivo=objetivo)


# ---------------------------------------------------------------- hardware real y simulado
def abrir_hw_real(puerto_motores, puerto_fz="/dev/ttyAMA0", signo_fz=1.0):
    def abrir():
        lector = L.LectorFzUART(puerto_fz, signo=signo_fz)          # ADC PRIMERO (reporte de Luis 2026-11-10)
        try:
            esp32 = L.ClienteVelocidadESP32(puerto_motores)          # PING -> PONG: confirma que es el de motores
        except BaseException:
            lector.cerrar()
            raise
        return lector, esp32
    return abrir


class SimSensoresAles(threading.Thread):
    """Alimenta el Visor con lineas H/I/T falsas a partir de la planta simulada de Luis (celda = 0.97*F + 12.3 N)."""

    def __init__(self, visor, planta):
        super().__init__(daemon=True)
        self.v, self.p, self.parar = visor, planta, threading.Event()

    def run(self):
        import random
        n, t0, prox = 0, time.monotonic(), {"H": 0.0, "I": 0.0, "T": 0.0}
        while not self.parar.is_set():
            t = time.monotonic() - t0
            tus = int(t * 1e6)
            if t >= prox["H"]:
                carga = self.p.k * max(0.0, self.p.descenso_mm - self.p.contacto_mm) if self.p else 0.0
                f = 12.3 + 0.97 * carga + random.gauss(0, 0.4)
                self.v.procesar("H,%d,%d,%d,%.4f" % (n, tus, int(f / 0.000226), f)); n += 1
                prox["H"] += 1 / 11
            if t >= prox["I"]:
                self.v.procesar("I,%d,%d,6200,1,%.2f,-179.9,67.3,0,3,0,0" % (n, tus, 0.7 + random.gauss(0, 0.05))); n += 1
                prox["I"] += 0.1
            if t >= prox["T"]:
                for s in (1, 2):
                    self.v.procesar("T,%d,%d,%d,%d,0" % (n, tus, s, 120 + 10 * s)); n += 1
                prox["T"] += 0.1
            time.sleep(0.005)


def crear_simulado(cfg):
    """Planta, ESP32 y AMTI simulados (de Luis) + celda simulada. Devuelve (abrir_hw, planta)."""
    planta = L._PlantaSimulada(contacto_mm=cfg.hueco_mm - 5.0)
    planta.offset_n = 0.0

    class _LectorSim(L.LectorSimulado):
        def tarar(self, n=200):          # el simulado de Luis no vacia su mediana al tarar (el real espera muestras nuevas)
            self.buffer.clear()
            return super().tarar(n)

    def abrir():
        return _LectorSim(planta), L.ESP32Simulado(planta)
    return abrir, planta


# ---------------------------------------------------------------- uso sin interfaz (pruebas)
if __name__ == "__main__":
    import argparse
    from visor_sensores_esp32 import Visor
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulado", action="store_true", help="todo simulado (sin hardware); unico modo de esta via")
    ap.add_argument("--hueco_mm", type=float, default=40.0)
    ap.add_argument("--n_trials", type=int, default=2)
    ap.add_argument("--sostener_s", type=float, default=2.0)
    ap.add_argument("--ventana_s", type=float, default=1.0)
    ap.add_argument("--descanso_s", type=float, default=2.0)
    ap.add_argument("--escalones", default="100,200,300")
    a = ap.parse_args()
    if not a.simulado:
        raise SystemExit("Sin interfaz solo se corre --simulado. Con hardware usar ales/app_escalones.py.")
    cfg = Config(hueco_mm=a.hueco_mm, escalones_n=[float(x) for x in a.escalones.split(",")], n_trials=a.n_trials,
                 sostener_s=a.sostener_s, ventana_s=a.ventana_s, descanso_s=a.descanso_s, rampa_n_s=100.0)
    v = Visor(60, os.path.join(AQUI, "datos"))
    abrir, planta = crear_simulado(cfg)
    SimSensoresAles(v, planta).start()
    time.sleep(1.5)
    p = PruebaEscalones(cfg, v, abrir, simulado=True)
    p.start()
    p.join()
    print(p.estado["analisis"])
