#!/usr/bin/env python3
"""GAITSIM · Escalones — la app de sensores de Ales + prueba escalonada AUTOMATICA contra el AMTI.

Es app_sensores.py (misma pantalla, misma lectura, TARAR/GRABAR) con un panel abajo para correr la prueba de
escalones (ales/escalones.py): el simulador baja el eje vertical, sostiene escalones de fuerza medidos con el
AMTI, guarda un CSV por trial + resumen + analisis, sin pulsar GRABAR a mano. En la grafica de fuerza se ve,
ademas de la celda, la Fz del AMTI y el objetivo.

Tres ESP32 distintos (NUNCA el mismo puerto para dos):
  --puerto_sensores  ESP32 de Ales (H/I/T/S por USB o UART4)
  --puerto_motores   ESP32 de motores del simulador (SET_VEL; se reinicia al abrirlo)
  --puerto_fz        ESP32 de lectura del AMTI (ADS1256), /dev/ttyAMA0
Con dos CP2102 enchufados los dos se llaman igual en /dev/serial/by-id: usar /dev/serial/by-path/...

Correr (interprete del venv de GAITSIM, que trae PySide6 y pyqtgraph):
  ~/Projects/gaitsim-control/venv/bin/python ales/app_escalones.py --simulado
  ~/Projects/gaitsim-control/venv/bin/python ales/app_escalones.py \\
      --puerto_sensores /dev/serial/by-path/<ESP32 de Ales> --puerto_motores /dev/serial/by-path/<ESP32 de motores>
"""
import argparse
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from app_sensores import PALETAS, PantallaSensores, VentanaApp  # noqa: E402
import escalones as E  # noqa: E402

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,  # noqa: E402
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout)
import pyqtgraph as pg  # noqa: E402

ESCALONES_DEF = "100,200,300,400,500,600,700"
TOPE_N = 800.0


