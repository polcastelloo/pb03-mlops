# Guión de la presentación — PB3 (MLOps) · ~10 min

> La demo se hace **contra la URL de Render** (no localhost). Grábalo después
> de desplegar. Arranca la URL 1 min antes (el free tier se duerme).
> URL pública: `https://<rellenar>.onrender.com`

---

## PARTE A — Producto (~4 min)

1. **El problema, en una frase + la URL.**
   > "Un asistente de residuos de Madrid. Antes corría en mi portátil; ahora
   > está publicado en esta URL y cualquiera puede usarlo." (enseña la URL)

2. **Demo en el front (contra Render).**
   - Abre el front Streamlit (apuntando a la URL de Render).
   - Pregunta: *"¿Cómo reciclo el aceite y dónde hay un punto limpio en Retiro?"*
   - Enseña la respuesta.

3. **Historial.**
   > "El historial no está en memoria del front: sale de la base de datos, por
   > `GET /threads/.../messages`." (crea nueva conversación y enseña que el hilo anterior sigue)

4. **HITL.**
   - Haz una pregunta, y en la barra lateral pulsa **Aprobar** (o Rechazar).
   > "Hasta que un humano no aprueba, no se cierra el turno."

---

## PARTE B — Técnico (~6 min)

1. **Swagger de la URL pública.**
   > "La documentación viva, en `/docs` de la URL de Render. Abre sin clave."

2. **`/health` y un 401.**
   - Enseña `/health` → dice `storage: postgres`.
   > "Y si llamo a `/ask` sin api_key, da 401. Las rutas de datos están protegidas."

3. **Dónde está el agente.**
   > "`POST /ask` llama a `procesar_turno`, el agente del PB2. El front NO importa
   > el grafo: solo habla HTTP. El agente vive dentro de la API."

4. **PostgreSQL.**
   > "Dos tablas, Conversation y Message, unidas por thread_id. Lo importante:
   > hago un turno, redesplego el servicio, y el historial SIGUE ahí. En memoria
   > solo está el checkpoint del grafo (MemorySaver); eso sí se perdería en un reinicio."

5. **Dockerfile.**
   > "Una sola imagen con la API, el agente y el RAG con su índice dentro.
   > Escucha en 0.0.0.0 y en el puerto que inyecta Render (`PORT`)."

6. **Variables en Render.**
   > "Las claves (API_KEY, GEMINI_API_KEY, DATABASE_URL) van en el panel de
   > Render, nunca en el repo." (enseña el panel SIN mostrar los valores)

7. **Conclusiones.**
   > "Un límite real que noté: _(cold start del free tier / cuota del LLM)_ y su
   > efecto en la demo. Coste: infra en free tier ~0€, y un `/ask` gasta unos
   > centenares de tokens. CI/CD: antes de desplegar comprobaría un test sin LLM
   > y un `docker build`; despliego con push a `main` y el rollback es volver al
   > deploy anterior en Render."

8. **3 fallos conocidos** (los del informe): HITL a medias se pierde en reinicio,
   cold start, rate limit en memoria por proceso.

---

## Frase de cierre

> "Es el mismo agente del PB2, pero ahora publicado: Swagger enseña el contrato,
> Postgres guarda el historial, Docker y Render lo sirven, y el front habla con
> esa URL. RAG → agente → servicio en producción."
