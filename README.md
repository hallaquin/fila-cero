# Fila Cero — Sistema Digital de Gestión de Turnos para Atención Ciudadana

## Participantes

- Jorge Rincon (Desarrollador Full Stack)

## Descripción del proyecto

En muchas oficinas de atención ciudadana la fila todavía es presencial: tickets de papel sin
trazabilidad o listas en sitio que obligan a la persona a esperar horas en el lugar para no
perder su puesto.

**Fila Cero** permite al ciudadano pedir un turno desde su teléfono o desde un punto de
atención, ver en tiempo real cuántas personas tiene delante y recibir un aviso cuando su
turno está próximo y cuando es llamado, indicando la taquilla. Así puede esperar fuera de la
oficina y llegar a tiempo.

Los operadores de taquilla llaman al siguiente turno, lo re-llaman, lo marcan como atendido
o ausente desde un panel web, y una pantalla pública para la sala de espera muestra los
últimos llamados con anuncio por voz.

### Arquitectura

```mermaid
flowchart LR
    subgraph Navegador
        C[Ciudadano<br/>móvil / web]
        O[Panel operador]
        P[Pantalla pública]
    end
    subgraph frontend [Frontend · nginx]
        SPA[React SPA]
    end
    subgraph backend [Backend · FastAPI]
        API[REST /api]
        WS[WebSocket /ws]
        Q[Lógica de cola<br/>queue_service]
        N[Notificador]
    end
    DB[(SQLite)]
    TG[Telegram Bot API<br/>opcional]

    C & O & P --> SPA
    SPA -- HTTP --> API
    SPA <-- tiempo real --> WS
    API --> Q --> DB
    Q --> N
    N --> WS
    N -.-> TG
```

- **Frontend (React + Vite)**, servido por nginx, que además hace de proxy hacia el backend
  (`/api`, `/ws`, `/docs`). Así todo se sirve desde un único origen.
- **Backend (FastAPI + SQLAlchemy)** con la lógica de la cola. Después de cada cambio
  (turno nuevo, llamado, atendido…) recalcula quién entró en la ventana de alerta, envía las
  notificaciones y publica el estado actualizado por WebSocket a todos los clientes conectados.
- **Canales WebSocket**: `/ws/tickets/{id}` (estado y avisos de un turno) y `/ws/board`
  (pantalla pública y paneles de operador).
- **Resiliencia**: el cliente se reconecta automáticamente con backoff exponencial; mientras
  está desconectado consulta por polling. Al reconectar recibe de inmediato el estado actual.
  El turno se recupera con el enlace privado (`/turno/{uuid}`), desde la lista guardada en el
  dispositivo o consultando la cédula.

### Flujo de estados del turno

```mermaid
stateDiagram-v2
    [*] --> WAITING: Ciudadano solicita turno
    WAITING --> UPCOMING: Quedan ≤ N turnos delante<br/>(alerta de proximidad)
    WAITING --> CANCELLED: Ciudadano cancela
    UPCOMING --> CANCELLED: Ciudadano cancela
    UPCOMING --> CALLED: Operador "Llamar siguiente"<br/>(alerta con nº de taquilla)
    CALLED --> CALLED: Re-llamar
    CALLED --> SERVED: Marcar atendido
    CALLED --> ABSENT: Marcar ausente
    SERVED --> [*]
    ABSENT --> [*]
    CANCELLED --> [*]
```

| Estado API  | Se muestra como | Significado                                         |
|-------------|-----------------|-----------------------------------------------------|
| `WAITING`   | En espera       | En la cola                                          |
| `UPCOMING`  | Próximo         | Faltan N turnos o menos (por defecto 3)             |
| `CALLED`    | En atención     | Llamado a una taquilla                              |
| `SERVED`    | Atendido        | Atención finalizada                                 |
| `ABSENT`    | Ausente         | No se presentó al llamado                           |
| `CANCELLED` | Cancelado       | El ciudadano canceló su turno                       |

### Cálculo del tiempo estimado de espera

```
espera = ceil( (personas_delante + 1) × duración_promedio / taquillas_activas_del_servicio )
```

La `duración_promedio` es la media de las últimas 10 atenciones reales del servicio (desde
que se llama hasta que se marca atendido). Si todavía no hay historial se usa el valor
configurado por servicio. El estimado se ajusta solo a medida que avanza la jornada.

## Alcance

**Implementado**

- Solicitud de turno: selección de servicio, cédula, nombre y canal de contacto (web,
  Telegram o correo). Genera un código único por servicio y por día (`A-014`), con posición y
  tiempo estimado.
