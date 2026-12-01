# Help Desk SaaS — DeskHelp

Sistema de mesa de ayuda para registrar, asignar y dar seguimiento a tickets, con
control de identidad por roles, SLA, notificaciones y empresas (tenants).

- **Frontend:** React + TypeScript (Vite). En contenedor se sirve con nginx.
- **Backend:** FastAPI + Python 3.12 (uvicorn), monolito modular.
- **Base de datos:** PostgreSQL 16.
- **Infraestructura:** `infra/docker-compose.yml` (PostgreSQL + API + frontend) y
  `render.yaml` (despliegue en Render).

Estado: MVP integral validado en local y contra PostgreSQL real. El despliegue en
Render está preparado; la creación del Blueprint la hace una sola vez el dueño de
la cuenta de Render (sección 3).

---

## 1. Cuentas de demostración

La semilla demo crea una empresa (`Empresa Demo HelpDesk`), cuatro cuentas y cuatro
tickets con distintos estados de SLA. Se ejecuta de forma idempotente al arrancar
la API cuando `HELPDESK_DEMO=1`.

| Rol | Correo | Para qué sirve |
| --- | --- | --- |
| Administrador de plataforma | `admin@helpdesk.dev` | Crear y administrar empresas |
| Administrador de empresa | `admin.empresa@helpdesk.dev` | Panel, asignación, SLA y cierre |
| Técnico | `tecnico@helpdesk.dev` | Prioridad, progreso, comentarios y resolución |
| Cliente | `cliente@helpdesk.dev` | Crear tickets y ver solo los suyos |

La contraseña es la que definas en `DEV_*_PASSWORD` (local y Render). No hay
contraseñas por defecto: si falta alguna, el arranque falla con un mensaje claro.

> La semilla es solo para demostración. En un entorno con datos reales usa
> `HELPDESK_DEMO=0`.

---

## 2. Usar la demo ya desplegada

Cuando el Blueprint esté creado (sección 3), las URLs son:

| Servicio | URL |
| --- | --- |
| Aplicación | <https://deskhelp-mvp-web.onrender.com> |
| API | <https://deskhelp-mvp-api.onrender.com> |
| Swagger | <https://deskhelp-mvp-api.onrender.com/docs> |
| Health | <https://deskhelp-mvp-api.onrender.com/health> |

1. Abre la aplicación.
2. Si el plan es `free`, la primera carga puede tardar ~50 s porque Render
   duerme el servicio tras 15 minutos sin tráfico. Espera y recarga.
3. Entra con `admin.empresa@helpdesk.dev` y la contraseña definida al desplegar.
4. Recorre: Panel → Tickets → Notificaciones → Empresas.

Si cambiaste los nombres en `render.yaml`, usa las URLs que te muestre Render.

---

## 3. Desplegar en Render desde cero (una sola vez)

### 3.1 Requisitos

- Cuenta en <https://render.com> (plan free es suficiente para la demo).
- Repositorio del proyecto en GitHub con acceso desde Render.
- Este `render.yaml` presente en la rama **`main`**.

### 3.2 Subir la versión estable a `main`

`main` solo recibe versiones estables. Integra primero en `develop` y luego
promueve a `main` con el flujo normal del proyecto (PR contra `develop`, PR de
`develop` a `main` cuando corresponda).

```powershell
git checkout develop
git pull origin develop
git checkout main
git pull origin main
# Integra develop en main según el flujo del repositorio y sube el resultado.
git push origin main
```

Verifica que el archivo exista en esa rama:

```powershell
git show origin/main:render.yaml | Select-Object -First 5
```

### 3.3 Crear el Blueprint

1. Entra a <https://dashboard.render.com>.
2. **New +** → **Blueprint**.
3. Conecta el repositorio del proyecto.
4. Selecciona la rama **`main`** y confirma. Render lee `render.yaml` y muestra
   los tres recursos: `deskhelp-mvp-api`, `deskhelp-mvp-web` y `deskhelp-mvp-db`.
5. Pulsa **Apply**.

> Los nombres de servicio son únicos en todo Render. Si alguno ya está ocupado,
> antes de aplicar cambia los tres nombres en `render.yaml` y el valor de
> `VITE_API_URL` (por ejemplo `https://mi-demo-api.onrender.com`). Después ajusta
> `FRONTEND_ORIGINS` con la URL real del sitio estático.

### 3.4 Variables que Render pedirá

El Blueprint marca como `sync: false` las variables que no deben guardarse en
Git. Complétalas en el asistente o en **Dashboard → servicio → Environment**:

