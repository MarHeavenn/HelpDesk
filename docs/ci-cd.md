# CI/CD en GitHub + despliegue en Render

Basado en los ejercicios `Ejercicio_CI.pdf` y `Ejercicio_CD.pdf` de la carpeta
`Proceso`. La diferencia es el destino del CD: **no hay VPS**; todo se despliega
en el plan gratuito de Render, pensado para una demo de **20 días como máximo**.

## Archivos

| Archivo | Función |
|---|---|
| `.github/workflows/ci.yml` | Quality gates y publicación en GHCR |
| `.github/workflows/deploy.yml` | Despliegue en Render tras CI exitosa en `main` |
| `render.yaml` | Blueprint: Web Service + Static Site + Postgres (plan `free`) |
| `backend/.dockerignore`, `frontend/.dockerignore` | Contextos de build limpios |

## 1. CI (sin cambios)

Se dispara en PRs y pushes a `develop` y `main`:
- **Backend quality gates**: Python 3.12, pytest con `HELPDESK_ALLOW_IN_MEMORY=1` y `docker build`.
- **Frontend quality gates**: Node 22, `npm ci`, lint, test, build y `docker build`.
- **Publish Docker images**: solo en push a `main`; publica `helpdesk-backend` y
  `helpdesk-frontend` con tags `sha-<commit>` y `latest`. En un PR aparece como
  *skipped*: es correcto, el PR solo valida.

Run verificado: `45263461824` → `success` (backend y frontend en verde).

Variable de repositorio pública `VITE_API_URL`: se usa en el build de la imagen
del frontend; para la demo conviene fijarla a `https://deskhelp-mvp-api.onrender.com`
(o al nombre que uses en `render.yaml`).

## 2. Qué crea el Blueprint

`render.yaml` define tres recursos, todos en plan `free`:

| Recurso | Nombre | Configuración |
|---|---|---|
| Web Service (Python) | `deskhelp-mvp-api` | `rootDir: backend`, aplica migraciones, siembra la demo (`HELPDESK_DEMO=1`) y arranca `scripts.start_server`; health `/health` |
| Static Site | `deskhelp-mvp-web` | compila `frontend/` y publica `frontend/dist`; rewrite `/* → /index.html` |
| Postgres | `deskhelp-mvp-db` | plan `free`, `DATABASE_URL` inyectada al API |

Los nombres deben ser únicos en todo Render. Si colisionan, cámbialos en
`render.yaml` junto con `VITE_API_URL` y `FRONTEND_ORIGINS`.

`autoDeployTrigger: 'off'`: Render **no** despliega solo con cada commit; lo hace
el workflow de GitHub mediante la API de Render (`POST /v1/services/{id}/deploys`).
Así el despliegue sigue ocurriendo solo después de que CI esté en verde en `main`.

### Variables a configurar en el dashboard de Render

El Blueprint marca varias variables con `sync: false` (no se guardan en Git):

| Variable | Dónde | Valor |
|---|---|---|
| `FRONTEND_ORIGINS` | `deskhelp-mvp-api` | `https://deskhelp-mvp-web.onrender.com` (o tu dominio, sin `/` final) |
| `DEV_ADMIN_PASSWORD` | `deskhelp-mvp-api` | Contraseña del administrador de plataforma |
| `DEV_COMPANY_ADMIN_PASSWORD` | `deskhelp-mvp-api` | Contraseña del administrador de la empresa demo |
| `DEV_TECH_PASSWORD` | `deskhelp-mvp-api` | Contraseña demo del técnico |
| `DEV_CLIENT_PASSWORD` | `deskhelp-mvp-api` | Contraseña demo del cliente |

No hay contraseñas demo por defecto: si falta una, el arranque falla y lo indica
en los logs. Define las cuatro antes del primer deploy.

