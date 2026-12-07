# EMPEZAR AQUÍ — próxima sesión (actualizado 2026-11-18 noche, al cerrar el laboratorio)

Si eres Claude y Luis dijo «continuar»: lee ESTE bloque primero; lo de más abajo (desde «HISTORIA») es de la mañana y queda solo como referencia. **Reglas de Luis: todo se documenta (Objetivo → Metodología → Resultado → Limitaciones → Fuentes), sin suponer ni inventar; horas con `date`; respuestas cortas, un tema por intercambio.**

## 🆕🆕🆕🆕🆕 (2026-12-07, laptop, sin RPi) AL DECIR «CONTINUAR», SEA EN RPi O EN LAPTOP: HACER `git pull` EN LOS **DOS** REPOS, SIEMPRE, SIN QUE LUIS TENGA QUE PEDIRLO POR SEPARADO
Son dos repos de GitHub distintos y un `git pull` en uno NO trae los cambios del otro:
1. `~/simulador-marcha-control` (RPi) / `C:\Control` (laptop) — repo `simulador-marcha-control`.
2. `~/Projects/gaitsim-control` (RPi) / `C:\GAITSIM` (laptop) — repo `GAITSIM`, la interfaz real (la app que corre en pantalla). **No hace falta que Luis diga "abre GAITSIM"**: este paso se hace siempre, solo.

**Resumen de las sesiones de laptop del 2026-12-03 al 12-06 (todo en modo SIMULADO, `tests/dev_interfaz_simulada.py`, SIN hardware real — NADA de esto se validó con el simulador físico todavía):**
- GAITSIM `9c1ca1a`: chequeo de Fz con 3 golpes, gráfico en vivo, reintentar/volver, botón "Buscar tara" con confirmación explícita, botón de extender búsqueda 200 mm, fix del bug que ocultaba "Buscar tara" (ventana de ~7 Hz de `_emisor_fz` se tragaba la transición "prueba_ok").
- GAITSIM `9e5e36b`: **corregido el punto de partida** — el "1 cm atrás/10 mm arriba" NO es una parada al encontrar la tara (`prepare_trial_start` ya no se mueve ahí, se queda en el contacto); es el tramo inicial de la MARCHA (balanceo), que `fz_control_screen.py` agrega siempre justo antes de correr cada pisada.
- GAITSIM `ad61fd8` y `31e5ad0`: en "Control de Fz", fmax/Kp/puerto ADC bloqueados (de solo lectura, se derivan solos); se agregó "el pie está SOBRE la plataforma" al cuadro de confirmación de seguridad.
- Pruebas de regresión (`tests/manual_test_post_home_flow.py`, `tests/manual_test_b6_fz_screen.py`) en TODO OK tras cada cambio — **correrlas de nuevo al llegar a la RPi antes de usar el simulador físico**, por si algo se comporta distinto con hardware real.

**Pendientes SIN resolver (necesitan a Luis, no inventar):**
1. **v máx. en "Control de Fz" sigue editable a mano** — falta que Luis confirme una fórmula a partir de la escala (hoy es un valor fijo sin relación con la escala elegida).
2. **Escalonamiento de carga (40→60→80 kg) no está forzado por software**, solo es una regla escrita en `safety_rules.py` — Luis no ha dicho si "ya se hizo el escalón anterior" debe guardarse solo durante la sesión de la app o persistir entre reinicios.

**Revisión general de seguridad (2026-12-06, pedida por Luis "pensando en futuros practicantes"):** comparado lo escrito en `src/ui/safety_rules.py` contra lo que el código realmente obliga — los 2 pendientes de arriba fueron los huecos encontrados (uno ya corregido, el otro sigue abierto). El resto de las reglas (tope de fuerza ≤1300 N, despegue de Y por contador de pasos aunque el ADC esté muerto, ejes siempre por número, puerto del ESP32 de motores con guard) ya están cerradas por código, no solo por regla escrita.

