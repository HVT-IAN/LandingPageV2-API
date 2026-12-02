# Referencia de la API REST

Base local: `http://localhost:8000/api/v1`
Base en producción: `https://<servicio>.onrender.com/api/v1`

Todas las peticiones y respuestas usan JSON (`Content-Type: application/json`), salvo
la subida de imágenes, que usa `multipart/form-data`.

> **Nombres de campos:** las rutas de administración y autenticación de REST usan
> **snake_case** (`seo_title`, `date_label`, `content_html`). La respuesta pública
> `GET /public/landing` y toda la API GraphQL usan **camelCase** (`seoTitle`,
> `dateLabel`, `contentHtml`).

La documentación interactiva generada por FastAPI está en `/docs` y el esquema OpenAPI
en `/openapi.json`. En producción puedes desactivarla o protegerla si lo necesitas.

## Sesión

El login establece una cookie `cms_session` (`HttpOnly`, `SameSite=Lax`, `Secure` si
`COOKIE_SECURE=true`). El navegador la envía automáticamente con `credentials: "include"`.

```text
POST /auth/login
Content-Type: application/json

{ "email": "admin@example.com", "password": "…" }
```

Respuesta `200`:

```json
{ "id": 1, "email": "admin@example.com" }
```

- `POST /auth/logout` → `204`.
- `GET /auth/me` → usuario actual o `401`.
- Las rutas bajo `/admin/*` requieren la cookie.

## Público

### `GET /health`

```json
{ "status": "ok" }
```

### `GET /public/landing`

Devuelve todo el contenido publicado que consume la landing. Los textos ricos
(`about.contentHtml`, `projects[].description`) vienen sanitizados con `nh3`.

```json
{
  "settings": {
    "seoTitle": "Ian Oscani",
    "metaDescription": "…",
    "logoUrl": "",
    "faviconUrl": "",
    "latitude": "",
    "longitude": "",
    "frameText": "",
    "availability": "",
    "heroTitle": "…",
    "heroSubtitle": "…",
    "heroHook": "…",
    "ctaPrimary": "…",
    "ctaSecondary": "…",
    "contactTitle": "…",
    "contactText": "…",
    "contactEmail": "…"
  },
  "about": {
    "paragraphs": ["…"],
    "contentHtml": "<p>…</p>",
    "contentColumns": 1,
    "contentAlign": "left",
    "photo": { "url": "/uploads/foto.webp", "alt": "…" }
  },
  "projects": [
    {
      "slug": "mi-proyecto",
      "title": "Mi proyecto",
      "dateLabel": "2026",
      "role": "Frontend",
      "description": "<p>…</p>",
      "descriptionColumns": 1,
      "descriptionAlign": "left",
      "image": { "url": "/uploads/proyecto.webp", "alt": "…" },
      "repoUrl": "https://github.com/…",
      "demoUrl": "https://…",
      "tags": ["HTML", "CSS"],
      "featured": true
    }
  ],
  "skillGroups": [{ "name": "Frontend", "skills": ["HTML", "CSS"] }],
  "socialLinks": [{ "platform": "github", "url": "https://github.com/…" }]
}
```

Solo se incluyen proyectos `published=true`, redes `visible=true` y el orden definido
por `position`.

### `POST /public/contact`

```json
{
  "name": "Ana",
  "email": "ana@ejemplo.com",
  "message": "Hola, me interesa colaborar.",
  "website": ""
}
```

- `website` es un honeypot: si llega con contenido, responde `202` pero no guarda nada.
- Límite: 3 mensajes por hora por IP (`429` al superarlo).
- Respuesta `202`: `{ "ok": true }`.
- Si SMTP está configurado, el correo se envía en segundo plano.

## Administración

### Configuración global

- `GET /admin/settings` → objeto con los 16 campos.
- `PUT /admin/settings` → actualización **parcial**: solo se modifican los campos enviados.
  Enviar `null` explícito es un error de validación.

```json
{
  "seo_title": "Ian | Frontend",
  "meta_description": "Portafolio…",
  "contact_email": "hola@ejemplo.com"
}
```

### Sobre mí

- `GET /admin/about`
- `PUT /admin/about` → **reemplazo total**.

