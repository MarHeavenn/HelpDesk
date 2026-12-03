# Memoria del proyecto
- `hotfix/interfaz-sla-y-tecnicos` desde `main` (`e0198d3`): edición de los cuatro plazos de resolución de la política general; directorio con búsqueda y enlace a tickets por responsable. Suite frontend local 471/471, lint y build aprobados. Chrome con API simulada: una columna en ventana estrecha y 4/3 columnas en escritorio (SLA/técnicos). Sin despliegue.

## Estado actual (2026-11-30, HU-26 despliegue)
- Pantalla de login rediseñada (`frontend/src/pages/LoginPage.tsx`, `components/auth/`, logo en `src/assets/logo.png` copiado desde `SaaS/imagenes`). Sigue usando la autenticación real de `AuthContext`; sin simulación. Tipos, lint, build y 468 tests verdes.
- Rama `fix/HU-26-validacion-integral-y-despliegue-del-mvp` con `origin/develop`
  fusionado; se adopta la semilla existente (`scripts/seed_demo_identity.py`,
  `seed_demo_tickets.py`, `start_server.py`, migración 013, `HELPDESK_DEMO=1`)
  y se descarta la semilla paralela `app/demo_seed.py`.
- `render.yaml`: `deskhelp-mvp-{api,web,db}`, Python 3.12, migraciones + `start_server`,
  `HELPDESK_DEMO=1`, rewrite SPA, `SameSite=None` (onrender.com está en la PSL) y
  contraseñas `DEV_*_PASSWORD` sin valores por defecto.
- Validación real con PostgreSQL 16 en `55432`: migraciones 001–013, empresa
  `Empresa Demo HelpDesk`, 4 cuentas y 4 tickets; reinicio conserva datos y no
  duplica la semilla; `/health`, login, listado, alta (201), empresas y dashboard
  SLA (`total_evaluated=4`, 50 %) verificados.
- Backend `2022 passed / 465 skipped`; frontend `464/464`, lint y build verdes;
  `docker-compose config` válido; YAML validado con `js-yaml`.
- PR #35 integrado en `develop`; `main` promovida (merge `da4a239`, árbol igual a
  `develop`). CI `46567844242` en verde y `Deploy` ejecutado con éxito pero **sin
  desplegar**: no hay Deploy Hooks ni cuenta de Render, solo avisos.
- Despliegue en Render creado por el titular (Blueprint `exs-dc741lk0916s73egk5o0`).
  Comprobado desde fuera: web `https://deskhelp-mvp-web.onrender.com` → 200 (SPA);
  API `https://deskhelp-mvp-api.onrender.com/health` → 200 `{"status":"ok"}`,
  `/openapi.json` 200, `/api/auth/me` y `/api/tickets` → 401 sin sesión, login inválido
  → 401, clave corta → 422. **No verificado**: login con las cuentas demo (las
  contraseñas las define el titular) y `/health` tardó en responder 404 al principio
  (servicio despertando). Consulta de solo lectura por API de Render (2026-12-01):
  Blueprint `in_sync` con rama `develop`; API `deskhelp-mvp-api` (Python, rama `main`)
  y web `deskhelp-mvp-web` (estático) en `live` con commit `ebeb3f8`; BD
  `deskhelp-mvp-db` `available`, plan free, **expira 2026-12-31**. Variables de la API
  verificadas por nombre (contraseñas sin leer). Deploy automático: el workflow usa
  la API de Render (sin hooks) con entorno GitHub `production` (secreto `RENDER_API_KEY`,
  variables de IDs de servicio, `HEALTH_URL`, `WEB_URL`); PR #36 integrado y workflow
  `Deploy` verificado (run 46575731775 en verde, ambos servicios `live` en `4e6d60b`). La clave API se pasó en el chat: no se
  guarda en el repo; conviene rotarla.

## Historial
- Recorrido navegador contra Compose aislado `helpdeskverify1129`: cliente
  creó ticket, admin asignó, técnico fijó prioridad, comentó, progresó,
  resolvió y cerró; cliente vio estado/comentario y marcó aviso leído.
  SQL confirmó Cerrado/Alta/asignado, 1 comentario y 5 avisos. El defecto de
  caché entre sesiones se corrigió en `e7d51f4` (`SessionQueryClientProvider`)
  junto con el healthcheck web.