**🎯 CRITERIO DE CIERRE DEL LAZO VERTICAL (regla fija de Luis, 2026-11-19, sigue vigente): Y en lazo cerrado + X y sagital en lazo abierto, en UNA sola corrida: (1) HOME sin prótesis → trayectoria → varias pisadas seguidas, desde la interfaz; (2) a 80 kg; (3) repetible con error menor a un umbral — ese umbral numérico sigue sin fijar por Luis.** Último intento real (2026-12-02): NO cerrado, 0 pisadas (la búsqueda de contacto bajó 328 mm sin detectar fuerza, AMTI saturado). **Esto se cierra únicamente con la RPi** — nada de lo hecho en la laptop reemplaza la validación física. Orden al volver: (1) `git pull` en los dos repos; (2) correr las 2 pruebas de regresión de arriba; (3) confirmar AMTI sin saturar con NetForce; (4) HOME sin prótesis; (5) medir el hueco con el pie puesto; (6) intentar la corrida de 80 kg con varias pisadas seguidas.

## 🆕🆕🆕 (2026-12-02, RPi, cierre ≈15:40) EMPEZAR POR: `reportes/2026-12-02_sesion_rpi_seguridad_fz.md` — Fz NO cerrado (0 pisadas). Incidente: la búsqueda de contacto bajó 328 mm sin detectar Fz (AMTI saturado, probable) y levantó la estructura. Ya hay prueba de vida de Fz, ventana de chequeo, tope 200 mm y reglas de seguridad (interfaz `main` `4cba184`, solo simulación). Pasos: comprobar AMTI con NetForce + `herramientas/visor_fz_uart.py` → HOME sin prótesis → medir hueco en X 20 cm → preparar → protocolo 12-01 desde el paso 5. Manda sobre lo de abajo.

## 🆕🆕 (2026-12-01, RPi, cierre) EMPEZAR POR: `reportes/2026-12-01_cierre_sesion_rpi.md` (decisiones pendientes + pasos en orden para cerrar Fz con montaje 31). Manda sobre lo de abajo.

## 🆕 00000. (2026-12-01, laptop) MONTAJE CAMBIA 37→31 cm — HACER ESTO ANTES DE CUALQUIER OTRA COSA, MANDA SOBRE TODO LO DE ABAJO
> **(2026-12-01, RPi) Pasos 1–3 HECHOS:** pull, CSV copiados, Ensayo A montaje 31 completo (talón 8.1 / plano 15.3 / punta 1.9 N/mm). Falta el paso 4. Reporte: `reportes/2026-12-01_ensayo_A_montaje31.md`.
> **(2026-12-01, RPi, tarde) Paso 4 HECHO (opción A, decisión de Luis):** interfaz `k_asumido`=15.3 y `K_DIN_TABLA_K`×0.667 (supuesto). Para cerrar Fz con montaje 31 seguir **`reportes/2026-12-01_protocolo_cierre_fz_montaje31.md`** (checklist: `reportes/2026-12-01_checklist_cierre_fz.md`; simulación: `reportes/2026-12-01_simulacion_lazo_fz_montaje31.md`). **Puertos:** hay 2 ESP32 CP2102 con el mismo serial (motores + Ales) → by-id es AMBIGUO; usar `herramientas/identificar_esp32.py` (motores = by-path `usb-0:1`, conector azul; Ales = `usb-0:2`, negro). La interfaz ya no abre el puerto de Ales. Sensores de Ales: `herramientas/registrar_sensores_ales.py` (su IMU BNO055 no responde).
Luis va a modificar el residual limb; la distancia de montaje pasa de 37 a **31 cm**. Ver decisión completa en `CLAUDE.md` (buscar "montaje31"). Al llegar a la RPi, en este orden:
1. `git pull` (trae `control/trayectorias_montaje31/{apoyo,balanceo}/Control_*_talla<165|170|174|180>_montaje31.csv`, generadas en la laptop con el mismo generador de siempre — ARTICULOQ2, sin tocar ese repo).
2. **Copiar esos 8 CSV a `~/Projects/gaitsim-control/data/trajectories/`** (donde la interfaz los lee siempre) — esto lo hace la propia RPi cuando Luis diga «iniciar», no antes.
3. Con el residual limb ya montado a 31 cm: **repetir el Ensayo A (rigidez k por ángulo)** para ver cómo cambiaron los parámetros frente a montaje37 (talón 26.4, plana 23.0, punta 2.4 N/mm) — esto es la preparación previa.
4. Solo DESPUÉS de tener el Ensayo A con montaje31: seguir con la mejora correspondiente (actualizar `tabla_k_por_protesis.json` / ganancia programada con los nuevos k, y recién ahí continuar con lo demás pendiente de abajo — Fy/CoP, etc.).

