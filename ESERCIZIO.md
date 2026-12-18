# Progetto AI-Nativa
## Descrizione del software
**Nome provvisorio:** *ChatAI*  
**Tipo:** applicazione conversazionale AI-native, multiutente, accessibile da web e dispositivi mobili.
**ChatAI** è un’applicazione di messaggistica e collaborazione in cui l’interazione principale avviene tramite linguaggio naturale. Gli utenti possono avviare conversazioni testuali con l’assistente AI, con altri utenti o in gruppi; l’AI partecipa attivamente alla conversazione, comprende il contesto, recupera informazioni autorizzate dalle fonti disponibili e può proporre o eseguire azioni concrete.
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
|---|---|
| **Utente finale** | Interagisce con l’AI, crea conversazioni, carica documenti, consulta la cronologia e fornisce feedback. |
| **Amministratore** | Gestisce utenti, ruoli, integrazioni, fonti di conoscenza, policy di retention e configurazioni del modello. |
| **Gestore dei contenuti** | Carica, aggiorna, classifica e revoca documenti nella knowledge base. |
| **Revisore/Moderatore** | Analizza segnalazioni, contenuti inappropriati e incidenti segnalati dagli utenti. |
| **Sistema AI/Agente** | Interpreta le richieste, orchestra strumenti e fonti, genera risposte e registra le tracce di audit. |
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