# 2026-12-02 (RPi) — Sesión de Luis: intento de cerrar Fz (montaje 31), incidente de la búsqueda de contacto y seguridad de Fz

Operó Luis (≈14:20–15:40, hora de la RPi). **Punto de entrada para la próxima sesión** (enlazado desde `INICIO_SESION_SIGUIENTE.md`).

## Objetivo
Cerrar el lazo vertical (Fz) con el montaje de 31 cm según `reportes/2026-12-01_protocolo_cierre_fz_montaje31.md`, para dejarlo listo para las pruebas de Alessandro (Y en lazo cerrado de Fz; X y sagital en lazo abierto con la trayectoria, porque esos lazos son de otras prácticas).

**Resultado: NO se cerró Fz. No se hizo ninguna pisada.** La sesión se fue en un incidente de seguridad y en arreglarlo.

## Metodología
- `git fetch` en los dos repos: sin cambios remotos. La interfaz estaba en la rama `ales-sensores` (de Ales) → se pasó a `main` (decisión de Luis: lo de Ales queda aparte hasta una prueba conjunta).
- Preflight (`pruebas/etapa2_rpi.sh preflight`, 14:22): ADC 999 paquetes/s, 0 corruptos, Fz en reposo −2.14 N (σ 4.10 N).
- R6 (pesas vs NetForce): **no se hizo** (Luis lo da por probado; sobre el AMTI está el sensor+plataforma de Ales). Queda pendiente como condición del criterio de Fz cerrado.
- HOME desde la interfaz (`herramientas/lanzar_interfaz_control.py`), sin prótesis y con OK explícito de Luis.

## Resultados (cronología, del log `logs/interfaz_*.log` y `dmesg`)
| Hora | Qué pasó | Evidencia |
|---|---|---|
| 14:28:59 | Al abrir el puerto del ESP32 de motores: `cp210x ... status: -71, Unable to enable UART` (2 veces) y reconexión USB; abrió al 3.er intento | dmesg |
| 14:29:18 | **HOME 1 cortado** a los 7 s: `usb3-port1: disabled by hub (EMI?)` (mismo problema de siempre con los servos en marcha) | dmesg, `logs/interfaz_20261202_142851.log` |
| 14:34:48 | HOME 2 completo (`READY:24554:42408:-5000:5578`), sin cortes | `logs/interfaz_20261202_143254.log` |
| 14:37:55–14:39:01 | **INCIDENTE:** búsqueda de contacto (tara) bajó Y **328 mm** (todo el recorrido) a 5 mm/s; Fz nunca pasó 10 N; según Luis **el pie empujó hasta levantar la estructura**. Abortó por «Sin contacto tras 328 mm». Luis subió Y a mano cerrando la interfaz → HOME perdido | mismo log |
| 15:07:14 | HOME 3 completo con la interfaz nueva (`READY:24556:42722:-5000:5573`), sin cortes | `logs/interfaz_20261202_150532.log` |
| 15:11:18 | Prueba de Fz nueva: abortó **sin mover nada** por «7 lecturas idénticas (2830.46 N)» = fondo de escala del ADC | mismo log |
| ≈15:13 | Lectura directa del ADC: **≈ −2740 N** (−2797 a −2574) con la plataforma vacía (a las 14:22 era −2 N) → **salida analógica del AMTI fuera de rango (≈ −4.8 V)** | lectura propia, 1990 muestras/2 s |
| 15:20:23 | `usb1-port2: disabled by hub (EMI?)` en el **teclado** (no en el ESP32 de motores) | dmesg |
| ≈15:27 | Luis conectó NetForce: escala ≈1.7 mV/N configurada, cero del amplificador. ADC directo: **−2.51 N** (p5 −9.8, p95 3.5, σ 4.0), 1000 muestras/s → en rango | lectura propia, 2999 muestras/3 s |
| 15:30:06–15:30:15 | Prueba de Fz **OK**: reposo −4.6…+4.1 N, presión manual **335 N**, vuelta a ≈0 | log |
| 15:30:26–15:31:07 | Búsqueda de contacto: bajó **200 mm** (nuevo tope) sin pasar 10 N → abortó, pie quieto. Luis **no vio la ventana** con Fz/mm durante la bajada; **los valores de Fz de la bajada NO quedaron en el log** | log |
| ≈15:35 | «Preparar ensayo» no se dejaba pulsar → **error de la interfaz** (no refrescaba los controles tras un fallo). Sesión cerrada sin mover más | código |

## Causa del incidente de las 14:37 — NO determinada (hipótesis)
1. **AMTI saturado (más probable):** a las 15:11–15:13 la salida estaba fuera de rango (±2740–2830 N en el ADC). Con la señal pegada al tope, la tara se resta y Fz no cambia al cargar → nunca hay "contacto" y el eje sigue bajando. No hay registro de Fz de las 14:37 para confirmarlo. Qué cambió la configuración del amplificador entre 14:22 y 14:37: **no se sabe** (cero manual, reinicio del amplificador, uso de NetForce por otra persona: sin verificar). Precedente: 2026-11-05 (amplificador en otra configuración).
2. **Pie fuera de la plataforma del AMTI** en X = 20 cm: no descartado.

## Por qué la bajada de las 15:30 no encontró contacto — NO determinado
Con el AMTI ya en rango y la prueba de Fz OK, bajó 200 mm sin pasar 10 N. Posibles: hueco > 200 mm desde la altura del HOME (el 14:37 se bajaron 328 mm), o pie fuera del AMTI. Luis no pudo verlo (ventana tapada). Falta medir el hueco con el pie en X 20 cm tras HOME.

