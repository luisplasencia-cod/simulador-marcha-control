# Reglas de trabajo de Alessandro (Ales)

Fijadas por Ales el 2026-11-30 y el 2026-12-01. Leer este archivo al inicio de cada sesión.

1. **Al empezar:** hacer `git pull` y mostrar a Ales qué se actualizó.
2. **Carpeta propia:** todo el trabajo nuevo de Ales va dentro de `ales/`. El nombre se queda `ales/` (decisión del 2026-12-01; no renombrar a `alessandro/`).
3. **Registro por sesión:** en `ales/reportes/AAAA-MM-DD.md` se anota qué se hizo, qué archivos se crearon o modificaron y por qué.
4. **Fuera de `ales/` no se toca nada sin permiso:** antes de editar, mover o borrar cualquier archivo fuera de `ales/`, preguntar a Ales y explicarle el cambio. El trabajo y la tesis de Luis Plasencia (`tesis/`, `CLAUDE.md`, `reportes/`, `control/`, etc.) no se editan, no se borran y no se mezclan con lo de Ales.
5. **Antes de apagar la Pi:** hacer commit y push a GitHub de `ales/`.
6. **(Luis, líder del proyecto, 2026-12-02) TODO lo que haga Ales se sube a GitHub**, en los dos repos: este (`ales/`) y la interfaz (`~/Projects/gaitsim-control`, su rama `ales-sensores`). **Al empezar y al terminar cada sesión, verificar que no queden modificaciones sin subir:** `git status` y `git log origin/<rama>..HEAD` en ambos repos deben salir vacíos; si no, commit + push (o avisar a Luis si no se sabe de quién es el cambio).

## Notas
- **(2026-12-02, aviso de Luis) Antes de mover cualquier eje: leer `ales/AVISO_DE_LUIS.md`.** El lazo de Fz y el movimiento quedan pendientes de Luis; para probar algo que mueva el simulador, llamarlo.
- `REPORTE.md` (raíz del repo) es el registro anterior de Ales, de la sesión 2026-11-30. Su copia vive en `ales/reportes/2026-11-30.md`. Qué hacer con el de la raíz queda pendiente de que Ales lo decida.
- Repo: `git@github.com:luisplasencia-cod/simulador-marcha-control.git`, rama `master`.
