# 2026-12-01 — Simulación del lazo de Fz con el montaje 31 cm (rigidez que cambia con el ángulo)

**SOLO SIMULACIÓN.** No se abrió ningún puerto ni se movió nada. No se tocó código de producción de la interfaz.

## Objetivo
Antes de probar en el simulador la interfaz ya ajustada al montaje 31 (opción A: `k_asumido_n_mm` = 15.3, tabla dinámica de 37 × 0.667), estimar:
1. qué velocidad de Y exige la referencia a 40/60/80 kg con escala x10 y si cabe en 9000 pasos/s;
2. cuánto descenso ordenado desde el contacto se acumula en una pisada y si llega al tope `compresion_max_mm` = 60 mm;
3. el error esperado (RMSE en %BW y r, pisadas 1–10 con ILC) con los parámetros vigentes frente a dejar los de montaje 37;
4. si hay riesgo de oscilación con la nueva relación k_real/k_asumido.

## Metodología
**Scripts:** `control/simulacion/sim_lazo_fz_montaje31.py` (simulación) y `control/simulacion/figuras_sim_montaje31.py` (figuras). Salidas numéricas: `control/simulacion/salida_montaje31/` (`resumen.json`, `consola.txt`, `consola_extra.txt`, `.npz`). Se reproduce con `interfaz/venv/bin/python control/simulacion/sim_lazo_fz_montaje31.py` (≈20 s) y luego el script de figuras.

**El lazo** es una copia de `FzLoop.pisada()` (`interfaz/src/fz/fz_loop.py`, leído hoy) corrida con tiempo simulado: P con Kp programado (`Kp·min(1, k_asumido/Ktabla(F))`), anticipación `ff = 0.7` con `Ktabla(r+δ)`, saturación ±`v_max`, compresión = suma de lo ordenado (igual que el código), referencia Gutenberg que avanza con el tiempo y el ILC **importado sin cambios** de la interfaz (`ControlFzILC`, γ 0.5, filtro Q, adelanto 30 ms → 1 muestra). Parámetros como en `fz_control_screen.py`: Kp 8 hasta 65 kg y 5 desde ahí (`kp_sugerido`), `v_max` 9000, escala x10 (apoyo 0.61 s × 10 = 6.1 s, trayectoria `Control_apoyo_talla174_montaje31.csv`). Periodo del lazo **13 ms** (mediana medida en los logs de la interfaz del 2026-11-19). Servo: retardo total comando→Fz **19 ms** (Ensayo B: 15–23 ms), repartido 12 ms de actuación + 7 ms de medición; primer orden **τ = 10 ms** (Ensayo B: 3–14 ms); ruido de Fz filtrado σ = 2 N (supuesto). Se compararon dos juegos de parámetros:
- **Vigente (opción A):** k_asumido 15.3, tabla (13.0, 22.9, 31.9, 35.9) N/mm.
- **Montaje 37:** k_asumido 26.4, tabla (19.5, 34.5, 48.0, 54.0) N/mm.

**Dos modelos de la prótesis (planta):**
- **Modelo A, el pedido:** curvas fuerza–penetración del Ensayo A (bajada «fino»; δ = 0 en 8 N, que es el umbral de contacto del lazo), mezcladas linealmente según el ángulo de la trayectoria (talón +11.6° ↔ plano 0° ↔ punta −37.5°). Por encima de la fuerza medida (100–153 N), la rigidez sigue la forma de la tabla dinámica de 37, partiendo de la pendiente final medida, con un barrido ×0.7/×1.0/×1.3.
- **Modelo B, calibrado:** con las 2 últimas pisadas de las 5 series reales de montaje 37 (40, 60, 75, 80 y 80 kg, interfaz, 2026-11-19), por cada 2 % del apoyo se ajusta descenso = g(apoyo) + a(apoyo)·∫dF/Ktabla37(F) (residuo mediano 0.37 mm, máx. 1.26 mm). g recoge lo que no depende de la carga (geometría de la rodadura y otros efectos); a recoge la complianza. Para montaje 31, a se multiplica por k37/k31 del Ensayo A según el ángulo (talón ×3.26, plano ×1.50, punta ×1.26, interpolado linealmente) y se barre la rigidez ×0.7/×1.0/×1.3. El ×1.50 del plano equivale exactamente al ×0.667 de la interfaz.

**Validación contra hardware:** se simuló montaje 37 con los parámetros de las pisadas reales del 2026-11-19 (sin ff, sin adelanto) y se comparó con esas pisadas.

