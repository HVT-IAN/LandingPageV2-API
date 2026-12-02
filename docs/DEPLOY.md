# Despliegue de la API (Render + Neon)

Arquitectura:

- **Landing:** GitHub Pages → [LandingPageV2](https://github.com/HVT-IAN/LandingPageV2).
- **API + panel:** Render → este repositorio (`render.yaml`).
- **Base de datos:** Neon PostgreSQL en producción; SQLite en local.
- **Panel:** build del repo [LandingPageV2-CMS](https://github.com/HVT-IAN/LandingPageV2-CMS),
  versionado aquí en `admin-dist/`.

## 1. Base de datos en Neon

1. Crea un proyecto en [Neon](https://neon.tech) y una base de datos.
2. Copia la connection string (`postgresql://usuario:clave@host/bd?sslmode=require`).
3. La app adapta automáticamente el prefijo a `postgresql+psycopg://`; puedes pegarla
   tal cual en `DATABASE_URL`.

## 2. Servicio en Render

El repositorio incluye [`render.yaml`](../render.yaml) como Blueprint:

```yaml
services:
  - type: web
    name: actmijangos-cms
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    healthCheckPath: /api/v1/health
```

### Servicio nuevo

1. En Render: **New → Blueprint** y selecciona `HVT-IAN/LandingPageV2-API`.
2. Render lee `render.yaml` y pide las variables marcadas con `sync: false`.
3. Configura:
   - `DATABASE_URL` → connection string de Neon.
   - `ADMIN_EMAIL` / `ADMIN_PASSWORD` → credenciales del administrador.
   - `ALLOWED_ORIGINS` → `https://TU-USUARIO.github.io` (o el dominio de la landing).

### Reconectar el servicio existente

El servicio actual se creó desde `LandingPageV2` con `rootDir: Backend/cms-backend`.
Como el backend ya no vive ahí:

1. En Render, abre el servicio **actmijangos-cms → Settings**.
2. Cambia el repositorio a `HVT-IAN/LandingPageV2-API`.
3. Deja **Root Directory** vacío (la API está en la raíz del nuevo repo).
4. Verifica Build/Start/Health Check y guarda.
5. Haz un deploy manual para comprobar.

> Si Render no permite cambiar el repositorio, crea un servicio nuevo desde el
> Blueprint y actualiza la URL en `JavaScript/script.js` de la landing
> (`API_PRODUCCION`).

## 3. Variables de entorno

| Variable | Valor |
|---|---|
| `DATABASE_URL` | Connection string de Neon |
| `SECRET_KEY` | Valor largo y aleatorio |
| `COOKIE_SECURE` | `true` |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Credenciales del administrador |
| `ALLOWED_ORIGINS` | `https://TU-USUARIO.github.io` |
| `ENVIRONMENT` | `production` (desactiva GraphiQL) |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `MAIL_TO` | Opcionales, para el correo de contacto |

## 4. Migrar contenido local (opcional)

Si ya tienes contenido en SQLite o en otra base:

```powershell
# En .env: TARGET_DATABASE_URL=postgresql://...
python scripts/migrate_to_postgres.py

# O pasando la URL directamente
python scripts/migrate_to_postgres.py --target "postgresql://..."
```

No copia usuarios: el administrador se crea con `ADMIN_EMAIL` / `ADMIN_PASSWORD`
al arrancar la app.

## 5. Publicar el panel

El panel se compila en LandingPageV2-CMS y su build se copia aquí:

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

Render reconstruye y sirve el nuevo `admin-dist/` en `/admin`. El panel y la API
comparten origen, así que la cookie `cms_session` funciona sin CORS.

## 6. Verificación

```powershell
# Health check
curl https://<servicio>.onrender.com/api/v1/health

# Contenido público
curl https://<servicio>.onrender.com/api/v1/public/landing

# Panel (debe devolver el index de la SPA)
curl -I https://<servicio>.onrender.com/admin
```

Comprueba también:

- Login en `/admin` y que `GET /api/v1/auth/me` responda.
- Crear/editar un proyecto y recargar la página.
- Enviar el formulario de la landing y ver el mensaje en el panel.
- Que `/api/v1/public/landing` devuelva el contenido migrado.

## 7. Limitaciones de Render

- **Disco efímero:** `uploads/` se pierde en cada reinicio o deploy. Para persistencia,
  integra Cloudinary, S3 o R2.
- **Plan free:** el servicio se suspende por inactividad; la primera petición puede
  tardar (cold start).
- **Rate limit en memoria:** no se comparte entre instancias ni sobrevive reinicios.