- D.3 implementada: `HELPDESK_DEMO=1` activa semilla; arranque normal sin ella,
  contraseñas demo sin valores por defecto. SQL demo/arranque 11 aprobadas.
  Compose aislado `helpdeskverify1129` construyó y db/API sanas; migraciones
  001–013 solo en volumen nuevo, login empresarial y 4 tickets correctos.
  Web HTTP 200 pero healthcheck localhost falla; Compose exit 1. Corregirlo
  requiere cambiar spec (lo declara fuera de alcance); reinicio y E pendientes.
  Proyecto/volumen de prueba conservados; npm reportó 15 vulnerabilidades.
- D.2 implementada: migración 013 y semilla de tickets demo con identidad
  explícita, empresa y lote transaccional; proceso nuevo preserva progreso.
  SQL demo 8 aprobadas, sin migrar public. D.3 integración de arranque, E y
  revisión B.IV siguen pendientes; la demo aún no está lista.
- Usuario autorizó reabrir Docker Desktop e iniciar `infra-db-1`; volumen intacto.
  D.1 implementada en `backend/scripts/seed_demo_identity.py`, aún sin conexión
  al arranque. Pruebas SQL/composición 13 aprobadas; memoria 21/2 omitidas.
  D.2–3, E y revisión B.IV pendientes; no aplicar migraciones a public.
- Solicitud actual: completar demo universitaria; usuario aprobó D–E. Seed
  actual crea tickets sin empresa y Compose incluye contraseñas predeterminadas.
  Revisión independiente B.IV interrumpida por límite de uso; no aprobada.
  No migrar public ni tocar volúmenes existentes.
- C.4 completada en pruebas aisladas: ticket, historial y avisos SQL comparten
  transacción en asignación/estado/reapertura; HTTP/proceso nuevo verificados.
  SQL HU-26 repetida 469 aprobadas; 13 focalizadas posteriores aprobadas; memoria
  2019/455 omitidas. Primera SQL 468/1 por Windows 10048, repetición verde.
  Migraciones 009–012 no aplicadas a public; B.IV revisión y demo/Compose pendientes.
- C.3 verificada: deduplicación SQL atómica de alertas entre conexiones y
  proceso nuevo, HTTP concurrente, aislamiento y fallo de commit; 9 pruebas
  SQL focalizadas aprobadas. C.4 sigue pendiente: avisos de cambios de tickets
  se publican después del commit en transacción separada; un fallo puede dejar
  ticket confirmado sin aviso. No declarar bloque completo ni desplegar.
- C.2 implementada: notificaciones y lecturas SQL con 012, destinatario,
  idempotencia y rollback; HTTP/proceso nuevo verificados. SQL focalizado 32,
  memoria 62 aprobadas. C.3–4 (deduplicación y publicación integrada) siguen
  pendientes; 012 no aplicada a public. No declarar despliegue listo.
- Hallazgos B.IV corregidos y pendientes de nueva revisión: cierre de ticket
  legado conserva resolución desconocida y objetivo previo; escaneo incluye
  tablas nuevas; proceso nuevo comprueba detalle/listado/comentarios/historial,
  métricas, objetivo y reapertura. Focalizadas SQL 34 aprobadas. No cerrar B.IV
  sin nueva QA; notificaciones C.2–4 siguen pendientes.
- C.1: configuración SLA SQL implementada con 011 para ámbito global y
  tabla empresarial existente; 6 SQL focalizadas, 139 memoria y suite
  HU-26 SQL 454 aprobadas (antes de la última prueba añadida). 011 no aplicada
  a public. Notificaciones C.2–4 pendientes.
- QA independiente B.IV: NO APROBADO. Cerrar un ticket legado Resuelto con
  fecha ausente inventa fecha/objetivo; también faltan tablas de asignaciones y
  modificaciones en escaneo de fronteras y cobertura HTTP de ciclo completo en
  proceso nuevo. Revisora verificó 449 SQL, 2019/435 memoria, nueve huellas
  public intactas y cero esquemas residuales; corregir antes de cerrar B.
