# 2026-12-01 (RPi) — Ensayo A con el montaje nuevo de 31 cm (antes 37 cm)

Horas leídas con `date` en la RPi. Operó Luis (en el simulador); Claude lanzó los scripts.

## Objetivo
Medir de nuevo la rigidez de contacto `k` del pie pasivo en las 3 posiciones del apoyo (talón, plano, punta) con el residual limb nuevo (distancia de montaje 31 cm), y compararla con la del montaje de 37 cm (2026-11-05), como paso previo a actualizar la ganancia del lazo de Fz (`INICIO_SESION_SIGUIENTE.md` § 00000).

## Metodología
1. `git pull` (`5f7fa31 → d404113`): trajo `control/trayectorias_montaje31/{apoyo,balanceo}/` (8 CSV, tallas 165/170/174/180).
2. **Trayectorias copiadas** a `~/Projects/gaitsim-control/data/trajectories/` (`cp -n`, verificado con `cmp`: idénticas; no había ninguna de montaje 31 antes → nada sobrescrito).
3. **Puertos:** ESP32 de motores = `ttyUSB0` (el de Ales se desconectó; los dos son CP2102 con el mismo número de serie, no distinguibles por software). ESP32 del AMTI por `/dev/ttyAMA0`: ≈1000 paquetes/s, ruido crudo σ ≈ 4.3–5 N (11-18: 2.6 N), **filtrado como en el ensayo σ 0.05 N**, Fz base ≈ −2.5 N (tarada por el script).
4. **Cambios de código** en `control/identificacion/ensayo_A_rigidez.py` (era de 2026-11-05 y leía Fz por SPI directo, cableado que ya no existe):
   - `--fuente_fz uart` (defecto) con `LectorFzUART` de `control/lazo_fz_tiempo_real.py` (filtro de 60 Hz); `fz(n)` = mediana de n/7 bloques. `--fuente_fz spi` conserva lo viejo.
   - `--puerto` obligatorio; se abre el ESP32 de motores DESPUÉS de comprobar que llega Fz (si no hay Fz aborta sin reiniciar ni mover).
   - Reconexión ante corte USB: ahora también atrapa `termios.error` (el `Input/output error` de hoy no heredaba de `OSError` y abortaba); en aproximación/tramo medio se reintenta SOLO si el comando no llegó a escribirse (sin duda de posición).
   - El encabezado del CSV registra `fuente_fz=`. Arreglado en consecuencia `comparar_k_por_angulo.py` (no reconocía el encabezado nuevo).
5. Movimientos (todos `MANUAL`, ejes como entero, `OK` del firmware; posiciones por pasos ordenados, no medidas):
   - 15:47 X +4000 (+10 cm, pedido de Luis). 15:53 Y +4000 (+5 cm). 15:58–16:02 K +100, +500 (sentido: **K «+» = pie adelante / talón abajo**, visto por Luis), +638, +50 → +1288 = **+11.59°**. 16:09 Y +8000 (+10 cm) y X +4000. 16:10 K −1820, −1820, −1819 → **−37.55°**. 16:10 X +2000 y +2000.
   - Ángulos = los de la trayectoria `Control_apoyo_talla174_montaje31.csv` (primera fila +11.59°, última −37.55°; montaje 37: +11.14° / −37.3°). 111.1 pasos/° de los comentarios del firmware, **no medido**.
   - Convención del ángulo (Luis lo preguntó; fuente `conferencia_copy.pdf`, sección de captura): θ = orientación del segmento perpendicular a la tibia (M3→M4, hacia adelante) respecto de la horizontal, positivo sobre ella = desviación de la tibia respecto de la vertical; la plataforma móvil del simulador es perpendicular al eje de la prótesis.
6. Ensayo A (`ensayo_A_rigidez.py ... --hueco_remedido --ejecutar`), visor en vivo en la pantalla de la RPi (`visor_ensayo_A.py`, con `.venv/bin/python`: el python del sistema no tiene matplotlib):

| Condición | Hueco declarado | Contacto real | Escalón | Tope | Resultado |
|---|---|---|---|---|---|
| Plano 0° | 140 mm | — | — | 150 N | 15:50 sin contacto en 160 mm (Luis: el pie no llegó a tocar; hueco real mayor) |
| Plano 0° | 75 mm | — | — | 150 N | 15:53 corte USB a 41 mm en el aire → abortó, Y repuesto |
| Plano 0° | 75 mm | 61 mm | 0.2 mm | 150 N | 15:55 corte USB a 73 N (`termios.error` no atrapado) → abortó |
| **Plano 0°** | 75 mm | 61 mm | 0.2 mm | 150 N | **15:56 COMPLETA** (153 N, 2 cortes con reconexión, subida registrada) |
| Talón +11.59° | 60 mm | — | — | 100 N | 16:02 abortó sin mover: ESP32 del AMTI sin transmitir (Luis lo reinició) |
| Talón +11.59° | 60 mm | — | — | 100 N | 16:04 corte USB a 29 mm en el aire → abortó |
| Talón +11.59° | 60 mm | — | — | 100 N | 16:05 corte a 25 mm; el ESP32 volvió como `ttyUSB1` y el script esperaba `ttyUSB0` → abortó (error mío, ver Limitaciones). Luis cambió el cable USB |
| **Talón +11.59°** | 60 mm | ≈67 mm | 0.2 mm | 100 N | **16:07 COMPLETA** (101.5 N, 0 cortes, ruta by-id) |
| **Punta −37.55°** | 140 mm | ≈141 mm | 2 mm | 100 N | **16:11 COMPLETA** (102 N, 0 cortes) |

