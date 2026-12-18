# ChatAI

Applicazione web conversazionale con chat AI, gestione documenti, memoria
personale e strumenti amministrativi. Lo stack effettivamente in uso e'
documentato in [STACK-TECNOLOGICO.md](./STACK-TECNOLOGICO.md).

## Git, GitHub CLI e pipeline

Il repository esclude `.env`, database locali, documenti caricati, virtualenv,
dipendenze e build output. `.env.example` contiene solo impostazioni d'esempio e
campi segreti vuoti: crea `.env` localmente e non aggiungerlo a Git. Non inserire
chiavi, password o dati reali nel codice o nei workflow.

Su Windows installa GitHub CLI, poi autenticalo nel browser:

```powershell
winget install --id GitHub.cli --exact
gh auth login --hostname github.com --web
```

Prima di preparare il commit iniziale:

```powershell
git init -b main
git check-ignore -v .env
python scripts/check_git_safety.py
git status --short --ignored
git add .
python scripts/check_git_safety.py
git diff --cached --name-only
```

Controlla l'elenco dei file staged prima di creare il commit. Per creare un
repository GitHub **privato** e collegarlo senza effettuare automaticamente il
push, sostituisci `OWNER` con il tuo account o organizzazione:

```powershell
gh repo create OWNER/ChatAI --private --source=. --remote=origin
git push -u origin main
```

La pipeline [CI](.github/workflows/ci.yml) parte su push e pull request:
controlla i percorsi sensibili, esegue i test backend, lint e build frontend e
valida Docker Compose. Dopo aver installato le dipendenze documentate sopra,
puoi eseguire localmente gli stessi controlli con:

```powershell
.\scripts\ci.ps1
```

## Avvio completo con Docker

Docker Compose avvia PostgreSQL, backend FastAPI e frontend React. Su Windows,
assicurati che Docker Desktop sia avviato.

1. Dalla cartella principale, crea `.env` solo se non esiste già:

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. Aggiorna `.env` senza sovrascrivere le tue altre impostazioni: imposta
   `CHATIA_POSTGRES_PASSWORD` (solo lettere, numeri e trattini),
   `CHATIA_JWT_SECRET`, `CHATIA_ADMIN_EMAIL` e `CHATIA_ADMIN_PASSWORD`.
   Le password admin e demo devono contenere almeno 12 caratteri. Imposta
   anche `CHATIA_DEMO_USER_PASSWORD` e
   `CHATIA_DEMO_CONTENT_MANAGER_PASSWORD`: Compose crea gli account
   `demo.user@example.test` (ruolo `user`) e
   `demo.manager@example.test` (ruolo `content_manager`) senza modificare le
   password di account gia' presenti. I file supportati in `dati_test` vengono
   importati nella categoria `Dati di test` all'avvio dell'API; la cartella e'
   montata in sola lettura. Il seeding e' attivo in Compose per impostazione
   predefinita; per disattivarlo imposta `CHATIA_SEED_TEST_DATA=false`.
   Per usare l'Ollama
   installato sul computer, imposta `CHATIA_AI_BASE_URL` a
   `http://host.docker.internal:11434/v1` (non `localhost`) e lascia
   `CHATIA_AI_API_MODE=ollama`.
3. Avvia l'applicazione:

   ```powershell
   docker compose up --build -d
   ```

4. Controlla che i servizi siano avviati e pronti:

   ```powershell
   docker compose ps
   Invoke-RestMethod http://localhost:8000/api/v1/health
   Invoke-RestMethod http://localhost:8000/api/v1/health/ready
   ```

5. Apri <http://localhost:8080>. La documentazione API è su
   <http://localhost:8000/docs>.

La configurazione d'esempio usa Ollama installato sul computer host
(`host.docker.internal:11434`) e il modello `qwen3.5:0.8b`. Avvia Ollama sul
computer e scarica il modello, se non è già presente:

```powershell
ollama pull qwen3.5:0.8b
```

Il database, API e frontend sono containerizzati; Ollama resta un servizio
separato sul computer host. Verifica che il modello sia disponibile prima di
inviare messaggi.
Il servizio Ollama deve essere raggiungibile dai container; se la connessione
fallisce, controlla l'indirizzo di ascolto di Ollama e le regole del firewall.
Mantieni il provider AI su Ollama o su un endpoint Ollama compatibile nella
rete locale/privata: le domande, i documenti e le risposte non devono essere
inoltrati a servizi AI pubblici.

