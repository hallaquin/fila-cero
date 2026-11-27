# Fila Cero — Sistema Digital de Gestión de Turnos para Atención Ciudadana

## 🎬 Video de presentación

**[▶ Ver el video (2:46)](docs/presentacion.mp4)** · [Diapositivas en PDF](docs/presentacion.pdf)

![Video de presentación de Fila Cero](docs/presentacion.mp4)

## Participantes

- Jorge Rincón, desarrollador

## Descripción del proyecto

En muchas oficinas de atención ciudadana la fila todavía es presencial: tickets de papel sin
trazabilidad o listas en sitio que obligan a la persona a esperar horas en el lugar para no
perder su puesto.

**Fila Cero** permite al ciudadano pedir un turno desde su teléfono o desde un punto de
atención, ver en tiempo real cuántas personas tiene delante y recibir un aviso cuando su
turno está próximo y cuando es llamado, indicando la taquilla. Así puede esperar fuera de la
oficina y llegar a tiempo.

Los operadores entran al panel con una clave de acceso y eligen su taquilla al iniciar
sesión; desde ahí llaman al siguiente turno, lo re-llaman, lo marcan como atendido o ausente.
Un encargado, con una clave distinta, es quien define la clave de acceso de los operadores.
Una pantalla pública para la sala de espera muestra los últimos llamados con anuncio por voz.

### Arquitectura

```text
NAVEGADOR        Ciudadano (móvil / web)    Panel de operador    Pantalla pública
                            │                       │                   │
                            └───────────────────────┼───────────────────┘
                                                    ▼
FRONTEND                                   React SPA (nginx)
                                            │             ▲
                                     HTTP   │             │  tiempo real
                                            ▼             ▼
BACKEND                                 REST /api    WebSocket /ws
(FastAPI)                                   │             ▲
                                            ▼             │
                                     Lógica de cola ──► Notificador ┄┄► Telegram (opcional)
                                     (queue_service)
                                            │
                                            ▼
DATOS                                     SQLite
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
  dispositivo o consultando la cédula o el RIF, con el PIN.

### Flujo de estados del turno

```text
Ciudadano solicita turno
          │
          ▼
       WAITING ──── Ciudadano cancela ─────────────────────► CANCELLED
          │
          │  Quedan N turnos o menos delante (alerta de proximidad)
          ▼
       UPCOMING ─── Ciudadano cancela ─────────────────────► CANCELLED
          │
          │  Operador "Llamar siguiente" (alerta con nº de taquilla)
          ▼
        CALLED ◄─── Re-llamar (se mantiene en CALLED)
          │
          ├──── Marcar atendido ───────────────────────────► SERVED
          └──── Marcar ausente ────────────────────────────► ABSENT

Estados finales: SERVED, ABSENT y CANCELLED.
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

- Solicitud de turno: selección de servicio, documento (un desplegable con Cédula V/E o
  RIF V/E/J/G), nombre, PIN de 4 dígitos y canal de contacto (web, Telegram o correo). Genera un código único por servicio y por día (`A-014`), con posición y
  tiempo estimado.
- No se permite más de un turno activo por documento en el mismo servicio (responde `409` con
  el enlace al turno existente).
- Vista del ciudadano en tiempo real: su número, el turno que se está atendiendo, cuántas
  personas tiene delante, el tiempo estimado y el estado.
- Notificaciones de proximidad (cuando faltan N turnos) y de llamado (con la taquilla), por
  WebSocket: aviso en pantalla, sonido, vibración y notificación del navegador. Se guarda un
  historial de avisos por turno.
- Telegram real si se configura `TELEGRAM_BOT_TOKEN`; el correo está simulado (se registra
  en el log del backend).
- Panel del operador protegido con clave de acceso; la taquilla se elige al iniciar sesión.
  Acciones: llamar siguiente, re-llamar, marcar atendido y marcar ausente.
- Pantalla del encargado: con su propia clave cambia la clave de acceso de los operadores
  (cierra todas las sesiones abiertas).
- Seguridad: claves guardadas con hash `scrypt` y sal, tokens de sesión con expiración,
  límite de peticiones por IP y bloqueo temporal ante intentos de fuerza bruta.
- Pantalla pública: último llamado destacado con anuncio por voz, historial de llamados y
  cantidad en espera por servicio.
- Recuperación del turno: enlace privado, turnos guardados en el dispositivo y búsqueda por
  cédula o RIF con el PIN.
- **«Voy tarde»**, como en la caja del supermercado: el turno queda en pausa, los de atrás pasan y no
  se pierde el lugar. Al tocar **«Ya llegué»** es de nuevo el siguiente que le corresponde. Varios en
  pausa conservan entre ellos su orden original. La taquilla ve cuántos hay en pausa.