- No se permite más de un turno activo por cédula en el mismo servicio (responde `409` con
  el enlace al turno existente).
- Vista del ciudadano en tiempo real: su número, el turno que se está atendiendo, cuántas
  personas tiene delante, el tiempo estimado y el estado.
- Notificaciones de proximidad (cuando faltan N turnos) y de llamado (con la taquilla), por
  WebSocket: aviso en pantalla, sonido, vibración y notificación del navegador. Se guarda un
  historial de avisos por turno.
- Telegram real si se configura `TELEGRAM_BOT_TOKEN`; el correo está simulado (se registra
  en el log del backend).
- Panel del operador: elegir taquilla, llamar siguiente, re-llamar, marcar atendido y marcar
  ausente.
- Pantalla pública: último llamado destacado con anuncio por voz, historial de llamados y
  cantidad en espera por servicio.
- Recuperación del turno: enlace privado, turnos guardados en el dispositivo y búsqueda por
  cédula.
- Datos semilla: 3 servicios y 2 taquillas.
- Documentación de la API con OpenAPI/Swagger.

**Fuera de alcance / limitaciones**

- El panel del operador no tiene autenticación (para producción se agregaría inicio de
  sesión por funcionario).
- No hay pantalla de administración para crear servicios o taquillas; se definen en el seed.
- SQLite con un solo proceso del backend. Para varias instancias habría que pasar a
  PostgreSQL y a un bus de mensajes (por ejemplo, Redis pub/sub) para los WebSocket.
- El envío por correo es simulado.

## Requerimientos del sistema

**Opción recomendada (Docker)**

- Docker 24+ con Docker Compose v2

**Desarrollo local sin Docker**

- Python 3.11+ (probado con 3.13)
- Node.js 20+ (probado con 22) y npm

**Stack**

| Capa          | Tecnología                                              |
|---------------|---------------------------------------------------------|
| Backend       | Python, FastAPI, SQLAlchemy 2, Uvicorn, WebSockets      |
| Base de datos | SQLite (archivo en un volumen de Docker)                |
| Frontend      | React 19, React Router 7, Vite 6                        |
| Servidor web  | nginx (sirve la app y hace de proxy de `/api` y `/ws`)  |
| Notificación  | WebSocket, Notification API del navegador, Telegram Bot API (opcional) |

**Variables de entorno** (todas opcionales; ver `.env.example`)

| Variable                  | Por defecto                        | Descripción                                   |
|---------------------------|------------------------------------|-----------------------------------------------|
| `ALERT_TICKETS_BEFORE`    | `3`                                | Turnos de anticipación para la alerta          |
| `DEFAULT_SERVICE_MINUTES` | `5`                                | Minutos por atención sin historial             |
| `TELEGRAM_BOT_TOKEN`      | *(vacío)*                          | Token del bot para enviar avisos por Telegram  |
| `DATABASE_URL`            | `sqlite:///./data/filacero.db`     | Conexión SQLAlchemy                            |
| `CORS_ORIGINS`            | `*`                                | Orígenes permitidos, separados por coma        |

## Instalación y despliegue

### Con Docker (un solo comando)

1. Clonar el repositorio:
   ```bash
   git clone <URL_DEL_PROYECTO>
   cd fila-cero
   ```
2. (Opcional) Configurar variables: `cp .env.example .env` y editar.
3. Levantar todo:
   ```bash
   docker compose up --build
   ```
4. Abrir:
   - Aplicación: <http://localhost:8080>
   - Documentación de la API (Swagger): <http://localhost:8080/docs>

Para probar desde un teléfono en la misma red, usa la IP del computador:
`http://<IP-del-PC>:8080`.

Para reiniciar los datos: `docker compose down -v`.

### Desarrollo local (sin Docker)

```bash
# Terminal 1 — backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxy hacia el backend en :8000)
```

### Pantallas

| Ruta          | Para quién        | Qué hace                                             |
|---------------|-------------------|------------------------------------------------------|
| `/`           | Ciudadano         | Inicio y turnos guardados en el dispositivo          |
| `/solicitar`  | Ciudadano         | Pedir turno                                          |
| `/turno/:id`  | Ciudadano         | Estado en vivo del turno y avisos                    |
| `/consultar`  | Ciudadano         | Recuperar el turno por cédula                        |
| `/operador`   | Operador          | Panel de taquilla                                    |
| `/pantalla`   | Sala de espera    | Pantalla pública (para un TV, a pantalla completa)   |

