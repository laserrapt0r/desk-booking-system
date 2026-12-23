# Manuale dell’amministratore – Prenotazione scrivanie condivise

Questo manuale descrive l’**amministrazione all’interno dell’applicazione**. È rivolto
agli utenti con autorizzazioni di amministrazione ed è consultabile nel sistema alla voce **Guida**.
(La documentazione tecnica di esercizio – installazione, server, backup – non fa
parte dell’applicazione ed è a disposizione dei responsabili della gestione tecnica.)

Tutte le sezioni sono raggiungibili dalla voce di menu **Amministrazione**.

---

## 1. Panoramica

La dashboard mostra gli indicatori principali (utenti, aree attive, scrivanie, prenotazioni di oggi)
e contiene i collegamenti a tutte le sezioni di amministrazione.

## 2. Gestione utenti

- **Creare utenti locali**: nome utente, nome visualizzato, e-mail (facoltativa, con controllo del formato),
  password (almeno 10 caratteri; memorizzata esclusivamente come hash) e ruoli.
- **Modificare**: nome visualizzato, e-mail (entrambi solo per gli account locali, altrimenti provengono da AD),
  ruoli e stato di attivazione; per gli account locali è possibile impostare una **nuova password**
  (reimpostazione della password). In tal caso vengono terminate tutte le
  sessioni in corso dell’account.
- Gli **utenti AD** compaiono automaticamente dopo il primo accesso. Le password e i
  dati anagrafici sono gestiti da Active Directory; i ruoli vengono assegnati tramite
  l’associazione ai gruppi AD (vedere più avanti).
- Non è possibile eliminare o disattivare il proprio account.
- Deve sempre rimanere almeno un **amministratore completo** attivo (con tutte e tre le autorizzazioni di amministrazione)
  le cui autorizzazioni non dipendano da AD: un account locale oppure un account AD
  con un ruolo assegnato manualmente. Le modifiche a utenti o ruoli che eliminerebbero l’ultimo
  vengono rifiutate.
- **Eliminare** o **disattivare** un utente annulla le sue prenotazioni in corso e
  future (le scrivanie tornano libere). La disattivazione termina inoltre immediatamente
  tutte le sessioni e rende non validi i link ancora aperti per reimpostare la password; dopo
  la riattivazione è necessario un nuovo accesso. Le postazioni fisse restano assegnate.

## 3. Ruoli, autorizzazioni e gruppi AD

Le autorizzazioni vengono concesse tramite i **ruoli**:

| Autorizzazione | Significato |
|----------------|-------------|
| Prenotare scrivanie | Creare prenotazioni per sé |
| Prenotare per altre persone | Creare prenotazioni per utenti AD ed esterni (efficace solo insieme a «Prenotare scrivanie») |
| Creare prenotazioni in serie | Prenotare più date in una sola volta (efficace solo insieme a «Prenotare scrivanie»). Inizialmente inclusa in tutti i ruoli |
| Consultare l’elenco presenze | Rilevante solo se l’elenco è limitato ai ruoli autorizzati (sezione 6) |
| Vedere e inviare richieste di funzionalità e votarle | Mostra la parte «Richieste di funzionalità» nella pagina Feedback. **Inizialmente non inclusa in alcun ruolo** |
| Gestire aree, scrivanie ed editor delle stanze | Gestire corridoi/aree, stanze e scrivanie; **inoltre consultare tutte le prenotazioni con i nomi** (anche se «Mostra chi ha prenotato una scrivania» è disattivato) **e annullarle** |
| Gestire utenti, ruoli e associazioni ai gruppi AD | Gestione di utenti e autorizzazioni |
| Gestire le impostazioni di sistema | Regole di prenotazione, LDAP, e-mail, parametri; inoltre segnalazioni di errori e richieste di funzionalità |

Sono predefiniti **Amministratore**, **Gestore delle prenotazioni** e **Utente** (ruoli di sistema:
non eliminabili, non rinominabili; le loro autorizzazioni, tranne «Creare prenotazioni in
serie» e quella per le richieste di funzionalità, possono solo essere integrate, non revocate, perché ad esempio il ruolo predefinito per gli utenti AD fa riferimento al loro nome).
È possibile definire liberamente ruoli propri. Può rinominare un ruolo solo chi possiede
tutte le autorizzazioni di amministrazione in esso contenute; il ruolo attualmente impostato come predefinito per gli
utenti AD non può essere né eliminato né rinominato (occorre prima scegliere un altro ruolo
predefinito).

**Disattivare le prenotazioni in serie:** togliere la spunta a «Creare prenotazioni in serie» nei ruoli interessati;
è possibile anche nei ruoli di sistema. Le autorizzazioni di più ruoli si sommano: chi
possiede l’autorizzazione tramite un ruolo qualsiasi può prenotare serie. Le date già prenotate restano valide.

**Attivare le richieste di funzionalità:** all’inizio sono disattivate, anche dopo l’aggiornamento da una versione
precedente. Mettere la spunta a «Vedere e inviare richieste di funzionalità e votarle» nei ruoli che devono
utilizzarle. Serve anche al ruolo Amministratore per gestirle. Senza questa autorizzazione la pagina Feedback mostra
solo la parte per segnalare errori. Le richieste e i voti già presenti restano salvati.

**Imporre una lingua:** nel modulo del ruolo è possibile stabilire una lingua per tutti gli utenti con quel ruolo. La lingua vale
per l’interfaccia, le e-mail e l’abbonamento al calendario, e la scelta nel profilo è bloccata. Per chi ha già effettuato l’accesso
il cambio avviene alla successiva apertura di una pagina. Con *Non imporre* vale la scelta effettuata nel profilo, altrimenti l’impostazione predefinita della
sezione 6 (alla consegna, la lingua del browser). Se più ruoli di una persona impongono lingue diverse,
vale quella del primo ruolo in ordine alfabetico. Prima dell’accesso la lingua imposta non può avere effetto.

**Impostazioni critiche per la sicurezza riservate agli amministratori completi:** tutte le impostazioni LDAP e
Kerberos (inclusa la keytab), server di posta, porta, crittografia,
credenziali e certificato client, l’URL di base e la protezione dei cookie possono
essere **modificati** solo da chi possiede **tutte** le autorizzazioni di amministrazione, anche tramite
l’importazione delle impostazioni. Chi controlla questi valori potrebbe altrimenti ottenere l’accesso a qualsiasi account
per mezzo di un proprio server di accesso o di posta. Anche il test della connessione
LDAP e l’e-mail di prova sono riservati agli amministratori
completi; i relativi messaggi di errore indicano solo il tipo di errore, i dettagli si trovano nel
log del backend.

