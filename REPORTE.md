# REPORTE de traspaso — cambios traídos con `git pull` (2026-11-30)

Preparado para **Ales** (nuevo encargado del proyecto). `git pull` en `master`: `b51cdfb` → `fb46279`, **21 commits, todos de Luis Plasencia, del 2026-11-20 al 2026-11-28**, 77 archivos (+3247 / −69 líneas). Sin conflictos.

**Objetivo:** dejar en un solo lugar qué se hizo en esos commits, por qué y cómo integrarlo al trabajo del proyecto.
**Metodología:** lectura de `git log`, `git diff b51cdfb..fb46279` y de los documentos nuevos (`CLAUDE.md`, `tesis/PLAN_DE_TESIS.md`, `reportes/2026-11-20_*`, `reportes/2026-11-26_*`, `tesis/PLATAFORMA_INSTRUMENTADA_USO.md`). **No se ejecutó nada con hardware ni se recalculó ninguna cifra**: los números son los de esos documentos.

---

## 1. Qué se hizo (agrupado por tema)

### A. Lazo de Fz: estado, criterio de "cerrado" y próxima sesión con la RPi
| Qué | Archivo | Por qué |
|---|---|---|
| Protocolo de la próxima sesión RPi con **un solo objetivo: cerrar Fz** (6 condiciones: flujo HOME→pisadas en la interfaz, 80 kg a x10, RMSE ≤ 5 %BW y r ≥ 0.986 en pisadas 6–10, 2 series repetibles, R6 masas vs NetForce, parámetros congelados) | `reportes/2026-11-20_protocolo_proxima_sesion_rpi.md` (y `INICIO_SESION_SIGUIENTE.md` §0000 apunta ahí) | Ordenar qué está validado y qué no antes de pasar a Fy; regla fija: no se toca otro lazo hasta cerrar Fz |
| **Escala vigente = x10** (todo lo del 11-19 se hizo a x10; x6 queda superado) | `CLAUDE.md` | Decisión de Luis 2026-11-20 |
| Criterio de error estandarizado (propuesta) | `reportes/2026-11-20_criterio_error_estandarizado.md` | No hay umbral estándar de RMSE en literatura; Luis no quería fijarlo a mano |
| Umbral "misma carga" calculado desde la variabilidad paso a paso de personas sanas (Fukuchi 2018): ≈ 4–5 %BW, r ≈ 0.99 | `control/referencia_grf/variabilidad_paso_a_paso_fukuchi.{py,csv,txt}` | Justificar el 5 %BW con datos, no a ojo |
| Análisis de normalización del RMSE (%BW vs N vs %pico) | `reportes/2026-11-26_analisis_normalizacion_rmse.md` + figura | Elegir la unidad del criterio |
| `analizar_pisadas_interfaz.py` da SÍ/NO del criterio (`--peso_kg 80`) | `herramientas/analizar_pisadas_interfaz.py` | Evaluar el criterio automáticamente (probado solo con datos sintéticos) |
| Protocolo estándar de identificación de rigidez k(F) + script simulado | `reportes/2026-11-20_protocolo_identificacion_rigidez_estandar.md`, `control/identificacion/protocolo_rigidez_estandar.py` | Que medir k de una prótesis nueva sea un procedimiento fijo (parte con respaldo de literatura, parte sin respaldo, marcado) |

### B. Figuras y bitácora (presentación)
- Versiones `_claro.png` de las figuras (títulos, ejes y leyendas en español, sin jerga) + índices `reportes/figuras/LEEME_figuras_2026-11-19.md` y `LEEME_figuras_antiguas.md`; generadores `herramientas/figuras_claras_*.py`. **Por qué:** cada figura debe poder presentarse sola.
- Regla: RMSE y r se calculan sobre **toda** la curva de Fz de la pisada.
- Bitácora 11-18 a 11-20 (`reportes/bitacora/bitacora_avances_2026-11-18_a_20.pptx`), índice cronológico `reportes/BITACORA_INDICE.md`, resumen visual `reportes/2026-11-19_resumen_visual_RPi.html`.
- Scripts de simulación/filtro (`control/simulacion/*`, `control/filtro_fz/analisis_notch_fz.py`) solo cambiaron rotulado de figuras.

