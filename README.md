# LandingPageV2 — API

API y CMS del portafolio de **Ian Oscani**. Este repositorio contiene el backend
(FastAPI + SQLAlchemy) que expone la API REST pública, la API GraphQL del panel,
sirve el panel compilado en `/admin` y gestiona la base de datos (SQLite en local,
PostgreSQL/Neon en producción).

| Repositorio | Contenido |
|---|---|
| **LandingPageV2-API** (este) | API REST + GraphQL, base de datos y panel compilado |
| [LandingPageV2-CMS](https://github.com/HVT-IAN/LandingPageV2-CMS) | Código fuente del panel de administración (Vite + React + TypeScript) |
| [LandingPageV2](https://github.com/HVT-IAN/LandingPageV2) | Landing estática publicada en GitHub Pages |

## Arquitectura

- **REST `/api/v1`**: la consume la landing (compatibilidad).
- **GraphQL `POST /graphql`**: la consume el panel de administración.
- **Panel `/admin`**: se sirve desde `admin-dist/`, el build que publica el repo
  [LandingPageV2-CMS](https://github.com/HVT-IAN/LandingPageV2-CMS).
- **Sesión**: cookie `cms_session` (`HttpOnly`, `SameSite=Lax`, `Secure` en producción).
  No hay tokens en `localStorage`.
- **Lógica compartida**: REST y GraphQL llaman a las mismas funciones de
  `app/content_service.py`; no hay reglas duplicadas.

## Requisitos

- Python 3.12+
- Node.js solo si vas a recompilar el panel (el build ya está en `admin-dist/`)

## Arranque rápido

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # edita SECRET_KEY, ADMIN_EMAIL y ADMIN_PASSWORD
python -m app.seed               # contenido inicial (opcional)
uvicorn app.main:app --reload
```

- Documentación interactiva (REST): <http://localhost:8000/docs>
- GraphiQL (solo fuera de producción): <http://localhost:8000/graphql>
- Panel: <http://localhost:8000/admin>
- Health check: <http://localhost:8000/api/v1/health>

## Variables de entorno

| Variable | Obligatoria | Descripción |
|---|---|---|
| `DATABASE_URL` | no | `sqlite:///./cms.db` por defecto; en producción la URL de Neon (`postgresql://...` se adapta a `psycopg`). |
| `SECRET_KEY` | sí en producción | Cadena larga y aleatoria para firmar la sesión. |
| `COOKIE_SECURE` | sí en producción | `true` en HTTPS. |
| `ENVIRONMENT` | no | `production` desactiva GraphiQL. |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | sí | Administrador que se crea al arrancar si no existe. |
| `ALLOWED_ORIGINS` | sí | Orígenes de la landing separados por coma. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_TO` | no | Si faltan, el formulario solo guarda el mensaje. |
| `TARGET_DATABASE_URL` | no | Solo para `scripts/migrate_to_postgres.py`. |

## API REST (prefijo `/api/v1`)

| Método | Ruta | Sesión |
|---|---|---|
| GET | `/health` | no |
| GET | `/public/landing` | no |
| POST | `/public/contact` (202; honeypot `website`; 3/hora por IP) | no |
| POST | `/auth/login` · `/auth/logout` · GET `/auth/me` | — |
| GET, PUT | `/admin/settings` | sí |
| GET, PUT | `/admin/about` | sí |
| GET, POST | `/admin/projects` | sí |
| PUT | `/admin/projects/order` (body `{"ids":[...]}`) | sí |
| PATCH, DELETE | `/admin/projects/{id}` | sí |
| GET, PUT | `/admin/skills` (lista completa) | sí |
| GET, PUT | `/admin/social-links` (lista completa) | sí |
| POST | `/admin/upload` (JPG/PNG/WebP, 5 MB, se convierte a WebP) | sí |
| GET | `/admin/messages` (`?unread_only=&page=&page_size=`) | sí |
| PATCH | `/admin/messages/{id}/read` | sí |
| DELETE | `/admin/messages/{id}` | sí |

Errores: `400` datos inválidos · `401` sin sesión · `404` no existe ·
`409` slug duplicado · `413` archivo grande · `429` límite de envíos.

Referencia completa con ejemplos: [`docs/REST.md`](docs/REST.md).

## API GraphQL

`POST /graphql` es la API que consume el panel. REST sigue vivo como capa de
compatibilidad para la landing.

- Librería: **Strawberry**; sesión con la misma cookie `cms_session`.
- Errores en `extensions.code`: `BAD_USER_INPUT`, `UNAUTHENTICATED`, `NOT_FOUND`,
  `CONFLICT`, `PAYLOAD_TOO_LARGE`, `TOO_MANY_REQUESTS`.
- Subida de imágenes con el multipart spec de GraphQL: `uploadImage(file: Upload!)`.
- SDL versionada: [`docs/graphql/schema.graphql`](docs/graphql/schema.graphql).
- Guía y ejemplos: [`docs/graphql/README.md`](docs/graphql/README.md).

| REST | GraphQL |
|---|---|
| `GET /health` | `{ health { status } }` |
| `GET /public/landing` | `{ publicLanding { … } }` |
| `POST /public/contact` | `mutation { submitContact(input: …) { ok } }` |
| `POST /auth/login` · `/auth/logout` · `GET /auth/me` | `login(...)` · `logout` · `{ me { id email } }` |
| `GET/PUT /admin/settings` | `{ settings }` · `updateSettings(input)` |
| `GET/PUT /admin/about` | `{ about }` · `updateAbout(input)` |
| `GET/POST /admin/projects`, `PATCH/DELETE /admin/projects/{id}` | `{ projects }` · `createProject` · `updateProject` · `deleteProject` |
| `PUT /admin/projects/order` | `reorderProjects(ids)` |
| `GET/PUT /admin/skills` | `{ skills }` · `replaceSkills(groups)` |
| `GET/PUT /admin/social-links` | `{ socialLinks }` · `replaceSocialLinks(links)` |
| `POST /admin/upload` | `uploadImage(file)` |
| `GET /admin/messages` | `{ messages(unreadOnly, page, pageSize) { items total page pageSize } }` |
| `PATCH /admin/messages/{id}/read` · `DELETE /admin/messages/{id}` | `markMessageRead(id)` · `deleteMessage(id)` |

## Panel de administración

El código fuente del panel **no vive aquí**: está en
[LandingPageV2-CMS](https://github.com/HVT-IAN/LandingPageV2-CMS). Este repositorio
solo versiona el build compilado en `admin-dist/` para que Render no necesite Node.

Para actualizar el panel:

```powershell
# En LandingPageV2-CMS
npm ci
npm run build
npm run publish:api -- ..\LandingPageV2-API

# En LandingPageV2-API
git add admin-dist
git commit -m "Actualiza el build del panel"
git push
```

En desarrollo se puede trabajar con el servidor de Vite (`http://localhost:5173/admin/`),
que hace proxy de `/graphql` y `/uploads` hacia `http://127.0.0.1:8000`. Así se mantiene
el mismo origen y la cookie funciona sin tocar CORS.

## Pruebas

```powershell
pytest -q
```

Los tests cubren REST, GraphQL, sanitización y subida de imágenes.

## Estructura

```text
app/
  main.py             arranque, montaje de rutas y estáticos
  config.py           variables de entorno
  models.py           tablas SQLAlchemy
  schemas.py          validación Pydantic
  security.py         argon2 + JWT
  deps.py             dependencia de sesión
  services.py         límite de envíos y correo
  sanitize.py         limpieza del HTML del editor enriquecido
  content_service.py  lógica compartida por REST y GraphQL
  graphql/            schema · query · mutation · types · inputs · context · errors
  seed.py             contenido inicial
  routers/            public · auth · admin
tests/                test_api · test_graphql · test_sanitize
scripts/              migraciones y utilidades
admin-dist/           build del panel (generado en LandingPageV2-CMS)
docs/                 documentación REST, GraphQL, despliegue y migración
render.yaml           Blueprint de Render
```

## Despliegue (Render + Neon)

1. Crea una base de datos en [Neon](https://neon.tech) y copia la connection string.
2. En Render, crea un **Web Service** desde este repositorio (o reconecta el servicio
   actual, que antes apuntaba a `LandingPageV2` con `rootDir: Backend/cms-backend`).
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health Check: `/api/v1/health`
   - Variables: `DATABASE_URL`, `SECRET_KEY`, `COOKIE_SECURE=true`,
     `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ENVIRONMENT=production` y
     `ALLOWED_ORIGINS=https://TU-USUARIO.github.io`
3. También puedes usar el [`render.yaml`](render.yaml) como Blueprint.
4. Migra el contenido local si hace falta:

   ```powershell
   # Pega la URL de Neon en .env como TARGET_DATABASE_URL
   python scripts/migrate_to_postgres.py
   ```

Pasos detallados: [`docs/DEPLOY.md`](docs/DEPLOY.md).

> El disco de Render es efímero: `/admin/upload` no persiste entre reinicios.
> Usa URLs externas (o Cloudinary/S3) hasta integrar almacenamiento persistente.

## Limitaciones conocidas

- **Uploads efímeros en Render**: integrar Cloudinary, S3 o R2 para persistencia.
- **Cold start de Render gratis**: la primera petición tras inactividad puede tardar.
- **Rate limit en memoria**: no se comparte entre workers ni sobrevive reinicios.
- **Sin Alembic**: las migraciones son aditivas e idempotentes; no renombrar ni
  eliminar columnas.

## Documentación

- [`docs/REST.md`](docs/REST.md) — referencia de la API REST con ejemplos.
- [`docs/graphql/README.md`](docs/graphql/README.md) — contrato GraphQL.
- [`docs/graphql/schema.graphql`](docs/graphql/schema.graphql) — SDL versionada.
- [`docs/DEPLOY.md`](docs/DEPLOY.md) — despliegue en Render + Neon.
- [`docs/migracion-graphql-y-panel.md`](docs/migracion-graphql-y-panel.md) — histórico
  de la migración de SQLAdmin a GraphQL + panel React.