| Variable | Servicio | Valor |
| --- | --- | --- |
| `FRONTEND_ORIGINS` | API | `https://deskhelp-mvp-web.onrender.com` (sin `/` final) |
| `DEV_ADMIN_PASSWORD` | API | Contraseña para `admin@helpdesk.dev` (plataforma) |
| `DEV_COMPANY_ADMIN_PASSWORD` | API | Contraseña para `admin.empresa@helpdesk.dev` |
| `DEV_TECH_PASSWORD` | API | Contraseña para `tecnico@helpdesk.dev` |
| `DEV_CLIENT_PASSWORD` | API | Contraseña para `cliente@helpdesk.dev` |

El resto lo inyecta el Blueprint: `DATABASE_URL`, `HELPDESK_DEMO=1`,
`SESSION_COOKIE_SECURE=true`, `SESSION_COOKIE_SAMESITE=none` y `VITE_API_URL`.

### 3.5 Verificar el despliegue

1. Espera a que el API termine el build y muestre **Live** (3–5 minutos).
2. Abre `https://deskhelp-mvp-api.onrender.com/health`; debe responder
   `{"status":"ok"}`.
3. En **Logs** del API deben aparecer la empresa demo y las cuatro cuentas.
4. Abre la aplicación, inicia sesión y crea un ticket como cliente.
5. Recarga una ruta interna (por ejemplo `/tickets`): el rewrite del sitio
   estático debe devolver el SPA, no un 404.

### 3.6 Deploy automático desde GitHub (opcional)

El Blueprint usa `autoDeployTrigger: 'off'`: no despliega con cada commit. Para
que lo haga GitHub Actions cuando CI esté verde en `main`:

1. En Render, crea una **API key** (Account Settings → API Keys).
2. En GitHub → **Settings → Environments**, crea el entorno `production`.
3. En ese entorno, en **Environment secrets**, crea `RENDER_API_KEY` con la clave.
4. En ese mismo entorno, en **Environment variables**, crea:
   - `RENDER_API_SERVICE_ID` = ID del servicio `deskhelp-mvp-api` (`srv-…`)
   - `RENDER_WEB_SERVICE_ID` = ID del servicio `deskhelp-mvp-web` (`srv-…`)
   - `HEALTH_URL` = `https://deskhelp-mvp-api.onrender.com/health`
   - `WEB_URL` = `https://deskhelp-mvp-web.onrender.com`
5. El workflow `.github/workflows/deploy.yml` se ejecuta solo tras CI exitosa en
   `main`, o a mano con **Actions → Deploy → Run workflow**. Si falta algún dato,
   avisa y no falla.

También puedes desplegar a mano desde el dashboard con **Manual Deploy →
Deploy latest commit**.

---

## 4. Ejecutar en local con Docker (recomendado para la demo)

Requiere Docker con daemon en ejecución y `docker compose` v2 (o
`docker-compose` v1).

```powershell
# 1. Configuración local (sin secretos en el repositorio)
Copy-Item .env.example infra\.env
# Edita infra\.env: define POSTGRES_PASSWORD y las cuatro DEV_*_PASSWORD.
# HELPDESK_DEMO=1 (valor del ejemplo) siembra la empresa y las cuentas demo.

# 2. Construir y arrancar PostgreSQL, API y frontend
docker compose -f infra\docker-compose.yml up --build -d

# 3. Comprobar que los tres servicios estén "healthy"
docker compose -f infra\docker-compose.yml ps

# 4. Ver logs del API si algo falla
docker compose -f infra\docker-compose.yml logs -f api
```

Con `docker-compose` v1, sustituye `docker compose` por `docker-compose`.

| Servicio | URL |
| --- | --- |
| Aplicación | <http://localhost:8080> |
| API | <http://localhost:8000> |
| Swagger | <http://localhost:8000/docs> |
| Health API | <http://localhost:8000/health> |
| Health web | <http://localhost:8080/health> |

La primera vez se aplican las migraciones y se siembra el tenant demo. Los datos
persisten en el volumen `pgdata`. Para empezar de cero (borra la base):

```powershell
docker compose -f infra\docker-compose.yml down -v
docker compose -f infra\docker-compose.yml up --build -d
```

Detener sin borrar datos:

```powershell
docker compose -f infra\docker-compose.yml down
```

---

## 5. Ejecutar en local sin Docker

### Opción A: con PostgreSQL instalado

```powershell
# 1. Crear la base (una sola vez)
createdb -h 127.0.0.1 -p 5432 -U postgres helpdesk

# 2. Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
cd backend
$env:DATABASE_URL = "postgresql://postgres:TU_PASSWORD@127.0.0.1:5432/helpdesk"
$env:HELPDESK_DEMO = "1"
$env:DEV_ADMIN_PASSWORD = "Demo12345"
$env:DEV_COMPANY_ADMIN_PASSWORD = "Demo12345"
$env:DEV_TECH_PASSWORD = "Demo12345"
$env:DEV_CLIENT_PASSWORD = "Demo12345"
..\.venv\Scripts\python.exe -m migrations.run
..\.venv\Scripts\python.exe -m scripts.start_server
```

En otra terminal:

