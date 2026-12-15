# Bug de firmware: RUN bloqueado permanentemente por `continuous_mode` pegado en X/K

## Objetivo
Entender por qué, en la demo del 2026-12-15 (montaje 27 cm, talla 170), el comando
`RUN` del ESP32 de motores empezó a devolver `ERROR` de forma inmediata y
repetible (sin mover ningún eje), incluso después de reconectar el cable USB,
reiniciar la interfaz y rehacer HOME.

## Metodología
- Lectura del log real `~/Projects/gaitsim-control/logs/gaitsim.log` en vivo por
  SSH durante la sesión (sin tocar hardware): se confirmó que `RUN:2` → `ERROR`
  se repitió 5 veces seguidas, siempre con la MISMA posición reportada
  (`GET_POSITION` nunca cambiaba por sí solo, y nunca volvió a `0:0:0`, señal de
  que el ESP32 no se reinició de verdad en ningún momento de la sesión).
- Lectura del parche de firmware actualmente grabado, `control/firmware/control_velocidad_continua_v4.patch`.
- Lectura de `run_calibration()` (HOME) en el firmware original, `Codigo ESP32 MOV/platformIO_control_trayectoria_v1/src/main.cpp`.
- Búsqueda cruzada en los 4 parches (v1-v4) para confirmar que ninguno toca `run_calibration()`.

## Resultado
Causa raíz encontrada con evidencia directa en el código (no es hipótesis):

1. v4 (2026-11-18) agrega la bandera por eje `continuous_mode`, usada para el
   modo de velocidad continua (`SET_VEL`, el lazo cerrado de Fz).
2. El handler de `RUN` (línea ~258 del patch v4) rechaza con `ERROR` si
   `Traj_state != TRAJ_IDLE` **o si `axis_x.continuous_mode` o
   `axis_k.continuous_mode` están en 1** (a propósito se excluye Y, que si
   puede seguir en SET_VEL durante RUN).
3. `continuous_mode` solo se inicializa a 0 en `axis_init()`, que **solo se
   ejecuta una vez, al arrancar el ESP32** (ver patch v4, hunk de
   `axis_init`). Ninguno de los 4 parches toca `run_calibration()` (confirmado
   por grep en los 4 `.patch`), así que **HOME nunca limpia esta bandera**.
4. Si un eje (X o K) queda alguna vez con `continuous_mode = 1` sin que el
   firmware alcance a desarmarlo por el camino normal (la bajada de flanco en
   la ISR que llama a `axis_stop()`) — por ejemplo por un corte de
   comunicación a mitad de una secuencia de `SET_VEL`, o cualquier prueba
   anterior en la sesión que haya mandado velocidad continua a X o K sin
   confirmar que terminó limpio — la bandera queda **pegada en RAM para
   siempre**. Reabrir el puerto serie desde la app (lo que hace la interfaz al
   "reiniciar") no reinicia el chip; solo un apagado/encendido real del ESP32
   limpia la bandera.
5. Consecuencia: `RUN` queda rechazado de forma permanente y 100% repetible,
   sin que HOME, reconectar el USB (solo datos) o reintentar ayuden en nada —
   coincide exactamente con lo observado en la demo de hoy.

## Fix propuesto (NO aplicado ni flasheado — sin RPi/hardware presente en esta sesión)
`control/firmware/control_velocidad_continua_v5.patch`: al INICIO de
`run_calibration()` (HOME), fuerza `continuous_mode = 0` (y desarma el timer
por si acaso) en los 3 ejes, dentro de una sección crítica. Así, sin importar
qué haya pasado antes en la sesión, un HOME siempre deja los 3 ejes en un
estado conocido y `RUN` vuelve a estar disponible.

## Limitaciones
- No se identificó el evento exacto que dejó `continuous_mode` pegado por
  primera vez esta sesión (no hay forma de verlo retroactivamente: el log de
  la app es rotativo y se quedó en 500 líneas, pisando lo más viejo).
- El fix v5 **no se ha compilado, flasheado ni probado en hardware**. Antes de
  grabarlo en el ESP32 real: seguir el protocolo del proyecto — respaldar la
  flash actual con `esptool`, compilar v5 sobre v4, probar SIN carga ni
  prótesis (regresión + `SET_VEL` + HOME + RUN con X/K en el aire), medir
  latencia (`PING`/`GET_POSITION`) antes de confiar en el binario.
- No se descarta que exista otro camino adicional para dejar `continuous_mode`
  pegado que el fix de v5 no cubra (p. ej. si el corte pasa DURANTE
  `run_calibration` mismo) — vigilar si el bug reaparece tras aplicar v5.

## Fuentes
- `control/firmware/control_velocidad_continua_v4.patch` (líneas del handler de `RUN` y de `axis_init`).
- `Codigo ESP32 MOV/platformIO_control_trayectoria_v1/src/main.cpp` (`run_calibration`, líneas 276-283).
- `~/Projects/gaitsim-control/logs/gaitsim.log`, sesión del 2026-12-15 (RPi), leído por SSH.
