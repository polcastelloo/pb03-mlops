# ♻️ Residuos de Madrid — API (PB3 · MLOps)

**Project Break 3.** El agente multiagente del PB2, **publicado como servicio**:
FastAPI + PostgreSQL + Docker + Render, con un front Streamlit que consume la URL
pública. Tercera pieza: **RAG (PB1) → Agente (PB2) → este servicio (PB3)**.

```text
Front Streamlit (local)
        │  HTTP   API_BASE_URL
        ▼
FastAPI + agente PB2 + RAG        ← una imagen Docker (en Render)
        │  /health /docs /ask /approve /threads/{id}/messages
        ▼
PostgreSQL (Render)
```

El RAG sigue siendo una **tool** del agente. El grafo del PB2 **no se reescribe**:
se mete detrás de la API.

---

## Endpoints

| Método | Ruta | api_key | Qué hace |
|--------|------|:-------:|----------|
| GET | `/health` | no | Pulso + tipo de almacenamiento |
| GET | `/docs` | no | Swagger |
| POST | `/ask` | **sí** | Un turno del agente |
| POST | `/approve` | **sí** | HITL: aprobar / rechazar |
| GET | `/threads/{thread_id}/messages` | **sí** | Historial (Postgres) |

Códigos: sin clave → **401**; sin `API_KEY` configurada → **503**; body inválido →
**422**; exceso de peticiones → **429**; turno demasiado largo → **504**.

**Contrato:**
- `AskIn`: `pregunta`, `thread_id`, `auto_aprobar` (def. `true`).
- `AskOut`: `respuesta`, `thread_id`, `done`, `pendiente_hitl`, `error`.
- `ApproveIn`: `thread_id`, `aprobado`.
- `MessageOut`: `role`, `content`.

---

## Arrancar en local

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate en Mac/Linux)
pip install -r requirements.txt
copy .env.example .env          # pon GEMINI_API_KEY y API_KEY
```

### La API

```bash
uvicorn app:app --reload
```

- Swagger: `http://127.0.0.1:8000/docs`
- `/health` y `/docs` abren sin clave. El resto pide `?api_key=...`.

**Base de datos en local:** por defecto usa **SQLite** (`pb03_local.db`), cómodo para
desarrollar. Para usar PostgreSQL de verdad en local, levanta uno con Docker y pon
`DATABASE_URL` en el `.env`:

```bash
docker run --name pb03-pg -e POSTGRES_PASSWORD=pb03 -e POSTGRES_DB=pb03 -p 5432:5432 -d postgres
# .env:
# DATABASE_URL=postgresql://postgres:pb03@localhost:5432/pb03
```

### El front (cliente HTTP)

En otra terminal:

```bash
# front/.env  ->  API_BASE_URL=http://127.0.0.1:8000   y   API_KEY=la_misma
streamlit run front/streamlit_app.py
```

El front solo habla HTTP: **no importa `graph.py` ni ejecuta tools.**

---

## Docker (local)

```bash
docker build -t pb03 .
docker run -p 8000:8000 --env-file .env pb03
# /health responde en http://127.0.0.1:8000/health
```

La imagen lleva la API, el agente y el **RAG con su índice** (`output/chroma_db`) dentro.
Escucha en `0.0.0.0` y en `${PORT:-8000}` (Render inyecta `PORT`).

---

## Render (producción)

1. **PostgreSQL** (New → PostgreSQL). Copia su *Internal Database URL*.
2. **Web Service** (New → Web Service) desde el repo de GitHub, runtime **Docker**.
3. Variables de entorno en el panel del servicio:
   - `DATABASE_URL` (la de Postgres; el código normaliza `postgres://`)
   - `API_KEY`
   - `GEMINI_API_KEY`
   - `CORS_ORIGINS=*`
   - `ASK_TIMEOUT_SECONDS=300`
   - `RATE_LIMIT_PER_MINUTE=30`
4. Deploy. `https://<servicio>.onrender.com/docs` y `/health` abren.
5. El push a `main` **redespliega** solo (auto-deploy).

Los secretos van **solo en el panel de Render y en el `.env` local**, nunca en el repo.

**Prueba de vida:** un turno en la URL pública → redeploy → `GET …/messages` sigue
devolviendo ese turno (el historial está en Postgres, no en el proceso).

---

## Qué sobrevive a un reinicio

El **historial** (Postgres) sobrevive. El **checkpoint del grafo** (`MemorySaver`) está
en memoria: un reinicio pierde un HITL a medias. Es una decisión consciente (ver
`entregables/informe_decisiones.md`).

---

## Estructura

```text
pb03-mlops/
├── app.py              # API FastAPI (rutas)
├── schemas.py          # contrato Pydantic
├── security.py         # api_key + rate limit
├── config.py           # DB, API key, timeout, CORS, límites
├── Dockerfile
├── src/
│   ├── db.py           # engine, create_all, acceso
│   ├── models.py       # Conversation, Message (SQLModel)
│   ├── agent.py        # procesar_turno / aprobar_plan  (PB2)
│   ├── graph.py        # grafo del PB2
│   └── tools/          # allowlist del PB2
├── rag/                # RAG del PB1/PB2 (dentro de la imagen)
├── output/chroma_db/   # índice vectorial ya construido
├── front/
│   └── streamlit_app.py  # cliente HTTP
└── entregables/
    └── informe_decisiones.md
```
