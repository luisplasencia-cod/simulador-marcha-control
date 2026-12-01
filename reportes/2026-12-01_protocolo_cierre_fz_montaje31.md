# Protocolo ejecutable: cerrar Fz con el montaje de 31 cm (preparado 2026-12-01, sin hardware)

> Manda sobre los pasos del protocolo del 2026-11-20 donde choquen (cambia el montaje, la trayectoria y el script de R6). Checklist completo de pendientes y evidencias: `reportes/2026-12-01_checklist_cierre_fz.md`.
> ⚠️ = Luis debe RETIRAR la prótesis antes (HOME). 🖐 = Luis con la mano en el paro y NetForce en cero. Nada se mueve sin el OK de Luis en ese momento.

## Objetivo
Cumplir las 6 condiciones de "Fz cerrado" (protocolo 11-20 §0) con el residual limb nuevo (montaje 31 cm): flujo completo en la interfaz, 80 kg a x10, RMSE ≤ 5 %BW y r ≥ 0,986 en las pisadas 6–10, 2 series, R6 con masas, parámetros congelados.

## Metodología (qué se usa)
- Interfaz vigente `~/Projects/gaitsim-control` (= `./interfaz`, rama main, con los cambios sin commit de hoy: `k_asumido` 15,3 y tabla dinámica ×0,667, opción A de Luis) operada con `herramientas/lanzar_interfaz_control.py` + comandos en `logs/interfaz_cmd.txt`.
- Trayectoria: **`Control_apoyo_talla174_montaje31`** (talla 174 = decisión de Luis 11-18; X 0→31,0 cm, ángulo +11,59° → −37,55°, 0,61 s → **6,1 s a x10**). El id es el nombre COMPLETO del CSV sin `.csv`.
- Parámetros que pone la pantalla Fz (no se tocan): Kp sugerido 8 (≤ 65 kg) / 5 (≥ 70 kg), Kp programado, ff 0,7, adelanto ILC 30 ms, v_max 9000 pasos/s, tope = 1,25·pico, búsqueda de contacto automática, `compresion_max_mm` 60 (fijo en `fz_loop.py`).
- Veredicto: `herramientas/criterio_cierre_fz.py` (RMSE %BW sobre toda la curva + r por pisada, ventana 6–10, repetibilidad). Figuras: `herramientas/analizar_pisadas_interfaz.py`.

## Antes de empezar: decisiones que Luis debe dar (checklist § C)
1. OK al umbral 5 %BW / r 0,986 (si no, pasar otros a `--umbral_bw/--r_min`).
2. Masas disponibles para R6.
3. Qué hacer si la predicción de compresión (> 50 mm) o de velocidad (> 105 mm/s) a 80 kg sale alta (ver paso 7).
4. Filtro 60 Hz en la interfaz: congelar sin él (como el 11-19) o portarlo antes (exige repetir todo).

## Pasos

**0. Llegada (sin mover nada)**
```
cd ~/simulador-marcha-control && git status --short | head; cd interfaz && git status --short | head; cd ..
ls -l /dev/serial/by-id/ /dev/serial/by-path/; dmesg | tail -20
```
- **Luis desconecta el ESP32 de Ales** (mismo CP2102/serial que el de motores: con los dos, el by-id del lanzador y de `subir_a_rafagas.py` es ambiguo) — hasta que el otro agente deje resuelta la identificación de puertos.
- Confirmar que no hay otro proceso con los puertos: `fuser /dev/ttyAMA0 /dev/ttyUSB* 2>&1` (vacío).
- `pruebas/etapa2_rpi.sh preflight` → debe decir LISTO (≈1000 paquetes/s por `/dev/ttyAMA0`).

**1. ⚠️ Luis retira la prótesis** (se necesita para HOME y deja la plataforma libre para R6).

**2. R6: masas vs NetForce (sin motores; el simulador no toca la plataforma)** 🖐 NetForce en cero
```
cd ~/simulador-marcha-control && .venv/bin/python -u pruebas/calibracion_pesas.py --masas 0 <m1> <m2> <m3> ... 0 --seg 3 --netforce
```
(interactivo: Luis pone cada masa, espera que se asiente, Enter, y escribe el valor de NetForce.) Guarda en `pruebas/resultados/calibracion_pesas_uart_<fecha>.csv`.
- **Pasa si:** signo OK, ganancia ADC vs m·g dentro de ±2 % (propuesta mía, sin respaldo: es el orden de lo visto con 2,246 kg, +1,8/+3,2 %) y ADC − NetForce consistente en todas las masas. **Si no pasa:** el lazo sigue la curva con una fuerza mal escalada → no se puede declarar Fz cerrado; documentar la ganancia y decidir con Luis si se corrige la escala del firmware de lectura.
- Retirar TODAS las masas de la plataforma antes del paso 3.