El backend ya soporta `SESSION_COOKIE_SECURE=true` y `SameSite=None`. `onrender.com`
está en la **Public Suffix List**, así que `deskhelp-mvp-api.onrender.com` y
`deskhelp-mvp-web.onrender.com` cuentan como sitios distintos: la cookie de sesión
necesita `SameSite=None` (con `Secure=true`, que Render ya trae por HTTPS). No uses
`SameSite=lax` en ese despliegue o el navegador no enviará la cookie y el login
parecerá fallar.

## 3. Preparar Render en 5 pasos

1. Crear cuenta en Render (plan Hobby, $0).
2. **New → Blueprint** → conectar el repositorio de GitHub → rama `main` → dar
   nombre al Blueprint. Render crea los tres recursos.
3. En `deskhelp-mvp-api`, completar las variables `sync: false` indicadas arriba.
4. En Render, crear una API key (Account Settings → API Keys).
5. En GitHub, crear el environment `production` con:
   - *Environment secret*: `RENDER_API_KEY`.
   - *Environment variables*: `RENDER_API_SERVICE_ID` y `RENDER_WEB_SERVICE_ID`
     (IDs `srv-…` de cada servicio), `HEALTH_URL` =
     `https://deskhelp-mvp-api.onrender.com/health` y `WEB_URL` =
     `https://deskhelp-mvp-web.onrender.com`.
6. Comprobar `https://deskhelp-mvp-api.onrender.com/health` → 200 y entrar con
   las cuentas demo.

El workflow `Deploy` también acepta `workflow_dispatch` para lanzarlo a mano
desde **Actions → Deploy → Run workflow**.

## 4. Flujo de despliegue

Push a `main` → CI en verde → el workflow `Deploy` (por `workflow_run`) llama a
la API de Render (`POST /v1/services/{id}/deploys`) para API y web con
`RENDER_API_KEY` → Render reconstruye y publica → los pasos `Verify API health` y
`Verify web` consultan `HEALTH_URL` y `WEB_URL` con reintentos. Si falta algún
dato, el workflow avisa y termina sin fallar.

El Web Service gratuito **duerme tras 15 minutos** y tarda ~1 min en despertar;
por eso el health check usa reintentos. Calienta la API antes de la demo.

## 5. Límites de la capa gratuita (importante para los 20 días)

Verificado en la documentación de Render (2026):

- Static sites: gratis, CDN, sin límite de tiempo.
- Web Service free: 750 horas/mes, 512 MB, duerme a los 15 min de inactividad.
- Postgres free: **1 GB, expira 30 días después de crearse**, con 14 días de
  gracia antes de borrarse; sin backups.

Con 20 días de ventana, crea el Blueprint **al empezar esa ventana** y la BD
seguirá viva. Si la demo se alarga, el paso de pago es ~$6/mes de BD y ~$7/mes
de Web Service.

## 6. Verificación y rollback

Antes de dar por buena la demo:
- `curl https://deskhelp-mvp-api.onrender.com/health` → 200.
- Login con las cuentas demo y recorrido CP-01..CP-12 del README.
- Recargar una ruta interna del SPA (por ejemplo `/tickets`) → 200, no 404.
- En Render → cada servicio → **Events/Logs** para confirmar qué commit se desplegó.

Rollback: en el servicio de Render, abrir un deploy anterior y pulsar
**Redeploy**. No hace falta recompilar ni tocar GHCR.

Evidencia a registrar: commit SHA, run de CI, run de Deploy, URL de los tres
servicios y resultado del health.

## 7. Regla de protección (opcional)

Tras el primer check verde: `Settings → Rulesets → New branch ruleset → main →
Require status checks` con `Backend quality gates` y `Frontend quality gates`.

## Limitación actual

El Blueprint y los workflows están listos. El camino PostgreSQL del tenant demo
se validó con una instancia real de PostgreSQL 16 (migraciones, semilla
idempotente, login, tickets, SLA, notificaciones y CORS). **La cuenta de Render y
los secretos los configura el usuario**: no se afirma que el MVP esté desplegado
hasta ver los tres servicios en el dashboard y el health en 200.