```powershell
cd frontend
npm install
$env:VITE_API_URL = "http://localhost:8000"
npm run dev
```

Abre <http://localhost:5173/login>. Usa `localhost`, no `127.0.0.1`, para que la
cookie de sesión viaje a la API.

### Opción B: sin PostgreSQL (solo desarrollo)

El modo memoria no requiere base de datos, pero **pierde todo al detener el
proceso** y no sirve para uso compartido.

```powershell
# Backend (terminal 1)
.\.venv\Scripts\python.exe backend\dev_server.py

# Frontend (terminal 2)
cd frontend
npm install
npm run dev
```

Credenciales: `admin@helpdesk.dev`, `tecnico@helpdesk.dev`,
`cliente@helpdesk.dev`. La contraseña se genera y aparece en la consola si no
defines `DEV_*_PASSWORD` (por ejemplo, `Demo12345`).

---

## 6. Recorrido sugerido de la demo

1. **Cliente:** inicia sesión, crea un ticket y consulta “Mis tickets”.
2. **Administrador:** revisa el panel, asigna el ticket a un técnico y observa el
   SLA.
3. **Técnico:** cambia prioridad, pasa a “En progreso”, comenta y resuelve.
4. **Administrador:** cierra el ticket y revisa el cumplimiento de SLA.
5. **Administrador de plataforma:** consulta el catálogo de empresas.

---

## 7. Pruebas y CI

```powershell
# Backend
.\.venv\Scripts\python.exe -m pytest backend\tests\ -q

# Frontend
cd frontend
npm run test
npm run lint
npm run build
```

GitHub Actions (`.github/workflows/ci.yml`) ejecuta estos quality gates en PRs y
pushes a `develop` y `main`; publica imágenes en GHCR solo al hacer push a
`main`. El detalle de CI/CD está en [`docs/ci-cd.md`](docs/ci-cd.md).

---

## 8. Problemas frecuentes

| Síntoma | Causa y solución |
| --- | --- |
| La web tarda ~50 s en abrir | Plan free de Render duerme el API. Espera la primera carga. |
| `/health` responde 502 | El API aún está compilando o despertando. Revisa **Logs**. |
| Login responde 401 | Contraseña distinta a la definida en `DEV_*_PASSWORD`. |
| Error de CORS en el navegador | `FRONTEND_ORIGINS` debe ser exactamente la URL del sitio, sin `/` final. |
| La cookie no se guarda | En local usa `localhost`. En Render, `onrender.com` está en la Public Suffix List: el Blueprint fija `SameSite=None` + `Secure=true`; no lo cambies a `lax`. |
| `tickets.company_id` viola NOT NULL | La cuenta no tiene empresa. Activa `HELPDESK_DEMO=1` o usa las cuentas demo. |
| Recargar `/tickets` da 404 en Render | Falta el rewrite SPA en el Static Site; confirma el `routes` de `render.yaml`. |
| La base expiró | PostgreSQL free dura 30 días. Crea una nueva y vuelve a desplegar. |
| Cambié `DEV_*_PASSWORD` y no puedo entrar | La semilla reutiliza cuentas existentes sin cambiar su contraseña. Usa la del primer arranque o recrea la base (local: `down -v`). |
| Los datos demo no aparecen | Revisa que `HELPDESK_DEMO=1` y que los logs de arranque no reporten credenciales demo faltantes. |

---

## 9. Limitaciones conocidas

- Render free: el Web Service se duerme a los 15 minutos y PostgreSQL expira a
  los 30 días de creado. Para una demo académica, crea la base al inicio del
  periodo de uso.
- Sin SMTP configurado, las invitaciones por correo no se envían (`RO-02`). El
  flujo de invitación funciona, pero el enlace no llega.
- La semilla demo está pensada para demostración; no debe usarse con datos
  reales.
- En el equipo de desarrollo original Docker no tenía daemon operativo; el
  camino PostgreSQL se validó con una instancia local real, no con Compose.

---

## 10. Estructura y flujo de ramas

- `backend/app/`: módulos `identity`, `tickets`, `assignment`, `sla` y
  `companies`, con capas `domain`, `application`, `infrastructure` e `interface`.
- `backend/scripts/seed_demo_identity.py`, `seed_demo_tickets.py` y
  `start_server.py`: semilla idempotente de la empresa, cuentas y tickets demo.
- `frontend/`: SPA React + TypeScript.
- `infra/docker-compose.yml`: PostgreSQL + API + frontend.
- `render.yaml`: Blueprint de Render.
- `specs/`: especificaciones, planes y tareas por historia.
- `MEMORY.md`: memoria viva del proyecto.

Flujo: `develop` es la rama de integración; cada historia sale como
`feature/<HU>-<descripcion>` y se integra con PR **contra `develop`**. `main`
solo recibe versiones estables; nunca se abre un PR directo contra `main`.