**3. ⚠️ HOME (prótesis FUERA, manos fuera del carro, OK explícito de Luis)**
```
cd ~/Projects/gaitsim-control && XDG_RUNTIME_DIR=/run/user/$(id -u) WAYLAND_DISPLAY=wayland-0 nohup venv/bin/python -u ~/simulador-marcha-control/herramientas/lanzar_interfaz_control.py > ~/simulador-marcha-control/logs/interfaz_$(date +%Y%m%d_%H%M%S).log 2>&1 &
echo $!   # anotar el PID (para cerrarla: kill <PID>)
```
El lanzador conecta y **pulsa HOME solo** (≈1,5 min). Verificar en el log: `READY:` y `estado -> IDLE`. Comprobar estado: `echo estado > ~/simulador-marcha-control/logs/interfaz_cmd.txt`.

**4. Luis monta la prótesis (montaje 31) con la interfaz abierta.** En la pantalla táctil: «Prótesis montada» → elegir `Control_apoyo_talla174_montaje31` → confirmar. La interfaz va a X 20 cm con +11,59°, baja hasta tocar y guarda la tara nueva (`interfaz/data/tara/Control_apoyo_talla174_montaje31.json`, hoy no existe). Alternativa por comando (con OK de Luis): `echo 'preparar Control_apoyo_talla174_montaje31' > ~/simulador-marcha-control/logs/interfaz_cmd.txt`. Log esperado: `Ensayo … preparado: tara guardada (Y …, contacto … N …)`.
- Luis mira que el pie esté sobre la plataforma y el ángulo sea el de talón. Tras HOME **no se gira K a mano** (el signo cambió el 11-19).

**5. Escalón 40 kg** 🖐
```
echo 'fz Control_apoyo_talla174_montaje31 40 10 5' > ~/simulador-marcha-control/logs/interfaz_cmd.txt
```
(≈30 s por pisada; abortar con `echo detener > …/interfaz_cmd.txt` ante cualquier aviso de Luis.)

**6. Guardar y analizar CADA serie** (los CSV de `interfaz/logs/fz/` no van a git)
```
S=<YYYYMMDD_HHMMSS de la serie>; D=reportes/datos/2026-12-01_cierre_fz_montaje31_<kg>kg_s<n>
mkdir -p $D && cp interfaz/logs/fz/${S}_* $D/ && cp logs/interfaz_<fecha>.log $D/
.venv/bin/python herramientas/criterio_cierre_fz.py --salida_csv $D/criterio.csv "$D/*_p*.csv"
.venv/bin/python herramientas/analizar_pisadas_interfaz.py --peso_kg <kg> --salida reportes/figuras/2026-12-01_montaje31_<kg>kg_s<n> "$D/*_p*.csv"
```
Escribir en `$D/LEEME.md`: hora, kg, escala, pisadas, trayectoria, Kp, qué vio Luis (oscilación, ruido, NetForce, diálogo «Guardar Posición Inicial»: debe NO aparecer).

**7. Criterio para subir de escalón** (todo debe cumplirse; si no, parar y decidir con Luis)

| Escalón | Pisadas | Pasa a la siguiente si… |
|---|---|---|
| 40 kg x10 | 5 | 5/5 completas, 0 abortos, sin corte USB; RMSE baja de la p1 a la p5; Luis no ve oscilación; **bajada_max × 2,35 ≤ 50 mm** y **v_max × 1,6 ≤ 105 mm/s** (predicción para 80 kg; razones medidas con montaje 37 el 11-19) |
| 60 kg x10 | 5 | igual; **bajada_max × 1,36 ≤ 50 mm** y **v_max × 1,16 ≤ 105 mm/s** |
| 80 kg x10 (serie 1) | 10 | `criterio_cierre_fz.py` → serie CUMPLE (p6–p10: ≤ 5 %BW y r ≥ 0,986) |
| 80 kg x10 (serie 2) | 10 | CUMPLE en un arranque distinto (ver paso 9) → repetibilidad CUMPLE |