- Usuario solicitó B.IV completo y después C (SLA/notificaciones), demo y
  Compose. Revisión independiente B.IV en curso. Prueba HU-26 SQL 449/0,
  huellas de nueve tablas public iguales; puerta de residuos exit 1 porque
  había un esquema `hu26_test_*` activo durante revisión paralela. No borrarlo:
  confirmar procedencia y ausencia al finalizar. Plan C registrado; no iniciado.
- Petición actual: preparar una demo universitaria desplegable, trabajando por
  bloques completos y con comunicaciones compactas; usuario aprobó B.IV.1–4.
  No migrar base activa, reiniciar ni desplegar sin autorización específica.
- B.IV.1–2 verificadas: SQL HTTP ciclo de vida/listados/métricas y fronteras;
  focalizada 15 aprobadas. Frontend offline 461/43, lint y build correctos.
  B.IV.3–4 pendientes de huellas/residuos y revisión independiente; C–E
  pendientes. No presentar como despliegue ni integración frontend/API viva.
- B.III.6 completa en esquema aislado: proceso nuevo consulta historial HTTP
  SQL, roles/empresa verificados; HU-26 SQL 448 aprobadas y suite en memoria
  2019 aprobadas/434 omitidas. Legado operativo no caracterizado: empates de
  comentarios antiguos no tienen orden conocido. B.IV y C–E siguen pendientes;
  no aplicar 009/010 ni declarar despliegue listo.
- B.III.5 completa: alta SQL revalida empresa, rol, asignación y estado bajo
  bloqueo. HTTP con sesiones reales prueba permisos, cambios antes del bloqueo
  y rollback al fallar commit; SQL focalizado 22 y memoria 37 aprobadas.
  B.III.6 y B.IV/C–E pendientes; no aplicar 009/010 ni desplegar.
- B.III.4 completa: repositorio SQL de comentarios, transacción externa y
  preservación del legado; SQL focalizado 21 y memoria 40 aprobadas.
  Empates heredados no tienen orden histórico conocido. Alta aún sin
  revalidación bajo bloqueo (B.III.5); no desplegar ni aplicar 009/010.
- B.III.3 completa: asignación SQL bajo bloqueo, registro atómico y aviso tras
  commit. HTTP con sesiones reales verificó roles, reasignación, no-op
  concurrente, cierre y fallo de commit. SQL focalizado 38 aprobadas;
  regresión de asignación en memoria 111 aprobadas. B.III.4–6 y B.IV/C–E
  siguen pendientes; no aplicar 009/010 a la base operativa ni desplegar.
## Estado actual
- HU-01..HU-14, HU-19, HU-21..HU-24 integradas en `develop`; HU-15 implementada y HU-16 en cierre de validación.
- HU-22 revisada en `feature/conexion-completa`: alta y modal de detalle ya
  implementados; 47 pruebas focalizadas, lint y build aprobados. T6 sigue
  abierta: no se repitieron suite frontend completa ni smoke manual actual.
- HU-23 ya implementada; revisión focalizada actual: frontend 170 pruebas y
  backend 56 pruebas en memoria aprobadas. No se repitió smoke ni suite completa.
- Solicitud actual: completar persistencia PostgreSQL y corregir arranque
  Compose/semilla multitenant. Diagnóstico inicial: HU-26 A y B.I ya validados;
  B.II–IV y C–E pendientes; `seed_sla_demo_tickets` crea tickets sin empresa.
  Usuario autorizó crear datos de prueba locales; se preservarán las cuentas
  ajenas y no se borrarán datos. Usuario aprobó el detalle B.II y continuar.
  B.II.1 completa: nueva 009 y adaptador de modificaciones, sin migrar base
  operativa. SQL aislado 5 aprobadas y conjunto tickets SQL 75 aprobadas;
  regresión memoria previa 2019 aprobadas/388 omitidas. Falta coordinación
  atómica B.II.2–5 y siguientes bloques; no desplegar estado parcial.
- B.II.2 completa: lectura SQL `FOR UPDATE`, conexión propia/externa y callback
  post-commit; 12 pruebas SQL aprobadas, 72 SQL focalizadas acumuladas y
  regresión memoria 2019 aprobadas/397 omitidas. Sigue sin conexión HTTP:
  B.II.3–5 y B.III–E pendientes; no desplegar estado parcial.