| 37, real vs simulado | RMSE %BW pisada 1 → última | r última | descenso máx. [mm] | Fz máx. 80 kg [N] |
|---|---|---|---|---|
| 40 kg real | 7.83 → 4.40 | 0.988 | 11.2 | — |
| 40 kg **modelo B** | 8.56 → 4.63 | 0.986 | 11.9 | — |
| 40 kg modelo A | 16.5 → 6.34 | 0.981 | **64.1** | — |
| 80 kg real | 10.31 → 4.18 | 0.989 | 26.0 | 890–919 |
| 80 kg **modelo B** | 10.64 → 5.07 | 0.984 | 26.9 | 888–917 |
| 80 kg modelo A | 21.9 → 7.86 | 0.969 | **94.2** | — |

**El modelo A queda descartado:** sobreestima ×3.6 el descenso real y duplica el error (fig. 1A). La razón probable es que el Ensayo A estático en punta (muy blando a baja carga) y sin geometría no representa la rodadura con carga. **Todas las respuestas usan el modelo B.** El modelo B sobreestima el RMSE real en 0.2–0.9 %BW.

## Resultado (modelo B; valor central = rigidez supuesta; rango = ×1.3 … ×0.7)

### 1. Velocidad de Y que exige la referencia (x10)
| carga | pico de la demanda | p95 | tiempo del apoyo sobre 112 mm/s |
|---|---|---|---|
| 40 kg | 158 mm/s (121–227) = 12 600 pasos/s | 48 mm/s | 2 % (0–3 % del apoyo) |
| 60 kg | 239 mm/s (183–343) = 19 100 pasos/s | 59 mm/s | 3 % |
| 80 kg | 317 mm/s (243–454) = 25 300 pasos/s | 71 mm/s | 3 % (hasta 4.4 % con ×0.7) |
Montaje 37 en el mismo cálculo: 46/70/94 mm/s, siempre por debajo del techo.

**No cabe en 9000 pasos/s, pero solo en el primer 0–3 % del apoyo** (la carga inicial sobre un talón ≈3× más blando). El resto del apoyo pide menos de 80 mm/s. En lazo cerrado, Y queda saturado ≈26–29 ciclos por pisada (≈0.35 s) a 60–80 kg; a 40 kg casi nunca. Subir a 12 000 pasos/s (fue brusco) o pasar a x14 solo baja el RMSE de 80 kg de 7.6 a 6.1–5.3 %BW (tabla de sensibilidad en `consola_extra.txt`).

### 2. Descenso ordenado desde el contacto (tope 60 mm)
| carga | seguimiento perfecto: máx. (rango) | lazo simulado, máx. en 10 pisadas (rango) | dónde |
|---|---|---|---|
| 40 kg | 29.5 mm (22–44) | 34 mm (26–50) | 5–13 % del apoyo |
| 60 kg | 39.4 mm (30–59) | 46 mm (35–69) | 5–13 % |
| 80 kg | 47.1 mm (36–72) | **54 mm (41–81)** | 7–13 % |
Cota superior sin la parte geométrica (g = 0): 80 kg ≈ 60 mm (seguimiento perfecto) y 67 mm (lazo).

- **Con montaje 31 el máximo ya NO está al final del apoyo (punta) sino al cargar (7–13 %), sobre el talón blando.** Hacia la punta el descenso baja: 80 kg ≈ 35 mm a 85 %. Con montaje 37 el máximo era 26 mm a ≈88 %.
- Con la rigidez supuesta, a 80 kg quedan 54 mm frente al tope de 60: **10 % de margen**. Si la prótesis es 30 % más blanda de lo supuesto, el tope se alcanza a 60 kg (69 mm) y a 80 kg (81 mm): la pisada abortaría.

### 3. Error esperado con ILC (RMSE sobre toda la curva)
| carga | **vigente** p1 → p10 [%BW] | r p10 | **parámetros 37** p1 → p10 [%BW] | r p10 | montaje 37 con parámetros vigentes (referencia) |
|---|---|---|---|---|---|
| 40 kg | 11.4 → **5.3** (4.8–6.6) | 0.985 | 14.3 → 6.8 | 0.976 | 3.3 |
| 60 kg | 10.1 → **6.2** (4.9–8.7) | 0.980 | 13.0 → 6.8 | 0.976 | 3.2 |
| 80 kg | 11.6 → **7.6** (6.0–10.5) | 0.974 | 14.5 → 8.1 | 0.970 | 3.7 |

