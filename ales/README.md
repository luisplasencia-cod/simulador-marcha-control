# ales/ — trabajo de Ales (separado del de Luis)

## App GAITSIM · Sensores (recomendada)
App de escritorio (PySide6 + pyqtgraph, mismo estilo y paleta que la interfaz GAITSIM, para la pantalla táctil de 1280×800). **Es una app aparte: no importa ni modifica el repo de GAITSIM**; solo usa el intérprete de su venv, que ya trae PySide6 y pyqtgraph.

```bash
cd ~/simulador-marcha-control
~/Projects/gaitsim-control/venv/bin/python ales/app_sensores.py                       # ventana
~/Projects/gaitsim-control/venv/bin/python ales/app_sensores.py --pantalla_completa   # Esc / F11
~/Projects/gaitsim-control/venv/bin/python ales/app_sensores.py --tema claro
```
- Tarjetas: **Fuerza** (N − offset, botón TARAR, antigüedad de la tara), **IMU** (roll grande; pitch, heading y calibración sys/gyr/acc/mag con puntos 0–3), **ToF1/ToF2** (mm, válido/no válido).
- Disposición: tarjetas en una columna a la izquierda; a la derecha, las 3 gráficas (fuerza, roll, ToF1/ToF2) a toda la altura, con ejes alineados y escala Y según lo visible. Huecos sin datos no se unen.
- Selector de ventana de tiempo **10 / 20 / 60 s** y botón **Pausar vista** (congela las gráficas para mirarlas; la lectura y la grabación siguen). Abre maximizada.
- Barra superior: estado del puerto y líneas/s, avisos SIN DATOS / SIN IMU, GRABAR/DETENER con cronómetro, tema claro/oscuro.
- Reconecta sola si el ESP32 se desconecta. Misma lógica (`Visor`) y mismo CSV que el visor simple.
- `PantallaSensores` es un QWidget autocontenido: se podría agregar como pestaña de GAITSIM más adelante (decisión pendiente; hoy no se toca GAITSIM).
- **No abrir la app y el visor simple a la vez**: los dos leerían el mismo puerto y se repartirían las líneas.

## Visor simple (matplotlib)
ESP32 de Ales → Raspberry Pi 5 por UART4: TX GPIO19 → pin 33 (RXD4), RX GPIO18 ← pin 32 (TXD4), GND común. Puerto `/dev/ttyAMA4`, 115200 8N1 (`dtoverlay=uart4-pi5` en `/boot/firmware/config.txt`).

Sensores (los lee el ESP32): celda de carga HX711 (N, ~11 Hz), 2× VL53L1X (mm, 10 Hz c/u), BNO055 (roll/pitch/heading en °, 10 Hz; montado invertido → el ángulo útil es el **roll**).

```bash
.venv/bin/python ales/visor_sensores_esp32.py                 # gráfica en la pantalla de la Pi
.venv/bin/python ales/visor_sensores_esp32.py --sin_grafica   # solo terminal + CSV
```
- Firmware del ESP32 sin cambios: la Pi solo LEE (no envía comandos). Tara y grabación se hacen en la Pi.
- **TARAR:** promedia `force_N` de las líneas H durante 2 s (celda sin carga) → offset; se grafica `force_N − offset`. Muestra "TARANDO… no toques la celda", el offset y su antigüedad (en rojo si pasa de 120 s o si no hay tara).
- **GRABAR / DETENER:** un CSV nuevo por grabación (`ales/datos/sensores_<fecha_hora>.csv`, nunca sobrescribe). Columnas `t_pi_iso,t_pi_unix,offset_N,linea_esp32`; cada tara como `# TARA offset_N=<valor> hora=<hora>`; corruptas como `# CORRUPTA ...`.
- **Avisos en rojo:** "SIN DATOS" (>1 s sin líneas H) y "SIN IMU" (>1 s sin línea I con ok=1).
- Sin ventana: `--sin_grafica --grabar --tarar_al_inicio --duracion_s N`.
- Gráfica: fuerza (N) y roll (°) arriba; ToF1/ToF2 (mm) aparte; panel con los últimos valores, calibración del IMU, estado `S` del ESP32 y conteo de corruptas. ToF con status ≠ 0 e IMU con ok ≠ 1 se dibujan como hueco.
- Corrupta = tipo desconocido o nº de campos distinto (H=5, T=6, I=12, S=13, E=6). Líneas `#` se guardan, no se grafican.
- Solo lee el puerto; no envía nada al ESP32.

Prueba sin hardware: `.venv/bin/python ales/simular_esp32.py` (imprime un puerto falso `/dev/pts/N`) y luego el visor con `--puerto /dev/pts/N`.

## Prueba escalonada automática (celda vs AMTI) — `app_escalones.py`
Es la app de sensores con un panel abajo. El simulador baja el eje vertical y sostiene escalones de fuerza, medidos con el AMTI (control de fuerza con el código de Luis, que no se modifica). Graba solo y analiza al terminar.

```bash
# sin hardware (todo simulado)
~/Projects/gaitsim-control/venv/bin/python ales/app_escalones.py --simulado
# con hardware: tres ESP32, cada uno en su puerto (con dos CP2102 usar /dev/serial/by-path/...)
~/Projects/gaitsim-control/venv/bin/python ales/app_escalones.py \
    --puerto_sensores /dev/serial/by-path/<ESP32 de Ales> \
    --puerto_motores  /dev/serial/by-path/<ESP32 de motores> \
    --puerto_fz /dev/ttyAMA0
```
- **Por defecto:** escalones de 100 a 700 N, de 100 en 100, primero subiendo y luego bajando (13 por trial); se sostiene cada uno 6 s y se usan los últimos 3 s; 5 trials; 30 s de descanso entre trials. **Aborta a 800 N** (en el AMTI o en la celda), detiene el eje y lo sube al punto de partida.
- **En cada trial:** tara del AMTI y de la celda (pie en el aire) → baja hasta contacto (Fz > 8 N) → rampa de 50 N/s hasta cada escalón y lo sostiene → sube al inicio.
- **Antes de INICIAR:** escribir el hueco suela→AMTI **medido ahora** y marcar la casilla de confirmación. Nunca se usa HOME.
- **También aborta si:** la celda deja de mandar datos más de 1 s, el AMTI da una lectura anómala, el descenso supera el hueco + 20 mm (sin contacto) o 50 mm después del contacto, el contador de pasos no sigue lo ordenado, o se pulsa ABORTAR.
- **Resultados** en `ales/datos/escalones_<fecha>/`:
  - `config.txt`: parámetros de la sesión.
  - `trial_NN.csv`: todas las señales a ~70–100 Hz.
  - `sensores_*.csv`: líneas crudas de la celda de cada trial.
  - `resumen.csv`: una fila por escalón y trial.
  - `analisis.txt` + `analisis_celda_vs_amti.png`: ajuste celda = a·Fz + b, R², RMSE, error por escalón (N y % del fondo de escala, 979 N), histéresis y repetibilidad (DE/CV entre trials).
- **Volver a analizar una sesión:** `.venv/bin/python ales/analizar_escalones.py ales/datos/escalones_<fecha>`.
- **Motor sin interfaz** (solo simulado, para pruebas): `~/Projects/gaitsim-control/venv/bin/python ales/escalones.py --simulado`.