## ⭐ 0000. AL DECIR «CONTINUAR»: `git pull` y seguir **`reportes/2026-11-20_protocolo_proxima_sesion_rpi.md`** (estado validado vs no validado, pendientes para pasar a Fy, pasos con comandos, frase exacta). Manda sobre §000, §00 y §0.2 donde choquen.

## 🟢 000. ESTADO AL CERRAR LA SESIÓN RPi DEL 2026-11-19 (11:55) — MANDA SOBRE LO DE ABAJO
- **Leer primero `reportes/2026-11-19_RPi_resumen_sesion.md`** (resultados, figuras, incidentes y pendientes en orden).
- Hecho: Kp 5/3/5, ganancia programada k(F), 3 ejes desde la interfaz 40–80 kg (ILC aprende, 80 kg 3.6 %), anticipación + adelanto ILC (solo Y 80 kg: **1.2 %, r 0.999**), diagrama alineado con el lazo real.
- Interfaz (`./interfaz` = `~/Projects/gaitsim-control` main): GitHub GAITSIM main `0110a13` con todas las mejoras (pusheado). Exporta sola la gráfica en vivo por pisada (`logs/fz/*_grafica.png`).
- **Siguiente:** HOME sin prótesis → 3 ejes desde la interfaz con las mejoras (ya activas por defecto): 40 → 60 → 80 kg, 5–10 pisadas; analizar con `herramientas/analizar_pisadas_interfaz.py`.
- Estado físico al cerrar: prótesis montada, pie plano 0° (acomodado a mano por Luis), HOME perdido/no verificado, interfaz cerrada.

## 🔴 00. ACTUALIZACIÓN 2026-11-19 (laptop, sin RPi) — MANDA SOBRE § 0.2 DONDE CHOQUEN
**Al decir «continuar» en la RPi: `git pull` y seguir `reportes/2026-11-19_protocolo_proxima_sesion_rpi.md` paso a paso.** Resumen del orden:
1. Paso 1: preflight, identificar los 2 ESP32, PING (sin mover).
2. Paso 1b: **ruido de 60 Hz** — `pruebas/ruido_60hz_filtro.py` (filtro nuevo, sin mover motores) + diagnóstico eléctrico (tomas/regletas/tierra) con Luis.
3. Paso 2: **prueba Kp 5 → Kp 3 → Kp 5** a 70 kg x10, 10 pisadas, con `--sin_filtro_60hz`, + 1 corrida Kp 5 con filtro. Decisión con `control/telemetria/espectro_corrida.py`: **frecuencia del pico igual → resonancia mecánica; cambia → la crea el lazo.** Va ANTES del HOME porque el script reinicia el ESP32 de motores y borra el HOME (por eso § 0.2 paso 2 se pasa a después).
4. Paso 3: HOME SIN prótesis → flujo de 3 ejes en la interfaz (§ 0.2 pasos 2–5 siguen valiendo desde aquí, incluido arreglar el hueco de 82 ms).
5. Paso 4: copiar TODOS los CSV de telemetría a `reportes/datos/` (están en `.gitignore`; sin ellos la laptop no puede analizar).

**Regla nueva de Luis (2026-11-19, en CLAUDE.md):** no se toca Fy/CoP hasta que el lazo de Fz esté listo para pasar (Y cerrado + X/K con trayectoria en la interfaz, varias pisadas, 80 kg, repetible con error < __ %BW).