## Resultado
`k` = ajuste lineal de la bajada fina (`ajuste_k.k_por_bandas`), N/mm:

| Condición | 8–40 N | 40–100 N | >100 N | Todo ≥8 N | Montaje 37 (todo) | Histéresis (bajada−subida)/bajada |
|---|---|---|---|---|---|---|
| Talón | 7.7 | 8.7 | — | **8.1** | 26.4 | 22 % (37: 20 %) |
| Plano | 12.2 | 15.7 | 18.0 | **15.3** | 23.0 | 25 % (37: 18 %) |
| Punta | 1.0 | 3.5 | — | **1.9** | 2.4 | 29 % (37: 20 %) |

- Con montaje 31 el mismo pie es **≈3.3× más blando en talón**, **≈1.5× en plano** y en punta algo más blando (sobre todo a baja carga: 8–40 N 1.0 vs 2.1). El talón pasó a ser más blando que el plano (en 37 era al revés). La histéresis es algo mayor en las tres.
- Figura (presentable sola): `reportes/figuras/2026-12-01_comparacion_k_montaje37_vs_31_claro.png` (script `control/identificacion/graficar_k_montaje37_vs_31.py`). Figuras por corrida y CSV en `control/identificacion/resultados/ensayo_A_ang*_montaje31_20261201_*`; logs en `logs/ensayo_A_*_montaje31_*.log`.
- **Consecuencia para el lazo:** la tabla de ganancia (`tabla_k_por_protesis.json`, `k` de diseño 26.4 = talón de montaje 37) queda desactualizada. Con el criterio vigente (usar el `k` MÁS RÍGIDO medido) el nuevo valor sería plano 15.3 N/mm — pendiente de decidir y aplicar (§ siguiente paso de `INICIO_SESION_SIGUIENTE.md`).

## Limitaciones
- **Una pasada por condición**; no hay repetibilidad del montaje 31. La diferencia con montaje 37 (×1.5–3.3) es mucho mayor que la repetibilidad medida el 11-05 en plano (≈1 %), pero eso fue con otro montaje.
- Penetración = desplazamiento ORDENADO del eje Y (80 pasos/mm), no medido; en punta incluye cualquier deslizamiento/flexión. Ángulos estimados por pasos (111.1 pasos/° no medido). Solo Fz (a −37° hay cortante no medido).
- Por qué cambia `k` con el montaje: NO investigado (el residual limb nuevo puede aportar su propia flexibilidad en serie — hipótesis, sin verificar).
- Plano llegó a 153 N y talón/punta a ≈100 N: los tramos >100 N no son comparables.
- **Cortes USB del ESP32 de motores: 7 hoy** (`disabled by hub (EMI?)`, todos con Y en movimiento; el teclado también se cortó en otro bus). Con el cable USB nuevo que puso Luis a las ≈16:07: 0 cortes en las 2 corridas siguientes (talón y punta). Poco para concluir que el cable era la causa.
- **Error mío:** pasé `--puerto /dev/ttyUSB0` en vez de la ruta by-id; tras un corte el ESP32 reaparece como `ttyUSB1` mientras el puerto viejo sigue abierto, y el script no lo encontró. Corregido usando by-id (con un solo ESP32 conectado, by-id es único). Si se vuelven a conectar los dos ESP32 (motores + Ales), by-id vuelve a ser ambiguo: desconectar el de Ales durante los ensayos o identificar por ruta física (`/dev/serial/by-path/`).
- Al abrir el puerto, el ESP32 a veces NO se reinicia (contadores conservados) y otras arranca con contadores ≠ 0 (Y 2000, K −650): el contador no es posición física.
- El ESP32 del AMTI dejó de transmitir una vez (≈16:02) y volvió al reiniciarlo; causa no determinada.
- Ruido crudo del AMTI ≈ 2× el del 11-18 (σ 4.3–5 vs 2.6 N); con el filtro del ensayo es despreciable (0.05 N). Causa no investigada.

## Estado físico al terminar (16:13)
Pie en punta −37.55° (K −4171 pasos desde plano, por pasos), Y en su posición de inicio de la corrida de punta (+10 cm sobre la del talón), X ≈ +30 cm desde el inicio de la sesión (por pasos). Sin carga. HOME no hecho.

## Fuentes
- Datos propios: CSV/PNG/log citados arriba.
- Montaje 37: `reportes/2026-11-05_ensayo_A_corridas_y_fallos_usb.md`.
- Convención del ángulo: `conferencia_copy.pdf` (definición de θ en la sección de captura de movimiento).
- Cortes USB: `reportes/PROBLEMA_PENDIENTE_desconexion_USB_ESP32.md`.