- **Voy tarde, Ya llegué y Cancelar turno piden el PIN**: tener el enlace no basta para cambiar un
  turno, y los PIN errados cuentan para el bloqueo.
- Datos semilla: 3 servicios y 2 taquillas.
- Validación de lo que se escribe, en el navegador y en el servidor (nombre, documento, PIN y
  contacto), con mensajes en español.
- Accesibilidad: letra grande, botones amplios, bordes visibles, textos cortos y sencillos.
- Documentación de la API con OpenAPI/Swagger.

**Fuera de alcance / limitaciones**

- Una sola clave de acceso compartida por los operadores (no hay usuarios individuales).
- El límite de peticiones se guarda en memoria: se reinicia al reiniciar el backend.
- No hay pantalla de administración para crear servicios o taquillas; se definen en el seed.
- SQLite con un solo proceso del backend. Para varias instancias habría que pasar a
  PostgreSQL y a un bus de mensajes (por ejemplo, Redis pub/sub) para los WebSocket.
- El envío por correo es simulado.
- Las pruebas automáticas cubren validaciones, seguridad básica y «Voy tarde», no toda la lógica de la
  cola.
- «Voy tarde» no tiene límite de tiempo: un turno en pausa no frena a nadie, pero queda abierto hasta
  que se cancele o la persona llegue.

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
| Seguridad     | scrypt (hashlib), tokens de sesión, rate limiting por IP |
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
| `OPERATOR_ACCESS_PASSWORD`| `Taquilla2026!`                    | Clave inicial de operadores (solo 1er arranque)|
| `MANAGER_PASSWORD`        | `Encargado2026!`                   | Clave del encargado                            |
| `SESSION_HOURS`           | `12`                               | Duración de la sesión del operador             |
| `RATE_LIMIT_PER_MINUTE`   | `300`                              | Peticiones a la API por minuto por IP          |
| `WS_MAX_PER_IP`           | `100`                              | Conexiones en vivo simultáneas por IP          |
| `MAX_FAILED_LOGINS`       | `5`                                | Intentos fallidos de clave antes del bloqueo   |
| `LOGIN_LOCKOUT_MINUTES`   | `15`                               | Duración del bloqueo por intentos fallidos     |
| `DATABASE_URL`            | `sqlite:///./data/filacero.db`     | Conexión SQLAlchemy                            |
| `CORS_ORIGINS`            | `*`                                | Orígenes permitidos, separados por coma        |

**Recursos de terceros** (declarados según la guía del evento)

- Librerías de código abierto: FastAPI, Pydantic, Starlette, Uvicorn, SQLAlchemy, HTTPX,
  React, React DOM, React Router y Vite.
- Imágenes de Docker: `python:3.13-slim`, `node:22-alpine`, `nginx:1.27-alpine`.
- Logo del Gobierno y MinCyT: tomado del instructivo oficial del Hackathon.
- Tipografías del sistema; sin fuentes ni iconos externos. `/docs` carga Swagger UI desde un CDN.
- Asistente de inteligencia artificial usado en el desarrollo: Claude Code.

## Instalación y despliegue

### Preparar un equipo desde cero

Con Docker solo hacen falta Git, Docker y Compose. En Canaima, Debian, Ubuntu o Mint:

```bash
sudo apt update
sudo apt install git docker.io docker-compose
sudo systemctl enable --now docker
sudo usermod -aG docker $USER   # cerrar sesión y volver a entrar
```

El grupo `docker` da permisos equivalentes a administrador; en un equipo compartido, omita esa línea
y anteponga `sudo` a los comandos de Docker. Si `docker compose` no existe, la distribución trae la
versión anterior, `docker-compose` (con guion), con la que este proyecto no se ha probado.

### Con Docker (un solo comando)

1. Clonar el repositorio:
   ```bash
   git clone https://gitlab.nube.gob.ve/desarrollo-de-productos-minimos-viables-de-software/zulia/34088147/fila_cero.git
   cd fila_cero
   ```
2. (Opcional) Configurar variables: `cp .env.example .env` y editar.
3. Levantar todo:
   ```bash
   docker compose up --build
   ```
4. Abrir:
   - Aplicación: <http://localhost:8080>
   - Documentación de la API (Swagger): <http://localhost:8080/docs>

Si la construcción no logra descargar dependencias (por ejemplo, con una VPN activa), use
`BUILD_NETWORK=host docker compose up --build`.

Para probar desde un teléfono en la misma red, usa la IP del computador:
`http://<IP-del-PC>:8080`.

Para reiniciar los datos: `docker compose down -v`.

