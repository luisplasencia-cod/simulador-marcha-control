# Checklist para CERRAR el lazo de Fz (2026-12-01, montaje 31 cm)

## Objetivo
Tener en un solo sitio TODO lo que falta para dar el lazo de Fz (eje vertical Y) por "listo para pasar" al siguiente lazo, según la regla de Luis del 2026-11-19 y las 6 condiciones del protocolo del 2026-11-20 §0. Cada ítem dice: estado (hecho / no hecho / parcial) con su evidencia, si necesita hardware y el paso exacto. El protocolo de la sesión, paso a paso: `reportes/2026-12-01_protocolo_cierre_fz_montaje31.md`.

## Metodología
- Barrido de: `CLAUDE.md` (regla fija 2026-11-19, decisión 2026-11-26, entradas 11-18 a 12-01), `INICIO_SESION_SIGUIENTE.md` (§00000 a §5), `reportes/2026-11-20_protocolo_proxima_sesion_rpi.md`, `reportes/2026-11-19_RPi_resumen_sesion.md`, `reportes/2026-11-18_noche_cable_nuevo_home_e_interfaz_vigente.md`, `reportes/2026-11-26_analisis_normalizacion_rmse.md`, `reportes/2026-12-01_ensayo_A_montaje31.md`, `tesis/PLAN_DE_TESIS.md` (pendientes), `interfaz/CLAUDE.md` (bloque ACTIVE PLAN).
- Lectura del código vigente de la interfaz (`interfaz/src/fz/fz_loop.py`, `fz_reader_uart.py`, `src/ui/screens/fz_control_screen.py`, `src/controllers/system_state.py`, `data/tara/`) y del lanzador `herramientas/lanzar_interfaz_control.py`.
- Recalculé, con la herramienta nueva `herramientas/criterio_cierre_fz.py`, las 5 series reales de la interfaz del 2026-11-19 (`interfaz/logs/fz/20261119_*.csv`). **No se movió nada ni se abrió ningún puerto.**

## Resultado

### A. Las 6 condiciones de cierre (protocolo 11-20 §0)

| # | Condición | Estado | Evidencia | ¿HW? | Paso exacto |
|---|---|---|---|---|---|
| 1 | Flujo completo en la interfaz: HOME sin prótesis → montar → trayectoria → 10 pisadas, sin abortos ni cortes USB | **Parcial** (hecho con montaje 37; con montaje 31 NO) | 11-19: HOME 11:08 + 31/31 pisadas, 0 abortos (`logs/interfaz_20261119_110758.log`). Montaje 31: nunca corrido en la interfaz | Sí | Protocolo 12-01, pasos 3–8 |
| 2 | 80 kg a x10 | **Parcial** (montaje 37 sí; montaje 31 no) | serie `20261119_113006` 80 kg x10 talla 170, 10 pisadas | Sí | Escalera 40 → 60 → 80 kg (protocolo, paso 7) |
| 3 | RMSE ≤ 5 %BW y r ≥ 0,986 en pisadas 6–10 | **Parcial**: 1 serie montaje 37 cumple, con poco margen en r | Recalculado hoy: `113006` pisadas 6–10 = 4,25–4,41 %BW, r 0,9874–0,9885 → CUMPLE (r mín 0,9874 vs 0,986). `113607` (talla 174) solo 6 pisadas → INCOMPLETA | Sí | `criterio_cierre_fz.py` sobre las series nuevas |
| 4 | 2 series que cumplan, arranques distintos | **No hecho** | Solo 1 serie de 10 pisadas a 80 kg en toda la historia | Sí | 2.ª serie 80 kg (protocolo, paso 9) |
| 5 | R6: masas conocidas vs NetForce | **No hecho** | Solo 1 masa (2,246 kg: +1,8/+3,2 %, laptop 11-18) y forma cualitativa (3 "M") | Sí | `pruebas/calibracion_pesas.py --masas 0 … 0 --netforce` (protocolo, paso 2) |
| 6 | Parámetros congelados + reporte + commit/push | **No hecho** | Hay cambios sin commit en la interfaz (`src/fz/fz_loop.py`, `data/fz/tabla_k_por_protesis.json`, trayectorias montaje 31, `data/positions/inicio.json`) y en este repo | No (commit/push lo autoriza Luis) | Al terminar, tabla de parámetros en el reporte de cierre (protocolo, paso 11) |

### B. Abiertos técnicos que pueden romper el cierre

