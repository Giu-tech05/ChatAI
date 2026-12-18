# Backend ChatAI

Backend REST basato su FastAPI e SQLAlchemy con registrazione, login JWT e
autorizzazioni per ruolo. Gestisce chat private, upload e indicizzazione di
documenti, categorie, citazioni RAG, feedback, segnalazioni e audit. Il
provider AI predefinito e' Ollama locale.

## Avvio locale

Dalla cartella principale del progetto:

```powershell
python -m venv backend\app\.venv
.\backend\app\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements-dev.txt
python -m uvicorn backend.app.main:app --reload
```

Il database predefinito e' SQLite (`chatai.db`). Copia `.env.example` nella
cartella principale come `.env` e imposta le variabili necessarie. Per creare
il primo amministratore, valorizza `CHATIA_ADMIN_EMAIL` e
`CHATIA_ADMIN_PASSWORD` (almeno 12 caratteri) prima del primo avvio. Il backend
crea l'account solo se quell'email non e' gia' registrata; non promuove account
esistenti. La chiave AI non va inserita nel codice.
In Docker Compose il seeding demo e' attivo di default: imposta
`CHATIA_DEMO_USER_PASSWORD` e `CHATIA_DEMO_CONTENT_MANAGER_PASSWORD` con
password di almeno 12 caratteri; per sicurezza e' consigliato usare valori
diversi. Crea `demo.user@example.test`
(ruolo `user`) e `demo.manager@example.test` (ruolo `content_manager`) senza
modificare gli account esistenti. A ogni avvio importa o aggiorna i file PDF,
DOCX, XLSX e TXT di `dati_test` nella categoria `Dati di test`; imposta
`CHATIA_SEED_TEST_DATA=false` per disattivare il seeding.

Se si avvia il backend direttamente e `CHATIA_JWT_SECRET` e' vuoto, il segreto
JWT viene generato casualmente a ogni avvio e i token precedenti non sono piu'
validi dopo un riavvio. Docker Compose richiede che `CHATIA_JWT_SECRET` sia
valorizzato in `.env` e non usa un valore predefinito. Imposta un segreto
persistente e privato, soprattutto in ambienti condivisi; non riutilizzare i
valori di esempio in produzione.
Per usare PostgreSQL, imposta `CHATIA_DATABASE_URL`, per esempio:

```powershell
$env:CHATIA_DATABASE_URL = "postgresql+psycopg://utente:password@localhost:5432/chatai"
```

All'avvio, Alembic applica lo schema; la migrazione iniziale aggiunge le nuove
tabelle e il proprietario alle conversazioni esistenti senza cancellare i
messaggi gia' salvati.

## Struttura del progetto

```text
ChatAI/
├── backend/              API FastAPI, logica applicativa e test backend
├── frontend/             Interfaccia React e TypeScript
├── dati_test/            Documenti di esempio importati da Docker Compose
├── docker-compose.yml    Avvio coordinato di database, API e frontend
├── .env.example          Modello di configurazione locale, senza segreti
└── README.md             Guida generale del progetto
```

Il backend e' suddiviso per responsabilita':

```text
backend/
├── app/
│   ├── ai/               Adattatori e integrazioni con i modelli AI
│   ├── domain/           Schemi e tipi del dominio
│   ├── infrastructure/   Database, modelli SQLAlchemy, impostazioni ed errori
│   ├── routers/          Endpoint HTTP e dipendenze delle API
│   ├── services/         Casi d'uso, chat, documenti, ricerca e bootstrap
│   ├── main.py           Creazione dell'app FastAPI e ciclo di avvio
│   ├── security.py       Hash password e gestione dei token
│   └── requirements.txt  Dipendenze runtime
├── alembic/              Configurazione e versioni delle migrazioni database
├── tests/                Test API, servizi, migrazioni e configurazione
├── Dockerfile            Immagine del backend
├── alembic.ini           Configurazione di Alembic
└── requirements-dev.txt  Dipendenze runtime e strumenti di test
```

All'interno di `app/`, i router traducono le richieste HTTP in operazioni dei
servizi; i servizi applicano le regole del caso d'uso e usano i modelli e gli
strumenti configurati in `infrastructure/`. `domain/` raccoglie gli schemi
condivisi, mentre `ai/` isola i diversi provider.