**Cambios de código del 2026-11-19 (laptop, solo probados en simulación/datos sintéticos):**
- `control/lazo_fz_tiempo_real.py`: por defecto `--fuente_fz uart --puerto_fz /dev/ttyAMA0` (antes `spi`, cableado que ya no existe); filtro de 60 Hz en `LectorFzUART` (activo por defecto, `--sin_filtro_60hz` lo apaga); el `.meta.txt` ahora registra `fuente_fz` y `filtro_60hz`.
- Nuevos: `control/telemetria/espectro_corrida.py`, `pruebas/ruido_60hz_filtro.py`, `control/filtro_fz/notch_fz.py` (NO conectado), análisis en `control/simulacion/`.
- **Reporte consolidado del día: `reportes/2026-11-19_reporte_dia.md`** (leerlo primero). Pendiente de diagrama: agregar el estimador de k al diagrama de bloques SOLO cuando esté integrado y validado.
- Reportes del día: `reportes/2026-11-19_*.md` (simulación de resonancia, notch, protocolo, causa raíz, estimador de k).
- Causa raíz probable de la oscilación (solo simulación): modo de ~7 Hz dentro del lazo + rigidez alta a carga alta; **interpretar la prueba Kp 3 vs 5 con la tabla corregida del protocolo (5d)**. El CSV ahora trae `t_real`; los CSV viejos tienen tiempo nominal (frecuencias ≈1.35× altas).
- **Reglas fijas nuevas (CLAUDE.md):** verificar que un archivo es el vigente ANTES de modificarlo; lo superado se elimina (se borró `control/diagramas/implementacion/` y el esquema del 2-nov). Vigentes: esquema eléctrico `esquemas/amti_ads1256_rpi/salida/esquema_protecciones_ads1256.png`; bloques `control/diagramas/salida/`.

## 0. DÓNDE TRABAJAR (no confundirse de proyecto)
- **Abrir Claude SIEMPRE en `~/simulador-marcha-control`.** La interfaz vigente se alcanza sin salir de aquí: `./interfaz` → enlace a `~/Projects/gaitsim-control` (rama `main`, repo GitHub `GAITSIM`). Ahí está integrado el lazo de Fz (pantalla «Control de Fz», tara automática, flujo post-HOME, pisadas con 3 ejes). Su estado detallado: `interfaz/CLAUDE.md`.
- **NO ENTRAR:** `~/Projects/gaitsim-control-fz_OBSOLETA_NO_USAR` (copia de la mañana, superada), `~/Projects/gaitsim-control-*backup*`, y las partes de la etapa 2 que no tocan el lazo (matriz de variabilidad, «Ir a Posición Inicial» manual, firmware viejo en `interfaz/firmware/`).
- Datos de las pisadas de la interfaz: `interfaz/logs/fz/*.csv` (NO van a GitHub) → **copiarlos** a `reportes/datos/<fecha>_.../` con un LEEME y graficarlos con `herramientas/graficar_pisadas_interfaz.py` (figura en `reportes/figuras/`, enlazada desde el reporte).

## 0.1 Estado al cerrar (2026-11-18, 18:00)
- **Desconectados por Luis al cerrar:** cable USB RPi↔ESP32 de motores (cable NUEVO desde 17:35) y el ESP32 del ADC. Reconectar ambos al llegar.
- **HOME perdido** (el ESP32 se reinicia al reconectar). Prótesis **montada** (pie en el punto de partida de talla170, ≈10 mm sobre la tara) → **para hacer HOME, Luis DEBE retirarla antes.**
- Último resultado: pisadas 3 ejes (X y ángulo lazo abierto, Y lazo cerrado de Fz; 75 kg, x10, Kp 5) muy repetibles (RMS ≈ 220 N, 25 %) pero sin aprendizaje: la pisada 2 se abortó por un **hueco de 82 ms en el lazo** (detector de saltos), no por el cable. Reporte con figura: `reportes/2026-11-18_noche_cable_nuevo_home_e_interfaz_vigente.md`.