| Ítem | Estado | Evidencia | ¿HW? | Paso |
|---|---|---|---|---|
| **Hueco de 82 ms del lazo** (abortó la pisada 2 del 11-18) | **Parcial: tolerado, no eliminado.** Desde 11-19 el detector de saltos escala con Δt real (`fz_loop.py:146-152`) | 11-19: 0 abortos en 31 pisadas, pero siguen huecos de 40–61 ms (T_max por pisada, `criterio_cierre_fz.py`: p.ej. 80 kg p3 = 61 ms). La causa (redibujado) no se quitó | Sí (vigilar) | La herramienta marca "hueco Nms" > 40 ms; si un aborto vuelve a deberse a un hueco, investigar el hilo |
| **Diálogo «Guardar Posición Inicial»** tras pisadas | **Parcial** | Arreglo en commit `f77f785` (11-18 noche), activo el 11-19. Ningún reporte del 11-19 lo menciona y el log del lanzador no registra diálogos → sin evidencia explícita | Sí (mirar) | Luis confirma a ojo, tras la 1.ª serie, que no aparece |
| **Ruido 60 Hz** | **Parcial** | Filtro (mediana 5 + promedio 17) existe SOLO en `control/lazo_fz_tiempo_real.py` (`LectorFzUART`): σ 2,63 → 0,24 N (11-19). **La interfaz NO lo tiene**: `interfaz/src/fz/fz_reader_uart.py:59-65` = solo mediana de 7. Las series de la interfaz del 11-19 corrieron SIN filtro. Hoy el ruido crudo es σ 4,3–5 N (2× el 11-18; Ensayo A 12-01). Origen eléctrico sin diagnosticar | No (código) / Sí (diagnóstico) | **Decisión de Luis** (C.4). El protocolo 11-20 §0.6 dice "filtro 60 Hz" entre lo congelado: hoy eso no es cierto en la interfaz |
| **R6 script** | **Hecho (software)** | `pruebas/calibracion_pesas.py` reescrito hoy para UART (`LectorFzUART`), con `--netforce`; probado SOLO con pty falso: recupera ganancia +2,00 % y offset 5,00 N sintéticos | Sí (para correrlo) | Protocolo paso 2 |
| **Escala x10** | **Hecho (decisión)** | CLAUDE.md 2026-11-20: "la escala VIGENTE es x10" | No | — |
| **Umbral 5 %BW / r 0,986** | **No confirmado por Luis** | CLAUDE.md 11-26 "propuesta … a confirmar por Luis"; `tesis/PLAN_DE_TESIS.md:135` lo lista como pendiente de OK | No | **Decisión de Luis** (C.1). La herramienta acepta `--umbral_bw` y `--r_min` |
| **Tope de compresión `compresion_max_mm` = 60 mm** (`fz_loop.py:78`, no expuesto en la pantalla) | **Riesgo abierto con montaje 31** | Montaje 37, 80 kg: descenso ordenado máx. 26 mm por pisada (recalculado hoy). Montaje 31 es 1,5× más blando en plano y 3,3× en talón (Ensayo A 12-01); en el CSV del Ensayo A (montaje 31) la punta pasa de 4,5 N a 102 N entre 149 y 203 mm de descenso ≈ **54 mm para 100 N**; talón ≈12 mm para 100 N (69→79 mm); plano ≈10 mm para 153 N (61→71 mm). Extrapolación ×1,5 → ≈39 mm (cabría); si domina el talón (×3,3) → ≈86 mm (abortaría). **NO VERIFICADO** | Sí | Medir en 40 kg y extrapolar (montaje 37: bajada 80 kg / 40 kg = 2,35; 80/60 = 1,36). Si la predicción a 80 kg pasa de ≈50 mm: parar y decidir (C.3) |
| **Techo de velocidad 9000 pasos/s (112,5 mm/s)** | **Riesgo abierto con montaje 31** | Montaje 37 a 80 kg: v ordenada máx. 66 mm/s (5306 pasos/s). Pie más blando ⇒ más mm por N ⇒ ≈1,5× → ≈99 mm/s (88 % del techo). **NO VERIFICADO**. 12 000 fue brusco (Luis, 11-18) | Sí | Medir en 40/60 kg (montaje 37: v 80/40 = 1,6; 80/60 = 1,16). Si la predicción pasa de ≈105 mm/s, parar y decidir |
| **`extra` de la búsqueda de contacto con k fijo 26,4** (`fz_control_screen.py:642`) | Bajo impacto | Solo fija el límite de descenso de la APROXIMACIÓN (hueco + 1,5·pico/26,4; 80 kg: +52 mm). La aproximación para al tocar 8 N; no limita la pisada | No | Opcional: usar `params.k_asumido_n_mm`. Archivo de la pantalla, no `fz_loop.py` |
| **Ganancia con montaje 31 (opción A)** | **Hecho en código, NO verificado** | `fz_loop.py`: `k_asumido` 15,3; tabla dinámica ×0,667 = (13,0; 23,0; 31,9; 35,9). Supuesto: la prótesis se endurece con la carga en la misma proporción que con montaje 37. `kp_sugerido` (8 hasta 65 kg, 5 desde 70) sigue siendo el de montaje 37. Si la tabla subestima k real → `ff` baja de más y Kp programado queda alto → riesgo de sobrepaso/oscilación; si la sobreestima → más lento (seguro) | Sí | Ver la oscilación y el sobrepaso en 40 kg antes de subir; recalcular la tabla con las pisadas reales (agente principal) |
| **Tara de las trayectorias montaje 31** | **No hay que hacer nada a mano** | `data/tara/` no tiene ninguna `*_montaje31.json`. El flujo post-HOME (`prepare_trial_start` + `tara_library.save_tara`) busca el contacto y la crea sola al elegir la trayectoria; `fz` además vuelve a buscar el contacto antes de las pisadas (log 11-19: "Tara encontrada: contacto a 10.0 mm…") | Sí (la crea el flujo) | Elegir `Control_apoyo_talla174_montaje31` tras el HOME |
| **Talla** | Decidido 174 (Luis, 11-18) | CLAUDE.md 11-18 "Talla 174, escala ×6" (la escala luego pasó a x10). El 11-19 se usó sobre todo 170; 170 vs 174 casi igual (3,6 vs 3,5 %pico). Ensayo A montaje 31 se hizo con los ángulos de talla 174 | No | Usar `Control_apoyo_talla174_montaje31` (X 0→31,0 cm, ángulo +11,59° → −37,55°, 0,61 s → 6,1 s a x10) |
| **Puertos: 2 ESP32 CP2102 con el mismo serial** | **Abierto (otro agente)** | Ensayo A 12-01: by-id deja de ser único con los dos conectados. Afecta a `herramientas/lanzar_interfaz_control.py:22` (puerto by-id fijo) y a `control/identificacion/subir_a_rafagas.py:5` (alivio de emergencia, también by-id) | Sí | Hasta que se resuelva: **desconectar el ESP32 de Ales durante la sesión** |
| **Cortes USB (EMI) del ESP32 de motores** | Abierto | 7 cortes el 12-01 (con Y en movimiento); 0 tras el cable nuevo de Luis (2 corridas). Con carga, un corte deja el pie apretado (11-18: 505/554 N, alivio a mano) | Sí | Procedimiento de alivio en el protocolo (§ "Si algo falla") |
| **Métrica de la interfaz ≠ criterio** | Aviso | El "RMS" que imprime la interfaz (log 11-19 80 kg p10: 37,6 N, 4,06 %) no es el RMSE del criterio (CSV: 33,4 N, 4,25 %BW): la interfaz lo calcula con el ILC (`registrar_medicion`) | No | Para el veredicto usar SOLO `criterio_cierre_fz.py` sobre los CSV |
| Periodo real del lazo ≈13 ms (no 10) | Limitación declarada (no bloquea, §0) | mediana 13 ms en los CSV | — | Se reporta |
| Desplazamiento de Y ordenado, no medido | Limitación declarada | sin sensor de posición | — | Se reporta |
| k(F) solo en plano / 1 pasada por ángulo | Limitación declarada | Ensayo A 12-01 | — | Se reporta |

