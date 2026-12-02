# Aviso de Luis para Ales — movimiento del simulador (2026-12-02)

**Leer antes de mover cualquier eje del simulador.**

El lazo vertical de Fz (Y en lazo cerrado; X y sagital en lazo abierto con la trayectoria) **todavía NO está listo ni validado**. Lo dejó pendiente Luis el 2026-12-02 tras un incidente: la búsqueda de contacto bajó el pie 328 mm sin detectar fuerza (el AMTI estaba saturado, causa probable) y levantó la estructura. Los arreglos de seguridad de la interfaz están hechos pero **solo probados en simulación**.

## Si quieres hacer algo que mueva el simulador
1. **No lo hagas solo:** queda pendiente de Luis. **Llama a Luis** para ver contigo cómo probarlo, en caso de que lo quieras hacer desde tu carpeta (`ales/`).
2. Lo que tienes que saber antes de hablar con Luis:
   - Estado y pasos pendientes: `reportes/2026-12-02_sesion_rpi_seguridad_fz.md` (es de Luis: leer, no editar).
   - Reglas de seguridad: `interfaz/docs/REGLAS_SEGURIDAD.md` (también en la interfaz, botón «Reglas de seguridad»).
   - **Nunca HOME con la prótesis montada.** Antes de bajar el pie: AMTI configurado en NetForce (Fz 10 V / ganancia 2000 / zero setpoint 0) y en cero, y la prueba de Fz (presionar la plataforma) en verde.
3. Leer sensores (tu placa, el AMTI por el visor `herramientas/visor_fz_uart.py`) **sin mover ejes** sí se puede. Cierra el visor antes de abrir la interfaz: comparten el puerto del ADC.

## Estado físico que dejó Luis (2026-12-02, ≈15:40)
Prótesis montada, pie en el aire (talón ≈ +11.6°, X ≈ 20 cm). La interfaz de Luis quedó abierta con HOME; al cerrarla se pierde y hay que repetir HOME **sin prótesis**.