## API

- `GET /api/v1/health` - stato del processo (liveness).
- `GET /api/v1/health/ready` - verifica della connessione al database
  (readiness). Gli URL legacy `/health` e `/health/ready` restano disponibili.
- `POST /api/count`, `GET /api/count/{id}`, `GET /api/usage` e
  `GET /api/usage/{client_id}/tokens` - conteggio token esatto con encoding
  `cl100k_base` e statistiche aggregate. Sono conservati solo conteggi e
  metadati essenziali, non il testo inviato.
- `GET /api/health` - verifica rapida dell'API di conteggio token.
- `POST /api/v1/auth/register` e `POST /api/v1/auth/login` - registra e
  autentica un utente; usare il token restituito come `Authorization: Bearer`.
- `GET /api/v1/auth/me` - profilo dell'utente autenticato.
- `PATCH /api/v1/auth/me` - aggiorna il nome visualizzato dell'utente
  autenticato.
- `PUT /api/v1/auth/me/password` - cambia la password verificando quella
  attuale; la nuova password deve avere almeno 12 caratteri.
- `POST /api/v1/conversations` - crea una conversazione privata.
- `GET /api/v1/conversations` - elenca le conversazioni; usare
  `?include_archived=true` per includere quelle archiviate. Gli utenti vedono
  le proprie; l'amministratore puo' gestire tutte le conversazioni.
- `GET /api/v1/conversations/{id}` - recupera una conversazione.
- `PATCH /api/v1/conversations/{id}` - rinomina una conversazione.
- `POST /api/v1/conversations/{id}/archive` e `/restore` - archivia o ripristina.
- `DELETE /api/v1/conversations/{id}` - elimina la conversazione e i messaggi.
- `POST /api/v1/conversations/{id}/messages` - invia un messaggio, genera una
  risposta AI basata sui frammenti documentali pertinenti e restituisce entrambi
  i messaggi, incluse le citazioni. Il corpo puo' includere `document_ids` e/o
  `category_ids` per limitare le fonti dell'archivio condiviso.
- `GET /api/v1/conversations/{id}/messages` - legge lo storico della chat.
- `POST/GET /api/v1/conversations/{id}/attachments` - carica e consulta file
  PDF, DOCX, XLSX o TXT privati della conversazione.
- `GET /api/v1/conversations/{id}/attachments/{document_id}/content` scarica
  un allegato; `DELETE /api/v1/conversations/{id}/attachments/{document_id}`
  lo rimuove.
- `POST /api/v1/messages/{id}/reports` - segnala un messaggio appartenente a una
  propria chat.
- `PUT /api/v1/messages/{id}/feedback` - valuta una risposta AI da 1 a 5.
- `GET /api/v1/content/documents` e `POST /api/v1/content/documents` -
  API testuale mantenuta per compatibilita' con record/documenti precedenti.
- `GET/POST /api/v1/categories`, `PATCH/DELETE /api/v1/categories/{id}` -
  gestione delle categorie; creazione, modifica ed eliminazione richiedono il
  ruolo `content_manager` o `administrator`. La rinomina aggiorna i riferimenti
  ai documenti; l'eliminazione non elimina i documenti e conserva le altre
  categorie assegnate. Se un documento non ne ha altre, viene assegnato a
  `Senza categoria`, categoria di sistema non modificabile né eliminabile.
- `GET/POST /api/v1/documents`, `GET/PATCH/DELETE /api/v1/documents/{id}` -
  elenco paginato, upload multipart, lettura e aggiornamento metadati,
  eliminazione di documenti.
- `GET /api/v1/documents/{id}/content` - download autenticato del file
  originale.
- `PUT /api/v1/documents/{id}/file` - sostituisce il file originale, conserva
  una revisione dei dati precedenti e avvia la reindicizzazione.
- `POST /api/v1/documents/{id}/reindex`, `POST .../revoke` e
  `POST .../restore` - indicizzazione, revoca e ripristino.
- `GET /api/v1/search?query=...` - ricerca testuale nelle fonti indicizzate e
  nei messaggi accessibili all'utente.
- `GET /api/v1/content/flagged-conversations` e
  `GET /api/v1/content/flagged-conversations/{id}/messages` - cronologia in
  sola lettura limitata alle chat con segnalazioni aperte o in revisione.