class PantallaEscalones(PantallaSensores):
    def configurar(self, abrir_hw, simulado):
        self.abrir_hw, self.simulado, self.prueba = abrir_hw, simulado, None

    # ---------------------------------------------------------------- UI
    def _construir(self):
        super()._construir()
        c = PALETAS[self.tema]
        self.c_amti = self.p_f.plot(connect="finite", pen=pg.mkPen(c["warn"], width=2))
        self.c_obj = self.p_f.plot(connect="finite", pen=pg.mkPen(c["muted"], width=1, style=Qt.DashLine))

        panel = QFrame(objectName="tarjeta")
        lay = QHBoxLayout(panel)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(16)

        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(4)
        g.addWidget(QLabel("PRUEBA ESCALONADA", objectName="titulo_tarjeta"), 0, 0, 1, 4)
        self.e_hueco = QDoubleSpinBox(decimals=0, minimum=0, maximum=300, suffix=" mm", value=0)
        self.e_esc = QLineEdit(ESCALONES_DEF)
        self.e_trials = QSpinBox(minimum=1, maximum=20, value=5)
        self.e_sost = QDoubleSpinBox(decimals=1, minimum=3, maximum=60, suffix=" s", value=6)
        self.e_desc = QDoubleSpinBox(decimals=0, minimum=0, maximum=600, suffix=" s", value=30)
        for i, (txt, w) in enumerate((("Hueco suela→AMTI", self.e_hueco), ("Escalones [N]", self.e_esc),
                                      ("Trials", self.e_trials), ("Sostener", self.e_sost), ("Descanso", self.e_desc))):
            g.addWidget(QLabel(txt, objectName="muted"), 1 + i % 3, (i // 3) * 2)
            g.addWidget(w, 1 + i % 3, (i // 3) * 2 + 1)
        self.e_esc.setMinimumWidth(230)
        self.chk = QCheckBox("Hueco medido AHORA · prótesis montada · manos fuera")
        g.addWidget(self.chk, 3, 2, 1, 2)
        lay.addLayout(g)

        est = QVBoxLayout()
        self.l_est1 = QLabel("Listo", objectName="valor_medio")
        self.l_est2 = QLabel("", objectName="muted")
        self.l_est3 = QLabel("", objectName="muted")
        self.l_est3.setWordWrap(True)
        for w in (self.l_est1, self.l_est2, self.l_est3):
            est.addWidget(w)
        lay.addLayout(est, 1)

        bot = QVBoxLayout()
        self.b_iniciar = QPushButton("▶  INICIAR", objectName="primario")
        self.b_abortar = QPushButton("■  ABORTAR", objectName="abortar")
        for b in (self.b_iniciar, self.b_abortar):
            b.setMinimumSize(170, 46)
            bot.addWidget(b)
        self.b_abortar.setEnabled(False)
        self.b_iniciar.clicked.connect(self._iniciar)
        self.b_abortar.clicked.connect(self._abortar)
        lay.addLayout(bot)

        raiz = self.layout()
        raiz.insertWidget(raiz.count() - 1, panel)   # antes del pie

    def aplicar_tema(self, tema):
        super().aplicar_tema(tema)
        c = PALETAS[tema]
        self.setStyleSheet(self.styleSheet() + f"""
            QPushButton#abortar {{ background:{c['danger']}; color:white; border:none; font-weight:700; font-size:17px; }}
            QPushButton#abortar:disabled {{ background:{c['surface_alt']}; color:{c['muted']}; }}
            QPushButton#primario:disabled {{ background:{c['surface_alt']}; color:{c['muted']}; }}
        """)
        if hasattr(self, "c_amti"):
            self.c_amti.setPen(pg.mkPen(c["warn"], width=2))

    def _titulos(self):
        super()._titulos()
        c = PALETAS[self.tema]
        self.p_f.setTitle('<span style="color:%s;font-weight:600">Celda − offset [N]</span>'
                          '&nbsp;&nbsp;<span style="color:%s;font-weight:600">AMTI Fz [N]</span>'
                          '&nbsp;&nbsp;<span style="color:%s">- - objetivo</span>'
                          % (c["fuerza"], c["warn"], c["muted"]), justify="left")

    # ---------------------------------------------------------------- acciones
    def _leer_config(self):
        try:
            esc = [float(x) for x in self.e_esc.text().replace(";", ",").split(",") if x.strip()]
        except ValueError:
            raise ValueError("Escalones: escribir números separados por comas (p. ej. %s)" % ESCALONES_DEF)
        if not esc or any(x <= 0 for x in esc) or esc != sorted(esc):
            raise ValueError("Escalones: positivos y en orden creciente")
        if max(esc) > TOPE_N - 50:
            raise ValueError("El escalón máximo debe dejar ≥ 50 N de margen al tope de %.0f N" % TOPE_N)
        if self.e_hueco.value() <= 0:
            raise ValueError("Falta el hueco suela→AMTI medido ahora (mm)")
        return E.Config(hueco_mm=self.e_hueco.value(), escalones_n=esc, n_trials=self.e_trials.value(),
                        sostener_s=self.e_sost.value(), ventana_s=min(3.0, self.e_sost.value() / 2),
                        descanso_s=self.e_desc.value(), fmax_amti=TOPE_N, fmax_celda=TOPE_N)

    def _iniciar(self):
        try:
            cfg = self._leer_config()
        except ValueError as e:
            QMessageBox.warning(self, "Revisar parámetros", str(e))
            return
        if not self.chk.isChecked():
            QMessageBox.warning(self, "Falta confirmar", "Marca la casilla: hueco medido ahora, prótesis montada, manos fuera.")
            return
        if self.v.avisos() and "SIN DATOS" in self.v.avisos():
            QMessageBox.warning(self, "Sin celda", "No llegan datos de la celda (ESP32 de Ales). Revisa el puerto.")
            return
        sec = cfg.secuencia()
        dur = cfg.n_trials * (25 + len(sec) * (cfg.sostener_s + 100 / cfg.rampa_n_s)) + (cfg.n_trials - 1) * cfg.descanso_s
        texto = ("%s\n\nSe va a MOVER EL EJE VERTICAL del simulador.\n\n"
                 "Escalones: %s N\nTrials: %d   ·   sostener %.0f s   ·   descanso %.0f s\n"
                 "Tope: %.0f N en AMTI y en la celda (aborta y sube el eje)\nHueco: %.0f mm   ·   duración aprox. %.0f min\n\n"
                 "No se usa HOME. Ten el paro de emergencia a mano. ¿Iniciar?"
                 % ("MODO SIMULADO (sin hardware)" if self.simulado else "HARDWARE REAL",
                    " → ".join("%.0f" % f for f, _ in sec), cfg.n_trials, cfg.sostener_s, cfg.descanso_s,
                    TOPE_N, cfg.hueco_mm, dur / 60))
        if QMessageBox.question(self, "Iniciar prueba escalonada", texto) != QMessageBox.Yes:
            return
        self.prueba = E.PruebaEscalones(cfg, self.v, self.abrir_hw, simulado=self.simulado)
        self.prueba.start()
        self.chk.setChecked(False)     # hay que volver a confirmar el hueco en la proxima sesion

    def _abortar(self):
        if self.prueba is not None:
            self.prueba.abortar.set()

    def corriendo(self):
        return self.prueba is not None and self.prueba.is_alive()

    # ---------------------------------------------------------------- refresco
    def refrescar(self):
        super().refrescar()
        c = PALETAS[self.tema]
        run = self.corriendo()
        for w in (self.e_hueco, self.e_esc, self.e_trials, self.e_sost, self.e_desc, self.chk, self.b_iniciar,
                  self.b_tarar, self.b_grabar):
            w.setEnabled(not run)
        self.b_abortar.setEnabled(run)
        p = self.prueba
        if p is None:
            return
        with p.lock:
            e = dict(p.estado)
            vivo = list(p.fz_vivo[-4000:])
        flecha = {"sube": "↑ subiendo", "baja": "↓ bajando"}.get(e["sentido"], "")
        if e["terminado"]:
            ok = e["motivo"] == "completado"
            self.l_est1.setText("✔ Terminado" if ok else "✖ " + e["motivo"][:90])
            self.l_est1.setStyleSheet("color:%s;" % (c["ok"] if ok else c["danger"]))
            self.l_est2.setText("Resultados: " + os.path.relpath(p.carpeta, os.path.dirname(AQUI)))
            if not getattr(p, "_mostrado", False):
                p._mostrado = True
                QTimer.singleShot(100, lambda: self._mostrar_analisis(e))
        else:
            self.l_est1.setText("Trial %d/%d  ·  escalón %d/%d %s  ·  objetivo %.0f N" % (
                e["trial"], e["n_trials"], e["escalon"], e["n_escalones"], flecha, e["objetivo"]))
            self.l_est1.setStyleSheet("color:%s;" % c["text"])
            self.l_est2.setText("AMTI %.1f N   ·   celda %.1f N   ·   Y %+.1f mm desde el inicio del trial   ·   %s" % (
                e["fz"], e["celda"], e["y_mm"], e["fase"]))
        self.l_est3.setText(e["mensaje"])
        if vivo and self.pausado_en is None:
            import numpy as np
            a = np.asarray(vivo)
            self.c_amti.setData(a[:, 0], a[:, 1])
            self.c_obj.setData(a[:, 0], a[:, 2])

    def _mostrar_analisis(self, e):
        m = QMessageBox(self)
        m.setWindowTitle("Prueba escalonada: " + ("terminada" if e["motivo"] == "completado" else "abortada"))
        m.setText("%s\n\nCarpeta: %s\n(gráfica: analisis_celda_vs_amti.png)" % (e["motivo"], self.prueba.carpeta))
        m.setDetailedText(e["analisis"])
        m.show()

    def cerrar(self):
        if self.corriendo():          # cerrar la ventana a mitad: abortar y esperar que el eje suba
            self.prueba.abortar.set()
            self.prueba.join(timeout=60)
        super().cerrar()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto_sensores", default=None, help="ESP32 de Ales")
    ap.add_argument("--puerto_motores", default=None, help="ESP32 de motores (obligatorio salvo --simulado)")
    ap.add_argument("--puerto_fz", default="/dev/ttyAMA0", help="ESP32 de lectura del AMTI")
    ap.add_argument("--signo_fz", type=float, default=1.0, choices=[1.0, -1.0])
    ap.add_argument("--simulado", action="store_true", help="celda, AMTI, motores y planta simulados")
    ap.add_argument("--tema", choices=("oscuro", "claro"), default="oscuro")
    ap.add_argument("--pantalla_completa", action="store_true")
    ap.add_argument("--captura", default="", help="(pruebas) PNG tras --captura_s y cierra")
    ap.add_argument("--captura_s", type=float, default=5.0)
    a = ap.parse_args()

    if not a.simulado:
        if not a.puerto_sensores or not a.puerto_motores:
            raise SystemExit("Con hardware hacen falta --puerto_sensores y --puerto_motores (ver --help).")
        reales = [os.path.realpath(p) for p in (a.puerto_sensores, a.puerto_motores, a.puerto_fz)]
        if len(set(reales)) != 3:
            raise SystemExit("Dos de los puertos apuntan al MISMO dispositivo: %s. Cada ESP32 tiene su puerto." % reales)

    app = QApplication(sys.argv[:1])
    app.setFont(QFont("Noto Sans", 11))
    pant = PantallaEscalones("SIMULADO" if a.simulado else a.puerto_sensores, tema=a.tema)
    if a.simulado:
        pant.parar.set()                         # sin puerto real: la celda la alimenta el simulador
        cfg_sim = E.Config(hueco_mm=40.0)
        abrir, planta = E.crear_simulado(cfg_sim)
        E.SimSensoresAles(pant.v, planta).start()
        QTimer.singleShot(1500, lambda: pant.estado_puerto.update(ok=True, msg=""))
        pant.configurar(abrir, True)
    else:
        pant.configurar(E.abrir_hw_real(a.puerto_motores, a.puerto_fz, a.signo_fz), False)
    win = VentanaApp(pant)
    win.setWindowTitle("GAITSIM · Escalones" + ("  [SIMULADO]" if a.simulado else ""))
    win.showFullScreen() if a.pantalla_completa else win.showMaximized()
    if a.captura:
        def capturar():
            win.grab().save(a.captura)
            win.close()
        QTimer.singleShot(int(a.captura_s * 1000), capturar)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
