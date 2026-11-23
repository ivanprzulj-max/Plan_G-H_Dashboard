# Uputa — scenarijski dashboard PGH-a za vaš grad

Namijenjeno kolegama koji izrađuju Plan grijanja i hlađenja i žele za svoj grad izgraditi scenarijski dashboard
istim motorom i logikom. Posao se radi u **Claude Codeu** (desktop aplikacija ili terminal), a ova uputa je slijed
koraka kojeg se treba držati. Tehnički opis je u `docs/KAKO_RADI.md`.

**Tri stvari koje vrijede cijelo vrijeme:**

1. **Kod je zajednički, podaci su vaši.** Repozitorij je javan. U njega ne ide ništa iz vašega grada — ni Master, ni
   definicija, ni karta, ni izgrađena preslika.
2. **Brojke računa Master vašega grada.** Motor su novi listovi `DB_*`; postojeće ćelije se ne diraju. Kanonski
   Master mijenja se tek nakon provjera i izričitog odobrenja voditelja plana.
3. **Odluke donosi voditelj plana.** Claude Code postavlja pitanja u krugovima, svako s preporukom; odluke se
   zapisuju u dnevnik grada prije gradnje.

Sadržaj: [A. Postavljanje](#a-postavljanje) · [B. Proba na demo-gradu](#b-proba-na-demo-gradu) ·
[C. Vaš grad: motor](#c-vaš-grad-motor) · [D. Karta](#d-karta) · [E. Objava preslike](#e-objava-preslike-claude-artefakt) ·
[F. Održavanje](#f-održavanje) · [G. Česte greške](#g-česte-greške)

---

## A. Postavljanje

Jednom po računalu.

1. **Preduvjeti:** Windows 10/11, Microsoft Excel (desktop, Microsoft 365), [Python](https://www.python.org/downloads/)
   3.12 ili noviji (provjereno na 3.14), [Git](https://git-scm.com/download/win), Claude Code.
2. **Klonirajte repozitorij izvan OneDrivea** (sinkronizirana mapa ometa git i Excel):

   ```powershell
   git clone https://github.com/ivanprzulj-max/Plan_G-H_Dashboard.git C:\repos\Plan_G-H_Dashboard
   ```

3. **Virtualno okruženje i paketi:**

   ```powershell
   cd C:\repos\Plan_G-H_Dashboard
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   Za lanac karte prostornih planova (dio D-2) dodatno:
   `.venv\Scripts\python -m pip install --only-binary=:all: -r requirements-karta.txt`

4. **Radna mapa izvan OneDrivea** za kopije Mastera i međurezultate: `C:\pgh-rad\<grad>\`.
5. **Mapa podataka grada** — u mapi vašega grada na SharePointu, npr. `…\<grad>\8_Radno\Dashboard_podaci\`. U nju
   idu definicija, dnevnik, parametri, karta i preslika.
6. **Claude Code:** otvorite `C:\repos\Plan_G-H_Dashboard` kao projekt (tada se učitava `CLAUDE.md`) i dodajte mapu
   podataka grada i radnu mapu kao dodatne mape sesije. Prva poruka neka bude:
   *„Radimo scenarijski dashboard PGH-a za grad X. Pročitaj CLAUDE.md i UPUTA.md pa kreni od dijela C.”*

U PowerShellu prije skripti postavite `$env:PYTHONIOENCODING = "utf-8"` (ispisi imaju dijakritike).

---

## B. Proba na demo-gradu

Prije vlastitoga grada prođite cijeli postupak na izmišljenom primjeru (10 minuta). Tako provjeravate da Excel,
Python i aplikacija rade na vašem računalu.

```powershell
.venv\Scripts\python demo\izradi_demo_master.py C:\pgh-rad\demo
.venv\Scripts\python skripte\build_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --definicija demo\definicija_grada.py
.venv\Scripts\python skripte\test_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --tiho
.venv\Scripts\python skripte\dump_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
.venv\Scripts\python app\app.py --master C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
```

Očekujte: gradnja bez grešaka u ćelijama, test završava s `U REDU`, u pregledniku se otvara „Demograd”. Adresa
`http://127.0.0.1:8765/?paritet=1` mora javiti `Paritet … U REDU`. Aplikaciju gasite s Ctrl+C u njezinu prozoru.

Otvorite `demo\definicija_grada.py` i `C:\pgh-rad\demo\MasterSheet_Demo.xlsx` (listovi `DB_*`) — to je uzorak
onoga što ćete izraditi za svoj grad.

---

## C. Vaš grad: motor

### C-1. Priprema mape podataka

U mapu podataka grada kopirajte iz `predlozak\`:

| Datoteka | Čemu služi |
|---|---|
| `definicija_grada.py` | sve gradsko za motor i sučelje (popunjava se u C-3) |
| `DNEVNIK_GRADA.md` | odluke, stanje, otvorene stavke — vodi se od prvog dana |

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

Popunite `definicija_grada.py` prema odlukama (Claude Code to radi uz vas). Zatim:

```powershell
.venv\Scripts\python skripte\popis_ulaza.py --definicija "<mapa podataka>\definicija_grada.py"
```

Nastaje `ULAZI_MOTORA.md` — popis svake ćelije Mastera koju motor čita. **Pregledajte ga s voditeljem plana**: to je
ugovor o ulazima. Skripta ujedno provjerava definiciju i ispisuje sve greške odjednom.

### C-4. Gradnja i provjere na kopiji

Master ne smije biti otvoren u Excelu dok ga kopirate.

```powershell
New-Item -ItemType Directory -Force C:\pgh-rad\<grad>\prije, C:\pgh-rad\<grad>\poslije
Copy-Item "<Master na SharePointu>" C:\pgh-rad\<grad>\prije\
Copy-Item "<Master na SharePointu>" C:\pgh-rad\<grad>\poslije\
.venv\Scripts\python skripte\build_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx --definicija "<mapa podataka>\definicija_grada.py"
.venv\Scripts\python skripte\test_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx
.venv\Scripts\python skripte\usporedi_listove.py C:\pgh-rad\<grad>\prije\<Master>.xlsx C:\pgh-rad\<grad>\poslije\<Master>.xlsx
```

| Provjera | Mora biti |
|---|---|
| Gradnja | `greške u ćelijama: 0` |
| `test_engine.py` | `U REDU` — Excel i neovisni Python izračun jednaki u svim scenarijima |
| `usporedi_listove.py` | `NEMA RAZLIKA izvan listova DB_*` — ostatak Mastera je netaknut |

Ako je motor već bio u Masteru, gradnji dodajte `--zamijeni` (spremljeni scenariji se prenose).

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
   ```

4. Dok Master nitko nema otvoren: kopirajte datoteku iz `poslije\` na mjesto kanonskog Mastera (kopiranje, ne
   premještanje), otvorite ga u Excelu i provjerite da se otvara bez upozorenja i da su listovi `DB_*` na mjestu.

Bez odobrenja se u mapu projekta na SharePointu ne piše ništa.

### C-7. Parametri za rad bez Excela i za presliku

```powershell
.venv\Scripts\python skripte\dump_engine.py C:\pgh-rad\<grad>\poslije\<Master>.xlsx --podaci "<mapa podataka>"
```

Nastaju `params_lokalno.json` i `engine_dump.json`.

### C-8. Pokretanje

Kopirajte `predlozak\Pokreni_lokalno.cmd` u korijen repozitorija kao `Pokreni_lokalno_<grad>.cmd`, upišite putanju
do Mastera i mape podataka, pa dvoklik. Ili:

```powershell
.venv\Scripts\python app\app.py --master "<Master na SharePointu>" --podaci "<mapa podataka>"
```

Aplikacija radi na vlastitoj snimci Mastera, pa Master smije biti otvoren u Excelu. Provjerite
`http://127.0.0.1:8765/?paritet=1` → `U REDU`. Kontrola naspram Mastera vidljiva je na dnu stranice.

---

## D. Karta

Dashboard radi i bez karte; karta se dodaje u tri neovisna koraka. Pojedinosti: `docs/KARTA.md`.

### D-1. Osnovna karta

`mapdata_lokalno.json` u mapi podataka: postojeća mreža, lokacije i trase mjera, zone širenja — iz GIS slojeva
vašega grada (EPSG:3765). Oblik datoteke i primjer su u `docs/KARTA.md` i `demo\podaci\`. Nazivi zona u karti moraju
odgovarati `SUCELJE['zone']` u definiciji, a oznake lokacija i trasa oznakama mjera.

### D-2. Slojevi prostornih planova i preklop ograničenja

Ako su kartografski prikazi planova PDF-ovi sa sačuvanim slojevima, lanac `skripte\karta_pp\` izvlači slojeve,
georeferencira ih i računa presjeke s mjerama. Sve gradsko ide u `karta_grada.py` (obrazac u `predlozak\`).
**Lanac nakon izdvajanja u ovaj repozitorij nije ponovno pokrenut od početka do kraja** — radite korak po korak i
svaki rezultat provjerite. Razine ograničenja su prijedlog `[P]` dok ih ne potvrdi pravna analiza.

### D-3. Veza s GIS poslužiteljem (neobavezno)

`karta_postavke.json` (obrazac u `predlozak\`) i `skripte\Pohrani_GIS_prijavu.cmd`, koju pokreće **korisnik**.
Lozinku nikad ne upisujte u datoteku, naredbu ni u razgovor s Claudeom. Prijavu u sučelju pokreće samo korisnik.

---

## E. Objava preslike (Claude artefakt)

Preslika je samostalna stranica: isto sučelje, brojke računa preglednik (JS preslika motora), bez Excela.

1. Uvjeti: parametri svježe izvezeni iz Mastera (C-7) i paritet `U REDU` (C-8).
2. Gradnja:

   ```powershell
   .venv\Scripts\python prototip\build_artifact.py --podaci "<mapa podataka>"
   ```

   Nastaju `<mapa podataka>\preslika\<grad>_dashboard.html` i `<grad>_dashboard_files.json` (popis datoteka karte).
3. U Claude Codeu: *„Objavi `<…>\preslika\<grad>_dashboard.html` kao artefakt; prateće datoteke karte su u
   `<grad>_dashboard_files.json`.”* Claude prije objave pročita stranicu, objavi je i vrati poveznicu. Artefakt je
   u početku privatan; dijeljenje poveznicom uključuje vlasnik.
4. Pri svakoj novoj verziji objavljujte **na istu adresu** (recite Claudeu da ažurira postojeći artefakt), da
   poveznice koje ste podijelili ostanu valjane. Adresu zapišite u dnevnik grada.

Prije dijeljenja provjerite da u stranici nema ničega povjerljivog: preslika nosi parametre iz Mastera i nazive
mjera. Tko ima poveznicu, vidi sve.

Za objavu izvan Claudea (bilo koji statički poslužitelj) dodajte `--samostalno` i uz stranicu kopirajte mapu `karta\`.

---

## F. Održavanje

| Kad | Što |
|---|---|
| **Revizija Mastera** | Provjerite `ULAZI_MOTORA.md` (umetnuti redci pomiču reference!) → ponovite C-4 do C-8 → ponovno izgradite presliku. |
| **Promjena mjera ili ciljnog scenarija u Planu** | Odluka u dnevnik → izmjena definicije → C-3 do C-8. |
| **Nova verzija koda** | `git pull` u repozitoriju. Ako se promijenila verzija motora (ispis gradnje), ponovite C-4 do C-8. |
| **Poboljšanje jezgre** | Granu ili pull request prema repozitoriju; izmjena pravila ide u sve tri implementacije i mora proći provjere. |

Vlastite izmjene koda ne držite samo lokalno: ili ih predložite u repozitorij, ili ih nemojte raditi — inače vas
sljedeći `git pull` dovodi u sukob.

---

## G. Česte greške

| Simptom | Uzrok i rješenje |
|---|---|
| Skripta javlja „oznaka POPUNI ostala je u …” | Definicija nije do kraja popunjena. |
| Gradnja: `greške u ćelijama` veće od 0 | Formula u definiciji pokazuje na nepostojeći list ili praznu ćeliju; ispis navodi list, redak i stupac. |
| `#N/A` u retku isporuke ili hlađenja | Bazna godina kontrolnih putanja veća je od 2026. ili stupci kontrolnih godina nisu dobro zadani. |
| Kontrola: isporuka u međugodinama odstupa | Referentna putanja u prvoj kontrolnoj godini nije jednaka baznoj isporuci. |
| Excel prikazuje „Can't Save Your Changes” ili skripta stoji | Master je otvoren iz sinkronizirane mape. Skripte pokrećite samo nad kopijom u `C:\pgh-rad`. |
| Aplikacija: „Master nema ugrađen motor ove verzije” | U Masteru nema `DB_meta` — motor nije izgrađen ili je starije izvedbe; izgradite ga (C-4, `--zamijeni`). |
| Aplikacija: „Nema parametara grada” | Nije zadan `--master` ni mapa podataka s `params_lokalno.json`. |
| „Upiši u Master” odbija upis | Master je otvoren u Excelu; zatvorite ga i ponovite. |
| Paritet nije `U REDU` | Parametri su iz druge verzije Mastera — ponovite C-7; ako i dalje odstupa, prijavite kao grešku jezgre. |
| Znakovi č, ć, ž krivo ispisani ili `UnicodeEncodeError` | `$env:PYTHONIOENCODING = "utf-8"` prije skripti. |
| U Upravitelju zadataka ostao skriveni Excel | Nakon zatvaranja aplikacije ili skripte njezina skrivena instanca Excela zna ostati još do oko minute pa nestane sama (izmjereno 3–60 s). Ne gasite Excel napamet — među procesima može biti i vaš otvoreni dokument. |
