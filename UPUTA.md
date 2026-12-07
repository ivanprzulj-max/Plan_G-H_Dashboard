# Uputa — scenarijski dashboard PGH-a za vaš grad

Namijenjeno kolegama koji izrađuju Plan grijanja i hlađenja i žele za svoj grad izgraditi scenarijski dashboard
istim motorom i logikom. Posao se radi u **Claude Codeu** (desktop aplikacija ili terminal), a ova uputa je slijed
koraka kojeg se treba držati. Tehnički opis je u `docs/KAKO_RADI.md`.

**Najkraći put:** `Postavi.cmd` (dio A) → u Claude Codeu `/pgh-dashboard <grad>`. Claude vas tada vodi kroz dijelove
C, D i E ove upute i sam pokreće naredbe; vi donosite odluke i odobravate kapije. Uputa ostaje mjerodavan opis
postupka — za rad korak po korak i za provjeru onoga što Claude radi.

**Tri stvari koje vrijede cijelo vrijeme:**

1. **Kod je zajednički, podaci su vaši.** Repozitorij je javan. U njega ne ide ništa iz vašega grada — ni Master, ni
   definicija, ni karta, ni izgrađena preslika.
2. **Brojke računa Master vašega grada.** Motor su novi listovi `DB_*`; postojeće ćelije se ne diraju. Kanonski
   Master mijenja se tek nakon provjera i izričitog odobrenja voditelja plana.
3. **Odluke donosi voditelj plana.** Claude Code postavlja pitanja u krugovima, svako s preporukom; odluke se
   zapisuju u dnevnik grada prije gradnje.

**Što morate imati za svoj grad:**

| Za što | Što | Odakle |
|---|---|---|
| motor i sučelje | Master tablica grada s mjerama, potencijalima, troškovima i ciljnim scenarijem | Plan grijanja i hlađenja grada |
| karta širenja mreže | GIS slojevi u EPSG:3765: toplinska mreža, lokacije i trase mjera, zone širenja | prostorna analiza Plana |
| preklop s prostornim planovima | PDF-ovi kartografskih prikaza sa sačuvanim slojevima i barem jedna mreža poznatih koordinata za georeferenciranje | grad, operator mreže |

Dashboard radi i samo s Masterom; karta i preklop dodaju se kad slojevi postoje.