- **La opción A ayuda, pero poco:** 0.5–1.5 %BW menos en la pisada 10 y ≈3 %BW menos en la pisada 1. En todos los barridos el vigente es igual o mejor.
- **El montaje 31 empeora el lazo frente al 37** (≈5–8 frente a ≈3–4 %BW con los mismos parámetros), y el error no baja de ≈5 %BW ni con 10 pisadas. Quitando el sesgo del modelo (0.2–0.9 %BW), lo esperable a 80 kg es ≈6.7–7.4 %BW: **por encima del umbral de trabajo propuesto (5 %BW / r 0.986)**.
- **Dónde está el error (80 kg, pisada 10):** 0–10 % del apoyo 17 %BW, 10–30 % 11 %BW, el resto 1–2 %BW. Es la carga inicial, en dos partes: primero Fz llega tarde (talón blando, Y saturado) y después **se pasa en el primer pico** (fig. 2B). El sobrepaso aparece porque, al girar el pie de talón a plano, el mismo descenso pasa a dar mucha más fuerza (talón ×3.26 frente a plano ×1.50) y el lazo no sube a tiempo.
- **Riesgo que no se preguntaba pero sale de la simulación:** ese sobrepaso supera el tope de fuerza por defecto de la pantalla (1.25 × pico: 578/867/1156 N) en la pisada 1 o 2 en casi todos los casos. A 80 kg con la rigidez supuesta, la pisada 1 llega a 1217 N. **Con la interfaz tal cual, lo más probable es que aborte por «Fuerza > tope» en las primeras pisadas**, antes de que el ILC lo corrija (el ILC lo baja a ≈+17–20 % en la pisada 10). Con montaje 37 el modelo no predice sobrepaso, igual que el hardware (máx. 919 N). Este resultado depende del supuesto «talón 3.26× más blando también a carga alta» (medido solo hasta 100 N).

### 4. Riesgo de oscilación
Ganancia de lazo L = Kp_efectiva·k_real/k_asumido. Es la rapidez del lazo: más alta = más agresivo.

| caso (40 kg, Kp 8) | L talón (0–12 %) | L plano (15–30 %) | L punta (85–100 %) | L máx. con rigidez ×1.3 |
|---|---|---|---|---|
| montaje 31, vigente | 2.6–4.0 | 5.6 | 3.6–4.7 | 7.3 |
| montaje 31, parámetros 37 | 1.5–2.7 | 3.7 | 2.1–3.1 | 4.8 |
| montaje 37, sus parámetros (probado en hardware) | 4.9–7.9 | 5.9 | — | — |

- **Nada es más agresivo que lo ya probado.** El L máximo del vigente es 5.6 (7.3 si la prótesis es 30 % más rígida), por debajo de 7.9, el de montaje 37 probado sin oscilación con Kp programado. Siempre se cumple L/Kp < 1 (≤ 0.91), y el margen de fase es ≥ 75° en todos los casos (retardo 25.5 ms con medio periodo). A 80 kg (Kp 5) todo es ≈0.6×.
- El talón quedó **más lento** que el diseño (L/Kp ≈ 0.33–0.5): es la causa del atraso al cargar, no de inestabilidad.
- Con los parámetros de 37 el lazo sería aún más lento en todo el apoyo (≈0.66×).
- Aviso: con el modelo A (descartado), el plano a carga alta llegaba a L 9.2–11.9 (L/Kp 1.15–1.5, «más agresivo que lo diseñado»), porque allí se extrapola la rigidez estática con la forma de la tabla. Sigue por debajo de la condición que oscilaba a 7 Hz el 2026-11-18 (Kp 8 fijo, L ≈ 16), pero no se puede descartar del todo.