Il frontend su `http://localhost:8080` inoltra `/api/` al container API, quindi
non serve configurare CORS o `VITE_API_BASE_URL` per l'avvio Docker. La porta
`8000` espone l'API direttamente per `/docs` e i controlli health; `5432`
espone PostgreSQL per strumenti locali. Nginx accetta upload fino a 1 MiB
più il margine per i campi multipart; il limite effettivo del file resta
`CHATIA_MAX_UPLOAD_SIZE_BYTES`.

I file caricati sono salvati nel volume Docker `chatai-documents`, separato
dallo storage del database e non esposto dal web server. La dimensione massima
predefinita e' 1 MiB (`CHATIA_MAX_UPLOAD_SIZE_BYTES`); il testo estratto non
puo' superare 8.000 caratteri per file
(`CHATIA_MAX_DOCUMENT_TEXT_CHARACTERS`). Per ogni documento recuperato come
fonte, il prompt include tutto il testo estratto, non solo il frammento usato
per trovarlo; il modello può ragionare sull'intero contenuto. Se i documenti
completi e la cronologia superano il budget configurato, l'API restituisce un
errore invece di inviare testo parziale: restringi i filtri o la cronologia,
oppure aumenta `CHATIA_AI_CONTEXT_CHARACTERS`. Timeout, temperatura, budget del contesto e
numero massimo di frammenti usati per il recupero sono configurabili con
`CHATIA_AI_TIMEOUT_SECONDS`, `CHATIA_AI_TEMPERATURE`,
`CHATIA_AI_CONTEXT_CHARACTERS` e `CHATIA_AI_MAX_RETRIEVAL_CHUNKS`.

Per vedere lo stato dei servizi e i log:

```powershell
docker compose ps
docker compose logs --tail=100 api
docker compose logs -f frontend
```

Se l'API non diventa `healthy`, controlla i log con
`docker compose logs --tail=200 api` e `docker compose logs --tail=200 db`.
La readiness controlla il database, non Ollama: l'applicazione può avviarsi
anche se il provider AI non è raggiungibile, ma la chat non genererà risposte
finché Ollama non è attivo.

Arresta i container mantenendo i dati con `docker compose down`. I dati
PostgreSQL restano nel volume `chatai-postgres-data`; **non** usare
`docker compose down -v` se vuoi conservarli.

## Avvio completo in locale senza Docker

Queste istruzioni avviano Ollama, il backend FastAPI e il frontend React
direttamente su Windows. Esegui i comandi da PowerShell.

### Prerequisiti

- Python installato e disponibile nel terminale.
- Node.js e npm.
- Ollama installato e in esecuzione.

### 1. Verifica il modello Ollama

Controlla i modelli installati:

```powershell
ollama list
```

Se `qwen3.5:0.8b` non compare, scaricalo:

```powershell
ollama pull qwen3.5:0.8b
```

Usa in seguito il nome riportato nella colonna `NAME`, non l'ID del modello.

### 2. Configura il provider AI

Nella cartella principale del progetto, crea `.env` copiando
[`.env.example`](<./.env.example>) se non esiste già:

```powershell
Copy-Item .env.example .env
```

Apri `.env` e imposta queste variabili per Ollama locale:

```env
CHATIA_AI_BASE_URL=http://localhost:11434/v1
CHATIA_AI_API_MODE=ollama
CHATIA_AI_MODEL=qwen3.5:0.8b
CHATIA_AI_API_KEY=
```

Se hai già un `.env`, modifica solo queste righe e conserva le altre
impostazioni. `ollama` usa l'API nativa e il controllo `think: false`;
per un endpoint OpenAI-compatible privato, imposta
`CHATIA_AI_API_MODE=openai_compatible`. Non inserire il nome o l'ID del modello
in `CHATIA_AI_API_KEY`.
Senza Docker il backend usa SQLite per impostazione predefinita, quindi non
serve configurare PostgreSQL o `CHATIA_POSTGRES_PASSWORD`.

Per abilitare l'amministratore iniziale, imposta anche `CHATIA_ADMIN_EMAIL` e
`CHATIA_ADMIN_PASSWORD` nel `.env`; usa una password di almeno 12 caratteri.
L'account viene creato una sola volta all'avvio. Gli utenti normali possono
registrarsi dalla pagina iniziale del frontend; l'amministratore assegna gli
altri ruoli dalle API in <http://localhost:8000/docs>. Se nel database ci sono
chat create prima degli account, l'amministratore puo' riassegnarle tramite
`PATCH /api/v1/admin/conversations/{id}/owner`.

