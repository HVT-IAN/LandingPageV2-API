# Métricas de tráfico web

Panel propio de analítica para la landing, sin servicios de terceros. Mide
tráfico web únicamente: no incluye métricas de sistema ni de actividad del CMS.

- **Ruta:** `/admin/metrics`
- **API:** `POST /api/v1/public/analytics` (ingesta) y `metrics` en GraphQL (lectura)
- **Base de datos:** tabla `analytics_events`

## Qué mide

| KPI | Definición |
|---|---|
| Páginas vistas | Total de eventos `page_view` en el rango |
| Sesiones | Sesiones anónimas distintas (`session_hash`) con al menos un `page_view` |
| Proyectos abiertos | Total de `project_open` |
| Contactos | Mensajes recibidos en `messages` dentro del rango |
| Conversión | `contactos / sesiones × 100` |

Además: evolución temporal, detalle mensual de 12 meses, top proyectos,
secciones, referrers, dispositivos y clics salientes.

> **Sesiones ≠ visitantes únicos.** La sesión vive en `sessionStorage`: una
> pestaña nueva cuenta como sesión nueva. Es una aproximación honesta y sin
> cookies persistentes.

## Eventos

| Evento | Cuándo se envía | Datos |
|---|---|---|
| `page_view` | Al cargar la landing | host del referrer |
| `section_view` | Al entrar en una sección (una vez por sesión) | id de la sección |
| `project_open` | Al pulsar un proyecto | slug |
| `outbound_click` | Al salir a una red social o al correo | host destino o `email` |

El contacto **no** se duplica como evento: se cuenta desde la tabla `messages`.

### Payload de ingesta

```json
{
  "event": "project_open",
  "session_id": "uuid-anonimo",
  "path": "/",
  "section": "",
  "project_slug": "deco-one",
  "referrer_host": "google.com",
  "target": ""
}
```

`event` y `session_id` son obligatorios; el resto se normaliza en el servidor
(host sin `www.` ni ruta, texto recortado, device derivado del user-agent).

## Privacidad

- **No se guarda** IP, email, user-agent completo ni URL completa del referrer.
- `session_id` se genera con `crypto.randomUUID()` y vive solo en
  `sessionStorage`; se pierde al cerrar la pestaña.
- El backend guarda `sha256(SECRET_KEY + session_id)` recortado a 32 caracteres.
- Se respeta `navigator.doNotTrack` (valores `1` y `yes`).
- Los eventos de `/admin` se descartan.
- Filtro básico de bots por user-agent.

## Rangos y retención

| Rango | Agrupación |
|---|---|
| 7 días | diaria |
| 30 días | diaria |
| 12 meses | mensual |

La retención por defecto es de **400 días** (`ANALYTICS_RETENTION_DAYS`), lo
justo para sostener la vista anual. La limpieza se ejecuta al arrancar la app:

```python
prune_events(db)  # borra eventos más antiguos que la retención
```

El primer año de la vista anual estará incompleto: los datos empiezan a existir
cuando se despliega esta versión.

## Backend

### Ingesta

`POST /api/v1/public/analytics` → `204 No Content`

- Whitelist de eventos (Pydantic `Literal`).
- Límite de tamaño por campo.
- Rate limit: 120 eventos cada 5 minutos por IP (en memoria).
- Bots y rutas `/admin` se responden con `204` sin guardar.

### Consulta GraphQL

```graphql
query Metrics($range: MetricsRange!) {
  metrics(range: $range) {
    totals { pageViews sessions projectOpens contactSubmissions conversionRate }
    previousTotals { pageViews sessions projectOpens contactSubmissions conversionRate }
    today { pageViews sessions contactSubmissions }
    avgDaily
    bestDay { bucket label pageViews sessions }
    series { bucket label pageViews sessions projectOpens }
    monthly { bucket label pageViews sessions projectOpens contactSubmissions conversionRate }
    topProjects { key label value }
    topSections { key label value }
    topReferrers { key label value }
    topOutbound { key label value }
    devices { key label value }
  }
}
```

- `range`: `LAST_7_DAYS` | `LAST_30_DAYS` | `LAST_365_DAYS`.
- Requiere sesión (`UNAUTHENTICATED` sin cookie).
- `previousTotals` permite calcular la variación contra el periodo anterior.
- `monthly` siempre devuelve 12 meses, aunque el rango sea de 7 días.

## Panel

- Ruta `/admin/metrics`, con carga diferida (`React.lazy`): Recharts solo se
  descarga al entrar.
- KPIs con variación vs. periodo anterior.
- Resumen de “este mes”, “hoy”, promedio diario y mejor día.
- Gráfica de área (día) o barras (mes).
- Tabla mensual con totales y exportación CSV en el cliente.
- Tarjetas de proyectos, secciones, referrers, dispositivos y clics salientes.
- Estados de carga, error y “sin datos”.

## Cómo probarlo en local

```powershell
cd LandingPageV2-API

# 1. Base de datos de prueba
$env:DATABASE_URL = "sqlite:///./demo_metrics.db"
.venv\Scripts\python.exe -m app.seed

# 2. Backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. Landing (otra terminal, desde la raíz de LandingPageV2)
python -m http.server 5500 --bind 127.0.0.1
```

Abre `http://127.0.0.1:5500`, navega por las secciones y pulsa un proyecto.
Luego entra en `http://127.0.0.1:8000/admin`, inicia sesión y abre “Métricas”.

Evento manual:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/v1/public/analytics `
  -ContentType "application/json" `
  -Body '{"event":"page_view","session_id":"sesion-demo-0001","path":"/","referrer_host":"google.com"}'
```

## Limitaciones conocidas

- Los bloqueadores pueden impedir los eventos; el panel no los verá.
- El rate limit es en memoria: no se comparte entre workers ni sobrevive reinicios.
- `sessionStorage` cuenta pestañas, no personas.
- El filtro de bots es básico (regex de user-agent).
- No hay atribución entre días: una sesión nueva cada pestaña.
- La agregación se hace en Python sobre los eventos del rango. Con el volumen de
  un portafolio es suficiente; si crece, se añadirían rollups diarios.
- Los cortes de día y de mes usan **UTC**, no la zona horaria local. En México
  (UTC-6) el “hoy” cambia a las 18:00 y el mes cierra a esa misma hora del
  último día. Si se necesita hora local, habría que guardar la zona del visitante
  o aplicar un desfase fijo en las consultas.

## Migración y rollback

La tabla se crea con `Base.metadata.create_all`; no hay migración destructiva.
Para desactivar la ingesta basta con no llamar a `iniciarAnalitica()` en
`JavaScript/script.js`. Los datos históricos permanecen en `analytics_events`.