## 0.2 Qué hacer al llegar, EN ORDEN (cada paso con el OK de Luis)
1. Reconectar el ESP32 de motores (USB) y el del ADC; comprobar sin mover: `ls /dev/serial/by-id/`, `dmesg | tail`, ADC por `/dev/ttyAMA0` (≈1000 paquetes/s).
2. Luis retira la prótesis → abrir la interfaz con el lanzador (sección 6): conecta y hace HOME solo. **El lanzador pulsa HOME automáticamente: no abrirlo con la prótesis puesta.**
3. Tras el HOME la interfaz muestra «Prótesis montada» → lista de trayectorias (elegir `Control_apoyo_talla170_montaje37`) → confirmación → tara automática. Luis lo opera en la pantalla táctil.
4. **Antes de más pisadas, arreglar (sin hardware) el hueco del lazo:** que el hilo del lazo no se retrase por el redibujado, o que el detector de saltos use |ΔF|/Δt; probar en simulación (`interfaz/tests/manual_test_b5_*`, `..._b6_*`).
5. Correr 5 pisadas (`fz Control_apoyo_talla170_montaje37 75 10 5`) y ver si el ILC baja el 25 %. Guardar CSV + figura + reporte.
6. Comprobar en hardware que ya no sale el diálogo «Guardar Posición Inicial» tras las pisadas (arreglado hoy, solo probado offscreen).
- Abierto: meseta de Fz a 4.5–6 s (¿rigidez en punta, k = 2.4 N/mm?), delta ILC ≈ 89 N casi constante, 60 Hz en Fz, R6 (pesas vs NetForce), oscilación ~7 Hz a carga alta (prueba Kp 3 vs 5), guardar automáticamente la imagen de las gráficas de la interfaz.
- **Errores que no se repiten (reglas):** el id de trayectoria es el nombre COMPLETO del CSV sin `.csv`; no abrir la copia obsoleta; no abrir `/dev/ttyUSB0` desde otro script con la interfaz abierta; leer el reporte más reciente y `git log` de ambos repos antes de abrir/configurar nada.

---
# HISTORIA (mañana del 2026-11-18; solo referencia)

## 1. Dónde quedó el rig (verificar a ojo antes de mover nada)
- **Prótesis acoplada**, pie **plano ≈ 0°** (por pasos de K, no medido), **X y K quietos**. Eje **Y de vuelta en su posición inicial** (contador relativo 0 tras cada corrida; el contador absoluto del firmware no es posición física). La planta del pie está a ≈ 57 mm del contacto (Luis midió «7 cm del suelo»).
- **ESP32 de motores:** firmware **v4** grabado (`SET_VEL` de Y permitido durante `RUN`); abrir su puerto lo reinicia y pierde el HOME (hoy no hay HOME: no hace falta para el lazo en una posición). Puerto `/dev/ttyUSB0` (único USB-serie visible).
- **ADC:** ESP32 de lectura (ADS1256 diferencial) → UART2 → `/dev/ttyAMA0` (NO `/dev/serial0`). Ese ESP32 está **alimentado por el USB de la laptop de Luis**: la laptop no debe suspenderse y nada debe abrir su COM8 (`C:\PB2\display\server.py` lo toma solo).
- **NetForce:** Luis lo usa como referencia visual (ponerlo en cero antes de cada corrida). Solo se lee **Fz** del AMTI por el ADC.
- **Reglas de seguridad:** **NUNCA `HOME` con la prótesis puesta** (Luis la retira, hace HOME, la vuelve a montar con la app abierta); ejes siempre como ENTERO (0=X, 1=Y, 2=K); `+` = subir en Y; Fz `+` = carga; un solo dueño del puerto del ESP32 de motores; matar procesos por PID, nunca `pkill -f`; antes de flashear respaldar la flash; `python -u` si se vigila la salida; avisar a Luis ANTES de cada corrida con carga (NetForce en cero, paro a mano) y esperar su OK.

## 2. Qué está hecho y validado en hardware (2026-11-18)
UART del ADC (R0–R5), Ensayo B (retardo ≈ 15–23 ms, tau ≈ 3–14 ms), lazo cerrado de Fz en Y con contacto, repetible, ILC converge (8 pisadas: 8.4 → 3.2 N a 60 N), tope de fuerza verificado, firmware v4, **escalera de carga 10/20/30/40 kg completa** (error final 3–4 % del pico; velocidad de Y hasta 57 mm/s; picos dentro de ±2 %), 50 kg abortó por el detector de saltos (corregido). Detalle: `reportes/2026-11-18_*.md`, `HISTORIAL.md` § 2026-11-18, figuras en `reportes/figuras/` y `reportes/escalera/20261118_124639/`.

