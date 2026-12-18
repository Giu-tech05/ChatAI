# ChatAI frontend

Interfaccia web in React, TypeScript e Vite. Permette di creare conversazioni,
consultare lo storico e chattare con il provider AI configurato nel backend
FastAPI. Gli utenti possono registrarsi o accedere; il token resta nella
sessione del browser e viene inviato alle API protette.

## Avvio con Docker

L'avvio completo usa il `docker-compose.yml` nella cartella principale del
progetto. Da quella cartella, crea `.env` se non esiste già, configura le
variabili richieste e avvia i servizi:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d
docker compose ps
```

Apri il frontend su <http://localhost:8080>. Nginx inoltra `/api/` al backend
nel network Docker; non serve impostare `VITE_API_BASE_URL` né configurare CORS
per questa modalità. La documentazione API è su
<http://localhost:8000/docs>. Verifica che il backend sia pronto con
`Invoke-RestMethod http://localhost:8000/api/v1/health/ready`.

Gli upload supportano file fino a 1 MiB per impostazione predefinita. Per
contenere il testo effettivamente inviato al modello locale, l'estrazione è
limitata a 8.000 caratteri per documento; i documenti più lunghi vanno divisi.
Il limite Nginx include un margine per i campi multipart; se cambi
`CHATIA_MAX_UPLOAD_SIZE_BYTES`, aggiorna anche `frontend/nginx.conf` e
ricostruisci il frontend. Per vedere i log: `docker compose logs -f frontend`
oppure `docker compose logs -f api`. Arresta i container con
`docker compose down`; questo conserva i volumi. `docker compose down -v`
cancella database e documenti persistenti.

## Avvio in sviluppo

Da questa cartella:

```powershell
npm install
npm run dev
```

In un altro terminale, dalla cartella principale del progetto, avviare il
backend:

```powershell
python -m uvicorn backend.app.main:app --reload
```

