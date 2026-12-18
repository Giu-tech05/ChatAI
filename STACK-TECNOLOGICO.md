# Stack tecnologico - ChatAI

## Frontend

- **React 19** e **React DOM** per l'interfaccia web.
- **TypeScript 7** per il codice e i contratti lato client.
- **Vite 8** e `@vitejs/plugin-react` per sviluppo e build.
- **CSS** scritto nel progetto per gli stili; non e' adottata una libreria di
  componenti UI.
- **Oxlint** per il linting e il compilatore TypeScript per il controllo dei
  tipi durante la build.
- **Node.js 22** e **npm** per installazione dipendenze, sviluppo e build.
- Il token di accesso viene conservato in `sessionStorage` del browser.

## Backend e API

- **Python 3.12**.
- **FastAPI** e **Uvicorn** per l'API REST e il server applicativo; la
  documentazione OpenAPI e' esposta da FastAPI.
- **Pydantic 2** e **pydantic-settings** per schemi, validazione e
  configurazione tramite variabili d'ambiente.
- **SQLAlchemy 2** per persistenza e ORM; **Alembic** per le migrazioni.
- **HTTPX** per le richieste HTTP ai provider AI.
- **python-multipart** per gli upload multipart.

## Database e persistenza

- In esecuzione diretta sul computer, il database predefinito e' **SQLite**.
- In Docker Compose viene usato **PostgreSQL 16**, collegato al backend con
  `psycopg` 3.
- L'immagine Compose e' `pgvector/pgvector:pg16`, ma lo schema applicativo
  attuale non usa tipi o query vettoriali: il recupero dei documenti e'
  lessicale.
- I file originali sono conservati nel filesystem privato configurato dal
  backend; Compose lo persiste nel volume `chatai-documents`. PostgreSQL usa il
  volume `chatai-postgres-data`.

## AI, ricerca e documenti

- Il provider predefinito e' **Ollama**, chiamato tramite la sua API nativa; il
  modello preconfigurato e' `qwen3.5:0.8b`.
- E' supportato anche un endpoint **OpenAI-compatible** raggiungibile solo
  dalla rete locale o privata. La chiave API e' opzionale e viene usata solo
  per questi endpoint; la validazione del backend rifiuta endpoint pubblici.
- Il flusso RAG corrente usa la ricerca lessicale per selezionare le fonti e
  localizzare le citazioni; per ogni documento recuperato fornisce al modello
  tutto il testo estratto, se rientra nel budget del contesto. In caso contrario
  la richiesta fallisce senza inviare testo parziale. Non genera o archivia
  embedding e non esegue ricerca semantica.
- L'estrazione supporta **PDF** (`pypdf`), **DOCX** (`python-docx`),
  **XLSX** (`openpyxl`) e **TXT**. L'indicizzazione in background usa le
  `BackgroundTasks` di FastAPI.
- **tiktoken** con encoding `cl100k_base` e' usato dall'API di conteggio token.

## Autenticazione e sicurezza

- **PyJWT** per i token di accesso.
- **pwdlib** con **Argon2** per l'hashing delle password.
- Autorizzazione applicativa basata su ruoli e proprieta' di conversazioni e
  documenti.

## Container, web server e CI

- **Docker** e **Docker Compose** per l'ambiente containerizzato.
- Backend: immagine `python:3.12-slim`.
- Frontend: build con `node:22-alpine`, servita da **Nginx**
  (`nginx:stable-alpine`); Nginx inoltra `/api/` al backend.
- Database: immagine PostgreSQL 16 sopra indicata.
- **GitHub Actions** esegue controlli di sicurezza sui percorsi, test backend,
  lint e build frontend e validazione della configurazione Compose.

## Test e controlli

- **pytest** per i test backend.
- **Oxlint** per il lint frontend.
- **TypeScript** e **Vite** per il controllo dei tipi e la build frontend.
- `scripts/ci.ps1` esegue localmente i controlli previsti dalla pipeline.

## Configurazioni di esecuzione

| Modalita' | Database | Provider AI | Frontend |
| :-- | :-- | :-- | :-- |
| Locale senza Docker | SQLite predefinito | Ollama sul computer o endpoint privato configurato | Vite |
| Docker Compose | PostgreSQL 16 | Ollama sul computer host o endpoint privato configurato | Nginx |

Il provider AI non e' incluso nei container. Per l'avvio Docker il backend
raggiunge Ollama sul computer host tramite `host.docker.internal`.