**Protezione dall’escalation dei privilegi:** è possibile concedere o
revocare solo le autorizzazioni di amministrazione che si possiedono; ciò vale per i ruoli, l’assegnazione dei ruoli
agli utenti, le associazioni ai gruppi AD e il ruolo predefinito. Gli account con
autorizzazioni di amministrazione che non si possiedono (ad es. un amministratore completo)
non possono essere modificati né eliminati, e non è possibile reimpostarne la password. Chi gestisce gli utenti può
comunque continuare ad amministrare liberamente gli utenti normali e le autorizzazioni di prenotazione
(«prenotare», «prenotare per altri»). Chi possiede solo «Gestire utenti, ruoli e associazioni ai
gruppi AD» non può quindi rendersi da sé amministratore completo.

**Gruppi AD → ruoli:** inserire un gruppo AD (DN completo o solo
nome del gruppo/CN) e scegliere il ruolo. Gli utenti AD ricevono automaticamente i ruoli **associati**
a ogni accesso, in base ai gruppi di cui sono membri;
i ruoli vengono anche revocati quando l’appartenenza a un gruppo viene meno. I ruoli assegnati **manualmente** (in *Utenti*)
non sono interessati da questa sincronizzazione e si conservano a ogni
accesso, anche se in seguito lo stesso ruolo deriva inoltre da un gruppo.
Vengono considerate solo le appartenenze **dirette** (`memberOf`), non i
gruppi annidati né il gruppo primario (di solito «Domain Users»).
Senza un’associazione a gruppi corrispondente vale il **ruolo predefinito** configurato (vedere le
impostazioni LDAP). Esso resta assegnato anche se si attribuiscono manualmente altri
ruoli all’utente. Se non lo si desidera, rimuoverlo dall’utente: finché questi possiede un
altro ruolo, quello predefinito non viene riassegnato all’accesso.

## 3a. Sedi e piani

In *Sedi* si rappresenta la struttura degli edifici: le **sedi** (con indirizzo
facoltativo, nome predefinito «Sede») contengono i **piani** (denominazione libera, nome predefinito
«Piano», univoco nella stessa sede). L’ordine si modifica con i pulsanti freccia. L’associazione di un
corridoio a un piano e la sua posizione nell’ordine si definiscono in *Aree*; la
pagina di prenotazione ordina le aree di conseguenza (sede · piano – corridoio).

Per ogni sede è inoltre possibile impostare:
- **Paese** e **Regione**: determinano quali giorni festivi ufficiali compaiono durante la prenotazione. Se non
  sono indicati, vale la selezione effettuata in *Prenotazione e sistema*. Le festività comunali e quelle che valgono solo in alcune parti
  di una regione possono mancare; se necessario, inserirle come giorni festivi personalizzati.
- **Fuso orario**: viene proposto in base al paese; per i paesi con più fusi orari, verificare
  la proposta. Se non è indicato, vale il fuso orario dell’installazione (`TIMEZONE`, vedere il manuale di esercizio).

Le prenotazioni si riferiscono sempre all’**ora locale della sede** e non vengono convertite per nessuno. Anche
«oggi», l’orizzonte di prenotazione, le e-mail di promemoria e lo svuotamento giornaliero dell’elenco presenze
seguono l’ora locale. Se si modifica il fuso orario o si associa un’area a un’altra sede, le prenotazioni
esistenti mantengono il loro orario: le 8:00 restano le 8:00. La fascia oraria prenotabile (ad es. dalle 6 alle
20) è uguale per tutte le sedi.

## 4. Corridoi/aree ed editor grafico

In **Aree** si gestiscono le aree prenotabili (tipicamente un **corridoio** con stanze):
nome, codice (sigla), descrizione, associazione a sede/piano, stato attivo/non attivo.
«Editor grafico» apre la planimetria.

### 4.1 Principio di base

- La **disattivazione** di un’area con prenotazioni in corso o future deve essere
  confermata; le prenotazioni vengono annullate.
- Un’area mostra al centro un **corridoio**; ai lati si trovano le **stanze**.
  Il corridoio può **girare ad angolo** e non è necessario che ci siano stanze ovunque.
- **Scala:** 1 m = 100 px. L’editor offre una **superficie di base libera**: si può disegnare in
  **tutte le direzioni**; la superficie visualizzata cresce e si riduce automaticamente
  con il contenuto.
- Le **scrivanie** possono essere collocate solo **all’interno delle stanze**; scrivanie,
  armadi e armadietti **non possono sovrapporsi**: le posizioni non valide vengono evidenziate
  in rosso e annullate al rilascio; il controllo avviene anche al salvataggio.
  È determinante il **centro** della scrivania; se la scrivania attraversa una parete, viene
  **evidenziata in arancione** (è solo un avviso). Se una stanza viene rimodellata o
  rimpicciolita, le sue scrivanie restano dove sono; se una scrivania non si trova più in alcuna stanza,
  resta **evidenziata in rosso** finché non viene spostata o la stanza non viene adattata.
- **Dimensioni:** una planimetria può misurare al massimo **200 m × 200 m**, margine incluso;
  al salvataggio l’editor segnala se gli oggetti sono più distanti tra loro.

### 4.2 Oggetti

Dalla barra degli strumenti si possono aggiungere: **Stanza, Scrivania, Tavolo riunioni,
Tratto di corridoio, Parete, Porta, Finestra, Armadio, Blocco armadietti, Armadio cancelleria, Fotocopiatrice,
Server, Vano scale, Ascensore, Estintore, Defibrillatore, Cassetta di primo soccorso, Distributore d’acqua,
Angolo cucina, Macchina da caffè, Frigorifero, Lavastoviglie, WC donne, WC uomini,
WC accessibile, Doccia, Via di fuga a sinistra/a destra (cartelli di salvataggio verdi, tooltip
attivo per impostazione predefinita), Sistema di videoconferenza, Calcio balilla, Distruggidocumenti, Etichetta**
(il menu contestuale «Aggiungi qui» dell’editor elenca gli stessi oggetti in ordine alfabetico).
Gli oggetti della cucina possono essere collocati liberamente (ad es. la macchina da caffè
sull’angolo cucina); per il distruggidocumenti, come per gli armadi, viene controllata la sovrapposizione.
I tratti di corridoio sono sempre visualizzati sotto tutti gli altri oggetti.
Per ogni oggetto è possibile definire un **colore**, ad eccezione dei cartelli
normalizzati (estintore, defibrillatore, cassetta di primo soccorso, via di fuga a sinistra/a destra,
WC donne/uomini/accessibile); le misure predefinite dei nuovi
oggetti si gestiscono alla voce di menu *Oggetti*.