La configurazione predefinita usa `http://localhost:8000/api/v1`. Per
personalizzare l'URL, crea `frontend/.env.local` con
`VITE_API_BASE_URL=http://localhost:8000/api/v1` (o l'indirizzo API desiderato)
e riavvia Vite. Vite carica questo file dalla cartella `frontend`; il `.env`
principale e' invece usato dal backend. `VITE_API_BASE_URL` non e' un segreto:
non inserire chiavi API o altre credenziali nei file frontend. La
configurazione del provider AI va fatta nel `.env` del progetto principale;
le chiavi restano nel backend.

La registrazione crea un account con ruolo `user`. L'amministratore può
assegnare gli altri ruoli dall'area Gestione utenti o tramite le API
documentate su `http://localhost:8000/docs`; l'account amministratore iniziale
si configura con `CHATIA_ADMIN_EMAIL` e `CHATIA_ADMIN_PASSWORD` nel `.env`
principale.
Dal pulsante **Account** nella barra superiore ogni utente può visualizzare la
propria email e modificare il nome visualizzato. La password può essere
aggiornata inserendo quella attuale e una nuova password di almeno 12
caratteri.

Le conversazioni vuote mantengono il titolo **Nuova conversazione**. Al primo
messaggio, il backend chiede al modello un titolo breve; se non riesce a
ricavarlo entro 20 secondi, mantiene il titolo predefinito.

## Allegati e risposte con fonti

Nella conversazione usa **Allega file** per caricare PDF, DOCX, XLSX o TXT
privati di quella chat. Lo stato passa a **Disponibile** al termine
dell'estrazione; solo allora il documento può fornire fonti e citazioni.
Per ogni documento recuperato come fonte, il backend invia al modello tutto il
testo estratto, così può analizzare anche le parti non individuate dai primi
frammenti di ricerca. Se i documenti completi e la cronologia superano il
budget di contesto configurato, la richiesta mostra un errore e non invia un
documento parziale.
L'invio dei messaggi resta disabilitato durante il caricamento e l'indicizzazione
degli allegati. Rimuovendo un allegato si elimina anche il relativo file e indice. I filtri
**Fonti per la risposta** limitano l'archivio condiviso; gli allegati della
chat restano inclusi. Per caricare un documento condiviso si usa invece la
pagina **Documenti**, riservata ai ruoli `content_manager` e `administrator`.
Da **Documenti**, gli stessi ruoli possono creare una categoria con
**Nuova categoria**; con **Gestisci categorie** possono rinominarla o
modificarne la descrizione ed eliminarla. Eliminare una categoria non elimina i
documenti: le altre categorie restano assegnate e i documenti senza categorie
vengono spostati in **Senza categoria**, che è una categoria di sistema e non
può essere modificata o eliminata. Le categorie sono selezionabili per i
documenti e nei filtri di ricerca.

La chat interroga il modello configurato anche quando non trova frammenti
documentali pertinenti. In questo caso la risposta non include citazioni
documentali e il modello viene istruito a non dichiarare di aver consultato
documenti. Le risposte basate su documenti mostrano invece le relative fonti.
Se una richiesta protetta riceve `401`, la sessione viene chiusa e viene
richiesto di accedere nuovamente.

Dopo l'accesso come amministratore, il pulsante **Gestione utenti** apre
l'area per creare account, assegnare ruoli, attivare/disattivare utenti e
consultare le conversazioni e i relativi messaggi. Gli account creati da qui
hanno inizialmente il ruolo `user`; la password iniziale va comunicata in modo
sicuro all'utente.

## Memoria personale

Il pulsante **Memorie** apre l'area personale. Da una propria conversazione si
può chiedere all'AI di proporre preferenze, progetti, decisioni o informazioni
durevoli; nessuna proposta viene salvata senza revisione e conferma esplicita.
È possibile anche creare, modificare ed eliminare memorie manualmente.

Ogni memoria ha una data di inizio validità e una scadenza, preimpostata a 90
giorni e modificabile. Le memorie attive vengono aggiunte automaticamente come
contesto ai messaggi nelle conversazioni dell'utente; non sono la cronologia e
non sono condivise con altri. L'AI riceve solo le memorie dell'utente
autenticato attive nel periodo corrente e deve usarle quando pertinenti. Ogni
proposta AI mostra la conversazione e il messaggio utente da cui deriva. La
cancellazione della memoria è definitiva; cancellando la conversazione o il
messaggio sorgente si cancellano anche le memorie derivate da quella fonte.

## Verifiche

```powershell
npm run build
npm run lint
```

## Struttura del frontend

```text
ChatAI/
├── backend/              API, persistenza e servizi applicativi
├── frontend/             Applicazione descritta in questo README
├── dati_test/            Documenti demo importati dal backend in Docker
├── docker-compose.yml    Avvio coordinato di API, PostgreSQL e frontend
└── .env.example          Modello delle variabili locali richieste

frontend/
├── public/               File statici serviti senza elaborazione
├── src/
│   ├── assets/           Immagini e risorse importate dall'interfaccia
│   ├── components/       Componenti riutilizzabili della UI
│   │   └── documents/    Form, filtri e viste per documenti e categorie
│   ├── hooks/            Stato e flussi asincroni delle pagine
│   ├── pages/            Schermate di chat, accesso, documenti e gestione
│   ├── services/         Client HTTP e chiamate alle API
│   ├── styles/           CSS organizzato per area dell'interfaccia
│   ├── types/            Tipi TypeScript dei dati applicativi
│   ├── utils/            Funzioni condivise e utilità
│   ├── App.tsx           Ripristino sessione e selezione della schermata
│   ├── main.tsx          Punto d'ingresso React
│   └── index.css         Stili globali
├── Dockerfile            Build del frontend e immagine Nginx
├── nginx.conf            Hosting statico e proxy delle richieste API
├── package.json          Dipendenze e comandi npm
└── vite.config.ts        Configurazione di sviluppo e build Vite
```

Le pagine compongono i componenti e delegano stato e operazioni asincrone ai
hook. I servizi incapsulano la comunicazione con il backend; `types/` definisce
i contratti condivisi con la UI. `App.tsx` gestisce il ripristino della
sessione e sceglie la schermata iniziale, mentre `main.tsx` avvia React.