Sadržaj: [A. Postavljanje](#a-postavljanje) · [B. Proba na demo-gradu](#b-proba-na-demo-gradu) ·
[C. Vaš grad: motor](#c-vaš-grad-motor) · [D. Karta](#d-karta) · [E. Objava preslike](#e-objava-preslike-claude-artefakt) ·
[F. Održavanje](#f-održavanje) · [G. Česte greške](#g-česte-greške)

---

## A. Postavljanje

Jednom po računalu.

1. **Preduvjeti:** Windows 10/11, Microsoft Excel (desktop, Microsoft 365), [Python](https://www.python.org/downloads/)
   3.12 ili noviji (provjereno na 3.14; pri instalaciji uključite „Add python.exe to PATH”),
   [Git](https://git-scm.com/download/win), Claude Code.
2. **Klonirajte repozitorij izvan OneDrivea** (sinkronizirana mapa ometa git i Excel):

   ```powershell
   git clone https://github.com/ivanprzulj-max/Plan_G-H_Dashboard.git C:\repos\Plan_G-H_Dashboard
   ```

3. **Dvoklik na `Postavi.cmd`** u mapi repozitorija. Skripta stvara virtualno okruženje `.venv`, instalira pakete iz
   `requirements.txt` i na izmišljenom gradu prolazi cijeli postupak (dio B). Radne kopije idu u `C:\pgh-rad`; drugu
   mapu izvan OneDrivea zadajete varijablom okruženja `PGH_RAD`.

   Ručno, umjesto skripte: `python -m venv .venv` pa `.venv\Scripts\python -m pip install -r requirements.txt`.
   Za kartu (dio D) dodatno: `.venv\Scripts\python -m pip install --only-binary=:all: -r requirements-karta.txt`

4. **Claude Code:** otvorite `C:\repos\Plan_G-H_Dashboard` kao projekt — učitavaju se pravila (`CLAUDE.md`) i
   naredba `/pgh-dashboard`. Mapu svojega grada dodajte kao dodatnu mapu sesije i napišite:

   ```
   /pgh-dashboard <naziv grada>
   ```

U PowerShellu prije ručnog pokretanja skripti postavite `$env:PYTHONIOENCODING = "utf-8"` (ispisi imaju dijakritike).

---

## B. Proba na demo-gradu

`Postavi.cmd` na izmišljenom gradu „Demograd” radi isto što ćete raditi za svoj grad: stvara Master, gradi motor na
kopiji, provjerava ga i izvozi parametre. Mora završiti ovako:

```
  [✓] Definicija i popis ulaza
  [✓] Kopije Mastera izvan OneDrivea
  [✓] Gradnja motora (0 grešaka u ćelijama)
  [✓] Motor = neovisna referenca
  [✓] Ostatak Mastera netaknut
  [✓] Parametri za sučelje i presliku
  Kontrola naspram ciljnog scenarija Plana: 4 od 4 ✓
```

Time je dokazano da Excel, Python i skripte rade na vašem računalu. Na pitanje na kraju odgovorite „D” — otvara se
demo dashboard (`http://127.0.0.1:8765/`); adresa `http://127.0.0.1:8765/?paritet=1` mora javiti `U REDU`.
Aplikaciju gasite s Ctrl+C u njezinu prozoru.

Otvorite `demo\definicija_grada.py` i `C:\pgh-rad\demo\poslije\MasterSheet_Demo.xlsx` (listovi `DB_*`) — to je uzorak
onoga što ćete izraditi za svoj grad. Iste korake pojedinačnim naredbama navodi `demo\README.md`.

---

## C. Vaš grad: motor

### C-1. Priprema mape podataka

```powershell
.venv\Scripts\python skripte\novi_grad.py "<Naziv grada>" --podaci "<mapa grada>\8_Radno\Dashboard_podaci" --master "<Master na SharePointu>"
```

Nastaje (postojeće datoteke se ne prepisuju):

| Što | Gdje | Čemu služi |
|---|---|---|
| `definicija_grada.py` | mapa podataka grada | sve gradsko za motor i sučelje (popunjava se u C-3) |
| `DNEVNIK_GRADA.md` | mapa podataka grada | odluke, stanje, otvorene stavke — vodi se od prvog dana |
| `karta_grada.py`, `karta_postavke.json` | mapa podataka grada | postavke karte (dio D) |
| `prije\`, `poslije\` | `C:\pgh-rad\<oznaka grada>\` | radne kopije Mastera izvan OneDrivea |
| `Pokreni_lokalno_<oznaka>.cmd` | korijen repozitorija (git ga ne prati) | dvoklik pokreće dashboard vašega grada |

Mapa podataka je u mapi vašega grada na SharePointu — nikad u repozitoriju (skripta to odbija).

### C-2. Odluke (krugovi pitanja)

Claude Code čita Plan i Master (samo za čitanje) i postavlja pitanja voditelju plana. Bez ovih odluka nema gradnje:

| # | Pitanje | Što se odlučuje |
|---|---|---|
| 1 | Koje mjere ulaze i u kojoj ulozi? | Sve mjere koje Plan i Master identificiraju, i nijedna druga. Uloge: izvor centraliziranog sustava, decentralizirani izvor, spremnik, električni kotao, hlađenje, fotonapon na zgradama, sunčana elektrana, izravno električno grijanje, industrija (`docs/DEFINICIJA_GRADA.md`, dio 4). |
| 2 | Koji je ciljni scenarij? | Zadani ulazi dashboarda: stopa obnove, isporuka u 2050., godina do koje je dopušten plin, načini i udjeli mjera — i gdje su u Masteru. |
| 3 | Postoje li uvjetni prekidač i zajednički resurs? | Npr. odluka koja otključava mjeru; granica biomase koju dijele dva izvora. |
| 4 | Koje su pretpostavke dashboarda `[P]`? | Samo ono čega u Masteru nema, s vrijednošću i izvorom. Sve ostalo je formula na Master. |
| 5 | Brzi scenariji i kontrola? | Gumbi u sučelju; pokazatelji kojima se motor stalno uspoređuje s ciljnim scenarijem Mastera. |

Ako mjera ne stane ni u jednu ulogu ili Master nema podatak koji motor traži: to je **otvorena stavka `[O]`** u
dnevniku, ne prilika za pretpostavku. Ništa se ne prepisuje iz demo-primjera ni iz drugoga grada.

### C-3. Definicija grada

Popunite `definicija_grada.py` prema odlukama (Claude Code to radi uz vas); svako polje opisuje
`docs/DEFINICIJA_GRADA.md`. Svaka brojka je formula na ćeliju Mastera.

### C-4. Gradnja i provjere na kopiji — jednom naredbom

Master ne smije biti otvoren u Excelu dok ga skripta kopira.

```powershell
.venv\Scripts\python skripte\izgradi.py --podaci "<mapa podataka>" --master "<Master na SharePointu>"
```

Kanonski Master se pritom **ne mijenja**: skripta ga kopira u `C:\pgh-rad\<oznaka>\prije` i `\poslije` i radi ondje.

| Korak | Što radi | Mora biti |
|---|---|---|
| 1. Popis ulaza | provjerava definiciju i piše `ULAZI_MOTORA.md` — svaka ćelija Mastera koju motor čita | bez grešaka; **popis pregledajte s voditeljem plana** (ugovor o ulazima) |
| 2. Kopije | Master → `prije\` i `poslije\` | — |
| 3. Gradnja | listovi `DB_*` u kopiji `poslije` | `greške u ćelijama: 0` |
| 4. Neovisna provjera | Excel naspram Python izračuna u nizu scenarija | `U REDU` |
| 5. Usporedba listova | `prije` naspram `poslije` | `NEMA RAZLIKA izvan listova DB_*` — ostatak Mastera je netaknut |
| 6. Parametri | `params_lokalno.json` i `engine_dump.json` u mapu podataka | — |

Na kraju ispisuje sažetak (šest kvačica), kontrolu naspram ciljnog scenarija Plana i sljedeći korak. Opcije:
`--bez-kopiranja` (radi na postojećim kopijama), `--bez-usporedbe` (preskače korak 5 na velikom Masteru; prije upisa
u kanonski Master obavezan). Pojedinačne skripte (`popis_ulaza.py`, `build_engine.py`, `test_engine.py`,
`usporedi_listove.py`, `dump_engine.py`) mogu se pokretati i zasebno — redoslijed je u `CLAUDE.md`.

### C-5. Kontrola naspram Plana

Gradnja ispisuje tablicu kontrole: motor / Master / razlika / status. Svako `odstupa` treba objašnjenje — najčešće
razlika metode (godišnja bilanca naspram satnog ili dnevnog modela u Planu). Objašnjenje i tko ga je prihvatio idu u
dnevnik grada. Tolerancija se ne širi da bi kontrola „prošla”; ako je uzrok greška u definiciji, ispravite je.

### C-6. Odobrenje i upis u kanonski Master

1. Claude Code sastavlja **numerirani popis izmjena** (četiri nova lista, imenovani rasponi, zapisi u evidenciji) i
   rezultate provjera. Voditelj plana odobrava izričito.
2. Sigurnosna kopija kanonskog Mastera u mapi grada (npr. `…\Radno\_rev_<datum>\`).
3. Gradnja na svježoj kopiji s evidencijom, pa ponovljene provjere:

   ```powershell
   .venv\Scripts\python skripte\build_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx --definicija "…\definicija_grada.py" --zamijeni --log "odobrio Ime Prezime, 4. 11. 2026."
   .venv\Scripts\python skripte\test_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx
   .venv\Scripts\python skripte\usporedi_listove.py C:\pgh-rad\<grad>\prije\<Master>.xlsx C:\pgh-rad\<grad>\poslije\<Master>.xlsx --dopusti <list evidencije>
   ```

4. Dok Master nitko nema otvoren: kopirajte datoteku iz `poslije\` na mjesto kanonskog Mastera (kopiranje, ne
   premještanje), otvorite ga u Excelu i provjerite da se otvara bez upozorenja i da su listovi `DB_*` na mjestu.
5. Parametre izvezite iz te, konačne kopije:

   ```powershell
   .venv\Scripts\python skripte\dump_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx --podaci "<mapa podataka>"
   ```

Bez odobrenja se u mapu projekta na SharePointu ne piše ništa.

### C-7. Pokretanje

Dvoklik na `Pokreni_lokalno_<oznaka>.cmd` (nastao u C-1; putanje do Mastera i mape podataka možete u njemu
ispraviti). Ili:

```powershell
.venv\Scripts\python app\app.py --master "<Master na SharePointu>" --podaci "<mapa podataka>"
```

Aplikacija radi na vlastitoj snimci Mastera, pa Master smije biti otvoren u Excelu. Provjerite
`http://127.0.0.1:8765/?paritet=1` → `U REDU`. Kontrola naspram Mastera vidljiva je na dnu stranice. Prije upisa u
kanonski Master aplikaciju pokrećite nad kopijom u `poslije\` (naredbu ispisuje `izgradi.py`).

---

## D. Karta

Dashboard radi i bez karte; karta se dodaje u tri neovisna koraka. Pojedinosti, atributi slojeva i pravila prikaza:
`docs/KARTA.md`. Za kartu trebaju dodatni paketi (dio A, korak 3).

### D-1. Osnovna karta — širenje centraliziranog sustava

Karta pokazuje postojeću mrežu, zone širenja koje se priključuju kako raste isporuka, te trase i lokacije mjera koje
se pale kad je mjera angažirana. Nastaje iz GIS slojeva vašega grada (EPSG:3765):

1. U `karta_grada.py` popunite `PROSTOR` (obuhvat karte), `MJERE_SLOJEVI` (lokacije, trase, zone) i `OSNOVNA_KARTA`
   (toplinska mreža; po želji ograničenja, ceste, rijeke, prikaz lokacija). Atribut `mjera` u slojevima mora nositi
   oznake mjera iz definicije grada.
2. U definiciji grada navedite zone redom priključenja, s indikativnom toplinom i mjerom-uvjetom
   (`SUCELJE['zone']`), ili ih dajte kao atribute sloja zona (`toplina_gwh`, `uvjet_mjera`).
3. Pokrenite:

   ```powershell
   .venv\Scripts\python skripte\karta_osnovna.py "<mapa podataka>" --grad "<mapa podataka>\karta_grada.py" --definicija "<mapa podataka>\definicija_grada.py"
   ```

Nastaje `mapdata_lokalno.json`; ispis navodi duljinu mreže, lokacije, trase i zone te rezultat provjere prema
definiciji. Slojevi mjera su izlaz prostorne analize Plana — ako ih još nema, dashboard ih ne nadomješta okvirnim
crtežom.

### D-2. Slojevi prostornih planova i preklop ograničenja

Ako su kartografski prikazi planova PDF-ovi sa sačuvanim slojevima, lanac `skripte\karta_pp\` izvlači slojeve,
georeferencira ih i računa presjeke s mjerama. Sve gradsko (listovi, katalog slojeva, razine ograničenja) ide u
`karta_grada.py`. Zatim jedna naredba, koja se ponavlja dok katalog nije potpun:

```powershell
.venv\Scripts\python skripte\karta_pp\izgradi_kartu.py C:\pgh-rad\<grad>\karta "<mapa podataka>" --grad "<mapa podataka>\karta_grada.py"
```

Skripta staje na georeferenciranju (jedini korak koji traži prosudbu) i ispisuje što treba napraviti; postupak i
što provjeriti u svakom koraku opisuje `docs/KARTA.md`, dio 2. Razine ograničenja su prijedlog `[P]` dok ih ne
potvrdi pravna analiza.

### D-3. Veza s GIS poslužiteljem (neobavezno)

`karta_postavke.json` (u mapi podataka) i `skripte\Pohrani_GIS_prijavu.cmd`, koju pokreće **korisnik**.
Lozinku nikad ne upisujte u datoteku, naredbu ni u razgovor s Claudeom. Prijavu u sučelju pokreće samo korisnik.

---

## E. Objava preslike (Claude artefakt)

Preslika je samostalna stranica: isto sučelje i ista karta, brojke računa preglednik (JS preslika motora), bez Excela.

1. Uvjeti: parametri svježe izvezeni iz Mastera (C-4 ili C-6) i paritet `U REDU` (C-7).
2. Gradnja:

   ```powershell
   .venv\Scripts\python prototip\build_artifact.py --podaci "<mapa podataka>"
   ```

   Nastaju `<mapa podataka>\preslika\<grad>_dashboard.html` i `<grad>_dashboard_files.json` (popis datoteka karte).
   Stranica je potpuna i spremna za objavu: uz naslov nosi i kratak opis za pretragu (oznaka `claude:search`), koji
   skripta sastavlja iz naziva grada i onoga što stranica prikazuje. Drukčiji opis zadaje se s `--opis "…"`: dvije
   do četiri rečenice, manje od 600 znakova, samo ono što se na stranici i vidi (bez imena osoba i bez podataka kojih
   na stranici nema).
3. U Claude Codeu: *„Objavi `<…>\preslika\<grad>_dashboard.html` kao artefakt; prateće datoteke karte su u
   `<grad>_dashboard_files.json`.”* Claude prije objave pročita stranicu, objavi je (stranicu kao `index.html`,
   datoteke karte pod putanjama iz popisa) i vrati poveznicu. Artefakt je u početku privatan; dijeljenje poveznicom
   uključuje vlasnik.
4. Pri svakoj novoj verziji objavljujte **na istu adresu** (recite Claudeu da ažurira postojeći artefakt), da
   poveznice koje ste podijelili ostanu valjane. Adresu zapišite u dnevnik grada.

Prije dijeljenja provjerite da u stranici nema ničega povjerljivog: preslika nosi parametre iz Mastera i nazive
mjera. Tko ima poveznicu, vidi sve.

Ista stranica radi i izvan Claudea, na bilo kojem statičkom poslužitelju: uz nju kopirajte mapu `karta\`. Ako alat
za objavu kostur stranice (`<html>…</html>`) dodaje sam i traži samo sadržaj, gradite s `--bez-kostura`.

---

## F. Održavanje

| Kad | Što |
|---|---|
| **Revizija Mastera** | Provjerite `ULAZI_MOTORA.md` (umetnuti redci pomiču reference!) → ponovite C-4 do C-7 → ponovno izgradite presliku. |
| **Promjena mjera ili ciljnog scenarija u Planu** | Odluka u dnevnik → izmjena definicije → C-4 do C-7. |
| **Novi ili izmijenjeni GIS slojevi** | D-1 (`karta_osnovna.py`), a ako su se promijenile lokacije, trase ili zone i D-2 (`izgradi_kartu.py` — ponavlja samo gradnju karte) → ponovno izgradite presliku. |
| **Nova verzija koda** | `git pull` u repozitoriju. Ako se promijenila verzija motora (ispis gradnje), ponovite C-4 do C-7. |
| **Poboljšanje jezgre** | Granu ili pull request prema repozitoriju; izmjena pravila ide u sve tri implementacije i mora proći provjere. |

Vlastite izmjene koda ne držite samo lokalno: ili ih predložite u repozitorij, ili ih nemojte raditi — inače vas
sljedeći `git pull` dovodi u sukob.

---

## G. Česte greške

| Simptom | Uzrok i rješenje |
|---|---|
| `Postavi.cmd`: „Python 3.12 ili noviji nije pronađen” | Python nije instaliran ili nije na PATH-u (ili se javlja prečac Microsoft Storea). Instalirajte ga s python.org uz „Add python.exe to PATH” i otvorite novi prozor. |
| `Postavi.cmd` staje na instalaciji paketa | Nema pristupa internetu ili ga ograničava vatrozid; pokrenite ručno `.venv\Scripts\python -m pip install -r requirements.txt` i pročitajte poruku. |
| Skripta javlja „oznaka POPUNI ostala je u …” | Definicija nije do kraja popunjena. |
| „Master je otvoren u Excelu” | Zatvorite Master (ili `izgradi.py --bez-kopiranja` nad postojećim kopijama). |
| Gradnja: `greške u ćelijama` veće od 0 | Formula u definiciji pokazuje na nepostojeći list ili praznu ćeliju; ispis navodi list, redak i stupac. |
| `#N/A` u retku isporuke ili hlađenja | Bazna godina kontrolnih putanja veća je od 2026. ili stupci kontrolnih godina nisu dobro zadani. |
| Kontrola: isporuka u međugodinama odstupa | Referentna putanja u prvoj kontrolnoj godini nije jednaka baznoj isporuci. |
| Excel prikazuje „Can't Save Your Changes” ili skripta stoji | Master je otvoren iz sinkronizirane mape. Skripte pokrećite samo nad kopijom u `C:\pgh-rad`. |
| Aplikacija: „Master nema ugrađen motor ove verzije” | U Masteru nema `DB_meta` — motor nije izgrađen ili je starije izvedbe; izgradite ga (C-4). |
| Aplikacija: „Nema parametara grada” | Nije zadan `--master` ni mapa podataka s `params_lokalno.json`. |
| „Upiši u Master” odbija upis | Master je otvoren u Excelu; zatvorite ga i ponovite. |
| Paritet nije `U REDU` | Parametri su iz druge verzije Mastera — ponovite izvoz (`dump_engine.py`); ako i dalje odstupa, prijavite kao grešku jezgre. |
| Karta je prazna | U mapi podataka nema `mapdata_lokalno.json` (D-1). |
| Zone se crtaju, ali se ne „priključuju” | Nema topline zona: `SUCELJE['zone']` u definiciji ili atribut `toplina_gwh` u sloju; nazivi zona moraju biti jednaki u oba. |
| `karta_osnovna.py`: upozorenje o oznaci | Atribut `mjera` u sloju nije oznaka mjere iz definicije — ispravite sloj ili definiciju. |
| `izgradi_kartu.py` staje s „Nedostaje: georef_….json” | Očekivano pri prvom prolazu: napravite georeferenciranje (`docs/KARTA.md`, 2.2) pa ponovite. |
| `izgradi_kartu.py`: „u radnoj mapi nedostaje … slika maski” | U radnu mapu prenesen je samo `<LIST>.pkl`, bez pratećih slika tog lista. Ponovite izvlačenje: ista naredba uz `--od slojevi --listovi <LIST>`. |
| Instalacija paketa za kartu pokušava graditi iz izvora | Uvijek s `--only-binary=:all:`; `fiona` nije potrebna. |
| Znakovi č, ć, ž krivo ispisani ili `UnicodeEncodeError` | `$env:PYTHONIOENCODING = "utf-8"` prije skripti. |
| U Upravitelju zadataka ostao skriveni Excel | Nakon zatvaranja aplikacije ili skripte njezina skrivena instanca Excela zna ostati još do oko minute pa nestane sama (izmjereno 3–60 s). Ne gasite Excel napamet — među procesima može biti i vaš otvoreni dokument. |
