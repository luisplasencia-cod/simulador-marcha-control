# REPORTE — sesiones de Alessandro (Ales)

Registro de lo que Ales hace en el proyecto, por qué y cómo se integra al proyecto y al simulador de marcha.

**Reglas de este registro (Ales, 2026-11-30):**
- Aquí solo va el trabajo de Ales. El trabajo y la tesis de Luis Plasencia van aparte: no se mezclan, no se editan y no se borran.
- Antes de editar o borrar cualquier archivo del proyecto, se pregunta a Ales.
- Al terminar cada sesión: commit y push a GitHub.

---

## Sesión 2026-11-30

### Qué se hizo
1. `git pull` en `master` (`b51cdfb` → `fb46279`). Trajo 21 commits de Luis (20 al 28 de noviembre). No se tocó nada de lo que trajo.
2. Se creó este archivo, `REPORTE.md`, en la raíz del repo.

### Por qué
- El pull deja el repo al día antes de empezar.
- `REPORTE.md` sirve para que Ales tenga su propio registro, separado del de Luis.

### Cómo se integra al proyecto y al simulador
- `REPORTE.md` es un archivo nuevo. No cambia código, firmware, interfaz ni documentos de Luis, y no afecta el funcionamiento del simulador.

### Consultas resueltas (solo lectura, sin cambiar archivos ni hardware)

**Conexión ESP32 de lectura (ADS1256) → Raspberry Pi 5** (fuente: `control/firmware/lectura_ads1256_esp32_diferencial/src/main.cpp` y `/boot/firmware/config.txt`):

| ESP32 de lectura | → | Raspberry Pi 5 |
|---|---|---|
| GPIO17 (TX de UART2) | → | GPIO15 / RXD0 (pin físico 10) |
| GND | → | GND (pin físico 6) |

- GPIO16 (RX2) del ESP32 no se conecta: el RPi no le envía nada.
- 115200 baudios, 8N1; paquete `<valor>` (Fz en N), ≈1000/s, sin confirmación.
- En el RPi el puerto es `/dev/ttyAMA0` (`dtoverlay=uart0-pi5`). No usar `/dev/serial0` (en el Pi 5 es el UART de depuración).
- El ESP32 de lectura no se alimenta del RPi por estos cables.
- El otro ESP32 (motores) va por USB como `/dev/ttyUSB0`: no confundirlos.

**Pines ADS1256 ↔ ESP32 de lectura (vigente):** CS→GPIO32, DRDY→GPIO33, SCLK→GPIO27, DOUT(MISO)→GPIO25, DIN(MOSI)→GPIO26; PDWN a regulador 3.3 V propio; RESET con pull-up en placa. Entrada diferencial: Fz en AIN1, referencia en AIN0, cada una con 1 kΩ en serie.

**Pines libres recomendados para trabajar con un ESP32** (fuentes: firmware del ESP32 de lectura y `pinctrl` en el RPi; el cableado físico NO se revisó):

*En el ESP32 de lectura (DevKit V1, WROOM-32):*
- Ocupados: 25, 26, 27, 32, 33 (ADS1256), 17 (TX al RPi), 16 (RX definido, sin cable).
- Recomendados: 18/19/23 (2.º SPI: SCK/MISO/MOSI), 21/22 (I2C: SDA/SCL), 4/13/14 (digitales), 34/35/36/39 (solo entrada, sin pull-up; analógico ADC1).
- Evitar: 6–11 (flash), 1/3 (USB-serial), 0/2/5/12/15 (arranque), ADC2 (4, 12–15, 25–27) si se usa WiFi.

*En la Raspberry Pi 5 (si se conecta otro ESP32 por pines):*
- Ocupados/reservados: 14/15 (UART0 del ESP32 de lectura, pin físico 10), 7–11 (SPI0 aún habilitado de la ruta antigua), 0/1 (EEPROM de HATs).
- Libres: 2/3 (I2C), 4, 5, 6, 12, 13, 16, 18–26. Revisar físicamente 17 y 27 antes de usarlos (DRDY y divisor de la ruta antigua).
- Opción más simple: conectar el ESP32 por USB (como el de motores), sin ocupar pines. Otro UART por pines (p. ej. `uart2-pi5`, GPIO4/5) requiere editar `/boot/firmware/config.txt` (solo con permiso).

### ESP32 de Ales conectado a la Pi por UART4 (comprobado)

| ESP32 de Ales | ↔ | Raspberry Pi 5 |
|---|---|---|
| GPIO19 (TX) | → | pin físico 33 (GPIO13, RXD4) |
| GPIO18 (RX) | ← | pin físico 32 (GPIO12, TXD4) |
| GND | ↔ | GND común |

- Puerto en la Pi: `/dev/ttyAMA4`, 115200 8N1. Prueba: el ESP32 manda `HOLA_PI desde ESP32 n=… t=… ms` cada 0.5 s; la Pi recibió 20/20 líneas en 10 s, `n` consecutivo, sin basura.
- Sentido Pi → ESP32: enviado `hola desde la pi`; recepción en el ESP32 por confirmar.
- **Cambio de sistema (con permiso de Ales):** se agregó `dtoverlay=uart4-pi5` al final de `/boot/firmware/config.txt` (respaldo: `/boot/firmware/config.txt.bak_20261130`). Activo ya en caliente; queda fijo tras reiniciar. No afecta a UART0 (`/dev/ttyAMA0`, ESP32 de lectura del ADS1256).
- Diagnóstico de los "ecos" que veía el ESP32: la Pi NO hacía eco (sin procesos ni getty en el puerto, `-echo`, y el pin 32 estaba como entrada sin TX cuando aparecieron). Hipótesis no verificada: acople entre los cables vecinos de los pines 32/33 mientras el RX del ESP32 quedaba sin nada que lo fijara; con el TX de la Pi activo deberían desaparecer.
- Primera conexión fallida: el ESP32 estaba desconectado (por eso los pines no mostraban señal).