### C. Tesis y prácticas DPB4 (lo más grande en volumen)
- **Lugar único de la tesis:** `tesis/PLAN_DE_TESIS.md` (título candidato, pregunta candidata, objetivos, justificación, alcance, §6 prácticas, registro de decisiones). Redacción según `tesis/GUIA_REDACCION_TESIS.md`. Apoyo: `tesis/VACIOS_Y_RELEVANCIA_CLINICA.md`, `tesis/investigacion/01–04`.
- **Pregunta candidata:** pie articulado vs fibra de carbono bajo la misma GRF + avance del CoP impuestos por el simulador en lazo cerrado de 3 ejes. La prótesis activa es caso adicional, fuera de la pregunta.
- **4 prácticas DPB4 enviadas al asesor el 2026-11-28** (Google Docs, ya revisados; no reabrir salvo pedido del asesor): P1 adquisición multicanal AD7606 + lazos Fy/CoP; P2 pieza de referencia + protocolo k(F); P3 activa: sincronización y medición del tobillo; P4 activa: rediseño mecánico + especificación del actuador.
- Investigación de actuadores lineales para la P4: `reports/Actuador lineal 50mm prótesis activa.md` + `research_notes/Actuador lineal 50mm prótesis activa/` (conclusión: ningún comercial cumple las 5 condiciones a la vez).
- **Decisión:** el lazo abierto actual NO se usa en la tesis (trayectorias no documentadas); toda comparación va contra bases públicas de marcha sana.
- Respuesta de Dante Elías recibida (2026-11-25): de acuerdo; involucra a Máximo (rol por aclarar); sugiere VRI/Concytec para financiamiento.
- Plazos: entrega teórica marzo–mayo 2027; pruebas de tesis 2.º semestre 2027.

### D. Plataforma instrumentada (interfaz encaje–muñón)
`tesis/PLATAFORMA_INSTRUMENTADA_USO.md`: cómo se usaría en tesis y prácticas (desplazamiento medido para k(F) real, ángulo para verificar el sagital, fuerza de interfaz solo como observación) y **8 pedidos concretos al practicante** (§5: specs por sensor, tipo de salida, base de tiempo común con AMTI/RPi, CSV con `t_real`, calibración, posición respecto del punto A, lector Python + README, pruebas de aceptación). No es una de las 4 prácticas DPB4.

---

## 2. Cómo integrarlo al proyecto

1. **Punto de entrada al retomar con la RPi:** `INICIO_SESION_SIGUIENTE.md` §0000 → `reportes/2026-11-20_protocolo_proxima_sesion_rpi.md`. La interfaz vigente es `./interfaz` (→ `~/Projects/gaitsim-control`, rama `main`); la copia `gaitsim-control-fz_OBSOLETA_NO_USAR` no se usa.
2. **Orden de trabajo:** cerrar Fz (criterio del protocolo §0) → recién después Fy y sagital por CoP (P1) y el AD7606. No tocar Fy/CoP antes.
3. **Tesis/prácticas:** toda decisión nueva se escribe en `tesis/PLAN_DE_TESIS.md` en el mismo momento; las prácticas solo en su §6. Nada pendiente hasta que responda el asesor.
4. **Decisiones técnicas del simulador:** se anotan en `CLAUDE.md` en el mismo turno (regla fija del archivo); el detalle en `reportes/` con estructura Objetivo → Metodología → Resultado → Limitaciones → Fuentes.
5. **Reglas de seguridad que siguen vigentes** (ver `CLAUDE.md`): nunca HOME con la prótesis montada; ejes al ESP32 siempre como entero (0=X, 1=Y, 2=K); no correr `--help` de scripts que mueven hardware; el signo de K se comprueba con un giro chico, no se supone; respaldar la flash antes de grabar firmware.
6. **Para la plataforma instrumentada:** pedir al practicante los 8 puntos de `tesis/PLATAFORMA_INSTRUMENTADA_USO.md` §5 antes de integrarla (sobre todo base de tiempo común y formato CSV compatible con `control/telemetria/`).

## 3. Pendientes abiertos (heredados)
- Luis/asesora: confirmar umbral de error (propuesta 5 %BW, r ≥ 0.986), título y pregunta de tesis.
- Hardware: validar en la interfaz la mejora ff 0.7 + adelanto ILC 30 ms; R6 (masas vs NetForce); repetibilidad a 80 kg; origen del ruido de 60 Hz; k(F) fuera del pie plano.
- P4: decidir si el OE4 queda en el alcance; P2: corregir a mano un guion del cronograma (Google Doc).
- Aclarar el rol de Máximo; revisar VRI/Concytec.

## 4. Limitaciones de este reporte
- Resume documentos; no verifica sus cifras ni ejecuta su código.
- Hay dos carpetas de reportes: `reportes/` (la de siempre) y `reports/` (nueva, solo el informe de actuadores). No se movió nada; conviene unificar en `reportes/` si se confirma que fue accidental.
- Quedan sin commitear 11 archivos `control/telemetria/registros/2026-11-19_*_fz.meta.txt` que ya estaban en la RPi antes del pull; no se incluyeron en este commit (no son parte de este reporte).

## 5. Fuentes
`git log b51cdfb..fb46279`; `CLAUDE.md`; `INICIO_SESION_SIGUIENTE.md`; `tesis/PLAN_DE_TESIS.md`; `tesis/PLATAFORMA_INSTRUMENTADA_USO.md`; `reportes/2026-11-20_protocolo_proxima_sesion_rpi.md`; `reportes/2026-11-20_criterio_error_estandarizado.md`; `reportes/2026-11-26_analisis_normalizacion_rmse.md`; `reportes/2026-11-20_protocolo_identificacion_rigidez_estandar.md`.