### Datos de demostración

Con el sistema en marcha, este comando carga datos ficticios (turnos en espera y dos taquillas atendiendo).
Requiere Python 3 en el equipo:

```bash
python3 scripts/demo_data.py
```

Para empezar de cero: `docker compose down -v` y volver a levantar.

### Si Docker no puede crear la red (Canaima GNU/Linux)

Si al levantar aparece `failed to create network ... iptables failed`, use el archivo que trabaja
con la red del equipo y no crea redes de Docker:

```bash
docker compose -f docker-compose.host.yml up --build
```

La aplicación queda igualmente en <http://localhost:8080>. Para detenerla:
`docker compose -f docker-compose.host.yml down`. Esta modalidad es solo para Linux.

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

### Pruebas

```bash
docker compose run --rm --no-deps -v "$PWD/backend/tests:/app/tests:ro" backend python -m unittest discover -s tests -t .
```

En equipos donde Docker no puede crear redes, agregue `-f docker-compose.host.yml` después de
`docker compose`.

### Pantallas

| Ruta          | Para quién        | Qué hace                                             |
|---------------|-------------------|------------------------------------------------------|
| `/`           | Ciudadano         | Inicio y turnos guardados en el dispositivo          |
| `/solicitar`  | Ciudadano         | Pedir turno                                          |
| `/turno/:id`  | Ciudadano         | Estado en vivo del turno y avisos                    |
| `/consultar`  | Ciudadano         | Recuperar el turno con documento y PIN               |
| `/operador`   | Operador          | Inicio de sesión (taquilla + clave) y panel          |
| `/encargado`  | Encargado         | Cambiar la clave de acceso de los operadores         |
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

**Credenciales de prueba**

| Rol       | Clave            | Dónde                    |
|-----------|------------------|--------------------------|
| Operador  | `Taquilla2026!`  | `/operador`              |
| Encargado | `Encargado2026!` | `/encargado`             |

Se cambian con las variables `OPERATOR_ACCESS_PASSWORD` y `MANAGER_PASSWORD` antes del
primer arranque. Una vez en marcha, el encargado cambia la clave de operadores desde
`/encargado`.

**Documentos de prueba**: el ciudadano no necesita credenciales.

| Tipo     | Prefijos   | Formato                     | Ejemplo        |
|----------|------------|-----------------------------|----------------|
| Cédula   | V, E       | 5 a 9 dígitos               | V-12345678     |
| RIF      | V, E, J, G | 9 dígitos (8 + verificador) | J-31234567-8   |

**Recorrido de demostración**

1. Abre `/pantalla` en una ventana (la "TV").
2. En otra ventana o en el teléfono, pide 4 o 5 turnos de *Información General* con
   documentos distintos y deja abierto el último (`/turno/...`).
3. En `/operador` elige *Taquilla 1*, ingresa la clave `Taquilla2026!` → **Llamar siguiente**. La pantalla anuncia el turno y,
   cuando al último le quedan 3 personas delante, su teléfono muestra el aviso de proximidad.
4. **Atendido** → **Llamar siguiente** hasta llegar a ese turno: el ciudadano recibe
   "¡Es tu turno! … dirígete a Taquilla 1".
5. Cierra la pestaña del ciudadano o desactiva la red y vuelve a abrir `/consultar` con su
   documento y PIN: el turno se recupera con el estado actualizado.
6. En `/encargado`, con `Encargado2026!`, cambia la clave de acceso: el operador queda fuera
   y debe entrar con la nueva clave.

### Endpoints principales

La documentación interactiva completa está en `/docs` (Swagger) y en `/openapi.json`.