### 3. Avvia il backend

Apri un terminale PowerShell nella cartella principale del progetto. Crea
l'ambiente virtuale e installa le dipendenze (solo la prima volta):

```powershell
python -m venv backend\app\.venv
.\backend\app\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Avvia FastAPI e lascia aperto questo terminale:

```powershell
.\backend\app\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Il database SQLite `chatai.db` viene creato nella cartella principale. La
documentazione API è disponibile su <http://localhost:8000/docs>.

### 4. Avvia il frontend

Apri un secondo terminale PowerShell nella cartella principale:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Apri <http://localhost:5173> nel browser e registrati o accedi. Per usare la
chat devono restare avviati sia il backend sia Ollama. Per arrestarli, premi
`Ctrl+C` nei rispettivi terminali.

### Risoluzione rapida dei problemi

- **HTTP 401 da ChatAI:** accedi di nuovo. Se ricapita dopo il riavvio del
  backend, imposta un `CHATIA_JWT_SECRET` persistente nel `.env` e riavvia i
  servizi. Senza questa variabile, un avvio backend diretto genera un segreto
  nuovo a ogni riavvio; Docker Compose richiede che il segreto sia valorizzato
  e non usa un valore predefinito.
- **Errore di autenticazione del provider:** verifica che `CHATIA_AI_BASE_URL`
  punti a Ollama e che `CHATIA_AI_API_KEY` sia vuota.
- **Modello non trovato:** confronta `CHATIA_AI_MODEL` con il nome esatto
  mostrato da `ollama list`; il backend controlla endpoint e modello prima di
  generare una risposta basata su fonti.
- **Errore di connessione al backend:** controlla che il terminale FastAPI sia
  ancora attivo su `http://localhost:8000`.
- Dopo aver modificato `.env`, arresta e riavvia FastAPI per caricare le nuove
  impostazioni.

## Knowledge base documentale

L'API backend accetta PDF, DOCX, XLSX e TXT fino a 1 MiB. Il testo estratto e'
limitato a 8.000 caratteri per file; file che superano il limite non vengono
indicizzati parzialmente e vanno divisi. L'upload restituisce uno stato iniziale;
estrazione e indicizzazione proseguono in background. Per riassumere o
analizzare un documento recuperato come fonte, il modello riceve tutto il testo
estratto e può ragionare sull'intero contenuto; i frammenti servono a trovare le
fonti e a indicare le citazioni. Se i documenti completi e la cronologia
superano il budget del contesto, la richiesta fallisce esplicitamente senza
inviare una versione parziale. Il modello non può analizzare contenuti non estraibili dal formato
supportato, come testo contenuto solo in immagini scansionate (OCR non incluso).
La risposta contiene citazioni con documento e posizione.
Il modello viene interrogato anche quando non vengono trovate fonti
documentali pertinenti, usando la domanda e la cronologia della conversazione.
In quel caso la risposta non include citazioni documentali e il modello viene
istruito a non dichiarare di aver consultato documenti.

Nella chat si possono allegare file direttamente alla conversazione. Gli
allegati sono privati di quella chat, vengono indicizzati e considerati nelle
risposte con fonti; non compaiono nell'archivio documentale condiviso e non
sono ricercabili da altre conversazioni. I filtri della chat limitano l'archivio
condiviso, mentre gli allegati della conversazione restano inclusi. Si possono
rimuovere dalla stessa chat; eliminando la conversazione vengono rimossi anche
i relativi file e frammenti. L'archivio condiviso continua a richiedere il
ruolo `content_manager` o `administrator`.

Le API sono disponibili nella documentazione interattiva su
`http://localhost:8000/docs`:

- `POST /api/v1/documents` carica un file multipart (ruolo
  `content_manager` o `administrator`).
- `GET /api/v1/documents` elenca con paginazione e filtri per nome, categoria,
  tipo e stato.
- `GET /api/v1/documents/{id}` e `GET /api/v1/documents/{id}/content`
  restituiscono metadati e file originale agli utenti autenticati.
- `POST/GET /api/v1/conversations/{id}/attachments` carica e consulta gli
  allegati privati della conversazione; il download e la rimozione sono
  disponibili tramite gli endpoint annidati `/content` e `DELETE`.
- `PATCH` e `DELETE /api/v1/documents/{id}` aggiornano metadati o rimuovono
  file, testo estratto e frammenti indicizzati.
- `PUT /api/v1/documents/{id}/file` sostituisce il file originale e avvia una
  nuova indicizzazione.