La tavolozza è suddivisa in gruppi che si possono aprire e chiudere; il browser lo ricorda. Contiene anche altri
**segnali di sicurezza** (Allarme antincendio, Naspo antincendio, Punto di raccolta, Telefono di emergenza, Lavaocchi,
Doccia di emergenza) e **pittogrammi** (Reception, Guardaroba, Cabina telefonica, Sala relax, Mensa, Biblioteca, Ufficio
posta, Bacheca, Distributore di snack, Distributore di bevande, Pianta, Cestino, Raccolta differenziata, WC unisex,
Parcheggio biciclette, Parcheggio, Colonnina di ricarica). Il loro colore non è modificabile, si collocano liberamente e
compaiono nella legenda della planimetria delle prenotazioni non appena l’area li contiene. Se manca qualcosa, creare
**oggetti personalizzati** ([sezione 4a](#4a-oggetti-misure-e-tooltip)).

- **Tavoli riunioni**: con «Prenotabile (attiva)» si stabilisce se possono essere prenotati.
- **Stanze**: per ogni stanza si inserisce un **numero di stanza** (compare nella planimetria e
  nell’elenco delle scrivanie della pagina di prenotazione). I numeri di stanza appartengono alle stanze: in *Aree*
  i corridoi/le aree ricevono solo un **codice** (sigla). La proprietà
  **«Proiettore disponibile»** viene indicata nella planimetria (simbolo del proiettore). Con **«Mostra superficie della
  stanza (m²)»** si stabilisce per ogni stanza se nella planimetria deve comparire la superficie calcolata in base alle
  misure delle pareti (impostazione predefinita: attiva).
- **Postazioni fisse**: nelle proprietà della scrivania, inserire in **«Assegnata in modo fisso
  a»** un nome utente (locale o AD, con suggerimenti di ricerca). La postazione è così
  assegnata in modo permanente ed esclusa dalla prenotazione libera; campo vuoto = scrivania condivisa.
- **Eliminare una scrivania**: al salvataggio le scrivanie rimosse vengono **eliminate con tutte le
  prenotazioni**. Se esistono prenotazioni per oggi o future, compare prima un
  **avviso** che deve essere confermato espressamente.

### 4.3 Utilizzo

- **Inserimento:** i nuovi oggetti si aggiungono dalla **barra degli strumenti** oppure con un
  **clic destro sull’area di disegno** (menu contestuale); con il clic destro
  l’oggetto viene creato **nel punto del clic** (le regole di collocazione vengono controllate).
  Quando si inserisce dalla barra degli strumenti, la pagina scorre automaticamente fino
  all’area di disegno e la vista si centra sul nuovo oggetto (il livello di zoom
  resta invariato).
- **Selezione multipla:** **Ctrl+clic** (macOS: Cmd; in alternativa **Maiusc+clic**)
  seleziona più oggetti (un nuovo clic li deseleziona).
  Gli oggetti selezionati si spostano insieme (trascinandone uno con il mouse o con i
  tasti freccia) e si eliminano insieme con **Canc** (con richiesta di conferma); nel frattempo le proprietà
  sono disattivate. Si procede più velocemente con il **riquadro di selezione**: **Maiusc + trascinamento** su un’area libera
  aggiunge alla selezione tutti gli oggetti nel riquadro: i mobili se il loro centro è all’interno, stanze, corridoi
  e pareti solo se vi rientrano per intero.
- **Allineamento durante il trascinamento:** i mobili si agganciano ai bordi e ai centri dei mobili vicini, nonché alle pareti e al
  centro della loro stanza; **linee guida** colorate mostrano a che cosa. Il calcolo segue la rotazione dell’oggetto
  trascinato: in una stanza obliqua, «alla stessa altezza» significa parallelamente alle sue pareti. Con gli oggetti vicini che hanno una rotazione
  diversa si aggancia solo il centro. **Maiusc** disattiva l’aggancio.
- **Allinea la selezione:** selezionare due o più mobili e, in **Allinea**, fare clic su un bordo o su un
  centro. Il mobile con il **contorno continuo** fa da riferimento e resta fermo; inizialmente è l’ultimo selezionato,
  ma con un clic su un altro oggetto della selezione il riferimento diventa quest’ultimo. Stanze, corridoi, pareti, porte e finestre inclusi nella selezione restano invariati. Sinistra, destra, sopra e sotto corrispondono a ciò che si vede sullo schermo, anche con la vista
  ruotata. **Distanza ↔/↕** distribuisce in modo uniforme gli spazi tra tre o più oggetti. **Adegua
  rotazione** applica la rotazione del riferimento o, per un solo oggetto, quella della parete più vicina, sempre per la
  via più breve: le scrivanie poste una di fronte all’altra restano quindi una di fronte all’altra. Se in questo modo gli oggetti
  si sovrappongono o le scrivanie finiscono fuori da una stanza, non viene modificato nulla.
- **Duplicare e copiare:** **«Duplica»** (Ctrl+D) colloca una copia della selezione nel
  primo spazio libero, possibilmente subito a destra; **«Copia»** (Ctrl+C) e
  **«Incolla»** (Ctrl+V) fanno lo stesso in due passaggi. Con **clic destro → «Incolla qui la
  copia»** si sceglie il punto esatto. Una **stanza** viene copiata con scrivanie,
  arredi, porte e finestre e condivide la parete con l’originale. Al termine la
  copia è selezionata per intero e può essere spostata in blocco. Le scrivanie
  ricevono nuovi nomi; **numeri di stanza e assegnazioni fisse** devono essere assegnati di nuovo.
- **Ruota selezione:** inserire l’angolo in gradi e fare clic su **↺/↻** accanto al campo. Le stanze ruotano
  con il loro contenuto, una selezione multipla ruota per intero attorno al proprio centro. Se in questo modo le scrivanie
  finiscono fuori da una stanza o si sovrappongono, la rotazione viene rifiutata.
- **Spostamento:** fare clic sull’oggetto e trascinarlo; una stanza porta con sé scrivanie, arredi, porte
  e finestre (griglia globale di 1 cm: così anche gli
  elementi ruotati combaciano perfettamente). Durante lo spostamento, **pareti, tratti di corridoio e stanze** si
  agganciano magneticamente a filo l’uno con l’altro (di preferenza vertice con vertice,
  sono possibili giunzioni a T): le stanze si affiancano in modo che le **linee delle pareti si sovrappongano formando
  una parete comune**; corridoi e stanze terminano a filo del
  **bordo esterno visibile** delle pareti. Al rilascio, **porte e finestre** si agganciano
  alla parete più vicina: ne assumono lo **spessore**,
  si dispongono parallelamente e la coprono esattamente; la posizione lungo la parete
  viene mantenuta. **Tasto Maiusc = magnete disattivato:** finché durante il trascinamento si tiene premuto
  Maiusc, nulla si aggancia magneticamente (resta solo la griglia di 1 cm); in questo modo
  è possibile collocare intenzionalmente gli elementi appena accanto a una posizione di aggancio. Dopo
  il rilascio del tasto, il magnete è di nuovo attivo al trascinamento successivo;
  Maiusc+clic senza movimento continua ad aggiungere o togliere oggetti dalla selezione multipla.
- **Modifica delle proprietà:** le etichette (nome, testo, numero di stanza) vengono applicate
  **subito durante la digitazione**; tutti gli altri campi al più tardi quando si esce
  dal campo o si fa clic su un altro oggetto: i dati inseriti non vanno persi.
- **Oggetto etichetta:** testo libero nella planimetria con **dimensione carattere**,
  **grassetto**, **corsivo** e **colore carattere** regolabili (pannello delle proprietà). I valori predefiniti
  si gestiscono in **Amministrazione → Oggetti**, direttamente nella riga «Etichetta».
- **Sistema di videoconferenza:** le stanze possono essere contrassegnate con la casella **«Sistema di videoconferenza disponibile»**
  (impostazione predefinita: non selezionata); nella planimetria compare un simbolo di telecamera
  in alto a destra nella stanza.
- **Stile del testo delle stanze:** per i tre testi visualizzati in una stanza (**etichetta,
  numero di stanza, superficie**) è possibile impostare per ogni stanza dimensione carattere, colore carattere, grassetto e corsivo
  (sezione «Stile del testo» nelle proprietà della stanza). Valori predefiniti:
  **Amministrazione → Oggetti**, riga «Stanza». Da lì è anche possibile applicare lo
  stile del testo predefinito salvato a **tutte le stanze di un’area**
  (scegliere l’area e confermare la richiesta di sicurezza; la modifica agisce sul
  layout pubblicato e su un’eventuale bozza salvata).
- **Etichette degli oggetti:** gli armadi cancelleria e i blocchi armadietti mostrano la loro etichetta
  solo se ne è stata inserita una. L’etichetta ha una **maniglia gialla** per
  spostarla liberamente e, accanto, una **maniglia di rotazione** (passi di 15°; con
  Maiusc/Ctrl di un grado);
  quando si sposta l’oggetto, l’etichetta si sposta con esso.
- **Dimensioni delle pareti:** le pareti hanno **due maniglie separate**: all’**estremità della parete**
  per la **lunghezza** (si trascina lungo la parete) e sul **lato lungo** per la
  **larghezza/lo spessore** (si trascina perpendicolarmente). I valori esatti si trovano come di consueto
  nelle proprietà (lunghezza/profondità in metri).
- **Rotazione:** durante la rotazione, un piccolo riquadro accanto al
  puntatore del mouse mostra l’**angolo attuale in gradi** (scompare al rilascio).
  Ogni oggetto ruotabile ha una **maniglia di rotazione** (cerchio in alto);
  trascinandola, l’oggetto ruota a **passi di 15°**; tenendo premuto il **tasto Maiusc o Ctrl**
  ruota **di un grado alla volta**.
- **Modifica delle dimensioni:** maniglia all’angolo dell’oggetto (anche per armadi, armadietti ecc.).
  Tenendo premuto il **tasto Maiusc** vengono mantenute le **proporzioni**:
  l’asse trascinato di più determina la dimensione, l’altro lo segue.
- **Pareti delle stanze:** quando una stanza è selezionata, compaiono **maniglie dei bordi su tutte le pareti**
  (anche per le stanze poligonali): trascinandole si sposta l’intera parete perpendicolarmente (modifica delle dimensioni dal
  bordo), con aggancio a stanze vicine, pareti e corridoi (Maiusc = magnete disattivato). Un **clic senza trascinamento** seleziona la parete (evidenziandola) e apre
  un **piccolo campo direttamente sulla parete**, in cui inserire la lunghezza in metri;
  il campo scompare quando si deseleziona. Tutte le lunghezze delle pareti sono riportate anche nelle proprietà.
  Se si modifica una lunghezza, si sposta solo la **parete adiacente, in parallelo**; tutti gli angoli restano
  invariati (un rettangolo resta un rettangolo, una stanza a L resta ad angoli retti). Se con quella lunghezza la forma
  non si chiude, l’editor lo segnala e non modifica nulla.
- **Etichetta della stanza:** nome, numero di stanza e indicazione dei m² ruotano con la stanza e
  possono essere **spostati liberamente** con la maniglia gialla. Se non è stata scelta una posizione, nei rettangoli il
  blocco si trova in alto al centro, altrimenti al centro **all’interno** della stanza, anche con forme a L, a U e
  a T. Nelle stanze strette il blocco è disposto in verticale o rimpicciolito. I simboli del proiettore e del sistema di videoconferenza si trovano nell’angolo in alto a destra della stanza
  o, nelle forme libere, nell’angolo più vicino in cui c’è spazio.
- **Maniglie:** quando si riduce molto la vista di planimetrie grandi, le maniglie mantengono una
  dimensione minima che permette di afferrarle; per lavori di precisione su oggetti piccoli, ingrandire la vista.
- **Vertici delle stanze (trapezio):** ogni stanza ha inoltre **maniglie dei vertici** (verdi). Trascinando un
  vertice si modella liberamente la stanza, anche **a trapezio**. Le pareti non possono però
  intersecarsi: una forma di questo tipo viene evidenziata in rosso e annullata al rilascio. I vertici si agganciano ad **angoli di 90°**
  (rispetto ai vertici adiacenti), nonché alle pareti di altre stanze e ai bordi dei corridoi. Al primo
  trascinamento di un vertice, un rettangolo diventa automaticamente una forma libera; con **«Converti in
  rettangolo»** (proprietà) si torna al rettangolo. L’indicazione dei m² e la
  regola «scrivanie solo nelle stanze» tengono conto della forma effettiva.
- **Fissare l’angolo di un vertice:** quando il puntatore del mouse si trova **vicino a una maniglia di vertice**,
  si apre automaticamente una **piccola finestra dell’angolo** con l’attuale
  **angolo interno** del vertice. Inserire qui un **angolo fisso** (1–359°):
  la parete in uscita ruota rigidamente attorno al vertice insieme a tutti i vertici successivi
  (tutte le lunghezze delle pareti restano invariate), mentre la parete di chiusura compensa la differenza. Gli angoli
  fissati restano invariati anche quando si **trascinano altri vertici o pareti**,
  vengono **salvati con il layout** e sono evidenziati in **viola** sulla maniglia del
  vertice. Se non è possibile rispettare contemporaneamente più angoli fissi, la modifica viene
  rifiutata; se si rimuove un vertice, decadono gli angoli fissati dei vertici adiacenti. Con **«Automatico»** si elimina il vincolo: il vertice può
  di nuovo essere trascinato liberamente come di consueto.
- **Tratti di corridoio:** un corridoio è composto da **tratti di corridoio indipendenti** (quadrilateri
  liberi). Ogni tratto può essere **eliminato (Canc), collegato e
  scollegato singolarmente** e ha una **larghezza propria**. Le **maniglie dei vertici** modellano liberamente il tratto,
  anche **a trapezio**; i vertici si agganciano **magneticamente e con precisione** ai vertici di altri
  tratti di corridoio (collegamento continuo), nonché **a filo delle estremità delle pareti, delle linee delle pareti e
  delle pareti delle stanze**: così i corridoi terminano a filo delle pareti, senza scarti.
  Le **maniglie dei bordi** spostano, come per le
  stanze, **ogni lato singolarmente**; così si modifica la larghezza da un solo lato anziché
  in modo simmetrico. Anche il bordo spostato si aggancia: si dispone **esattamente lungo i
  vertici vicini di stanze e pareti** oppure **a filo del bordo esterno delle pareti**
  (il raggio di aggancio si adatta allo zoom).
  La **maniglia di rotazione** (cerchio nel tratto, sopra di esso se il tratto è stretto) **ruota** l’intero tratto
  attorno al suo centro (passi di 15°; con Maiusc/Ctrl di un grado). Le larghezze esatte si inseriscono in metri nelle
  proprietà.
  **«Aggiungi tratto di corridoio (inizio/fine)»** crea un nuovo tratto separabile sul
  bordo terminale condiviso; **«Diramazione dal vertice selezionato»** (fare prima clic sul vertice) crea
  una diramazione perpendicolare, a filo del tratto. **«Collega al tratto di corridoio
  più vicino»** accosta a filo il bordo rivolto verso il tratto più vicino,
  **«Scollega (separa)»** sposta il tratto in modo che possa essere mosso liberamente.
  I tratti collegati condividono il bordo e si uniscono **senza rientranze né
  sovrapposizioni**. I corridoi esistenti creati con versioni precedenti vengono suddivisi automaticamente in singoli tratti
  all’apertura dell’editor (i collegamenti restano continui).
- **Navigazione:** **rotellina del mouse** = zoom (attorno al puntatore); la vista si sposta con il
  **pulsante centrale del mouse** oppure, su un’area libera, **tenendo premuto il pulsante sinistro**
  (il puntatore si trasforma in una mano); pulsanti +/−/«Adatta alla vista».
- I **corridoi** formano un **angolo** nei loro vertici e arrivano fino alla
  parete nell’angolo (nessuna curva).
- **Tooltip per singolo oggetto:** nelle proprietà dell’oggetto, in
  **«Tooltip nella planimetria delle prenotazioni»**, si sceglie tra *Predefinito* (secondo la voce di menu «Oggetti»),
  *Mostra* e *Non mostrare*.
- **Eliminazione:** rimuovere l’oggetto selezionato con il **tasto Canc** o con il pulsante.
- **Annullamento delle modifiche:** **Ctrl+Z** o pulsante «↶ Annulla modifica» (fino a 60 passaggi).
- **Tastiera:** gli oggetti selezionati si possono spostare con i tasti freccia di **0,1 m**
  e, con **Maiusc, di 0,01 m** (regolazione fine); tutti i valori sono modificabili anche
  come numeri.
  **Tab** scorre gli oggetti della planimetria, **Invio** seleziona (più oggetti con **Ctrl**), un altro Invio porta
  alle proprietà ed **Esc** riporta all’oggetto; nella planimetria Esc annulla la selezione. Anche i pulsanti freccia
  sulla planimetria spostano la porzione visualizzata.
- **Senza mouse:** in **Vertici**, nelle proprietà di una stanza, si impostano posizione e angolo di ogni vertice
  («Automatico» libera un angolo fisso), si inseriscono vertici e si rimuovono. Anche la **posizione dell’etichetta**
  e il **vertice per la diramazione** di un tratto di corridoio sono campi.
- **Ruota vista** (solo la visualizzazione; le etichette restano leggibili): con i pulsanti **↺/↻** la vista ruota a
  passi di 15°; l’angolo può anche essere **inserito liberamente come numero** («Ripristina»
  riporta a 0°). Con la vista ruotata, i **nuovi oggetti vengono inseriti in base all’angolo di
  rotazione**, lo **zoom resta centrato correttamente sul puntatore** e lo **spostamento con
  i tasti freccia segue la direzione dello schermo**: in questo modo è possibile disegnare fedelmente le parti di edificio
  che nella realtà sono oblique. Le **maniglie dei vertici** di una stanza o di un tratto di corridoio
  disegnati nella vista ruotata si agganciano alla
  **linea orizzontale/verticale dello schermo** dei vertici adiacenti (angoli retti come a 0°).
  «Ripristina» riporta indietro la rotazione attorno al centro dell’immagine: il punto su cui si sta lavorando resta visibile;
  **salvataggio e pubblicazione** lasciano invariati rotazione, zoom e porzione visualizzata.
- **Vano scale:** l’oggetto mostra una **freccia di direzione centrale** (senza la
  dicitura «Vano scale»). Con la proprietà **Direzione delle scale** si sceglie tra
  **Su ↑** e **Giù ↓**.
- **Vertici della stanza:** un **clic destro su una parete della stanza** vi inserisce un nuovo
  **vertice** (sono possibili anche stanze a L «ad angolo»); un **clic destro su
  una maniglia di vertice** rimuove il vertice (devono restarne almeno tre). Le stanze sono sempre
  chiuse, non si creano segmenti di parete aperti; l’indicazione dei m² segue la
  forma effettiva.
- **Segmenti di parete:** nelle proprietà della stanza si definisce singolarmente, in metri, la **lunghezza di ogni
  segmento di parete** (al posto di lunghezza/larghezza); l’ultima
  parete chiude la stanza e risulta dalle altre.
- **Dimensioni e posizione:** le modifiche delle dimensioni **non spostano gli oggetti, nemmeno se ruotati**:
  l’angolo in alto a sinistra (nella direzione dell’oggetto) resta fermo come punto di ancoraggio.
- **Azioni (bozza e pubblicazione):** direttamente sopra l’area di disegno si trovano
  **«↶ Annulla modifica»**, **«Salva bozza»** (salva lo stato attuale come bozza, non ancora visibile in
  «Prenota»), **«Pubblica bozza»** (rende lo stato attuale visibile a
  tutti gli utenti; se si eliminano scrivanie prenotate, compare comunque l’avviso),
  **«Ripristina ultima versione pubblicata»** (scarta la bozza e le modifiche in corso e
  ripristina l’ultima versione pubblicata) e **«Scarta e torna
  all’elenco delle aree»**. Se nel frattempo
  un’altra persona ha salvato la stessa area, l’editor chiede conferma prima di sovrascrivere. Una bozza salvata viene caricata automaticamente
  alla successiva apertura dell’editor (con un avviso).

### 4.4 Scrivanie

Per ogni scrivania si gestiscono nome, prenotabilità, colore, eventuale assegnazione fissa e
**parametri della dotazione** (ad es. Numero di monitor, Regolabile in altezza). I monitor e il
simbolo ↕ (regolabile in altezza) vengono rappresentati direttamente sulla scrivania. Per eliminare
scrivanie con prenotazioni, vedere «Eliminare una scrivania» più sopra (avviso con conferma).

Se una scrivania viene impostata come **non prenotabile**, le sue prenotazioni future vengono annullate
alla pubblicazione; se viene **assegnata in modo fisso** a una persona, vengono annullate le
prenotazioni future di **altre** persone per quella scrivania. Dopo la pubblicazione l’editor
comunica il numero di prenotazioni annullate.

### 4.5 Esportazione / importazione

In *Aree* è possibile esportare l’intera configurazione (aree, planimetrie,
scrivanie, parametri), compresi indirizzo, paese, regione e fuso orario delle sedi, in formato **JSON** e
importarla di nuovo. L’importazione crea con questi dati le sedi mancanti, anche quelle senza aree; quelle esistenti restano invariate; se il paese o il fuso orario
di una sede esistente è diverso, compare un avviso. L’importazione aggiorna
le aree in base al codice e le scrivanie in base al nome; i file di esportazione meno recenti
(versione 1) vengono acquisiti automaticamente. Nomi di scrivanie duplicati all’interno di un’area e
colori non validi vengono rifiutati con un messaggio di errore; le scrivanie disattivate
dall’importazione perdono le loro prenotazioni future. Se nel file un’intera area è
disattivata, le sue prenotazioni future vengono annullate e il loro numero è riportato negli avvisi.

- **Dotazione:** i parametri che il file conosce ma lascia senza valore vengono rimossi durante l’importazione. In questo
  modo un backup ripristina lo stato di allora.
- **Postazioni fisse:** se il sistema non conosce una persona assegnata (nemmeno in
  AD) o se il suo account è disattivato, l’intera importazione viene rifiutata con l’indicazione del
  nome. Creare l’account oppure rimuovere `assigned_username` dal file.
- **Collocazione:** le scrivanie fuori da una stanza e le sovrapposizioni vengono importate, ma
  segnalate come avvisi. L’editor salva di nuovo l’area solo dopo che sono state corrette.
- **Oggetti personalizzati:** il file contiene i tipi di oggetto personalizzati con le relative immagini. L’importazione
  crea quelli mancanti; quelli esistenti restano invariati e, se sono diversi, compare un avviso. È sufficiente il diritto per le stanze.

## 4a. Oggetti (misure e tooltip)

Alla voce di menu **Oggetti** (in precedenza «Misure degli oggetti») si definiscono due impostazioni
predefinite per ogni tipo di oggetto: il **comportamento predefinito del tooltip** nella planimetria delle prenotazioni
(casella «Tooltip nella planimetria delle prenotazioni»; attivo per impostazione predefinita per ascensore, estintore,
defibrillatore, cassetta di primo soccorso, fotocopiatrice, server, blocco armadietti, distributore d’acqua,
angolo cucina, macchina da caffè, frigorifero, lavastoviglie, WC donne/uomini/accessibile,
doccia, via di fuga a sinistra/a destra, sistema di videoconferenza, calcio balilla, distruggidocumenti e tutti gli altri segnali di sicurezza e pittogrammi; le scrivanie
mostrano invece sempre le loro prenotazioni) e le misure predefinite
(lunghezza × larghezza/profondità in centimetri) di **tutti** gli oggetti inseribili nell’editor,
dalla stanza alle scrivanie, agli armadi e alle icone di sicurezza. Quando si inserisce
un oggetto nell’editor grafico, vengono applicate inizialmente queste misure; gli oggetti
esistenti restano invariati. Con «Ripristina valori predefiniti» è possibile tornare
ai valori originali (salvare al termine).

### Oggetti personalizzati

Nella stessa pagina, in **Oggetti personalizzati**, si creano altri tipi di oggetto, ad esempio un tavolo da ping-pong o
la mascotte aziendale. È necessario il diritto per le impostazioni. Per ogni tipo si indicano:

- **Nome:** compare nell’editor, nel tooltip e nella legenda (qui solo i tipi con immagine). Non viene tradotto e deve essere univoco.
- **Misure** e **tooltip nella planimetria delle prenotazioni**, come per gli oggetti forniti.
- **Arredo:** se selezionato, l’oggetto non può sovrapporsi a scrivanie o altri arredi (come un armadio).
- **Immagine** (facoltativa): PNG, JPEG, GIF, WebP o SVG fino a 5 MB e 16 megapixel. Sono adatte le viste dall’alto e i pittogrammi
  semplici su sfondo trasparente. Senza immagine compare un’area del **colore** scelto con il nome.

Nell’editor questi tipi si trovano in «Oggetti personalizzati» e si possono spostare, ruotare e ridimensionare come tutti
gli altri. Nome, immagine, tooltip e «Arredo» valgono subito in tutte le planimetrie, misure e colore solo per gli
oggetti inseriti in seguito. Se attivando «Arredo» esiste già una sovrapposizione, nell’editor compare in rosso e l’area si
può salvare di nuovo solo dopo averla corretta. Un tipo può essere eliminato solo quando nessuna planimetria e nessuna bozza lo contiene; il messaggio indica le aree interessate.
Sono possibili al massimo 200 tipi; le loro immagini convertite possono occupare in totale al massimo 8 MB.

Il server ricrea le immagini caricate dai loro pixel; tutto il resto del file viene scartato. Se è configurato un
antivirus (manuale operativo), questo controlla prima ogni file. Usare solo immagini di cui si possiedono i diritti
necessari.

## 4b. Prenotazioni (tutte le persone)

In **Prenotazioni** sono visibili **tutte le prenotazioni di tutte le persone** in un
**intervallo di date** regolabile, con scrivania, stanza, area, «Prenotata per/da» e stato.
Qui è possibile **annullare** le prenotazioni in corso e future (con richiesta di conferma; in seguito sono contrassegnate
come «annullata»); quelle terminate non possono più essere modificate.

**Conservazione:** le prenotazioni vengono **eliminate automaticamente e definitivamente 30 giorni dopo la loro
fine** (processo notturno in background, eseguito anche all’avvio del backend). Lo stesso processo rimuove le sessioni scadute,
i link scaduti per reimpostare la password e le vecchie voci del blocco degli accessi. La panoramica
può quindi risalire al massimo a 30 giorni prima.

**Occupazione:** più in basso è indicata, per ogni area, la quota delle scrivanie liberamente prenotabili che risultano prenotate: in
media, per giorno della settimana e nel giorno di punta. Vengono conteggiati i giorni da lunedì a venerdì, esclusi i giorni festivi della sede;
le postazioni fisse e le scrivanie disattivate non sono considerate. Una scrivania conta come prenotata anche se è
occupata solo per alcune ore. La base di calcolo è il numero attuale di scrivanie. L’analisi non contiene dati sulle persone;
nelle aree con solo una o due scrivanie è comunque possibile trarre conclusioni.

### Nota sul caricamento di file (PEM, keytab)

Se il browser è in esecuzione in una sandbox (Snap/Flatpak, ad es. Firefox in Ubuntu),
non può leggere i file di alcune cartelle. Durante il caricamento compare allora un
messaggio di errore corrispondente: copiare il file nella propria **cartella
personale** e selezionarlo di nuovo.

## 5. Catalogo dei parametri

Il catalogo dei parametri si gestisce in **Oggetti**, direttamente nell’oggetto
**Scrivania** (il pulsante «Parametri…» apre il catalogo):
caratteristiche della dotazione con nome, ambito di validità
(scrivania/stanza/entrambi) e tipo di dati (numero, sì/no, testo). I parametri possono essere aggiunti
ed eliminati; i valori si impostano nell’editor. Le caratteristiche «Numero di
monitor», «Docking station» e «Regolabile in altezza» servono anche come filtri
nell’**elenco delle scrivanie** della pagina di prenotazione.

## 6. Impostazioni di prenotazione e di sistema

- **Nome dell’applicazione:** lasciare vuoto per usare il nome predefinito nella lingua di ciascuna persona
  («Prenotazione scrivanie condivise», in inglese «Shared Desk Booking» ecc.). Un nome personalizzato vale in tutte le lingue.
- **Logo:** caricare un file immagine (PNG, JPEG, GIF, WebP o SVG fino a 5 MB e 16 megapixel) e mostrarlo a sinistra, prima del nome,
  oppure in alto a destra. Compare anche nella pagina di accesso. Il caricamento ha effetto immediato, la posizione e il
  testo alternativo con «Salva impostazioni». Le immagini vengono trattate come descritto nella [sezione 4a](#4a-oggetti-misure-e-tooltip).
- **Note legali e informativa sulla privacy:** per ciascuna, *Non mostrare*, *Link a un altro sito web* o *Testo inserito
  qui* (per lingua). Entrambe compaiono nel piè di pagina di ogni pagina, anche prima dell’accesso. Le righe vuote
  separano i paragrafi; `## Titolo`, `- voce` e `[testo](https://…)` servono per la formattazione. Se manca una lingua,
  viene mostrato il testo nella lingua predefinita, altrimenti quello tedesco o un altro disponibile. L’applicazione non
  verifica il contenuto.
- **Orizzonte di prenotazione** (giorni di anticipo; predefinito 28 giorni = 4 settimane, massimo 365),
  **prenotazione a giornata/a ore** (almeno una delle due deve essere attiva) e fascia oraria prenotabile (dalle/alle ore).
- **Limiti giornalieri** (per entrambi **0 = illimitato**, massimo 100): **prenotazioni proprie** per persona
  e giorno (predefinito **1**) e **prenotazioni per altre persone** – interni ed
  esterni insieme – per persona che prenota e giorno (predefinito **6**). Oltre il
  limite il sistema rifiuta la prenotazione con un messaggio; le prenotazioni
  annullate non vengono conteggiate.
- **Mostra chi ha prenotato una scrivania** (attivo/disattivato) e **storico** (attivo/disattivato).
- **Elenco presenze:** *Visibile a tutti gli utenti che hanno effettuato l’accesso* (predefinito), *Visibile solo ai ruoli
  autorizzati* oppure *Disattivato*. Con l’opzione intermedia vedono l’elenco solo i ruoli con l’autorizzazione
  «Consultare l’elenco presenze»; tutti possono registrarsi e la pagina iniziale indica
  loro i ruoli autorizzati. Quando si disattiva l’elenco o lo si estende a tutti, le registrazioni
  esistenti e l’indicazione automatica in caso di prenotazione vengono eliminate. Se solo i superiori vedono
  l’elenco, può facilmente sembrare uno strumento di controllo: in caso di dubbio, consultare prima i responsabili della protezione dei dati e la
  rappresentanza del personale.
- **Abbonamento al calendario delle proprie prenotazioni** (predefinito: attivo): ogni persona può creare nel proprio profilo un link
  segreto con cui i programmi di calendario recuperano le sue prenotazioni senza effettuare l’accesso. Viene memorizzato solo un hash
  del link. La disattivazione blocca subito tutti i link; dopo la riattivazione tornano validi. Un link cessa di essere valido quando la persona lo
  sostituisce o lo elimina, quando la sua password viene modificata o quando l’account viene disattivato qui. **Se un account viene bloccato solo in
  AD, il link resta valido**: in tal caso disattivarlo anche nella gestione utenti.
- **Giorni festivi:** il **paese** impostato qui vale per tutte le sedi senza una propria indicazione. Per la Germania sono disponibili tutti i
  giorni festivi ufficiali e sono preselezionati quelli validi in tutto il paese; per gli altri paesi
  si sceglie solo la regione. La scelta di uno **stato federato** seleziona le caselle corrispondenti; in seguito
  ogni giorno festivo può essere modificato singolarmente. I giorni festivi validi solo in
  alcune parti di uno stato federato sono elencati nella pagina, per essere selezionati manualmente. Durante la prenotazione compaiono come
  avviso e non bloccano alcuna prenotazione. In **Giorni festivi e giorni liberi personalizzati** si possono
  inserire altri giorni o periodi con un nome a scelta, se lo si desidera con ricorrenza annuale,
  ad esempio la chiusura aziendale. Valgono per tutte le sedi; se ne riguardano una sola, indicare il luogo
  nel nome.
- **Lingua** (riquadro «Generale»): *Secondo il browser*, *Deutsch*, *English*,
  *Français*, *Español*, *Italiano* o *Português (Brasil)*. Vale per tutti coloro che
  non hanno scelto una lingua nel proprio profilo e il cui ruolo non ne impone una (sezione 3), nonché per le e-mail a loro indirizzate (con *Secondo il
  browser* le e-mail sono in tedesco). I browser già aperti di altre persone applicano una
  modifica dopo la disconnessione o al successivo avvio del browser. I ruoli e le caratteristiche forniti con il sistema compaiono tradotti; i nomi
  assegnati dagli utenti, le stanze e i giorni festivi personalizzati restano come sono stati inseriti.
- **Protezione dei cookie** (flag Secure) per l’esercizio tramite HTTPS.
- **Esporta/importa impostazioni**: salvare tutte le impostazioni in un file JSON
  e importarle di nuovo (senza il logo e, per motivi di sicurezza, senza le password).

## 6a. Account utente: password

- Quando si creano o si modificano account locali, è possibile registrare un **indirizzo e-mail**
  (per i promemoria e per la funzione «Password dimenticata?»).
- Quando si imposta una password, è possibile selezionare la casella secondo cui **deve essere modificata al prossimo
  accesso** (preselezionata alla creazione): fino alla modifica l’utente viene indirizzato alla pagina del profilo.
- **Password dimenticata:** il link di reimpostazione contenuto nell’e-mail viene creato a partire dall’**URL di base**
  dell’applicazione (impostazione `app.base_url`, ad es. `https://buchung.firma.de`;
  in alternativa definito dalla gestione tecnica come `PUBLIC_BASE_URL`). Se non è configurato alcun
  URL di base, **non** viene inviata alcuna e-mail di reimpostazione. Per ogni dato inserito
  (nome utente o indirizzo e-mail) vengono elaborate al massimo 5 richieste in 15 minuti
  (20 per indirizzo IP); l’accesso
  all’account non ne risente. Dopo una reimpostazione o
  una modifica della password, tutte le altre sessioni dell’account vengono terminate e i link di reimpostazione
  ancora aperti perdono validità.

## 6b. Segnalazioni di errori

In *Segnalazioni di errori* sono visibili tutte le segnalazioni degli utenti con descrizione,
passaggi per riprodurre l’errore e screenshot allegati. Per ogni segnalazione è inoltre possibile
**aggiungere commenti** (cronologia con data, ora e autore); chi ha inviato la
segnalazione vede questi riscontri in Feedback → «Le mie segnalazioni». Lo **stato**
si modifica per ogni segnalazione: **nuova → in lavorazione → risolta**. Le richieste di funzionalità si gestiscono direttamente nella
pagina *Feedback* (segnandole come realizzate o eliminandole), purché il proprio ruolo includa la relativa autorizzazione.

## 7. LDAP / Active Directory e SSO

In *LDAP e SSO* si configura l’intero collegamento ad AD dall’interfaccia:

- Server, porta, LDAPS/StartTLS, verifica del certificato, DN di bind e password di bind
  (account di servizio), DN di base e filtro utenti. L’**impostazione predefinita del
  filtro utenti** accetta come nome di accesso **UPN o sAMAccountName**:
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))`;
  in questo modo funziona anche la risoluzione del principal Kerberos (nome breve) dopo l’SSO.
  Se un nome corrisponde a **più** account, l’accesso viene rifiutato.
- Gli **account disattivati e gli account computer** vengono rifiutati indipendentemente dal filtro e
  non compaiono nella ricerca delle persone. Tuttavia, dopo la disattivazione in AD una **sessione già aperta**
  resta attiva fino a **12 ore**. Se l’accesso deve cessare subito,
  disattivare l’account anche in *Utenti*.
- **Associazione degli attributi**: i nomi degli attributi per **UUID/GUID, UPN, nome visualizzato,
  nome, cognome e indirizzo e-mail** sono configurabili liberamente (impostazione predefinita:
  objectGUID, userPrincipalName, displayName, givenName, sn, mail). L’**associazione
  univoca** di un utente avviene tramite **UUID/GUID**: un account viene così riconosciuto correttamente anche
  dopo una ridenominazione; l’**UPN** funge da nome di accesso.
  Nome e indirizzo e-mail vengono ripresi da AD a ogni accesso; un indirizzo
  **eliminato** in AD viene rimosso anche qui (lo stesso vale per quelli aggiunti manualmente).
- **«Verifica connessione»** controlla subito i dati attualmente inseriti (anche se non salvati).
- **AD non raggiungibile:** all’accesso ciò viene segnalato espressamente e non viene conteggiato come
  tentativo non riuscito. Gli **account locali** (ad es. `admin`) possono continuare ad accedere.
- **Disattivare LDAP** è possibile solo se esiste un amministratore completo attivo con account
  **locale**; altrimenti nessuno potrebbe più accedere all’amministrazione.
- **Autorità di certificazione interna:** vedere il manuale di esercizio, sezione 3.4. Non si dovrebbe
  disattivare per questo la verifica del certificato.
- Ruolo predefinito per utenti AD senza associazione a gruppi (deve esistere; anche nell’interfaccia italiana
  i ruoli forniti vanno indicati con il nome tedesco, ad es. `Benutzer`).
- **SSO Kerberos:** attivarlo, inserire il service principal e caricare il **file
  keytab**. Un file illeggibile viene rifiutato (quello precedente resta attivo); se la
  keytab non corrisponde al service principal impostato, compare un avviso. In seguito, nella pagina di accesso compare «Accesso Windows (SSO)».
  Vengono accettate solo identità Kerberos del **realm consentito** (impostazione
  `kerberos.realm`; vuoto = realm del service principal, ad es. `FIRMA.DE` da
  `HTTP/buchung.firma.de@FIRMA.DE`). Se **non** è possibile determinare alcun realm, l’SSO viene
  rifiutato. Se LDAP è attivo, l’identità deve essere trovata in AD,
  altrimenti l’accesso SSO viene rifiutato.
- **Gli account locali sono protetti da AD/SSO:** un accesso AD o SSO non assume
  mai il controllo di un account **locale** con lo stesso nome (ad es. `admin`); un
  conflitto di questo tipo viene rifiutato e annotato nel log del backend.
- **Password di bind salvata e nuova destinazione:** se si modificano server, porta,
  LDAPS/StartTLS o la verifica del certificato, per il salvataggio e per «Verifica
  connessione» occorre **inserire di nuovo la password di bind**: la password salvata non può quindi
  essere inviata a un altro server o senza crittografia. Un’importazione
  delle impostazioni con una destinazione diversa **elimina** la password salvata e lo segnala.
  Lo stesso vale per la password del server di posta (server, porta, crittografia).
- **Ruolo predefinito:** come ruolo predefinito per gli utenti AD si possono scegliere solo ruoli
  di cui si possiedono tutte le autorizzazioni di amministrazione.

## 7a. Versione, registro delle modifiche e visibilità della guida

- La **versione** installata è indicata nel piè di pagina di ogni pagina; il **registro delle modifiche**
  è consultabile dagli amministratori completi in *Guida*. Gli aggiornamenti del database vengono eseguiti automaticamente
  all’avvio, a partire da qualsiasi versione precedente.
- Il manuale utente e il manuale dell’amministratore sono disponibili in tutte e sei le lingue, gli altri documenti in tedesco e inglese.
- Visibilità dei documenti della guida: **Manuale utente** per tutti;
  **Manuale dell’amministratore, Panoramica delle funzionalità** per tutti gli amministratori (anche quelli con autorizzazioni parziali);
  **Registro delle modifiche, Requisiti, User story, Riferimento del codice sorgente** solo per gli **amministratori completi**
  (tutte e tre le autorizzazioni di amministrazione).

## 8. Server di posta e promemoria

In *E-mail* si configurano:

- **Server SMTP** (host, porta, STARTTLS/SSL/nessuna crittografia, nome utente/password,
  indirizzo mittente).
- Facoltativamente, un **certificato client** (certificato PEM + chiave privata) per
  l’autenticazione presso il server di posta.
- **E-mail di promemoria**: attivarle e definire l’anticipo in ore. Per ogni prenotazione viene inviato
  al massimo un promemoria; il destinatario è la persona per cui è stata effettuata la prenotazione.
- **E-mail di prova** per verificare la configurazione (salvare prima).