> ⚠️ **CÓMO SE TRABAJA HOY (léase primero, 2026-11-18 noche):**
> - **Dos repos, dos sesiones de Claude.** Este repo (`~/simulador-marcha-control`) = scripts de control, pruebas, firmware y REPORTES. La interfaz del simulador = `~/Projects/gaitsim-control` (rama `main`): es la app de la etapa 2, pero **en ella se integró el lazo de Fz de este proyecto** (pantalla «Control de Fz», tara automática, flujo post-HOME, 1.ª pisada 3 ejes 17:21). La sesión de la tarde del 2026-11-18 corrió DESDE ese directorio (transcripción en `~/.claude/projects/-home-simgaitlibra-Projects-gaitsim-control/`); su estado detallado está en el `CLAUDE.md` de ese repo.
> - **La copia `~/Projects/gaitsim-control-fz` (rama `integracion-fz`) está OBSOLETA: no abrirla.** (17:41 la abrí por error y mandé HOME desde ella.)
> - **Para abrir y OPERAR la interfaz desde Claude:** `herramientas/lanzar_interfaz_control.py` (de este repo; ver la sección 6). Abre la interfaz vigente a pantalla completa, conecta, **pulsa HOME solo** (¡nunca con prótesis!) y luego obedece comandos escritos en `logs/interfaz_cmd.txt`: `preparar <trayectoria>`, `fz <trayectoria> <kg> <escala> <pisadas>`, `detener`, `estado`. Log en `logs/interfaz_<fecha>.log`. El ESP32 se reinicia al abrir el puerto: con la interfaz abierta NO correr scripts que abran `/dev/ttyUSB0`.
> - **Antes de abrir/configurar algo:** mirar `git log` de AMBOS repos y el reporte más reciente por hora; el documento de inicio puede estar atrasado respecto de lo hecho después.

## 3. Decisiones de Luis vigentes
Varias pisadas seguidas tras un solo HOME, reutilizando el flujo de la app de la etapa 2 (punto inicial, regreso y repetición); talla **174**; escala **×6**; peso objetivo **80 kg** subiendo de a poco (10→20→…→90); visible en vivo en la pantalla del RPi y todo en el reporte; techo de velocidad de Y **9000 pasos/s** (12 000 fue brusco); autorizado modificar firmware de motores si se documenta; **la escala de tiempo para 80–90 kg la decide Luis** (cálculo: ×12 para 80 kg, ×14 para 90 kg, ver `reportes/2026-11-18_escalera_10_a_50kg_y_escala.md`).

## 4. Qué sigue, EN ORDEN (cada paso con el OK de Luis)
0. **✅ ACTUALIZADO (ver `reportes/2026-11-18_escalera_50_a_90kg_x10_y_abortos.md`): la escalera de carga YA ESTÁ COMPLETA, 10 a 90 kg** (10–40 kg a ×6; 50–90 kg a ×10, Kp 8 hasta 60 kg, Kp 5 desde 70 kg). Error final 3–4 % del pico en todos los escalones. Los pasos 2 y 3 de abajo (retomar desde 50 kg, analizar rigidez/velocidad) ya NO aplican tal como estaban escritos por la mañana — lo que sigue pendiente de esa tanda es la oscilación del punto 5.
1. **Preflight (sin mover):** `pruebas/etapa2_rpi.sh preflight` → debe decir «LISTO».
2. **Reconectar hardware** (USB del ESP32 de motores y del ESP32 del ADC, desconectados al cerrar) y **HOME sin la prótesis puesta** (se perdió al aliviar la carga en los dos cortes USB de la escalera de 80 kg).
3. **Arreglar el hueco de 82 ms en el lazo de 3 ejes** (el que abortó la pisada 2 en la prueba de 75 kg×10 con los 3 ejes) antes de correr más pisadas con X/ángulo activos.
4. **Decidir con Luis si se investiga la oscilación de 6–8 Hz** (punto 5) antes de seguir con más pisadas de 3 ejes o más escalones de carga — Luis exige que el lazo no oscile con ningún material, así que probablemente bloquea avanzar a comparar prótesis.
5. **Integración con la interfaz de la etapa 2** (`~/Projects/gaitsim-control-fz`, rama `integracion-fz`, también subida a GitHub): hecho B1–B3 (`SET_VEL` en la app, latencia 3.9 ms, `src/fz/` con el lazo, probado en simulación). Falta B4 (enviar la trayectoria con **columna Y constante**), B5 (máquina de estados del flujo con lazo), B6 (pantalla «Control de Fz» con peso en kg y gráficas en vivo), luego Fase C (Ensayo A a −10/−20/−30°, pesas vs NetForce) y Fase D (sesión con HOME **sin pie**, trayectoria X/K con Y en lazo cerrado). Ver `PLAN_INTEGRACION_LAZO_Y.md`.