- `GET /api/v1/moderation/reports` e
  `PATCH /api/v1/moderation/reports/{id}` - coda e revisione per moderatori e
  amministratori; la cronologia collegata e' disponibile da
  `GET /api/v1/moderation/reports/{id}/history`.
- `/api/v1/admin/users`, `/api/v1/admin/settings` e
  `/api/v1/admin/audit-logs` - gestione utenti/ruoli, impostazioni del modello,
  policy di retention e registro di audit, riservati agli amministratori.
- `PATCH /api/v1/admin/conversations/{id}/owner` - trasferisce una chat, ad
  esempio per assegnare allo storico esistente un proprietario dopo
  l'aggiornamento.
- `POST /api/v1/admin/retention/purge` - elimina i messaggi piu' vecchi della
  policy configurata; la policy e' disattivata quando `history_retention_days`
  e' 0.
- `GET /docs` - documentazione OpenAPI interattiva.

Le risposte di errore JSON hanno la forma
`{ "code", "message", "detail", "request_id" }`; `detail` mantiene la forma
preesistente per compatibilità. L'identificativo è presente anche nell'header
`X-Request-ID`. Gli errori di validazione non includono i valori inviati.
La readiness controlla attualmente solo il database: non certifica la
disponibilità di Ollama, dello storage o dell'indice documentale.

I ruoli sono `user`, `administrator`, `content_manager` e `moderator`.
L'account AI e' registrato nell'audit come attore di sistema, non e' un account
con password. Il gestore dei contenuti puo' leggere solo le chat segnalate;
moderatori e amministratori possono consultare il contesto delle segnalazioni.

Per impostazione predefinita `CHATIA_AI_API_MODE=ollama`: il provider usa
l'API nativa `/api/chat` e disattiva l'output di ragionamento (`think: false`),
così il modello restituisce il testo della risposta. Da Docker, la base URL
predefinita è `http://host.docker.internal:11434/v1`; il backend rimuove il
suffisso `/v1` per chiamare gli endpoint nativi di Ollama. Per un altro
endpoint OpenAI-compatible nella rete privata, imposta
`CHATIA_AI_API_MODE=openai_compatible`; in quel caso il backend usa
`/chat/completions` e, se necessario, `CHATIA_AI_API_KEY`.
Prima di generare una risposta con fonti, il backend verifica che l'endpoint
sia raggiungibile e che il modello configurato sia disponibile. Usa solo
Ollama o endpoint compatibili nella rete locale/privata: domande, documenti e
risposte non devono essere inviati a provider AI pubblici.
`CHATIA_AI_TIMEOUT_SECONDS`, `CHATIA_AI_TEMPERATURE` e
`CHATIA_AI_CONTEXT_CHARACTERS` configurano timeout, generazione e budget del
contesto. `CHATIA_AI_MAX_RETRIEVAL_CHUNKS` controlla quanti frammenti al massimo
vengono forniti al modello. Se il provider non risponde, l'API restituisce un
errore senza salvare una coppia di messaggi incompleta.

I formati accettati sono PDF, DOCX, XLSX e TXT; OCR non e' incluso. Il limite
predefinito per il file originale e' 1 MiB, configurabile con
`CHATIA_MAX_UPLOAD_SIZE_BYTES`. Il testo estratto e' limitato a 8.000 caratteri
per file (`CHATIA_MAX_DOCUMENT_TEXT_CHARACTERS`): i file oltre soglia vengono
segnalati come non elaborabili, senza indicizzare testo parziale. Quando si
usa un documento come fonte, il prompt include tutto il testo estratto e non
solo i frammenti usati per trovarlo; il modello può ragionare sull'intero
contenuto. Se i documenti completi e la cronologia superano
`CHATIA_AI_CONTEXT_CHARACTERS`, l'API restituisce un errore esplicito senza
inviare testo parziale. Riduci le fonti o la cronologia, oppure aumenta il
budget del contesto.
`CHATIA_DOCUMENT_STORAGE_DIR` indica una directory privata fuori dalle
directory pubbliche del frontend. Il nome fisico dei file e' generato dal
backend. Gli stati di elaborazione sono `uploaded`, `processing`, `ready` ed
`error`; in caso di errore il dettaglio diagnostico e' disponibile nella
scheda del documento. Gli allegati caricati in chat sono limitati alla
conversazione proprietaria: non compaiono nell'archivio condiviso e non
possono essere usati da altre chat. Sono inclusi nella ricerca della propria
conversazione anche quando si applicano filtri all'archivio condiviso.