- `POST /api/v1/documents/{id}/reindex` ripete l'estrazione e l'indicizzazione.
- `GET/POST /api/v1/categories` e `PATCH/DELETE /api/v1/categories/{id}`
  gestiscono le categorie; le modifiche sono riservate ai ruoli di gestione.
- `GET /api/v1/search?query=...` cerca nei documenti indicizzati e nei
  messaggi delle conversazioni accessibili all'utente.

Per limitare una domanda AI a fonti scelte, includi `document_ids` e/o
`category_ids` nel corpo di `POST /api/v1/conversations/{id}/messages`.

## Health check ed errori API

`GET /api/v1/health` verifica che il processo API sia attivo;
`GET /api/v1/health/ready` controlla la connessione al database. Gli endpoint
legacy `/health` e `/health/ready` rimangono disponibili. La readiness attuale
non verifica Ollama, lo storage dei file o l'indice documentale.

Gli errori JSON includono `code`, `message`, `detail` e `request_id`; il campo
`detail` conserva la forma precedente per compatibilità. Lo stesso ID è
restituito nell'header `X-Request-ID` e può essere fornito all'assistenza per
correlare l'errore con i log. I dettagli di validazione escludono i valori
inviati.

## Visione di prodotto e requisiti progettuali

Le sezioni seguenti riportano la visione e i requisiti progettuali iniziali:
non descrivono tutte funzionalita' gia' implementate. Per il comportamento
disponibile oggi, fare riferimento alle istruzioni operative e ai limiti
indicati sopra; per lo stack effettivo, consultare
[STACK-TECNOLOGICO.md](./STACK-TECNOLOGICO.md).

**Nome provvisorio:** *ChatAI*  
**Tipo previsto:** applicazione conversazionale AI-native multiutente via web.
L'interfaccia attuale e' una web app responsive; non e' un'app mobile nativa.

La visione di **ChatAI** e' un'applicazione di messaggistica e collaborazione
in cui l'interazione principale avviene tramite linguaggio naturale. Le
funzionalita' di collaborazione tra utenti, gruppi e azioni AI sono obiettivi
progettuali e non sono tutte disponibili nella versione attuale.

L’applicazione è progettata attorno a un nucleo di intelligenza artificiale: un modello linguistico di grandi dimensioni (LLM) interpreta le richieste, pianifica le risposte e orchestra l’uso di strumenti esterni. Il sistema adotta il paradigma **RAG** (*Retrieval-Augmented Generation*): prima di rispondere, recupera informazioni pertinenti da documenti, knowledge base, cronologia delle conversazioni e dati aziendali autorizzati, per fondare le risposte su contenuti verificabili e ridurre le risposte inventate.

Ogni conversazione ha una **memoria di sessione**, che conserva il contesto recente, e una **memoria persistente controllata**, che può memorizzare preferenze, progetti, decisioni e informazioni rilevanti dell’utente. La memoria deve essere gestita con regole di provenienza, validità, scadenza, autorizzazioni e cancellazione, evitando che l’assistente utilizzi dati non autorizzati o non più pertinenti.

L’utente può chiedere all’assistente di:

- Rispondere a domande generali o specifiche.  
- Riassumere conversazioni, documenti e thread.  
- Tradurre o riformulare messaggi.  
- Generare bozze di testo, email, appunti, piani o risposte.  
- Estrarre informazioni e dati strutturati da documenti caricati.  
- Cercare informazioni nelle fonti connesse e citare le fonti usate.  
- Pianificare attività, creare promemoria, assegnare task o suggerire passi successivi.  
- Eseguire azioni su sistemi integrati, previa autorizzazione e conferma dell’utente quando richiesto.

Il sistema distingue tra **risposte generate dall’AI**, **contenuti recuperati dalle fonti** e **azioni eseguite su sistemi esterni**. Le risposte devono indicare le fonti utilizzate, consentire la verifica e offrire all’utente la possibilità di correggere, rigenerare, valutare o segnalare una risposta inadeguata.

## Utenti e ruoli

| Ruolo | Descrizione |
| :---- | :---- |
| **Utente finale** | Interagisce con l’AI, crea conversazioni, carica documenti, consulta la cronologia e fornisce feedback. |
| **Amministratore** | Gestisce utenti, ruoli, integrazioni, fonti di conoscenza, policy di retention e configurazioni del modello. |
| **Gestore dei contenuti** | Carica, aggiorna, classifica e revoca documenti nella knowledge base. |
| **Revisore/Moderatore** | Analizza segnalazioni, contenuti inappropriati e incidenti segnalati dagli utenti. |
| **Sistema AI/Agente** | Interpreta le richieste, orchestra strumenti e fonti, genera risposte e registra le tracce di audit. |