- B.II.3 implementada en caso de uso aislado: prioridad y registro atómicos,
  con revalidación bajo bloqueo; SQL focalizado 76 aprobadas, regresión memoria
  2019 aprobadas/401 omitidas. Router, B.II.4–5 y B.III–E siguen pendientes.
- B.II.4 implementada en casos de uso aislados: ciclo de estado/resolución/
  reapertura con registro atómico y avisos posteriores al commit; SQL 79
  aprobadas, memoria 2019 aprobadas/404 omitidas. Router y B.III–E pendientes.
- B.II.5 completa en su alcance: router usa casos SQL para prioridad/estado/
  reapertura. HTTP con sesión real prueba roles, empresa, carrera y rollback
  sin aviso; SQL HU-26 422 aprobadas, memoria 2019/408 omitidas. B.III–E y
  la migración operativa siguen pendientes; no desplegar.
- B.III: usuario aprobó seis tareas. B.III.1 implementada: migración 010
  preserva comentarios existentes sin inventar orden; SQL HU-26 425 aprobadas,
  memoria 2019/411 omitidas. No se aplicó a base operativa. B.III.2–6,
  B.IV y C–E siguen pendientes; no desplegar.
- B.III.2 implementada: registro de asignaciones SQL con orden, rollback,
  seam explícito y sin borrado SQL. Pruebas focalizadas 32 aprobadas;
  regresión memoria 2019/417 omitidas. Falta B.III.3–6 y B.IV/C–E;
  no desplegar ni aplicar migraciones a `public` todavía.
- HU-26/CI/CD integradas: Docker/nginx, Actions/GHCR, Render demo 20 días; PostgreSQL free 30 días (crear al inicio). CI `45263461824` verde.
- Rama `feature/HU-18-support-management-metrics`, desde `develop` `0263108` (2026-11-25); cambios locales preservados.
- Usuario autorizó entregar HU-18 + HU-26 A/B.I juntos; commit `e3b1648` subido.
  Después autorizó incluir agentes (también `coordinator-classic`), configuración
  OpenCode y skill `complexity-classifier` en la misma rama. B.II–E siguen pendientes.
- HU-18: T1–T10 y QA aprobados (RF-179–191); panel admin por ID, actorKey/guardia
  401; manual navegador pendiente. Frontend 461/43, lint/build y grafos verdes.
- HU-17 hecha (RF-165–178): solicitante mínimo, filtro SLA y aislamiento de cuatro listados; docs consolidados, PostgreSQL limitado.
- HU-17 y HU-26 comparten RF-165–RF-172: citar HU + RF, sin renumerar.
- Stash `backup-before-develop-sync-HU17-20261125`; agentes/config locales preservados.
- Fix HU-26 (RF-167/RF-168/RF-171) en `fix/HU-26-validacion-integral-y-despliegue-del-mvp`
  desde `origin/develop`: cache de React Query por sesión (`SessionQueryClientProvider`
  con `key`), `/health` de nginx + healthcheck web, seed de tickets demo solo en
  memoria y dependencias frontend sin vulnerabilidades (Vite 8, Vitest 5,
  React Router 7, plugin-react 6, typescript-eslint 8; build en Node 22).
  Frontend 464/464, lint y
  build verdes; backend 2020 passed/385 skipped; `docker-compose config` válido.
  Docker daemon ausente: no se afirmó arranque real de contenedores.

## Decisiones y reglas
- `companies` posee catálogo/contacto/estado; `identity` cuentas/invitaciones;
  `tickets` tickets. Solo contratos `interface/*_contract.py` entre módulos.
- Unicidad de empresa en aplicación con advisory lock e índice NO único;
  tolerar datos heredados sin inventar empresa o ampliar acceso.
- HU-13: invitación 168 h con hash/un solo uso, correo global único, último
  administrador activo protegido; precedencia 401 → 404 → 422 → 409.
- HU-17 resumen: ocho claves, `requester` solo `{name}` o `null`, sin correo.
  Autorizar por empresa del ticket antes de componer solicitante/SLA.
- HU-23 listado compartido con URL como fuente; HU-24 señal desde `sla`,
  alertas a `/tickets?q=<id>`; dashboard reciente sin SLA ni contador ficticio.
- HU-15: sin actor, polling 30 s + foco; HU-16 deduplica por ticket/tipo/destinatario/vencimiento solo en memoria.