| Método | Ruta                                    | Descripción                                                     |
|--------|-----------------------------------------|-----------------------------------------------------------------|
| GET    | `/api/services`                         | Servicios con cantidad en espera                                |
| POST   | `/api/tickets`                          | Pedir turno. `409` si ya hay uno activo (`ticket_id` solo con su PIN) |
| GET    | `/api/tickets/{id}`                     | Estado del turno (posición, espera, atendiendo ahora)           |
| POST   | `/api/tickets/lookup`                   | Turnos activos con documento y PIN                              |
| GET    | `/api/tickets/{id}/notifications`       | Historial de avisos del turno                                   |
| POST   | `/api/tickets/{id}/hold`                | «Voy tarde»: pausar sin perder el lugar (pide el PIN)           |
| POST   | `/api/tickets/{id}/resume`              | «Ya llegué»: volver a la cola (pide el PIN)                     |
| POST   | `/api/tickets/{id}/cancel`              | Cancelar un turno en espera (pide el PIN)                       |
| GET    | `/api/counters`                         | Taquillas activas (para el inicio de sesión)                    |
| POST   | `/api/auth/login`                       | `{counter_id, password}` → token de sesión del operador         |
| GET    | `/api/auth/me`                          | 🔒 Sesión actual                                                |
| POST   | `/api/auth/logout`                      | 🔒 Cerrar sesión                                                |
| POST   | `/api/auth/access-password`             | `{manager_password, new_password}` → cambia la clave de acceso  |
| GET    | `/api/operator/counter`                 | 🔒 Turno en atención y cola de la taquilla de la sesión         |
| POST   | `/api/operator/call-next`               | 🔒 Llamar al siguiente turno                                    |
| POST   | `/api/operator/recall`                  | 🔒 Re-llamar el turno actual                                    |
| POST   | `/api/operator/serve`                   | 🔒 Marcar como atendido                                         |
| POST   | `/api/operator/absent`                  | 🔒 Marcar como ausente                                          |
| GET    | `/api/board`                            | Últimos llamados y espera por servicio                          |
| WS     | `/ws/tickets/{id}`                      | Mensajes `status` y `notification` de un turno                  |
| WS     | `/ws/board`                             | Mensaje `board` en cada cambio de la cola                       |

🔒 = requiere `Authorization: Bearer <token>` obtenido en `/api/auth/login`. La taquilla
se toma de la sesión, así que un operador solo puede actuar sobre la suya.

Ejemplo:

```bash
curl -X POST http://localhost:8080/api/tickets \
  -H "Content-Type: application/json" \
  -d '{"service_id": 1, "document_type": "CEDULA", "document_prefix": "V",
       "document_number": "12345678", "name": "María Pérez", "pin": "4821",
       "contact_channel": "web"}'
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

### Seguridad

- **Claves**: nunca se guardan en texto plano; se almacenan con `scrypt` (sal aleatoria por
  clave) y se comparan en tiempo constante.
- **Sesiones**: token aleatorio de 256 bits; en la base solo se guarda su SHA-256. Expiran a
  las 12 h y se invalidan todas al cambiar la clave de acceso.
- **Fuerza bruta**: tras 5 claves incorrectas desde una IP (operador o encargado), esa IP queda
  bloqueada 15 minutos (`429` con `Retry-After`), incluso si luego usa la clave correcta.
- **PIN del turno**: se guarda con `scrypt`. Sin él, conocer una cédula ajena no permite ver
  ni cancelar su turno. Tras 5 fallos se bloquean la IP y el documento por 15 minutos.
- **Límite de peticiones**: 300 peticiones por minuto a la API y 100 conexiones en vivo
  simultáneas por IP.
- **Cabeceras**: `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options` y
  `Referrer-Policy` desde nginx.
- **Cancelación**: el ciudadano cancela su propio turno; el operador marca como *ausente* a
  quien fue llamado y no se presentó.
- **CORS abierto (`*`)**: decisión consciente. La sesión viaja en la cabecera `Authorization`,
  no en cookies, y la aplicación se sirve desde un solo origen. En un despliegue público se
  restringe con `CORS_ORIGINS`.
- **API documentada en público**: `/docs` queda abierto porque el reto pide documentación
  OpenAPI/Swagger. Las rutas de operador siguen exigiendo sesión.
- **Pendiente para producción**: HTTPS (hoy las claves viajan sin cifrar en la red local) y
  ejecutar los contenedores con un usuario sin privilegios.
- **IP real**: nginx sobrescribe `X-Forwarded-For` con la IP del cliente y el backend no se
  publica fuera de Docker, así que la IP no se puede falsificar para saltar los límites.
- **Datos personales**: el ciudadano ve su turno solo con su enlace privado (UUID) o con su
  documento y PIN; el documento solo lo ve el operador autenticado.

### Notificaciones por Telegram (opcional)

1. Crea un bot con [@BotFather](https://t.me/BotFather) y copia el token en `.env`
   (`TELEGRAM_BOT_TOKEN=...`).
2. El ciudadano le escribe al bot y obtiene su *chat ID* (por ejemplo, con @userinfobot).
3. Al pedir el turno elige "Telegram" e ingresa su chat ID; los avisos le llegarán también
   por ese medio.

## Presentación

- [Diapositivas en PDF](docs/presentacion.pdf) ([versión editable](docs/presentacion.pptx))
- Generadas con python-pptx y LibreOffice, con asistencia de Claude Code.
- [Video](docs/presentacion.mp4): voz del participante; demostración grabada de la aplicación real
  con un guion automatizado, montada con ffmpeg y con reducción de ruido RNNoise
  ([modelo](https://github.com/GregorR/rnnoise-models)), con asistencia de Claude Code.