## Memoria conversazionale e personale

La memoria di sessione è già basata sulla cronologia della conversazione:
prima di ogni risposta il backend invia all'AI i messaggi precedenti e quello
appena inviato. La memoria persistente è invece separata per account. Dall'area
**Memorie**, l'utente può chiedere all'AI proposte ricavate dai propri messaggi
e deve rivederle e confermarle prima che siano salvate. Può anche aggiungere,
modificare o cancellare ricordi manualmente.

Le memorie hanno categoria, provenienza, validità e scadenza (90 giorni per
impostazione predefinita). Il backend include nel contesto solo memorie
appartenenti all'utente autenticato e valide nel periodo corrente; non le
inserisce nelle conversazioni di altri utenti. Le scadute restano consultabili
e modificabili ma non vengono inviate al modello. La cancellazione di una
memoria è definitiva; la cancellazione del messaggio o della conversazione
origine rimuove anche le memorie derivate.

## Flusso principale

1. L’utente accede all’applicazione tramite autenticazione sicura.  
2. Crea una nuova chat oppure seleziona una conversazione esistente.  
3. Invia un messaggio in testo naturale; può allegare documenti, immagini o altri file.  
4. Il sistema analizza l’intento, identifica il contesto e determina se occorrono fonti, strumenti o azioni.  
5. Il motore RAG recupera solo le informazioni autorizzate e pertinenti.  
6. L’LLM genera una risposta, che viene filtrata da regole di sicurezza, policy aziendali e controlli di qualità.  
7. Il sistema mostra la risposta, le fonti citate, le azioni suggerite e la possibilità di correggerla o rigenerarla.  
8. L’utente può accettare, modificare, rifiutare o segnalare la risposta.  
9. Il sistema aggiorna la memoria conversazionale e registra l’interazione per audit, qualità e miglioramento continuo.

## Capacità AI-native

L’applicazione deve includere:

- **Comprensione del linguaggio naturale:** interpretazione di richieste ambigue, domande di follow-up, riferimenti al contesto precedente e richieste implicite.  
- **Gestione del contesto:** mantenimento coerente dello stato della conversazione all’interno della sessione e, dove autorizzato, nelle conversazioni successive.  
- **Memoria utente:** memorizzazione facoltativa di preferenze, progetti, vincoli e informazioni operative, con possibilità di visualizzazione, modifica e cancellazione.  
- **Retrieval aumentato (RAG):** ricerca semantica e ibrida su documenti, FAQ, manuali, policy e contenuti aziendali.  
- **Citazione delle fonti:** ogni risposta basata su documenti deve mostrare l’origine delle informazioni e permettere di aprire il documento o il passaggio citato.  
- **Tool use / function calling:** capacità dell’AI di richiamare funzioni interne o API esterne, ad esempio per cercare informazioni, creare un task, inviare un messaggio o recuperare dati.  
- **Orchestrazione multi-step:** scomposizione di richieste complesse in passaggi, uso sequenziale di strumenti e gestione di eventuali errori o ambiguità.  
- **Interfaccia adattiva:** proposta di suggerimenti, azioni rapide, modelli di risposta, follow-up e contenuti contestuali.  
- **Modalità multimodale:** supporto iniziale a testo e file; evoluzione verso immagini, audio e voce.  
- **Fallback umano:** passaggio a un operatore umano o a un flusso alternativo quando l’AI non è affidabile, l’utente lo richiede o la richiesta è sensibile.

## Chat e collaborazione

Oltre alla chat con l’AI, il sistema supporta conversazioni tra utenti e gruppi di lavoro. L’AI può essere invocata in una chat individuale o in un gruppo, ma deve rispettare permessi, visibilità dei messaggi e regole di partecipazione.

Funzionalità previste:

- Creazione di chat individuali e di gruppo.  
- Invio e ricezione di messaggi in tempo reale.  
- Storico delle conversazioni con ricerca full-text e semantica.  
- Caricamento e condivisione di allegati.  
- Risposte AI generate nel contesto della chat.  
- Riassunto automatico di conversazioni lunghe.  
- Estrazione di decisioni, action item e scadenze.  
- Assegnazione e tracciamento di task suggeriti dall’AI.  
- Notifiche per messaggi, menzioni, task assegnati e aggiornamenti rilevanti.  
- Possibilità di limitare la partecipazione dell’AI a specifiche chat o argomenti.