```json
{
  "paragraphs": ["Uno", "Dos"],
  "content_html": "<p>Texto <strong>rico</strong></p>",
  "content_columns": 2,
  "content_align": "justify",
  "photo_url": "/uploads/foto.webp",
  "photo_alt": "Ian"
}
```

`content_html` se sanitiza con `nh3`; `content_columns` acepta `1`, `2` o `3` y
`content_align` acepta `left` o `justify` (cualquier otro valor cae a `1` / `left`).

### Proyectos

- `GET /admin/projects` → lista ordenada por `position`.
- `POST /admin/projects` → `201` con el proyecto creado.
- `PATCH /admin/projects/{id}` → actualización parcial.
- `DELETE /admin/projects/{id}` → `204`.
- `PUT /admin/projects/order` → `204`; body `{ "ids": [3, 1, 2] }`. Debe incluir
  **todos** los ids existentes.

Crear:

```json
{
  "slug": "mi-proyecto",
  "title": "Mi proyecto",
  "date_label": "2026",
  "role": "Frontend",
  "description": "<p>…</p>",
  "description_columns": 1,
  "description_align": "left",
  "image_url": "",
  "image_alt": "",
  "repo_url": "",
  "demo_url": "",
  "tags": ["HTML", "CSS"],
  "featured": false,
  "published": true
}
```

El `slug` debe cumplir `^[a-z0-9]+(?:-[a-z0-9]+)*$` y ser único (`409` si se repite).
Los campos `image_url`/`image_alt` se guardan y la API pública los expone como
`image: { url, alt }`.

### Tecnologías

- `GET /admin/skills` → `{ "groups": [{ "name": "Frontend", "skills": ["HTML"] }] }`
- `PUT /admin/skills` → reemplazo total de la lista.

### Redes sociales

- `GET /admin/social-links` → `{ "links": [{ "platform": "github", "url": "…", "visible": true }] }`
- `PUT /admin/social-links` → reemplazo total.

`platform` debe cumplir `^[a-z0-9_-]{2,40}$`; `url` tiene máximo 500 caracteres.

### Subida de imágenes

```text
POST /admin/upload
Content-Type: multipart/form-data
Campo: file
```

- Formatos: JPG, PNG, WebP.
- Tamaño máximo: 5 MB (`413` si se supera).
- Se valida con Pillow, se redimensiona a 2400 px de ancho máximo y se guarda como
  WebP (calidad 82).
- Respuesta `201`:

```json
{ "url": "/uploads/1712345678-ab12cd.webp", "width": 2400, "height": 1600 }
```

La URL es relativa. En Render el disco es efímero, así que no persiste entre reinicios.

### Mensajes

- `GET /admin/messages?unread_only=false&page=1&page_size=20` → **lista** de mensajes
  (REST no envuelve la respuesta en un objeto paginado; GraphQL sí devuelve `total`).
- `page` mínimo 1 y `page_size` se recorta a `1..100`.
- `PATCH /admin/messages/{id}/read` → `204`.
- `DELETE /admin/messages/{id}` → `204`.

```json
[
  {
    "id": 1,
    "name": "Ana",
    "email": "ana@ejemplo.com",
    "message": "Hola…",
    "read": false,
    "created_at": "2026-12-02T10:00:00"
  }
]
```

## Errores

| Código | Significado |
|---|---|
| `400` | Datos inválidos (slug, longitudes, plataforma, reorder incompleto…). |
| `401` | Sin sesión o credenciales incorrectas. |
| `404` | Proyecto o mensaje inexistente. |
| `409` | Slug duplicado. |
| `413` | Imagen de más de 5 MB. |
| `429` | Más de 3 contactos por hora desde la misma IP. |

FastAPI devuelve `{ "detail": "…" }` para los errores. Los mensajes están en español.

## Ejemplo con curl

```bash
# Login y guardado de cookie
curl -c cookies.txt http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"…"}'

# Consulta autenticada
curl -b cookies.txt http://localhost:8000/api/v1/admin/projects

# Contacto público
curl http://localhost:8000/api/v1/public/contact \
  -H "Content-Type: application/json" \
  -d '{"name":"Ana","email":"ana@ejemplo.com","message":"Hola","website":""}'

# Subida de imagen
curl -b cookies.txt http://localhost:8000/api/v1/admin/upload \
  -F "file=@foto.png"
```