### C. Lo que necesita decisión de Luis
1. **Umbral de trabajo**: ¿OK a RMSE ≤ 5 %BW y r ≥ 0,986 en las pisadas 6–10? (propuesta 11-26). Con montaje 37 se cumplió con r 0,9874: poco margen.
2. **Mejora ff 0,7 + adelanto 30 ms**: ya es el defecto de la pantalla (`fz_control_screen.py:631`) pero nunca se probó en la interfaz con hardware (11-19 se corrió antes). La sesión la va a probar de hecho; si empeora, ¿se vuelve a `ff=0` (requiere tocar código)?
3. **`compresion_max_mm` = 60 mm**: si la predicción a 80 kg con montaje 31 pasa de ≈50 mm, ¿subirlo (y a cuánto) o parar? (cambio en `fz_loop.py`, archivo del agente principal).
4. **Filtro de 60 Hz en la interfaz**: (a) congelar SIN filtro (lo que se validó el 11-19) o (b) portarlo a `fz_reader_uart.py` (≈+6–7 ms de retardo; habría que repetir las series). Hoy el ruido crudo está 2× peor.
5. **Masas para R6**: cuáles hay en el laboratorio (propuesta: 0 → todas las disponibles hasta ≥ 20 kg → 0).
6. **Commit/push** al final (los dos repos).