## Cambios de software (interfaz `~/Projects/gaitsim-control`, rama `main`, commits locales `0b89f7a` y `4cba184`, SIN push) — solo probados en simulación
| Cambio | Archivo |
|---|---|
| **Prueba de vida de Fz ANTES de mover cualquier eje** (tara → presionar la plataforma > 20 N → soltar ≈0; si no, error y nada se mueve; 90 s) en «Preparar ensayo» y al inicio de cada serie de la pantalla Fz | `src/controllers/system_state.py` (`_verificar_fz_responde`, `prepare_trial_start`, `find_contact_tara`) |
| **Rechazo de AMTI fuera de rango**: si la tara cruda supera ±300 N, «AMTI FUERA DE RANGO: revisa NetForce…» | `system_state.py` (`FZ_CRUDO_MAX_N`) |
| Tope de la búsqueda de contacto **200 mm** (antes todo el recorrido, 328 mm) | `system_state.py` (`MAX_BUSQUEDA_CONTACTO_MM`) |
| **Ventana de chequeo de Fz** (Fz grande, ✔/✖ ADC con muestras/s, ✔/✖ AMTI responde, mm bajados; rojo «SIN DATOS» si calla >1 s; se trae al frente en cada actualización) | `src/ui/fz_check_dialog.py`; conectada en `connection_screen.py` y `fz_control_screen.py` |
| **Fz y mm bajados en el texto de estado y en el log** cada 0.25 s durante la bajada (antes no se registraban) | `system_state.py` |
| «Preparar ensayo» se reactiva tras un fallo (era el bloqueo de las 15:35) | `connection_screen.py` (`_on_action_failed`) |
| **Reglas de seguridad visibles** (botón «Reglas de seguridad» + aviso rojo fijo junto a HOME); fuente única `src/ui/safety_rules.py`, exportada a `docs/REGLAS_SEGURIDAD.md` | `src/ui/safety_rules*.py`, `docs/REGLAS_SEGURIDAD.md` |
| Botones de cierre visibles en las dos ventanas | `safety_rules_dialog.py`, `fz_check_dialog.py` |
| Lector: `contadores()` para medir la tasa del ADC sin consumir muestras | `src/fz/fz_reader_uart.py` |

Pruebas en simulación (`tests/manual_test_contact_tara.py`, `manual_test_post_home_flow.py`, `manual_test_b6_fz_screen.py`): **TODO OK** tras cada cambio. Nueva ayuda de prueba `con_mano()` en `tests/sim_rig_fz.py`. **Ninguno de estos cambios corrió aún con el simulador**: la interfaz abierta en la RPi al cerrar es la versión de `0b89f7a` (sin los arreglos de `4cba184`).

Herramienta nueva en este repo: `herramientas/visor_fz_uart.py` (Fz CRUDO del ADC en vivo, sin tara, con la tensión en AIN y ⚠ si |F| > 2500 N; cerrarlo antes de usar la interfaz: comparten el puerto).

## Limitaciones
- Causa de ambas bajadas sin contacto: sin determinar (falta registro de Fz en la bajada y observación del pie).
- La configuración del amplificador del AMTI se puede perder sin NetForce; qué la cambió hoy, no se sabe.
- Cortes USB por EMI del ESP32 de motores siguen (1 hoy, en el HOME); el cable nuevo no los evitó.
- La X de las ventanas no las cerraba (reportado por Luis; causa no investigada; ahora hay botón de cierre y Esc).
- Ninguna pisada → nada del criterio de Fz cerrado avanzó.

## Estado físico al cerrar (≈15:40)
Prótesis **montada**, pie en talón (≈ +11.6°), X ≈ 20 cm, Y 200 mm por debajo de la altura de HOME (pie en el aire, sin contacto según Fz). HOME hecho en la interfaz abierta (PID 4519, versión `0b89f7a`), pero **se pierde** al reiniciarla → la próxima sesión empieza con HOME **sin prótesis**. AMTI configurado con NetForce y en cero.

## PRÓXIMA SESIÓN — en orden (cada movimiento con OK de Luis)
1. Comprobar el AMTI **antes de nada**: NetForce conectado (Fz 10 V / ganancia 2000 / zero setpoint 0, cero con plataforma vacía) y `herramientas/visor_fz_uart.py`: ≈0 N en vacío y sube al presionar. Cerrar el visor.
2. Cerrar la interfaz vieja (PID 4519 si sigue) y abrir la nueva (`4cba184`) con el lanzador → ⚠ **HOME sin prótesis**.
3. Montar la prótesis. **Medir con regla el hueco suela→plataforma con el pie en X 20 cm** y confirmar que la suela está **sobre** el AMTI. Si el hueco > 180 mm, decidir con Luis: bajar Y antes de buscar, o subir `MAX_BUSQUEDA_CONTACTO_MM`.
4. «Preparar ensayo» → prueba de Fz → bajada mirando la ventana/estado (Fz y mm en vivo) con la mano en el paro.
5. Seguir el protocolo del 12-01 desde el paso 5 (40 → 60 → 80 kg ×10, 2.ª serie de 80 kg).
6. Decisiones aún abiertas de Luis: umbral 5 %BW / r ≥ 0.986; `compresion_max_mm` 60 → 75; filtro 60 Hz en la interfaz; R6 con masas (pendiente).
7. Investigar por qué la X no cierra las ventanas (labwc/Wayland) y probar en hardware el reactivado de «Preparar ensayo».

## Fuentes
`logs/interfaz_20261202_142851.log`, `logs/interfaz_20261202_143254.log`, `logs/interfaz_20261202_150532.log`, `dmesg` de la RPi (no guardado aparte), `esquemas/amti_ads1256_rpi/CONFIGURACION_ACTUAL.md` (configuración del amplificador), commits `0b89f7a`/`4cba184` de la interfaz.