## Recomendaciones (para que Luis decida)
1. **Mantener la opción A** (vigente): es mejor o igual en todos los casos y no agrega riesgo de oscilación.
2. **`v_max`: dejar 9000 pasos/s en todos los escalones.** Lo que excede el techo es un tramo de 0–3 % del apoyo. Subirlo a 12 000 mejora poco (80 kg: 7.6 → 6.1 %BW) y ya se vio que es brusco. No hace falta bajarlo en cargas bajas: a 40 kg la demanda fuera de la carga inicial es menor a 50 mm/s.
3. **`compresion_max_mm`:** a 80 kg el lazo simulado pide 54 mm (41–81). Propuesta: **75 mm** para 60–80 kg (margen ≈40 % sobre el valor central; cubre la rigidez ×0.7 a 60 kg, 69 mm, pero no a 80 kg, 81 mm). Dejar 60 mm en 40 kg (34 mm, 26–50). Antes de subirlo, mirar el `compresion_mm` real de las primeras pisadas a 40 kg: si pasa de ≈40 mm, la prótesis es más blanda de lo supuesto y a 80 kg harían falta >75 mm. Es un tope de seguridad: el número final lo fija Luis.
4. **Tope de fuerza:** la simulación predice que la pisada 1 supera 1.25 × pico. Opciones: (a) subir la carga de a poco (20 → 40 → 60 → 80 kg) para que el ILC aprenda antes con fuerzas bajas, aunque el ILC se reinicia en cada corrida de la interfaz, así que esto solo sirve para conocer el sobrepaso real; (b) con OK de Luis, tope ≈1.35–1.4 × pico solo en las primeras pisadas (80 kg: 1.35 × 924 = 1247 N; por debajo del pico máximo de 1500 N decidido por Luis, CLAUDE.md). La primera corrida en hardware a 40 kg dirá si el sobrepaso existe.
5. **Medir lo que decide todo:** k del talón con montaje 31 **por encima de 100 N** (Ensayo A en talón hasta ≈300 N). El sobrepaso, la saturación y la compresión dependen de que el talón siga ≈3× más blando a carga alta.

## Limitaciones
- **Todo es simulación**, y el resultado depende de un supuesto central no medido: que la complianza de montaje 31 = la de montaje 37 × (k37/k31 del Ensayo A, ≤100–153 N, una pasada por condición), interpolada linealmente por ángulo. La parte g se asume igual en ambos montajes: puede no serlo, porque cambió la distancia de montaje y la geometría de la rodadura. Se acotó con g = 0 (cota superior del descenso).
- El modelo B se calibró y validó con los mismos datos de montaje 37 (no es una validación independiente; reproduce bien el descenso y la Fz máx.). Para montaje 31 no hay ninguna pisada real.
- Descenso y velocidad son ORDENADOS (contador), igual que en `fz_loop.py`; el desplazamiento real no se midió.
- No modela: el modo mecánico de 4–7 Hz, la histéresis (22–29 % en el Ensayo A de montaje 31), el deslizamiento del pie, ni la aproximación ni el contacto (cada pisada arranca en 8 N). El retardo, τ y el ruido son de un solo Ensayo B (montaje 37) o supuestos. La latencia se barrió en un caso (80 kg): retardo 8–16 ms y τ 3–14 ms → RMSE p10 7.2–7.8 %BW, sin cambio de conclusiones.
- Modelo A: hecho como se pidió y reportado, pero invalidado por la comparación con hardware.
- La métrica de oscilación (σ de la segunda diferencia de F) no puede detectar un modo que la planta no tiene.

## Fuentes
- Lazo e ILC: `interfaz/src/fz/fz_loop.py`, `fz_ilc.py`, `ilc_core.py`; parámetros de pantalla: `interfaz/src/ui/screens/fz_control_screen.py` (Kp sugerido, `v_max` 9000, escala x10, tope 1.25 × pico, ff 0.7, adelanto 30 ms, `compresion_max_mm` 60).
- Ensayo A montaje 31: `control/identificacion/resultados/ensayo_A_ang*_montaje31_20261201_{160739,155641,161159}.csv`, `reportes/2026-12-01_ensayo_A_montaje31.md`. Montaje 37: `ensayo_A_ang11.14_talon_20261105_160831.csv`, `ensayo_A_ang0_plana_20261105_162448.csv`, `ensayo_A_ang-37.3_punta_20261105_164410.csv`.
- Pisadas reales montaje 37: `~/Projects/gaitsim-control/logs/fz/20261119_{111244,112242,112547,113006,113607}_*_p*.csv`; `reportes/2026-11-19_pruebas_3ejes_cargas_y_trayectorias.md`.
- Tabla dinámica: `reportes/2026-11-19_ganancia_programada_k_vs_carga.md`. Retardo/τ: `reportes/2026-11-18_ensayo_B_respuesta_dinamica.md`. Techo 9000 y brusquedad a 12 000: CLAUDE.md (2026-11-18, 12:31).
- Referencia de Fz: Gutenberg Gait Database (Horst 2021, DOI 10.1038/s41597-021-01014-6), `interfaz/data/fz/referencia_fz_gutenberg.csv`.
- Figuras: `reportes/figuras/2026-12-01_sim_montaje31_descenso_y_velocidad.png`, `reportes/figuras/2026-12-01_sim_montaje31_error_y_estabilidad.png`.