L'indicizzazione iniziale usa frammenti testuali con riferimenti a pagina,
paragrafo, riga o foglio/celle. La ricerca e' lessicale; i frammenti individuano
le fonti e le posizioni delle citazioni, mentre al modello viene fornito il
testo estratto completo di ciascun documento recuperato, entro il budget del
contesto. Non richiede API esterne o embedding hosted. I documenti attivi
dell'archivio sono condivisi tra gli utenti autenticati,
come assunzione iniziale dello SRS. Il provider viene chiamato anche quando il
retrieval non trova frammenti pertinenti; in tal caso la risposta non include
citazioni documentali e il modello viene istruito a non dichiarare di aver
consultato documenti.

I timestamp vengono serializzati in UTC con fuso esplicito; il browser li
visualizza nel fuso orario locale. Le API admin e content management sono
utilizzabili tramite `/docs` aggiungendo l'header Bearer.

## Docker

Il `docker-compose.yml` nella cartella principale avvia PostgreSQL, questo
backend e il frontend Nginx. Dalla cartella principale del progetto, creare
`.env` senza sovrascriverne uno esistente:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Impostare in `.env` almeno `CHATIA_POSTGRES_PASSWORD` (solo lettere, numeri e
trattini), `CHATIA_JWT_SECRET` e, per creare il primo amministratore,
`CHATIA_ADMIN_EMAIL` con `CHATIA_ADMIN_PASSWORD` (almeno 12 caratteri). Il
backend accetta anche i nomi `CHATIA_BOOTSTRAP_ADMIN_EMAIL` e
`CHATIA_BOOTSTRAP_ADMIN_PASSWORD`. Impostare anche
`CHATIA_DEMO_USER_PASSWORD` e `CHATIA_DEMO_CONTENT_MANAGER_PASSWORD` (almeno
12 caratteri ciascuna; e' consigliato che siano diverse) per creare gli account
demo. Compose importa i documenti
da `dati_test` a ogni avvio dell'API; i file originali sono montati in sola
lettura e copiati nel volume persistente dei documenti. Per ambienti diversi
dallo sviluppo impostare `CHATIA_SEED_TEST_DATA=false`. Avviare i container:

```powershell
docker compose up --build -d
docker compose ps
```

Il frontend è su `http://localhost:8080`; inoltra le richieste `/api/` al
backend. L'API è esposta anche su `http://localhost:8000` e la documentazione
interattiva su `http://localhost:8000/docs`. Verificare l'avvio con:

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
docker compose logs --tail=100 api
```

PostgreSQL è esposto sulla porta `5432`; database e documenti persistono nei
volumi `chatai-postgres-data` e `chatai-documents`. `docker compose down` ferma
i container e conserva i dati; `docker compose down -v` elimina anche i volumi.

Il provider AI non è incluso nei container. Per la configurazione predefinita,
avviare Ollama sul computer host, scaricare il modello con
`ollama pull qwen3.5:0.8b` e mantenere `CHATIA_AI_BASE_URL` su
`http://host.docker.internal:11434/v1`. La readiness dell'API verifica solo
PostgreSQL, non la connessione a Ollama. I valori `.env.example` sono per uso
locale, non per produzione.

## Test

```powershell
python -m pytest backend\tests
```

## Limiti attuali

Questa base implementa l'autenticazione password/JWT, i ruoli e i flussi API
principali, ma non e' ancora pronta per la produzione. MFA/SSO, rate limiting,
verifica email, OCR, coda durevole per i job di indicizzazione, ricerca
semantica/embedding locale, backup pianificati e protezione CSRF/sessione con
cookie HttpOnly restano da realizzare. Il modello viene interrogato anche se
la ricerca non trova fonti documentali: in quel caso riceve la domanda e la
cronologia, ma non vengono restituite citazioni documentali. La configurazione
del provider principale accetta solo endpoint nella rete locale o privata.