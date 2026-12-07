"""Italian: English text -> italiano (src/i18n).

Texts with values use templates: '{n}' (any name in braces) stands for the value.
Missing texts stay in English; tools/i18n_strings.py it lists them.
"""

STRINGS = {
    # ------------------------------------------------------------------ home
    'MAIN MENU': 'MENU PRINCIPALE',
    'NEWS': 'NOVITÀ',
    'NEWS {a}/{b}': 'NOVITÀ {a}/{b}',
    'LEADERBOARD': 'CLASSIFICA',
    'FLOCK': 'STORMO',
    "WHAT'S NEW": 'NOVITÀ',
    "WHAT'S NEW IN {v}": 'NOVITÀ DELLA {v}',
    'v{v} · up to date ✓': 'v{v} · aggiornato ✓',
    'v{v} is out: UPDATE': 'è uscita la v{v}: AGGIORNA',
    'v{a}  ·  update {b} available': 'v{a}  ·  aggiornamento {b} disponibile',
    'v{a}  ·  downloading {b}: {p}': 'v{a}  ·  scarico la {b}: {p}',
    'v{a}  ·  {b} ready: RESTART': 'v{a}  ·  {b} pronta: RIAVVIA',
    'See CHANGELOG.md': 'Vedi CHANGELOG.md',
    'THIS WEEK · {d}': 'QUESTA SETTIMANA · {d}',
    'THIS MONTH · {d}': 'QUESTO MESE · {d}',
    'SEASON {n} · {d}': 'STAGIONE {n} · {d}',
    'SEASON {n}': 'STAGIONE {n}',
    'ALL TIME · {d}': 'DI SEMPRE · {d}',
    'THIS WEEK': 'QUESTA SETTIMANA',
    'THIS MONTH': 'QUESTO MESE',
    'ALL TIME': 'DI SEMPRE',
    'Offline: no leaderboard.': 'Offline: niente classifica.',
    'SETTINGS > ONLINE': 'IMPOSTAZIONI > ONLINE',
    'Loading...': 'Caricamento...',
    'Nobody yet this week:': 'Ancora nessuno questa settimana:',
    'be the first!': 'sii il primo!',
    'Your best: #{r} · {s}': 'Il tuo record: #{r} · {s}',
    '❖ {n} feathers': '❖ {n} piume',
    '❖ {n} to spend': '❖ {n} da spendere',
    'FEATHERS': 'PIUME',
    'STARTING LANES': 'CORSIE DI PARTENZA',
    'STARTING LANES · random': 'CORSIE DI PARTENZA · casuali',
    'FLOCK > FORMATIONS to set them': 'STORMO > FORMAZIONI per sceglierle',
    'last run: +{r} (level {l}, {b} bosses, {n} bats)': 'ultima partita: +{r} (livello {l}, {b} boss, {n} pipistrelli)',
    'UPGRADES  {a}/{b} levels': 'POTENZIAMENTI  {a}/{b} livelli',
    'BIRDS  {a}/{b} discovered': 'UCCELLI  {a}/{b} scoperti',
    '{navigate} Scroll the news  {change} Panels  {back} Menu': '{navigate} Scorri le novità  {change} Pannelli  {back} Menu',
    '{navigate} Pick a game  {select} Watch its replay  {change} Panels': (
        '{navigate} Scegli una partita  {select} Guarda il replay  {change} Pannelli'
    ),
    '{navigate} Navigate  {change} News, leaderboard  {select} Select': (
        '{navigate} Naviga  {change} Novità, classifica  {select} Seleziona'
    ),
    '{navigate} Navigate  {change} Difficulty  {select} Start': '{navigate} Naviga  {change} Difficoltà  {select} Gioca',
    # ------------------------------------------------------------------ menus
    'CONTINUE': 'CONTINUA',
    'NEW GAME': 'NUOVA PARTITA',
    'ENDLESS': 'INFINITA',
    'CHALLENGE': 'SFIDA',
    'CO-OP': 'COOP',
    'LOAD': 'CARICA',
    'ACHIEVEMENTS': 'OBIETTIVI',
    'LEADERBOARDS': 'CLASSIFICHE',
    'REPLAYS': 'REPLAY',
    'BIRDPEDIA': 'UCCELLOPEDIA',
    'SETTINGS': 'IMPOSTAZIONI',
    'CREDITS': 'RICONOSCIMENTI',
    'QUIT': 'ESCI',
    'BACK': 'INDIETRO',
    '< BACK': '< INDIETRO',
    'RESUME': 'RIPRENDI',
    'RESTART': 'RICOMINCIA',
    'SAVE': 'SALVA',
    'SAVE GAME': 'SALVA PARTITA',
    'LOAD GAME': 'CARICA PARTITA',
    'PAUSED': 'IN PAUSA',
    'GUIDE': 'GUIDA',
    'HOW TO PLAY': 'COME SI GIOCA',
    'SOUND': 'AUDIO',
    'GRAPHICS': 'GRAFICA',
    'CONTROLS': 'COMANDI',
    'LANGUAGE': 'LINGUA',
    'DIFFICULTY': 'DIFFICOLTÀ',
    'ONLINE': 'ONLINE',
    'TUTORIAL': 'TUTORIAL',
    'NETWORK TEST': 'TEST DI RETE',
    'CHECK FOR UPDATES': 'CERCA AGGIORNAMENTI',
    'WIPE SAVE': 'CANCELLA I DATI',
    'WIPE SAVE?': 'CANCELLARE I DATI?',
    'YES, START OVER': 'SÌ, RICOMINCIA DA ZERO',
    'NO, KEEP EVERYTHING': 'NO, TIENI TUTTO',
    'SFX': 'EFFETTI',
    'MUSIC': 'MUSICA',
    'BACKGROUND': 'SFONDO',
    'PARALLAX': 'PARALLASSE',
    'ACCESSIBILITY': 'ACCESSIBILITÀ',
    'BUTTON LABELS': 'TASTI MOSTRATI',
    'POWER BUTTON': 'TASTO POTERE',
    'BOUNCE ON ENTER': 'RIMBALZO CON INVIO',
    'TRIGGER ON ENTER': 'POTERE CON INVIO',
    'MOVE LEFT': 'SINISTRA',
    'MOVE RIGHT': 'DESTRA',
    'BOUNCE': 'RIMBALZO',
    'SWAP': 'SCAMBIO',
    'ON': 'SÌ',
    'OFF': 'NO',
    'AUTO': 'AUTO',
    'NORMAL': 'NORMALE',
    '(empty)': '(vuoto)',
    'SLOT {n}': 'SLOT {n}',
    'PEACEFUL': 'TRANQUILLA',
    'ADVENTURE': 'AVVENTURA',
    'SURVIVAL': 'SOPRAVVIVENZA',
    'LEGENDARY': 'LEGGENDARIA',
    'FORMATION': 'FORMAZIONE',
    'FORMATIONS': 'FORMAZIONI',
    'NEW FORMATION': 'NUOVA FORMAZIONE',
    'START': 'PARTENZA',
    'RANDOM LANES': 'CORSIE CASUALI',
    'LANE {n}': 'CORSIA {n}',
    'FORMATION {n}': 'FORMAZIONE {n}',
    'UPGRADES': 'POTENZIAMENTI',
    'BIRDS': 'UCCELLI',
    'FLOCK STATS': 'STATISTICHE STORMO',
    'VETERANS': 'VETERANI',
    'COLLECTION': 'COLLEZIONE',
    'BIRD-DEX': 'UCCELLI',
    'BAT-DEX': 'PIPISTRELLI',
    'BIOMES': 'BIOMI',
    'BOSSES': 'BOSS',
    'COMMANDS': 'COMANDI',
    'SYNERGIES': 'SINERGIE',
    'GRADES': 'GRADI',
    'POWERS': 'POTERI',
    'ENEMIES': 'NEMICI',
    'OBSTACLES': 'OSTACOLI',
    'PACTS': 'PATTI',
    'EGGS AND CARDS': 'UOVA E CARTE',
    'THE MERCHANT': 'IL MERCANTE',
    'MOMENTUM AND GEAR': 'SLANCIO E MARCIA',
    'SWAPS: YOUR BRAKE': 'SCAMBI: IL TUO FRENO',
    'BAT WAVES': 'ONDATE DI PIPISTRELLI',
    'FEAR': 'PAURA',
    'WEEKLY CHALLENGE': 'SFIDA SETTIMANALE',
    'NO CHALLENGE NOW': 'NESSUNA SFIDA ORA',
    'No challenge now (SETTINGS > ONLINE).': 'Nessuna sfida ora (IMPOSTAZIONI > ONLINE).',
    'CO-OP ROOM': 'STANZA COOP',
    'INVITE A FRIEND': 'INVITA UN AMICO',
    'JOIN': 'ENTRA',
    'JOIN A ROOM': 'ENTRA IN UNA STANZA',
    'LOCAL': 'LOCALE',
    'ONLINE: CREATE ROOM': 'ONLINE: CREA STANZA',
    'ONLINE: JOIN ROOM': 'ONLINE: ENTRA IN STANZA',
    'MAKING A ROOM...': 'CREO LA STANZA...',
    'Leave': 'Esci',
    'ONLINE?': 'ONLINE?',
    'PLAY ONLINE': 'GIOCA ONLINE',
    'PLAY OFFLINE': 'GIOCA OFFLINE',
    'ASK ME LATER': 'CHIEDIMELO DOPO',
    'Anonymous data is sent:': 'Si inviano dati anonimi:',
    '- finished games, to': '- le partite finite, per',
    '  verify leaderboards': '  verificare le classifiche',
    '- play statistics, to': '- statistiche di gioco, per',
    '  improve the game': '  migliorare il gioco',
    'No name, no email.': 'Niente nome, niente email.',
    'Change it any time in': 'Si cambia quando vuoi in',
    'SETTINGS > ONLINE.': 'IMPOSTAZIONI > ONLINE.',
    'OFFLINE': 'OFFLINE',
    '(SETTINGS > ONLINE)': '(IMPOSTAZIONI > ONLINE)',
    'LOADING...': 'CARICAMENTO...',
    'NO GAMES SENT YET': 'NESSUNA PARTITA INVIATA',
    'REPORT A BUG': 'SEGNALA UN BUG',
    'PRIVACY': 'PRIVACY',
    'Made with Python, pygame': 'Fatto con Python, pygame',
    'and numpy': 'e numpy',
    'by Onheiron': 'di Onheiron',
    'up to date ✓': 'aggiornato ✓',
    'checking...': 'controllo...',
    'turned off': 'disattivato',
    'Steam updates it': 'lo aggiorna Steam',
    '{v} available: see the main menu': '{v} disponibile: vedi il menu principale',
    'MODE': 'MODALITÀ',
    'TOTALS': 'TOTALI',
    'FEATHERS ❖': 'PIUME ❖',
    'Achievement!': 'Obiettivo!',
    'Achievements: {a} of {b} ❖': 'Obiettivi: {a} su {b} ❖',
    'Discovered: {a}/{b}': 'Scoperti: {a}/{b}',
    '{a}/{b} discovered': '{a}/{b} scoperti',
    'upgrade FORMATIONS': 'potenziamento FORMAZIONI',
    'Paid once, the first time.': 'Si paga una volta, la prima.',
    'Press new key...  ESC Cancel': 'Premi il nuovo tasto...  ESC Annulla',
    # menu hints
    '{navigate} Navigate  {change} Change  {select} Select': '{navigate} Naviga  {change} Cambia  {select} Seleziona',
    '{navigate} Navigate  {select} Select  {back} Back': '{navigate} Naviga  {select} Seleziona  {back} Indietro',
    '{navigate} Navigate  {rebind} Rebind  {back} Back': '{navigate} Naviga  {rebind} Cambia tasto  {back} Indietro',
    '{navigate} Navigate  {select} Select': '{navigate} Naviga  {select} Seleziona',
    '{scroll} Scroll  {select} or {back} Back': '{scroll} Scorri  {select} o {back} Indietro',
    '{navigate} Lane  {select} Pick / swap  {change} Bird  {back} Back': (
        '{navigate} Corsia  {select} Prendi / scambia  {change} Uccello  {back} Indietro'
    ),
    '{navigate} choose  {take} take  {reroll} reroll  {skip} skip': (
        '{navigate} scegli  {take} prendi  {reroll} rilancia  {skip} salta'
    ),
    '{navigate} choose  {take} buy': '{navigate} scegli  {take} compra',
    '{navigate} choose  {take} confirm': '{navigate} scegli  {take} conferma',
    '{ok} got it   {skip} skip the tutorial': '{ok} capito   {skip} salta il tutorial',
    '  {move} - Move cursor': '  {move} - Muovi il cursore',
    '  {bounce} - Bounce / Power': '  {bounce} - Rimbalzo / Potere',
    '  {swap} - Start/Execute swap': '  {swap} - Inizia/esegui scambio',
    '  {pause} - Pause game': '  {pause} - Pausa',
    '  {xp} - Toggle XP overlay': '  {xp} - Mostra/nascondi XP',
    '  {formation} - Back in formation': '  {formation} - Torna in formazione',
    # ------------------------------------------------------------------ in game
    'Wave {n}': 'Ondata {n}',
    'Wave {n} in {s}s': 'Ondata {n} tra {s}s',
    'Waves {a}-{b}': 'Ondate {a}-{b}',
    'Boss in {s}s': 'Boss tra {s}s',
    'Boss!': 'Boss!',
    'Elite!': 'Elite!',
    'SYNERGY!': 'SINERGIA!',
    'New bird': 'Nuovo uccello',
    'Hatches now': 'Si schiude ora',
    'Already in formation': 'Già in formazione',
    '{n} swaps': '{n} scambi',
    '{n} swap': '{n} scambio',
    'Not enough momentum: {a} of {b} swaps': 'Slancio insufficiente: {a} scambi su {b}',
    'Rerolls {r}   Skips {s}': 'Rilanci {r}   Salti {s}',
    'Rerolls {r}, skips {s}': 'Rilanci {r}, salti {s}',
    'A PACT IS OFFERED': 'TI OFFRONO UN PATTO',
    'COMMON EGG': 'UOVO COMUNE',
    'UNCOMMON EGG': 'UOVO NON COMUNE',
    'RARE EGG': 'UOVO RARO',
    'EPIC EGG': 'UOVO EPICO',
    'LEGENDARY EGG': 'UOVO LEGGENDARIO',
    'MYTHICAL EGG': 'UOVO MITICO',
    'MERCHANT STOCK': 'MERCE DEL MERCANTE',
    'COMMON': 'COMUNE',
    'UNCOMMON': 'NON COMUNE',
    'RARE': 'RARA',
    'EPIC': 'EPICA',
    'MYTHICAL': 'MITICA',
    'Permanent': 'Permanente',
    'Lv {a}/{b} · Permanent': 'Lv {a}/{b} · Permanente',
    'Instant': 'Immediata',
    'Boost': 'Spinta',
    'Power-up': 'Potenziamento',
    'Cursed': 'Maledetta',
    'Pact': 'Patto',
    'Nest': 'Nido',
    'Training': 'Allenamento',
    'Refuse': 'Rifiuta',
    'Keep things as they are.': 'Lascia tutto com\'è.',
    'Price {p} ❖ (this run has {h})': 'Prezzo {p} ❖ (questa partita ne ha {h})',
    'Open a common egg now.': 'Apri subito un uovo comune.',
    'Open a rare egg now.': 'Apri subito un uovo raro.',
    'Common Egg': 'Uovo comune',
    'Rare Egg': 'Uovo raro',
    # cards
    'Sharp Beaks': 'Becchi Affilati',
    'Every bird hits harder.': 'Ogni uccello colpisce più forte.',
    'Hollow Bones': 'Ossa Cave',
    'Birds climb faster (and faster birds hit harder).': 'Gli uccelli salgono più veloci (e più veloci colpiscono più forte).',
    'Feather Brake': 'Freno di Piume',
    'Birds fall more slowly: more time to bounce them.': 'Gli uccelli cadono più piano: più tempo per farli rimbalzare.',
    'Keen Eyes': 'Occhio di Falco',
    'More critical hits.': 'Più colpi critici.',
    'Heavy Blows': 'Colpi Pesanti',
    'Critical hits hurt more.': 'I critici fanno più male.',
    'Brave Hearts': 'Cuori Coraggiosi',
    'Scared birds fall less fast.': 'Gli uccelli spaventati cadono meno veloci.',
    'Steady Nerves': 'Nervi Saldi',
    'Scares wear off sooner.': 'Gli spaventi passano prima.',
    'Piercing Talons': 'Artigli Perforanti',
    'Ignore part of the armor of bats and barriers.': "Ignora parte dell'armatura di pipistrelli e barriere.",
    'Bat Hunter': 'Cacciatore di Pipistrelli',
    'More damage against bats.': 'Più danni ai pipistrelli.',
    'Lumberjack': 'Taglialegna',
    'More damage against obstacles.': 'Più danni agli ostacoli.',
    'Much more damage against obstacles, and it ignores part of their armor.': 'Molti più danni agli ostacoli, e ignora parte della loro armatura.',
    'Giant Slayer': 'Ammazzagiganti',
    'More damage against elites and bosses.': 'Più danni a elite e boss.',
    'Wide Wings': 'Ali Larghe',
    'Birds collect eggs from farther away.': 'Gli uccelli raccolgono le uova da più lontano.',
    'Lucky Feather': 'Piuma Fortunata',
    'An egg a bird collects may turn one rarity rarer.': 'Un uovo raccolto può diventare di una rarità più rara.',
    'Quick Study': 'Studio Rapido',
    'Birds earn more XP from hits and kills.': 'Gli uccelli guadagnano più XP da colpi e uccisioni.',
    'Show-off': 'Esibizionista',
    'More points.': 'Più punti.',
    'Lasting Powers': 'Poteri Duraturi',
    'Powers, timed cards and power-ups last longer.': 'Poteri, carte a tempo e potenziamenti durano di più.',
    'Potent Powers': 'Poteri Potenti',
    'Powers hit harder.': 'I poteri colpiscono più forte.',
    'Safety Net': 'Rete di Sicurezza',
    'A bird reaching the floor may bounce back instead.': 'Un uccello che tocca il fondo può invece rimbalzare.',
    'Second Wind': 'Secondo Fiato',
    'Every bird can fire its power once more per ascent.': 'Ogni uccello può usare il potere una volta in più per salita.',
    'Frenzy': 'Frenesia',
    'A short burst of damage.': 'Un breve picco di danni.',
    'Fearless': 'Impavido',
    'Bats may fail to scare the flock.': 'I pipistrelli possono non riuscire a spaventare lo stormo.',
    'Updraft': 'Corrente Ascensionale',
    'Birds fall slowly for a while.': 'Gli uccelli cadono piano per un po\'.',
    'Golden Hour': "Ora d'Oro",
    'More points for a while.': 'Più punti per un po\'.',
    'Tailwind': 'Vento in Coda',
    'A wind that lifts the whole flock.': 'Un vento che solleva tutto lo stormo.',
    'Wide Cursor': 'Cursore Largo',
    'The cursor covers more lanes.': 'Il cursore copre più corsie.',
    'Timelapse': 'Rallentatore',
    'Slow time down to catch falling birds.': 'Rallenta il tempo per riprendere gli uccelli che cadono.',
    'XP for every bird right now.': 'XP subito per ogni uccello.',
    'Glass Wings': 'Ali di Vetro',
    'Much more damage, but birds fall faster.': 'Molti più danni, ma gli uccelli cadono più veloci.',
    'Heavy Crown': 'Corona Pesante',
    'Much more score, but birds rise more slowly.': 'Molto più punteggio, ma gli uccelli salgono più piano.',
    'Reckless': 'Spericolato',
    'More crits, but scares last longer.': 'Più critici, ma gli spaventi durano di più.',
    'Blood Price': 'Prezzo di Sangue',
    'Stronger powers, but hitting things stuns longer.': 'Poteri più forti, ma colpire stordisce più a lungo.',
    "Gambler's Luck": 'Fortuna del Giocatore',
    'Luckier finds, but a smaller pickup range.': 'Ritrovamenti più fortunati, ma raggio di raccolta minore.',
    'Four-leaf Clover': 'Quadrifoglio',
    'Luck: enemies drop rarer eggs.': 'Fortuna: i nemici lasciano uova più rare.',
    'Fame': 'Fama',
    'Fixed prestige for the flock: more score, rarer drops.': 'Prestigio fisso per lo stormo: più punti, bottino più raro.',
    'Legend': 'Leggenda',
    'Multiplies the whole prestige of the flock.': 'Moltiplica tutto il prestigio dello stormo.',
    'Second Chance': 'Seconda Possibilità',
    'One more egg reroll for this run.': 'Un rilancio di uova in più per questa partita.',
    'Escape Hatch': "Via d'Uscita",
    'One more egg skip for this run.': 'Un salto di uova in più per questa partita.',
    'Wider Nest': 'Nido più Largo',
    'Every egg offers one more card.': 'Ogni uovo offre una carta in più.',
    'Lucky Nest': 'Nido Fortunato',
    'Enemies drop rarer eggs.': 'I nemici lasciano uova più rare.',
    'Patient Nest': 'Nido Paziente',
    'Dropped eggs last longer before they are gone.': 'Le uova lasciate durano di più prima di sparire.',
    'An egg of bird cards only: a new bird hatches.': 'Un uovo di soli uccelli: ne nasce uno nuovo.',
    # card effect lines
    '+{n}% damage': '+{n}% danni',
    '+{n}% damage vs obstacles': '+{n}% danni agli ostacoli',
    '+{n}% damage vs bats': '+{n}% danni ai pipistrelli',
    '+{n}% damage vs elites': '+{n}% danni alle elite',
    '+{n} crit damage': '+{n} danno critico',
    '+{n}% crit chance': '+{n}% probabilità di critico',
    '+{n} prestige': '+{n} prestigio',
    '+{n}% prestige': '+{n}% prestigio',
    '+{n}% luck (rarer drops)': '+{n}% fortuna (bottino più raro)',
    '+{n}% lucky finds (a collected egg turns rarer)': '+{n}% ritrovamenti fortunati (un uovo raccolto diventa più raro)',
    '+{n} choice per egg': '+{n} scelta per uovo',
    '+{n} egg reroll this run': '+{n} rilancio di uova in questa partita',
    '+{n} egg skip this run': '+{n} salto di uova in questa partita',
    '+{n} pickup radius': '+{n} raggio di raccolta',
    '−{n} pickup radius': '−{n} raggio di raccolta',
    '+{n} power use per ascent': '+{n} uso del potere per salita',
    '+{n} seconds an egg lasts': '+{n} secondi di durata delle uova',
    '+{n}% fear resistance': '+{n}% resistenza alla paura',
    '+{n}% fear immunity': '+{n}% immunità alla paura',
    '+{n}% fear duration': '+{n}% durata della paura',
    '−{n}% fear duration': '−{n}% durata della paura',
    '+{n}% floor save': '+{n}% salvataggio dal fondo',
    '+{n} armor pierce': '+{n} perforazione armatura',
    '+{n} armor pierce vs obstacles': '+{n} perforazione armatura contro gli ostacoli',
    '+{n} rising speed': '+{n} velocità di salita',
    '−{n} rising speed': '−{n} velocità di salita',
    '+{n} falling speed': '+{n} velocità di caduta',
    '−{n} falling speed': '−{n} velocità di caduta',
    '+{n}% power strength': '+{n}% forza dei poteri',
    '+{n}% power duration': '+{n}% durata dei poteri',
    '+{n}% score': '+{n}% punteggio',
    '+{n}% XP': '+{n}% XP',
    '+{n} XP to every bird': '+{n} XP a ogni uccello',
    '+{n}% impact stun': '+{n}% stordimento da impatto',
    'Falling birds −{n} speed': 'Uccelli in caduta −{n} velocità',
    'Rising birds +{n} speed': 'Uccelli in salita +{n} velocità',
    'The game runs {n}× slower': 'Il gioco va {n}× più lento',
    'Bounce {n} lanes with one press': 'Fa rimbalzare {n} corsie con un tasto',
    # ------------------------------------------------------------------ tutorial
    'KEEP THEM FLYING': 'TIENILI IN VOLO',
    'Birds fall. Press {bounce} when one is over the cursor to send it back up; {move} moves the cursor. '
    'A bird that touches the ground is lost.': (
        'Gli uccelli cadono. Premi {bounce} quando uno è sopra il cursore per rimandarlo su; {move} muove il '
        'cursore. Un uccello che tocca terra è perso.'
    ),
    'Press {bounce} on a RISING bird to fire its power: every kind has its own. '
    'SETTINGS > CONTROLS > POWER BUTTON moves powers to {power}.': (
        'Premi {bounce} su un uccello IN SALITA per usare il suo potere: ogni specie ha il suo. '
        'IMPOSTAZIONI > COMANDI > TASTO POTERE sposta i poteri su {power}.'
    ),
    'Rising birds hit what is above them. Break obstacles for points and XP; a bird that hits one and '
    'does not break it is knocked back down.': (
        "Gli uccelli in salita colpiscono ciò che hanno sopra. Rompi gli ostacoli per punti e XP; un uccello "
        "che ne colpisce uno senza romperlo viene ributtato giù."
    ),
    'Bats scare birds: a scared bird falls faster and cannot be bounced for a moment. Fast birds (Blue) '
    'fall furthest. Fear resistance and shorter scares are a build of their own.': (
        'I pipistrelli spaventano gli uccelli: uno spaventato cade più veloce e per un attimo non rimbalza. '
        'I più veloci (Blu) cadono più lontano. Resistenza alla paura e spaventi brevi sono una build a sé.'
    ),
    'Some birds work together when they fly side by side. Bring the two marked birds together: {swap} on '
    'one, move next to the other, {swap} again.': (
        'Alcuni uccelli lavorano insieme quando volano affiancati. Avvicina i due uccelli segnati: {swap} su '
        "uno, spostati accanto all'altro, di nuovo {swap}."
    ),
    '{swap} on a lane, move, {swap} again: the two birds change lanes. Every swap costs momentum: swap to '
    'slow down when the gear climbs too high, and to put the right bird in the right lane.': (
        '{swap} su una corsia, spostati, di nuovo {swap}: i due uccelli si scambiano corsia. Ogni scambio costa '
        'slancio: scambia per rallentare quando la marcia sale troppo e per mettere l\'uccello giusto nella '
        'corsia giusta.'
    ),
    'Momentum grows while your flock flies high (its centre of mass, above a third of the screen) and drops '
    'while it sinks low. Momentum raises the gear: faster, more points, but birds fall faster too.': (
        'Lo slancio cresce mentre lo stormo vola alto (il suo baricentro sopra un terzo dello schermo) e cala '
        'quando scende. Lo slancio alza la marcia: più veloce, più punti, ma anche gli uccelli cadono più veloci.'
    ),
    'Every egg offers cards; rarer eggs, rarer cards. Lasting cards have levels and a run follows only a few '
    'kinds: a common card spends a level on a small value, so wait for rare ones. {reroll} rerolls, {skip} '
    'skips. Timed cards and birds cost no level.': (
        'Ogni uovo offre carte; uova più rare, carte più rare. Le carte permanenti hanno livelli e una partita '
        'ne segue solo pochi tipi: una carta comune spende un livello per poco, quindi aspetta quelle rare. '
        '{reroll} rilancia, {skip} salta. Carte a tempo e uccelli non costano livelli.'
    ),
    'The road stops until the boss is dead. Beat it for its pact: a strong bonus with a price.': (
        'La strada si ferma finché il boss non muore. Battilo per il suo patto: un bonus forte con un prezzo.'
    ),
    'A pact gives a lot and takes something back. You may refuse it.': (
        'Un patto dà molto e si riprende qualcosa. Puoi rifiutarlo.'
    ),
    'Birds earn XP by hitting things and climb grades: stronger, and more powers per ascent. Some kinds evolve '
    'at the top grade.': (
        'Gli uccelli guadagnano XP colpendo e salgono di grado: più forti e con più poteri per salita. Alcune '
        'specie si evolvono al grado massimo.'
    ),
    'Bats come in waves, one every so often, whether you killed the last ones or not. The boss comes only when '
    'every wave of its level is dead.': (
        'I pipistrelli arrivano a ondate, una ogni tanto, che tu abbia ucciso le ultime o no. Il boss arriva '
        'solo quando ogni ondata del suo livello è morta.'
    ),
    "Between worlds the merchant sells eggs and lives for the run's feathers: what you spend comes off the "
    "run's reward.": (
        'Tra un mondo e l\'altro il mercante vende uova e vite per le piume della partita: quello che spendi '
        'viene tolto dalla ricompensa.'
    ),
    'A bat bit one of your birds. It scores nothing and may bite its neighbours: keep your flock away from it.': (
        'Un pipistrello ha morso un tuo uccello. Non fa punti e può mordere i vicini: tieni lo stormo lontano.'
    ),
    '{pair}. Every pair of kinds that works together is in the BIRDPEDIA: build your lanes around them.': (
        "{pair}. Ogni coppia di specie che lavora insieme è nell'UCCELLOPEDIA: costruisci le corsie intorno a loro."
    ),
    'Music and sounds: SETTINGS > SOUND.': 'Musica e suoni: IMPOSTAZIONI > AUDIO.',
    'NEW BIRD: {b}': 'NUOVO UCCELLO: {b}',
    'EVOLUTION: {b}': 'EVOLUZIONE: {b}',
    # ------------------------------------------------------------------ game over
    'GAME OVER': 'PARTITA FINITA',
    'THE SIX WORLDS ARE YOURS': 'I SEI MONDI SONO TUOI',
    'Final Score:    {s}': 'Punteggio:      {s}',
    'Level Reached:  {l}': 'Livello:        {l}',
    'Time Played:    {t}': 'Tempo:          {t}',
    'Enter name for leaderboard:': 'Il tuo nome per la classifica:',
    '> [ RETRY ] <': '> [ RIPROVA ] <',
    '    RETRY': '    RIPROVA',
    '    EXIT': '    ESCI',
    '> [  EXIT ] <': '> [  ESCI  ] <',
    '{navigate} select | {select} confirm': '{navigate} scegli | {select} conferma',
    'Type your name, or arrows + {confirm} to pick keys (OK to confirm) | ESC skip': (
        'Scrivi il nome, o frecce + {confirm} per scegliere i tasti (OK conferma) | ESC salta'
    ),
    'D-pad pick a key | {select} type | {delete} delete | {pause} done': (
        'Croce: scegli un tasto | {select} scrivi | {delete} cancella | {pause} fatto'
    ),
    # replays from the home
    'Replay:': 'Replay:',
    'Not archived yet: verified games are, in a few minutes.': 'Non ancora archiviata: le partite verificate lo sono tra pochi minuti.',
    'Played with another version of the game: it cannot be replayed.': (
        "Giocata con un'altra versione del gioco: non si può rivedere."
    ),
    # world names
    'WINDY WOODS (1-1 to 1-3)': 'BOSCHI VENTOSI (da 1-1 a 1-3)',
    'THE BORDERS (2-1 to 2-3)': 'I CONFINI (da 2-1 a 2-3)',
    'ROTTEN MARSHES (3-1 to 3-3)': 'PALUDI MARCE (da 3-1 a 3-3)',
    'THE DARK SWAMP (4-1 to 4-3)': 'LA PALUDE OSCURA (da 4-1 a 4-3)',
    'THE VOID CAVE (5-1 to 5-3)': 'LA CAVERNA DEL VUOTO (da 5-1 a 5-3)',
    'MOUNTAIN RANGE (6-1 to 6-3)': 'CATENA MONTUOSA (da 6-1 a 6-3)',
    'Red': 'Rosso',
    'Yellow': 'Giallo',
    'Blue': 'Blu',
    # bird tips
    'Hold {bounce} on its lane while it rises: it stops and charges, and fires when you let go. The longer the '
    'charge and the more Reds beside it, the harder the shot.': (
        'Tieni premuto {bounce} sulla sua corsia mentre sale: si ferma e si carica, e spara quando lasci. Più '
        'lunga la carica e più Rossi accanto, più forte il colpo.'
    ),
    'No power of its own: it takes the best stats of its two neighbours, and counts as a Yellow and as a Red '
    'for their bonuses.': (
        'Nessun potere suo: prende le statistiche migliori dei due vicini e conta come Giallo e come Rosso per '
        'i loro bonus.'
    ),
    'It bounces by itself while it has charge. {bounce} on it while it rises winds it up (+1, up to 3): its '
    'speed is its charge. It loses one every 30 s.': (
        'Rimbalza da solo finché ha carica. {bounce} mentre sale gli dà la carica (+1, fino a 3): la sua '
        'velocità è la sua carica. Ne perde una ogni 30 s.'
    ),
    'Learns 1.5x faster. {bounce} while it rises drops a crumb of its XP for another bird to pick up; after '
    'its 5th crumb it is gone.': (
        'Impara 1,5 volte più in fretta. {bounce} mentre sale lascia una briciola dei suoi XP che un altro '
        'uccello può raccogliere; dopo la 5ª briciola sparisce.'
    ),
    'It passes through enemies, obstacles and loot. {bounce} while it rises makes it solid for 3 s: fast, very '
    'strong and fearless. Time it on what is above.': (
        'Passa attraverso nemici, ostacoli e bottino. {bounce} mentre sale lo rende solido per 3 s: veloce, '
        'fortissimo e senza paura. Usalo al momento giusto su ciò che ha sopra.'
    ),
    '{bounce} while it rises: a tailwind on its lane and both neighbours. Birds there rise faster (and hit '
    'harder) and fall slower.': (
        '{bounce} mentre sale: vento in coda sulla sua corsia e sulle due vicine. Lì gli uccelli salgono più '
        'veloci (e colpiscono più forte) e cadono più piano.'
    ),
    'What it hits may freeze: frozen bats move slowly and lose armor. {bounce} while it rises sends a frost '
    'wave over three lanes. Next to a Red, the Red shots freeze.': (
        'Ciò che colpisce può congelarsi: i pipistrelli congelati sono lenti e perdono armatura. {bounce} '
        'mentre sale manda un\'onda di gelo su tre corsie. Accanto a un Rosso, i colpi del Rosso congelano.'
    ),
    'What it hits may be poisoned. {bounce} while it rises makes its poisons virulent: the target slows and '
    'loses armor for good. Next to a Red, the Red shots poison.': (
        'Ciò che colpisce può essere avvelenato. {bounce} mentre sale rende i veleni virulenti: il bersaglio '
        'rallenta e perde armatura per sempre. Accanto a un Rosso, i colpi del Rosso avvelenano.'
    ),
    'What it hits may bleed. {bounce} while it rises: a frenzy, faster, more crits and more bleeding.': (
        'Ciò che colpisce può sanguinare. {bounce} mentre sale: frenesia, più veloce, più critici e più sanguinamento.'
    ),
    'Slow and heavy. Every {bounce} while it rises (up to 3) loads inertia: faster, harder hits and knockback. '
    'After a hit it hangs, then falls in steps: one {bounce} a step.': (
        'Lento e pesante. Ogni {bounce} mentre sale (fino a 3) carica inerzia: più veloce, colpi più forti e '
        'contraccolpo. Dopo un colpo resta sospeso, poi cade a scatti: un {bounce} a scatto.'
    ),
    'Big and heavy: it takes 15 presses of {bounce} to bounce it (every third slows its fall). It hits hard '
    'and scores double.': (
        'Grande e pesante: servono 15 pressioni di {bounce} per farlo rimbalzare (ogni terza rallenta la '
        'caduta). Colpisce forte e fa punti doppi.'
    ),
    'Anything can happen: random speed, damage and prestige, it may swap lanes, nudge your cursor or copy itself.': (
        'Può succedere di tutto: velocità, danni e prestigio casuali, può cambiare corsia, spostarti il '
        'cursore o copiarsi.'
    ),
    'At the floor it wraps to the ceiling while it has charge. The charge runs out; {bounce} on its lane may '
    'give some back.': (
        'Toccato il fondo ricompare in alto finché ha carica. La carica finisce; {bounce} sulla sua corsia '
        'può ridargliene un po\'.'
    ),
    'A Blue at grade S. Its power bounces falling birds within two lanes and fires the powers of the Yellow, '
    'Red and Blue birds there.': (
        'Un Blu al grado S. Il suo potere fa rimbalzare gli uccelli che cadono entro due corsie e attiva i '
        'poteri di Gialli, Rossi e Blu lì vicino.'
    ),
    'A Red at grade S. It kills anything in one hit. At the ceiling it turns into an egg: {bounce} on its lane '
    'may wake it, but an egg not woken in time is lost.': (
        'Un Rosso al grado S. Uccide tutto con un colpo. In cima diventa un uovo: {bounce} sulla sua corsia '
        'può svegliarlo, ma un uovo non svegliato in tempo è perso.'
    ),
    'A Yellow at grade S. Barely hurts enemies, but a lot of score and prestige: hard to keep alive, worth it.': (
        'Un Giallo al grado S. Fa pochi danni, ma tanti punti e prestigio: difficile tenerlo in vita, ne vale la pena.'
    ),
    'BOSS': 'BOSS',
    'ZOMBIE': 'ZOMBIE',
    'Merchant': 'Mercante',
    'English': 'English',
    'Start': 'Partenza',
    'Speed {s} · Damage {d}': 'Velocità {s} · Danni {d}',
    '{k} {g}, lane {n}': '{k} {g}, corsia {n}',
    'Cards taken: {n}': 'Carte prese: {n}',
    '{n} ❖ to spend': '{n} ❖ da spendere',
    '{n} ❖ earned in all': '{n} ❖ guadagnate in tutto',
    '{n} bats left': '{n} pipistrelli rimasti',
    '{n} bats, tier {t}': '{n} pipistrelli, livello {t}',
    'Flock bonus': 'Bonus stormo',
    'Every bird (cards, pacts):': 'Ogni uccello (carte, patti):',
    'Pacts:': 'Patti:',
    'SETTINGS > CONTROLS.': 'IMPOSTAZIONI > COMANDI.',
    'SETTINGS > ONLINE turns them on.': 'IMPOSTAZIONI > ONLINE le attiva.',
    '(it needs SETTINGS > ONLINE)': '(serve IMPOSTAZIONI > ONLINE)',
    'Offline: the leaderboards could not': 'Offline: non è stato possibile',
    'be read.': 'leggere le classifiche.',
    'REROLLS': 'RILANCI',
    'SKIPS': 'SALTI',
    'OPENING CARD': 'CARTA INIZIALE',
    # ------------------------------------------------------------------ mastery
    'MASTERY': 'MAESTRIA',
    'Mastered!': 'Padroneggiato!',
    '{b} can now be a starting bird': '{b} ora può essere tra gli uccelli di partenza',
    'Master a bird to start with it: FLOCK > MASTERY': 'Padroneggia un uccello per partire con lui: STORMO > MAESTRIA',
    'Mastered birds may be starting birds (FORMATIONS > START):': 'Gli uccelli padroneggiati possono partire nello stormo (FORMAZIONI > START):',
    'any common or uncommon, {n} rare at most, one epic or rarer.': 'comuni e non comuni senza limiti, al massimo {n} rari, un solo epico o più raro.',
    '{a} ({b}): mastered': '{a} ({b}): padroneggiato',
    'Fire {n} Red shots with a Patchwork beside the Red': 'Spara {n} colpi di Rosso con un Patchwork accanto',
    'Fire {n} fully charged Purple shots': 'Spara {n} colpi di Purple caricati al massimo',
    "Freeze {n} enemies with a Frosty's frost wave": "Congela {n} nemici con l'onda di gelo di un Frosty",
    'Deal {n} poison damage': 'Infliggi {n} danni da veleno',
    'Deal {n} bleed damage': 'Infliggi {n} danni da sanguinamento',
    'Hit {n} times with a Rock at full inertia (3 UPs)': 'Colpisci {n} volte con un Rock a inerzia piena (3 UP)',
    'Have {n} Cookie crumbs picked up by other birds': 'Fai raccogliere {n} briciole di Cookie ad altri uccelli',
    "Deal {n} impact damage under a Twister's tailwind": 'Infliggi {n} danni da impatto nel vento in coda di un Twister',
    'Wind a Clockwork {n} times on a low charge (yellow light)': 'Ricarica un Clockwork {n} volte in carica bassa (luce gialla)',
    'Kill {n} bats with a solid Stealth': 'Uccidi {n} pipistrelli con uno Stealth solido',
    'Bounce 3 birds or more with one White power, {n} times': 'Fai rimbalzare 3 o più uccelli con un solo potere del Bianco, {n} volte',
    'Kill {n} elite bats with a Phoenix': 'Uccidi {n} pipistrelli élite con una Fenice',
    'End {n} worlds with a Gold alive': 'Finisci {n} mondi con un Oro vivo',
    'Bounce a Dinosaur {n} times in one run': 'Fai rimbalzare un Dinosauro {n} volte in una partita',
    'A Glitch survives the floor {n} times': 'Un Glitch sopravvive al fondo {n} volte',
    'A Rainbow wraps from the floor {n} times in one run': 'Un Rainbow passa dal fondo al soffitto {n} volte in una partita',
    # ------------------------------------------------------------------ cursors
    'CURSOR': 'CURSORE',
    'Cursor': 'Cursore',
    'Unlocked!': 'Sbloccato!',
    '{a} cursor: FLOCK > CURSOR': 'Cursore {a}: STORMO > CURSORE',
    'Unlock a cursor first: ENTER shows how': 'Prima sblocca un cursore: INVIO mostra come',
    'LEFT / RIGHT on CURSOR picks the cursor of your next runs.': 'SINISTRA / DESTRA su CURSORE sceglie il cursore delle prossime partite.',
    'Not in co-op or weekly challenges. Same leaderboards for all.': 'Non in co-op né nelle sfide settimanali. Classifiche uguali per tutti.',
    '{a}: unlocked': '{a}: sbloccato',
    '{a}: locked': '{a}: bloccato',
    'Not with: {a}': 'Senza: {a}',
    'Score x{n}': 'Punteggio x{n}',
    'Unlock: {a}': 'Sblocco: {a}',
    'Normal': 'Normale',
    'Gust': 'Raffica',
    'Bouncy': 'Rimbalzo',
    'Wide': 'Largo',
    'Twin': 'Gemello',
    'Egg': 'Uova',
    'Phoenix': 'Fenice',
    "A permanent tailwind on the cursor's lane and the two beside it": 'Vento in coda permanente sulla corsia del cursore e sulle due accanto',
    'Bounce near the start line: a sprint without fear. On it: a phoenix launch': 'Rimbalzo vicino alla partenza: scatto senza paura. Sulla linea: lancio da fenice',
    'Always three lanes wide; only the middle bird fires its power': "Sempre largo tre corsie; solo l'uccello al centro usa il potere",
    'A mirror cursor on the opposite lane: UP acts on both': 'Un cursore specchio sulla corsia opposta: SU agisce su entrambe',
    'Jumps to a random lane now and then, without warning': 'Ogni tanto salta su una corsia a caso, senza preavviso',
    "Enemies' eggs fall from the top onto the cursor's lanes, gone at the start line": "Le uova dei nemici cadono dall'alto sulle corsie del cursore, spariscono alla partenza",
    'Finish the game 3 times': 'Finisci il gioco 3 volte',
    'End a world from the fourth on without losing a bird': 'Finisci un mondo dal quarto in poi senza perdere uccelli',
    'Finish the game': 'Finisci il gioco',
    'Finish the game without a swap': 'Finisci il gioco senza scambi',
    'Finish the game with a Glitch alive': 'Finisci il gioco con un Glitch vivo',
    'Open 200 eggs and finish the game': 'Apri 200 uova e finisci il gioco',
}
