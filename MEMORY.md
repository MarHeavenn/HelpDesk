# Memoria del proyecto

## Estado actual
- HU-01..HU-14, HU-19, HU-21..HU-24 integradas; HU-15/HU-16 implementadas; HU-17, HU-18 y HU-26 en cierre.
- Rama activa: `fix/HU-26-validacion-integral-y-despliegue-del-mvp` (desde `origin/develop`).
- HU-26 despliegue preparado: `backend/app/demo_seed.py` crea empresa + 4 cuentas + 4 tickets
  de forma idempotente cuando `HELPDESK_SEED_DEMO=1`; `dev_server.py` aplica migraciones antes
  de sembrar; Compose activa la semilla; `render.yaml` usa `deskhelp-mvp-{api,web,db}`,
  rewrite SPA y arranque único; `deploy.yml` admite `workflow_dispatch`, hooks opcionales y
  verificación de API/web; README reescrito paso a paso.
- Validación 2026-11-30 con PostgreSQL 16 real (clúster temporal en `55432`): migraciones
  001–008, semilla repetida sin duplicar, `/health`, login de las 4 cuentas, 4 tickets,
  alta de ticket (201), dashboard SLA, notificaciones y CORS con credenciales.
- Frontend 464/464, lint y build verdes. Backend: ejecutar suite completa antes de cerrar.
- **No hay despliegue real todavía**: faltan cuenta de Render, Blueprint y secretos/hooks.
  No afirmar lo contrario hasta ver los servicios y `/health` en 200.

## Decisiones y reglas
- `companies` posee catálogo/contacto/estado; `identity` cuentas/invitaciones; `tickets`
  tickets. Solo contratos `interface/*_contract.py` entre módulos.
- Unicidad de empresa con advisory lock; tolerar datos heredados sin inventar empresa.
- HU-13: invitación 168 h con hash de un solo uso, correo global único, último admin
  activo protegido; precedencia 401 → 404 → 422 → 409.
- HU-17: ocho claves, `requester` solo `{name}` o `null`; autorizar por empresa del ticket.
- HU-23/24: listado compartido con URL como fuente; alertas SLA enlazan a `/tickets?q=<id>`.
- Semilla demo solo con flag explícito; no reasignar cuentas con tickets (FK compuesta
  `tickets(company_id, user_id)`); `HELPDESK_SEED_DEMO=0` para datos reales.
- Render free: Web Service duerme a los 15 min; PostgreSQL expira a los 30 días.
- `onrender.com` está en la Public Suffix List: API y web son sitios distintos, así que
  el despliegue usa `SESSION_COOKIE_SAMESITE=none` + `SESSION_COOKIE_SECURE=true`.

## Entorno y errores que evitar
- Backend tests: `$env:PYTHONPATH='backend'; .\.venv\Scripts\python.exe -m pytest backend\tests -q`.
- Frontend: `npm run test|lint|build`. Si hay una API local en `:8000`, sus 401 disparan
  el logout global y 6 tests fallan de forma engañosa: detén la API o stubea `fetch`.
- Docker sin daemon en este equipo (VirtualBox `-5607`); no se probó Compose real.
  El camino PostgreSQL se validó con una instancia nativa temporal.
- `docker-compose config -q` requiere `POSTGRES_PASSWORD`; YAML validado con `js-yaml`.
- CodeGraph por `cmd /c`; sync tras cambiar código. No guardar secretos ni afirmar
  pruebas/despliegues no ejecutados.
- Próximo paso del usuario: crear el Blueprint en Render desde `main`, definir
  `FRONTEND_ORIGINS` y `DEV_*_PASSWORD`, y verificar `/health` y el login.