### Visor de sensores del ESP32 (carpeta nueva `ales/`)
- **Qué:** `ales/visor_sensores_esp32.py` (gráfica en vivo fuerza N + roll °, ToF1/ToF2 mm aparte, panel de últimos valores, CSV con hora de la Pi), `ales/simular_esp32.py` (ESP32 falso para probar), `ales/README.md`.
- **Por qué:** ver y registrar los sensores del ESP32 de Ales (HX711, 2× VL53L1X, BNO055) desde la Pi, usando el mismo formato CSV que el firmware ya manda por USB (H/T/I/S/E), sin inventar uno nuevo.
- **Probado:** con el simulador (tasas H 11/s, T 20/s, I 10/s, S 1/s; corruptas detectadas; CSV correcto). Con el ESP32 real el puerto funciona, pero aún manda `HOLA_PI` (descartado como corrupto): **falta cargar en el ESP32 el firmware que manda las líneas H/T/I/S/E por UART4**.
- **Integración:** carpeta propia, no toca nada de Luis. Usa el `.venv` del repo (matplotlib 3.11, pyserial 3.5). Puerto UART4 independiente de UART0 (ADS1256 de Luis) y del USB del ESP32 de motores.

### Visor: tara, grabación por botón y avisos (pedido de Ales)
- **Qué:** botones TARAR (promedio de `force_N` de las H durante 2 s → offset; se muestra fuerza − offset; offset en rojo si tiene >120 s) y GRABAR/DETENER (un CSV nuevo por grabación, nunca sobrescribe; columnas `t_pi_iso,t_pi_unix,offset_N,linea_esp32`; taras como `# TARA offset_N=… hora=…`); avisos rojos "SIN DATOS" (>1 s sin H) y "SIN IMU" (>1 s sin I ok=1).
- **Por qué:** Ales decidió no cambiar el firmware del ESP32: todo el control va en la Pi, que solo lee el puerto.
- **Probado (solo con `simular_esp32.py`, offset simulado 12.3 N):** tara 12.22–12.34 N; avisos aparecen en los cortes simulados; dos grabaciones → dos archivos con su línea de tara; tara sin datos → "TARA FALLO"; botones y ventana armados fuera de pantalla. Con el ESP32 real: pendiente.

### App "GAITSIM · Sensores" (`ales/app_sensores.py`)
- **Qué:** app de escritorio PySide6 + pyqtgraph con tarjetas de Fuerza/IMU/ToF, gráficas en vivo, TARAR, GRABAR/DETENER, avisos, tema claro/oscuro, pantalla completa; reconecta sola si se cae el puerto.
- **Por qué:** Ales pidió un visor más robusto y con GUI tipo GAITSIM, dedicado solo a los sensores.
- **Decisiones de Ales:** (1) app propia en `ales/`, NO dentro de GAITSIM (no se toca el repo de Luis); (2) se corre con el intérprete del venv de GAITSIM (`~/Projects/gaitsim-control/venv/bin/python`), sin instalar ni cambiar nada en él.
- **Integración:** reutiliza la clase `Visor` del visor simple (misma lógica de tara/grabación/CSV). Paleta copiada (solo leída) de `gaitsim-control/src/ui/style.py`. `PantallaSensores` es un QWidget que podría ser pestaña de GAITSIM en el futuro, si se decide.
- **Probado (solo simulador, fuera de pantalla):** tara 12.32 N vs 12.3 simulado; grabación con su línea `# TARA`; avisos SIN DATOS/SIN IMU; huecos sin unir; ambos temas; desconexión del puerto → aviso y reintento sin caerse; ancho mínimo 913 px (cabe en 1280). Con el ESP32 real: pendiente (al abrirla, el ESP32 no estaba mandando datos).

### App de sensores: gráficas más grandes y legibles (pedido de Ales)
- **Problema:** en la pantalla real (1280×800, ≈1280×720 útil) las tarjetas ocupaban casi la mitad de la altura: cada gráfica quedaba en ≈110 px, la leyenda de ToF tapaba datos y los ejes no estaban alineados.
- **Cambio:** tarjetas compactas en columna izquierda (300 px); gráficas a la derecha a toda la altura (≈3× más altas), títulos arriba de cada gráfica (leyenda de ToF en el título), ejes Y alineados, escala Y según lo visible; selector de ventana 10/20/60 s y "Pausar vista" (la grabación sigue); abre maximizada.
- **Probado (simulador, 1280×720 fuera de pantalla):** captura revisada; pausa congela la curva mientras las líneas grabadas siguen subiendo; selector 60 s cambia el eje a 0–60 s.

### Pendiente
- Definir con Ales en qué parte del proyecto y del simulador va a trabajar.