## Conoscenza e documenti

Gli utenti autorizzati possono caricare documenti e contenuti nella knowledge base. Il sistema li elabora, li indicizza e li rende disponibili alle risposte AI secondo le autorizzazioni dell’utente che formula la domanda.

Funzionalità previste:

- Caricamento di PDF, Word, Excel, PowerPoint, testo, Markdown, pagine web e altri formati supportati.  
- Estrazione del testo, suddivisione in chunk e generazione di embedding.  
- Indicizzazione in un motore di ricerca vettoriale e/o ibrido.  
- Aggiornamento, sostituzione e revoca dei documenti.  
- Controllo delle versioni e tracciamento della provenienza.  
- Permessi per documento, cartella, reparto, progetto o utente.  
- Esclusione di contenuti riservati dalle risposte AI.  
- Cancellazione sicura di documenti, indici e contenuti derivati quando richiesto.

## Sicurezza, privacy e affidabilità

Il trattamento dei dati deve rispettare minimizzazione, limitazione delle finalità, controllo degli accessi, trasparenza e possibilità di revoca del consenso. Il NIST evidenzia che privacy, sicurezza, trasparenza, responsabilità e gestione dei bias sono caratteristiche di affidabilità da considerare lungo tutto il ciclo di vita del sistema AI.

Requisiti di base:

- Autenticazione con password, MFA e Single Sign-On.  
- Autorizzazioni basate su ruoli e su singola risorsa.  
- Crittografia dei dati in transito e a riposo.  
- Isolamento dei dati tra tenant, se il prodotto è multi-tenant.  
- Registro di audit per accessi, richieste AI, fonti usate, azioni eseguite e modifiche.  
- Policy di retention e cancellazione dei dati.  
- Filtri per contenuti illeciti, dati sensibili e informazioni personali.  
- Meccanismi anti-hallucination: grounding, citazioni, controllo delle fonti e dichiarazione di incertezza.  
- Valutazione continua della qualità delle risposte e gestione degli incidenti.

## Esempio di interazione

**Utente:** “Riassumi le decisioni prese nella chat del progetto Alpha e crea i task per i responsabili.”  
**Sistema:** recupera la cronologia autorizzata della chat, identifica decisioni e azioni, mostra un riassunto con riferimenti ai messaggi, propone i task e chiede conferma prima di assegnarli.  
**Utente:** “Includi anche il vincolo della consegna del 30 giugno.”  
**Sistema:** aggiorna il piano, memorizza il vincolo solo se autorizzato e mostra la modifica con la fonte del messaggio originale.

## Requisiti funzionali estraibili

Dalla descrizione precedente si ricavano i seguenti requisiti:

- **RF-01:** Il sistema deve consentire all’utente autenticato di creare, aprire, rinominare, archiviare ed eliminare conversazioni.  
- **RF-02:** Il sistema deve inviare e ricevere messaggi in tempo reale.  
- **RF-03:** Il sistema deve mantenere il contesto della conversazione corrente per generare risposte coerenti.  
- **RF-04:** Il sistema deve permettere all’utente di attivare, disattivare, visualizzare, modificare ed eliminare la memoria personale.  
- **RF-05:** Il sistema deve recuperare informazioni solo dalle fonti autorizzate per l’utente.  
- **RF-06:** Il sistema deve mostrare le fonti utilizzate per ogni risposta basata su documenti.  
- **RF-07:** Il sistema deve permettere il caricamento, l’aggiornamento e l’eliminazione di documenti nella knowledge base.  
- **RF-08:** Il sistema deve supportare la ricerca full-text e semantica nelle conversazioni e nei documenti.  
- **RF-09:** Il sistema deve permettere all’AI di richiamare strumenti autorizzati per eseguire azioni.  
- **RF-10:** Il sistema deve richiedere conferma esplicita per azioni irreversibili o ad alto impatto.  
- **RF-11:** Il sistema deve permettere all’utente di valutare, correggere, rigenerare e segnalare una risposta AI.  
- **RF-12:** Il sistema deve registrare audit trail per richieste, risposte, fonti, strumenti e azioni.  
- **RF-13:** Il sistema deve gestire ruoli, permessi e visibilità dei contenuti.  
- **RF-14:** Il sistema deve rilevare e bloccare contenuti non conformi alle policy di sicurezza e privacy.  
- **RF-15:** Il sistema deve consentire il passaggio a un operatore umano quando l’AI non è in grado di gestire la richiesta.