### Datos de prueba

El seed se carga automáticamente la primera vez que arranca el backend:

| Servicio                    | Prefijo | `service_id` |
|-----------------------------|---------|--------------|
| Información General         | A       | 1            |
| Recepción de Documentos     | B       | 2            |
| Entrega de Certificados     | C       | 3            |

| Taquilla   | `counter_id` | Atiende |
|------------|--------------|---------|
| Taquilla 1 | 1            | A, C    |
| Taquilla 2 | 2            | A, B    |

No hacen falta credenciales. Se puede usar cualquier cédula de 5 a 10 dígitos, por ejemplo
`12345678`, `23456789` o `34567890`.

**Recorrido de demostración**

1. Abre `/pantalla` en una ventana (la "TV").
2. En otra ventana o en el teléfono, pide 4 o 5 turnos de *Información General* con cédulas
   distintas y deja abierto el último (`/turno/...`).
3. En `/operador` elige *Taquilla 1* → **Llamar siguiente**. La pantalla anuncia el turno y,
   cuando al último le quedan 3 personas delante, su teléfono muestra el aviso de proximidad.
4. **Atendido** → **Llamar siguiente** hasta llegar a ese turno: el ciudadano recibe
   "¡Es tu turno! … dirígete a Taquilla 1".
5. Cierra la pestaña del ciudadano o desactiva la red y vuelve a abrir `/consultar` con su
   cédula: el turno se recupera con el estado actualizado.

### Endpoints principales

La documentación interactiva completa está en `/docs` (Swagger) y en `/openapi.json`.

| Método | Ruta                                    | Descripción                                                     |
|--------|-----------------------------------------|-----------------------------------------------------------------|
| GET    | `/api/services`                         | Servicios con cantidad en espera                                |
| POST   | `/api/tickets`                          | Pedir turno. `409` si ya hay uno activo (incluye `ticket_id`)   |
| GET    | `/api/tickets/{id}`                     | Estado del turno (posición, espera, atendiendo ahora)           |
| GET    | `/api/tickets?national_id=12345678`     | Turnos activos de una cédula                                    |
| GET    | `/api/tickets/{id}/notifications`       | Historial de avisos del turno                                   |
| POST   | `/api/tickets/{id}/cancel`              | Cancelar un turno en espera                                     |
| GET    | `/api/counters`                         | Taquillas y servicios que atienden                              |
| GET    | `/api/counters/{id}`                    | Turno en atención y cola de la taquilla                         |
| POST   | `/api/counters/{id}/call-next`          | Llamar al siguiente turno                                       |
| POST   | `/api/counters/{id}/recall`             | Re-llamar el turno actual                                       |
| POST   | `/api/counters/{id}/serve`              | Marcar como atendido                                            |
| POST   | `/api/counters/{id}/absent`             | Marcar como ausente                                             |
| GET    | `/api/board`                            | Últimos llamados y espera por servicio                          |
| WS     | `/ws/tickets/{id}`                      | Mensajes `status` y `notification` de un turno                  |
| WS     | `/ws/board`                             | Mensaje `board` en cada cambio de la cola                       |

Ejemplo:

```bash
curl -X POST http://localhost:8080/api/tickets \
  -H "Content-Type: application/json" \
  -d '{"service_id": 1, "national_id": "12345678", "name": "María Pérez", "contact_channel": "web"}'
```

```json
{
  "id": "b9827afd-c024-4168-b968-37260921bd90",
  "code": "A-001",
  "name": "María Pérez",
  "status": "UPCOMING",
  "service": { "id": 1, "name": "Información General", "description": "…", "prefix": "A" },
  "counter_name": null,
  "people_ahead": 0,
  "estimated_wait_minutes": 2,
  "now_serving": null,
  "times_called": 0,
  "created_at": "2026-11-26T10:49:01",
  "called_at": null
}
```

Mensaje de notificación por WebSocket:

```json
{ "type": "notification",
  "data": { "kind": "CALLED", "message": "¡Es tu turno! A-001, dirígete a Taquilla 1.", "created_at": "…" } }
```

### Notificaciones por Telegram (opcional)

1. Crea un bot con [@BotFather](https://t.me/BotFather) y copia el token en `.env`
   (`TELEGRAM_BOT_TOKEN=...`).
2. El ciudadano le escribe al bot y obtiene su *chat ID* (por ejemplo, con @userinfobot).
3. Al pedir el turno elige "Telegram" e ingresa su chat ID; los avisos le llegarán también
   por ese medio.