### D. Validación de la herramienta de criterio (datos reales 11-19)
`herramientas/criterio_cierre_fz.py` sobre `interfaz/logs/fz/20261119_11*.csv`:

| Serie | kg (inferido) | Última pisada: RMSE N / %BW / %pico / r | Reportado el 11-19 / 11-26 |
|---|---|---|---|
| 111244 | 40 | 17,2 / 4,40 / 3,73 / 0,9878 | 17,2 N, 3,7 %, r 0,988 |
| 112242 | 60 | 22,5 / 3,82 / 3,24 / 0,9906 | 22,5 N, 3,2 %, r 0,991 |
| 112547 | 75 | 34,3 / 4,67 / 3,96 / 0,9862 | 34,3 N, 4,0 %, r 0,986 |
| 113006 | 80 | 33,4 / 4,25 / 3,61 / 0,9879 | 33,4 N, 3,6 %, r 0,988; 4,26 %BW |
| 113607 | 80 (talla 174) | 32,8 / 4,18 / 3,55 / 0,9890 | 32,8 N, 3,5 %, r 0,989 |

Coinciden con lo reportado. Veredictos: 113006 **CUMPLE** (pisadas 6–10: 4,25–4,41 %BW, r ≥ 0,9874); las demás INCOMPLETAS (≤ 6 pisadas); repetibilidad: 1 de 2 series → NO CUMPLE TODAVÍA.
Diferencia con `analizar_pisadas_interfaz.py`: ese script toma un solo `--peso_kg` para todas las series (mezclando 40 y 80 kg da %BW erróneos) y no emite el veredicto de la ventana 6–10; la herramienta nueva infiere el peso por serie desde `objetivo_N` (pico / (1,178·9,81)), da el veredicto por serie y de repetibilidad, y avisa de pisadas cortas (abortadas), huecos > 40 ms y bajada > 80 % de 60 mm. Las dos siguen sirviendo (la vieja hace las figuras).

## Limitaciones
- Las extrapolaciones de compresión y velocidad a montaje 31 son proporcionales a la razón de k del Ensayo A (1 pasada, carga ≤ 150 N): **NO VERIFICADAS**.
- Que el diálogo «Guardar Posición Inicial» no aparezca se infiere por ausencia de reporte, no por evidencia.
- La herramienta y el script de R6 solo se probaron con datos guardados / pty falso, no con el ESP32 real.
- Los mm del Ensayo A son descenso ORDENADO del eje (no medido), de una pasada.

## Fuentes
`CLAUDE.md`; `INICIO_SESION_SIGUIENTE.md`; `reportes/2026-11-20_protocolo_proxima_sesion_rpi.md` §0; `reportes/2026-11-19_RPi_resumen_sesion.md`; `reportes/2026-11-19_pruebas_3ejes_cargas_y_trayectorias.md`; `reportes/2026-11-18_noche_cable_nuevo_home_e_interfaz_vigente.md`; `reportes/2026-11-26_analisis_normalizacion_rmse.md`; `reportes/2026-12-01_ensayo_A_montaje31.md`; `tesis/PLAN_DE_TESIS.md:135`; `interfaz/src/fz/fz_loop.py:31-80,146-152,236`; `interfaz/src/fz/fz_reader_uart.py:59-65`; `interfaz/src/ui/screens/fz_control_screen.py:87-89,631,642`; `interfaz/src/controllers/system_state.py:884-920`; `logs/interfaz_20261119_110758.log`; `interfaz/logs/fz/20261119_*.csv`; `control/identificacion/resultados/ensayo_A_ang{-37.55_punta_montaje31_20261201_161159,11.59_talon_montaje31_20261201_160739,0_plana_montaje31_20261201_155641}.csv`.