`bajada_max` = columna `bajada_max[mm]` de `criterio_cierre_fz.py` (descenso ORDENADO por pisada); `v_max` = `vmax[mm/s]` de `analizar_pisadas_interfaz.py`. Referencia montaje 37 (11-19): 40 kg 11 mm / 41 mm/s; 60 kg 19 mm / 57 mm/s; 80 kg 26 mm / 66 mm/s. 50 mm deja ≈17 % de margen al aborto de 60 mm; 105 mm/s ≈ 93 % del techo de 9000 pasos/s (112,5 mm/s).
Comandos: `echo 'fz Control_apoyo_talla174_montaje31 60 10 5' > …/interfaz_cmd.txt`, luego `… 80 10 10`.

**8. Si la serie de 80 kg no cumple:** no tocar parámetros a ciegas. Mirar en qué fase está el error (`analizar_pisadas_interfaz.py`, RMSE por fase) y si r < 0,986 es por forma (carga inicial) o por oscilación; volver a la checklist con Luis.

**9. Repetibilidad: 2.ª serie de 80 kg en un arranque distinto.** Mínimo: nuevo comando `fz … 80 10 10` (el ILC arranca de cero y se vuelve a buscar el contacto). Mejor (a decidir por Luis): cerrar la interfaz (`kill <PID>`), reabrirla (⚠️ hace HOME: prótesis fuera) y repetir 4–6; ideal: otro día.

**10. Cierre de hardware:** `kill <PID>` de la interfaz; Luis desconecta lo que decida. Antes de apagar la RPi: `sync`.

**11. Congelar y documentar** (sin hardware): reporte del día (Objetivo → Metodología → Resultado → Limitaciones → Fuentes) con la tabla de parámetros congelados (Kp sugerido, Kp programado + tabla dinámica usada, ff, adelanto, v_max, compresion_max_mm, k_asumido 15,3, filtro 60 Hz sí/no, escala, trayectoria, tara), R6, resultados de las 2 series y el veredicto; actualizar `CLAUDE.md` e `INICIO_SESION_SIGUIENTE.md`. Commit/push de ambos repos solo con OK de Luis.

## Si algo falla
- **Aborto por software** (tope de fuerza, salto, compresión, sin contacto): la interfaz detiene Y y sube sola. Anotar el motivo exacto del log (`grep -n "Abortado\|ERROR\|PISADA" logs/interfaz_<fecha>.log`) y no repetir sin entenderlo.
- **Corte USB del ESP32 de motores con carga** (log `ERROR`, `dmesg`: `disabled by hub (EMI?)`): el pie puede quedar apretado. 🖐 Luis decide. Opción usada el 11-18: cerrar la interfaz (`kill <PID>`) y subir por ráfagas `.venv/bin/python control/identificacion/subir_a_rafagas.py 1600` (20 mm, by-id: exige el ESP32 de Ales desconectado). Después el HOME está perdido → volver al paso 1.
- **ESP32 del AMTI deja de transmitir** (pasó el 12-01 a las 16:02): el lazo aborta por falta de muestras; Luis lo reinicia; repetir preflight.

## Limitaciones
- Umbrales de paso de escalón (50 mm, 105 mm/s, ±2 % en R6) son propuestas mías, sin respaldo de literatura; las razones 2,35/1,36/1,6/1,16 son de montaje 37 (una serie por carga) y se suponen iguales con montaje 31 (NO VERIFICADO).
- La mejora ff 0,7 + adelanto 30 ms nunca se probó en la interfaz con hardware: la serie de 40 kg es su primera prueba.
- Sin filtro de 60 Hz en la interfaz (`fz_reader_uart.py`): lo validado el 11-19 se corrió así.
- Comandos no ejecutados al escribir este documento; `calibracion_pesas.py` y `criterio_cierre_fz.py` solo probados con pty falso / CSV guardados.

## Fuentes
`reportes/2026-11-20_protocolo_proxima_sesion_rpi.md`; `reportes/2026-12-01_checklist_cierre_fz.md`; `reportes/2026-12-01_ensayo_A_montaje31.md`; `reportes/2026-11-19_RPi_resumen_sesion.md`; `herramientas/lanzar_interfaz_control.py`; `interfaz/src/ui/screens/fz_control_screen.py`; `interfaz/src/fz/fz_loop.py`; `interfaz/src/controllers/system_state.py`; `logs/interfaz_20261119_110758.log`; `INICIO_SESION_SIGUIENTE.md` §6.