## 5. Abierto / sin explicar (no ocultar)
- **🔴 Oscilación de 6–8 Hz que CRECE con la carga y con las pisadas** (escalera 50–90 kg x10: 60 kg 7.9→15 N rms en 10 pisadas; 90 kg hasta 31 N rms ≈3 % del pico): no es falta de filtro (el Hanning del ILC ya existe). Hipótesis: resonancia estructural/actuador excitada por el propio lazo. Prueba propuesta, sin hacer: misma carga con Kp 3 vs Kp 5 — si la amplitud a ~7 Hz no cambia, confirma resonancia (remedio: filtro de muesca o perfil de velocidad más suave). Luis exige que no oscile con ningún material (residual limb más blando/rígido, silicona 30) — **probable bloqueo antes de comparar prótesis**. Ver `reportes/2026-11-18_escalera_50_a_90kg_x10_y_abortos.md`.
- **Dos cortes de USB por EMI durante la escalera cargada** (`disabled by hub`, pie a 505 N y 554 N; el auto-retorno falló ambas veces, se alivió a mano): cable ya revisado por Luis, no repitió después de la 2.ª vez, causa no demostrada.
- **60 Hz** en Fz (σ 2.6 N, 2.4 N rms a 60 Hz; no lo causan los drivers quietos): origen sin determinar; prueba barata pendiente: laptop a batería.
- **Calibración en N contra NetForce:** solo validada la forma (3 «M»); falta leer magnitudes y pesas conocidas.
- **Anomalía del 10 kg (pisada 1):** Fz plana ≈ 370 ms al cargar; no se repitió en 9 pisadas; causa sin determinar.
- **Velocidad alta sin rampa:** 12 000 pasos/s fue brusco (Luis); el firmware no tiene rampa de aceleración (se podría suavizar desde el RPi); no se midió si el servo sigue el salto.
- **Contador de Y arranca en 4500 (no 0) tras abrir el puerto:** causa sin investigar (usar siempre `pos_y_rel()`).
- **«7 cm del suelo»:** no se sabe si es el suelo del laboratorio o la superficie del plato.
- Firmware v3 recompilado da SHA distinto al grabado (mismo tamaño): reproducibilidad exacta sin demostrar.
- Sin respuesta: Dante Elías y la asesora; AD7606 (módulo Reland) pedido/decidido pero sin esquema ni lector.

## 6. Comandos útiles
- Estado/arranque: `pruebas/etapa2_rpi.sh preflight`; ADC en vivo y resultados: `pruebas/etapa2_rpi.sh r2|r3|r5`.
- Lazo manual: `control/lazo_fz_tiempo_real.py --peso_sujeto_n <N> --fmax_n <1.25×pico> --hueco_mm 45 --extra_mm 60 --hueco_remedido --angulo_deg 0 --n_ciclos 6 --v_max <pasos/s> [--duracion_apoyo_s 0.615×escala] --fuente_fz uart --puerto_fz /dev/ttyAMA0 --ejecutar` (sin `--ejecutar` solo imprime el plan).
- Graficar una corrida: `control/telemetria/graficar_corrida.py <csv> --titulo "…" --salida x.png --mostrar`.
- Firmware: binarios en `control/firmware/binarios/` (v3, v4, original); respaldos en `control/firmware/respaldos_flash/`; restaurar con `esptool` (ver `control/firmware/README.md`).
- Interfaz VIGENTE operada por Claude: `cd ~/Projects/gaitsim-control && XDG_RUNTIME_DIR=/run/user/$(id -u) WAYLAND_DISPLAY=wayland-0 nohup venv/bin/python -u ~/simulador-marcha-control/herramientas/lanzar_interfaz_control.py > ~/simulador-marcha-control/logs/interfaz_$(date +%Y%m%d_%H%M%S).log 2>&1 &` → comandos: `echo 'estado' > ~/simulador-marcha-control/logs/interfaz_cmd.txt`. Cerrar: `kill <PID>`. Manual (Luis): `cd ~/Projects/gaitsim-control && ./venv/bin/python main.py`. ~~Copia `gaitsim-control-fz`~~: OBSOLETA.