## Entorno y errores que evitar
- Registro (`feature/registro-usuarios`, sobre `hotfix/login-rediseno`): usa `POST /api/auth/register` (rol solicitado `cliente` o `tecnico`; la cuenta siempre es `cliente` y `tecnico` queda pendiente con la migración 014; reglas del proyecto: nombre 2-100, contraseña 8-128). Con la API local encendida (`backend/dev_server.py`), `npm test` falla en AppShell/MobileSidebar/DashboardPage porque los tests llaman a `localhost:8000` real: detener la API antes de testear.
- Arranque local autorizado 2026-11-27: Compose db/API/web healthy, puertos
  55432/8000/8080; HTTP `/health`, `/` y `/login` respondieron 200.
  Override externo `C:\Users\nicom\AppData\Local\Temp\opencode\helpdesk-local-no-seed.yml`:
  omite seed antiguo (tickets sin empresa → NOT NULL) y healthcheck web usa 127.0.0.1.
  Esas dos correcciones ya están en el YAML/dev_server: no hace falta el override.
  Arranque ejecutó runner de
  migraciones en BD local; backup previo externo `helpdesk_before_local_restart_20261127_223003.dump`.
  Volumen `infra_pgdata` conservado; no se restablecieron contraseñas ni se validó login.
  No fixtures destructivas sobre demo: SQL en esquema propio, sin public en path.
- Python disponible 3.10.0: `$env:PYTHONPATH='backend'; python -m pytest -q -rs`.
  Frontend: `npm test`, `npm run lint`, `npm run build`; cookie en localhost.
- CodeGraph por `cmd /c`; sync tras cambiar código y `graphify update .`.
- Un TestClient por rol; 422 Pydantic lista/dominio cadena; fechas, no sleeps; resetear SLA.
  RTL requiere cleanup y API falsa/fetch stubeado. Migraciones sin última fija.
- HU-26 A aprobado por reviewer-deep: users/proyección atómica, empresas SQL,
  contratos y proceso nuevo; QA A 208 passed/0 skips. Frontend 461/43, lint/build
  offline verdes; API viva: 6 fallos 401 heredados. PERSIST global parcial.
- B.I.1–2 hechas: legado 007 sin inferencias y 008 nullable; «si» autorizó
  acotar cuatro escenarios A2/A7 a 007 sin cambiar aserciones.
- «completa las demas tareas» aprueba B.I.2–9 secuencial, no B.II–IV ni despliegue.
- B.I.1–9 APROBADO por QA independiente reviewer-deep, sin bloqueantes; QA no editó,
  sin reviewer-expert. Lecturas/snapshot/INSERT SQL; HTTP padre→hijo sin seed/caché/sesión.
  A2/A7 históricos autorizados respetados; nombre faltante por contrato tras autorizar.
  QA SQL A1–A7+B.I 399/0 (208,57 s); G 2019/385 skips (166,91 s), exit 0:
  345 SQL aparte, 40 previos no acreditados; 11 huellas public intactas/0 residuos.
  Primera QA SQL 398/1 por Windows10048 al conectar antesHTTP (read_http.py:194);
  repetición completa verde sin cambios código/servicios; diff-check QA 0.
  QA no repitió frontend/lint/build: implementer offline 461/43, lint/build 0;
  seis 401 con API viva siguen como límite, no integración desplegada.
  PERSIST-1/2/5 parcial/6/8, RF-165 alta/consulta y RF-171 cumplen B.I, no global.
  HU-18 RF-179–188/191 compatible; RF-187 ciclo de vida solo memoria, no SQL.
- Pendientes: B.II–E, sesiones, HU-17 persistente, CP-13/14/16, HU-16, smoke HU-15,
  visual HU-21/24 y Render. Graphify sin SQL/HTML; no mutaciones/seed adelantados.
- No borrar `helpdesk_hu16_validation_20261117` sin autorización; no guardar secretos ni afirmar pruebas/despliegues no ejecutados.
- UI autenticada (rama `feature/login-fondo-helpdesk`): fondo `fondo-helpdesk.png` + logo en barra lateral y panel móvil, ambos con tema azul translúcido; login/registro sin cambios. 479 pruebas verdes.
