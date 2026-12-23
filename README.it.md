# Prenotazione scrivanie – sistema self-hosted per postazioni condivise

[English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Português (Brasil)](README.pt-BR.md)

**Sistema open source per prenotare le scrivanie negli uffici con postazioni condivise** (desk
sharing, hot desking): il personale prenota il proprio posto su una planimetria interattiva e
l’amministrazione disegna le planimetrie in un editor grafico. Funziona sul proprio server con Docker
Compose, con accesso tramite Active Directory (LDAP, SSO Kerberos) o account locali.
Sintesi per la direzione: [panoramica delle funzionalità](docs/en/FEATURES.md) (in inglese).

![Pagina di prenotazione con le prenotazioni di oggi, la presenza, la scelta della data e la planimetria di un corridoio](docs/bilder/en-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/en-editor.png" alt="Editor grafico delle planimetrie con una stanza selezionata e le sue proprietà"></td>
<td width="37%" valign="top"><img src="docs/bilder/en-meine-buchungen.png" alt="Le mie prenotazioni: elenco per annullare o aggiungere al calendario"><br><img src="docs/bilder/en-einstellungen.png" alt="Amministrazione: impostazioni di prenotazione e di sistema"></td>
<td width="23%" valign="top"><img src="docs/bilder/en-handy.png" alt="Pagina di prenotazione su uno smartphone"></td>
</tr>
<tr><td align="center">Editor delle planimetrie</td><td align="center">Le mie prenotazioni e impostazioni</td><td align="center">Su smartphone</td></tr>
</table>

## Funzionalità

### Prenotazione

- **Planimetria interattiva** con zoom; ogni scrivania mostra il suo stato con colore e testo
- **Vista elenco** con ricerca e filtri: due monitor, docking station, regolabile in altezza, webcam, proiettore, ufficio singolo
- Prenotazione a giornata o a ore: per sé, per i colleghi o per persone esterne
- **Prenotazioni in serie** nei giorni scelti, ogni una-quattro settimane, con anteprima
- “Le mie prenotazioni” con annullamento, **file o abbonamento al calendario**, e-mail di promemoria
- **Elenco presenze** facoltativo con numero di stanza, svuotato ogni notte

### Editor delle planimetrie

- Disegnare gli uffici **in scala**: stanze con un numero qualsiasi di angoli, corridoi, pareti, porte, finestre, arredi – oltre 50 tipi di oggetto, più i propri con immagine
- Trascinamento con **aggancio, linee guida, allineamento e distanze uguali**, anche in stanze oblique
- Valori esatti in metri e gradi, selezione multipla, copia e incolla, annullamento
- Controlla la planimetria: scrivanie solo all’interno delle stanze, nessun arredo sovrapposto
- **Bozze** visibili solo dopo la pubblicazione; importazione ed esportazione in JSON

### Sedi e calendario

- Sedi, piani e aree; ogni sede ha **Paese, regione e fuso orario** propri
- **Festività** di oltre 200 Paesi, più giorni liberi propri
- Orari prenotabili, anticipo massimo e limiti giornalieri configurabili

### Amministrazione

- Utenti, **ruoli con singole autorizzazioni** e associazione dei gruppi Active Directory
- **Postazioni fisse** per singole persone, catalogo delle dotazioni, tavoli per riunioni
- **Occupazione** per area e giorno della settimana, senza dati personali
- Richieste di funzionalità con votazione (facoltative, attivabili per ruolo), segnalazioni di errori con schermate
- Server di posta, anche con certificato client; impostazioni esportabili e importabili
- **Logo** proprio, note legali e informativa sulla privacy; **antivirus** (ClamAV) facoltativo per le immagini caricate

### Accesso

- Account locali con reimpostazione della password via e-mail
- **Active Directory** tramite LDAP/LDAPS e **accesso unico di Windows** (Kerberos)

### Sicurezza, privacy e accessibilità

- Password con hash Argon2, sessioni lato server, protezione CSRF, criteri di sicurezza dei contenuti restrittivi, blocco dopo tentativi falliti
- Privacy come impostazione predefinita: i nomi si possono nascondere, le prenotazioni vengono eliminate 30 giorni dopo la fine, nulla viene caricato da server di terzi
- Progettato secondo le **WCAG 2.1 AA** e la BITV 2.0 (la norma tedesca sull’accessibilità); funziona su computer e smartphone
- **Sei lingue**: italiano, inglese, tedesco, francese, spagnolo, portoghese (Brasile), selezionabili per persona, ruolo o installazione

## Architettura

| Container | Tecnologia | Compito |
|-----------|------------|---------|
| `frontend` | nginx + applicazione web statica (HTML/CSS/JS, moduli ES) | Interfaccia utente, reverse proxy verso l’API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | API REST, autenticazione, logica applicativa |
| `db` | PostgreSQL 16 (open source) | Archiviazione dei dati |

## Avvio rapido

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # impostare tutte e tre le password/chiavi in questo file!
docker compose up -d --build
```

Applicazione: **http://localhost:8080** – per il primo accesso e l’uso quotidiano vedere
[docs/en/OPERATIONS.md](docs/en/OPERATIONS.md) (in inglese; password iniziale, backup, HTTPS, Kerberos).

Impostare `APP_LANGUAGE=it` in `.env` prima del primo avvio per avere dati di esempio in italiano e l’italiano
come lingua predefinita; altrimenti i dati di esempio sono in tedesco. `TIMEZONE` definisce il fuso orario
(predefinito `Europe/Berlin`, in Italia `Europe/Rome`); ogni sede può avere il proprio.

Al primo avvio vengono creati due corridoi di esempio con 14 stanze ciascuno. Si possono modificare
nell’editor grafico, in *Amministrazione*.

## Documentazione

- [Guida per l’utente](docs/it/GUIDA_UTENTE.md) – uso quotidiano (nell’applicazione alla voce “Aiuto”, per tutti)
- [Guida per l’amministratore](docs/it/GUIDA_AMMINISTRATORE.md) – amministrazione nell’applicazione (visibile lì solo agli amministratori)
- [Manuale operativo](docs/en/OPERATIONS.md) (in inglese) – installazione e gestione del sistema
- [Requisiti](docs/en/REQUIREMENTS.md) · [User story](docs/en/USER_STORIES.md) · [Riferimento del codice sorgente](docs/en/SOURCE_REFERENCE.md) (in inglese)
- [Registro delle modifiche](docs/en/CHANGELOG.md) · [Licenze di terzi](docs/en/LICENCES.md) (in inglese)
- [Test](tests/README.md) (in tedesco) – oltre 300 test automatici (API, accesso LDAP/Kerberos, browser)

## Nota sull’IA

Questo software è stato sviluppato con l’aiuto dell’**intelligenza artificiale**: gran parte del codice
sorgente, dei test e della documentazione è stata scritta e verificata da Claude (Anthropic) secondo le
indicazioni del responsabile del progetto; il suo contributo è documentato nella cronologia Git. A ogni
modifica vengono eseguiti test automatici e controlli di sicurezza. Il codice generato dall’IA può comunque
contenere errori: effettuare verifiche proprie prima di usarlo con dati reali. Anche questa traduzione è stata
realizzata con l’IA.

L’**applicazione stessa non contiene funzioni di IA** e non invia dati a servizi di IA.

## Licenza

Questo progetto è pubblicato con [licenza MIT](LICENSE): si può usare, modificare e ridistribuire
liberamente, anche a scopo commerciale, purché si conservi il testo della licenza. Non c’è alcuna garanzia.

Segnaletica di emergenza e antincendio secondo ISO 7010: Wikimedia Commons, di MaxxL, AnonMoos, M!dgard e
Clemenspool (pubblico dominio o CC0), vedere [pittogrammi](docs/en/LICENCES.md#pictograms) (in inglese).

I componenti di terzi sono soggetti alle rispettive licenze, per lo più permissive (MIT, BSD, Apache-2.0, ISC,
PostgreSQL License); `ldap3` e `psycopg` sono sotto **LGPL-3.0**. L’elenco completo e gli aspetti da considerare in
caso di ridistribuzione sono in [docs/en/LICENCES.md](docs/en/LICENCES.md) (in inglese).
