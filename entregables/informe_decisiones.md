# Informe de decisiones — PB3 (MLOps)

**Proyecto:** Asistente de residuos de Madrid, publicado como servicio.
**URL de despliegue:** `https://<rellenar-tras-el-deploy>.onrender.com`

---

## 1. Dibujo del sistema desplegado

```text
Front Streamlit (local)
        │  HTTP  (API_BASE_URL = URL de Render, ?api_key=…)
        ▼
┌─────────────────────────────────────────────┐
│  Web Service (Render)  ·  una imagen Docker  │
│   FastAPI → agente PB2 → tools (RAG, API,    │
│   hora, visión)  ·  RAG + índice dentro      │
└─────────────────────────────────────────────┘
        │  DATABASE_URL                 │ GEMINI_API_KEY
        ▼                               ▼
  PostgreSQL (Render)              LLM (Gemini)
```

## 2. Contrato: qué es público y qué lleva api_key

- **Público:** `GET /health` y `GET /docs` (Swagger). Para poder entrar y ver el
  servicio sin credenciales.
- **Protegido con `api_key`:** `POST /ask`, `POST /approve`,
  `GET /threads/{id}/messages`. La clave va en query para poder probarla en Swagger.
- Códigos: 401 (sin clave / incorrecta), 503 (servicio sin `API_KEY`), 422 (body
  inválido), 429 (rate limit), 504 (timeout del turno).

## 3. Datos: Postgres vs MemorySaver

- En **PostgreSQL** vive el **historial de turnos cerrados** (`Conversation` y
  `Message`, unidos por `thread_id`). Sobrevive a reinicios y redeploys.
- El **checkpoint del grafo** (`MemorySaver`) está **en memoria del proceso**. Es una
  decisión consciente: llevar el checkpoint de LangGraph a Postgres queda fuera del
  alcance. **Consecuencia:** un reinicio del servicio pierde un HITL a medias (un plan
  propuesto y aún no aprobado). El historial ya guardado **no** se pierde. En la
  práctica no es grave: el usuario vuelve a preguntar y el turno se rehace.

## 4. Prueba de vida

1. Turno en la URL pública (`POST /ask` con `auto_aprobar=true`) → `done=true`.
2. `GET /threads/{id}/messages` → devuelve user + assistant.
3. **Redeploy** (o reinicio del servicio en Render).
4. El mismo `GET …/messages` **sigue devolviendo** el turno. ✅

URL enviada al profesorado: `https://<rellenar>.onrender.com`
(la API key de demo se entrega por el canal de entrega, no en el repo).

## 5. Conclusiones de arquitectura y coste

- **Piezas:** front en local, **un** Web Service (API + agente + RAG en el mismo
  contenedor) y un Postgres managed. La API va en un solo contenedor porque el agente
  y el RAG son dependencias directas de `/ask`: separarlos añadiría latencia de red y
  complejidad sin ganancia para esta escala.
- **Límite real notado:** _(rellenar con lo que viváis)_ — p. ej. **cold start** del
  free tier de Render (el servicio se duerme; la primera petición tarda ~30–60 s), o
  la **cuota del LLM** (varias llamadas por turno). Efecto en la demo: arrancar la URL
  un minuto antes.
- **Escalado:** el primer paso con más usuarios sería **subir de plan** (instancia que
  no se duerme, más RAM). **No** montamos varias réplicas ni colas: fuera de alcance.
- **Coste (orden de magnitud):**
  - Infra: free tier de Render (web + Postgres) = 0 €/mes mientras dure el free tier;
    un plan básico de pago ronda ~7 €/mes por servicio.
  - Tokens de un `/ask`: un turno hace varias llamadas al LLM (supervisor + RAG +
    síntesis). Con un modelo `flash-lite`, el orden es de **centenares a ~mil tokens**
    por turno → fracciones de céntimo por consulta.

## 6. Conclusiones de CI/CD

- **Antes de cada deploy comprobaríamos:** un test que **no** llama al LLM (p. ej. el
  contrato de la API con `PB2_FAKE_LLM=1`: 401, 422, health, historial) y un
  `docker build` que no rompe.
- **Secretos:** en el **panel de Render** (producción) y en el **`.env` local**
  (desarrollo). Nunca en el repo ni en los logs (el log no imprime la API key, la clave
  del LLM ni la connection string).
- **Despliegue actual:** push a `main` → Render **redespliega** solo. **Rollback:** en
  Render, volver al *deploy anterior* (Rollback) desde el historial de deploys.
- **Dev vs producción:** la diferencia son las **variables de entorno**: en local
  SQLite y claves de prueba; en Render, Postgres managed y las claves del panel. El
  código es el mismo.

## 7. Tres fallos y qué haríamos después

1. **HITL a medias se pierde en un reinicio** (MemorySaver en memoria). *Siguiente
   paso:* checkpointer de LangGraph en Postgres (fuera de alcance aquí).
2. **Cold start del free tier**: la primera petición tras un rato es lenta. *Siguiente
   paso:* subir de plan o un ping periódico.
3. **Rate limit en memoria por proceso**: con varias réplicas no sería consistente.
   *Siguiente paso:* mover el contador a Redis si algún día hay más de una instancia.

---

### Extra (opcional)
- SDD: el contrato HTTP (tabla de rutas y schemas) se fijó **antes** de escribir el
  código. Evidencia en este informe y en el README.
- Abstención del RAG y multimodal se pueden disparar desde Swagger en la URL pública.
