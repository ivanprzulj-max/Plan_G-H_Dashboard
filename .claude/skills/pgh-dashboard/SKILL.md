---
name: pgh-dashboard
description: Izrada scenarijskog dashboarda Plana grijanja i hlađenja (PGH) za grad iz ovog predloška — motor u Master tablici grada, lokalna aplikacija, karta sa širenjem centraliziranog toplinskog sustava (mreža, zone, trase, lokacije mjera, slojevi prostornih planova) i objavljiva preslika (artefakt). Koristi kad korisnik kaže „/pgh-dashboard”, „dashboard za grad X”, „postavi dashboard”, „napravi kartu za dashboard”, „širenje mreže na karti”, „izgradi motor u Masteru”, „objavi presliku dashboarda” ili nastavlja rad na dashboardu grada.
---

# PGH dashboard — vođenje od praznog do objavljenog

Ti vodiš korisnika; on donosi odluke. Pravila iz `CLAUDE.md` vrijede bez iznimke (kanonski Master samo uz odobrenje,
podaci grada izvan repozitorija, ništa se ne izmišlja ni ne prepisuje iz demo-primjera ili drugoga grada, lozinke
samo u Windows Credential Manageru, tuđi Office procesi se ne gase). Naredbe pokreći iz korijena repozitorija; ispred
Python naredbi postavi `PYTHONIOENCODING=utf-8`. Python je `.venv\Scripts\python` ako postoji, inače `python`.

## 0. Utvrdi stanje (uvijek prvo)

1. Koji grad? Gdje su Master, mapa podataka grada i (za kartu) GIS slojevi? Tko je voditelj plana?
2. Postoji li `.venv`? Ako ne: korisnik pokreće `Postavi.cmd` (venv, paketi, proba na demo-gradu). Ne nastavljaj dok
   demo ne završi s `U REDU` — to dokazuje da Excel, Python i aplikacija rade na tom računalu.
3. Postoji li mapa podataka s `DNEVNIK_GRADA.md`? Ako da, pročitaj ga i nastavi gdje je stalo. Ako ne:

   ```
   python skripte\novi_grad.py "<Naziv grada>" --podaci "<mapa grada>\8_Radno\Dashboard_podaci" --master "<Master grada>"
   ```

## 1. Odluke (kapija K1) — prije ikakve gradnje

Pročitaj Plan i Master **samo za čitanje** (`openpyxl`, jednom s `data_only=False`, jednom `True`). Postavljaj
pitanja u krugovima, svako s preporukom i obrazloženjem; odgovore odmah upiši u `DNEVNIK_GRADA.md`:

1. Mjere Plana i njihove uloge (`docs/DEFINICIJA_GRADA.md`, dio 4). Sve mjere Plana i samo one. Mjera koja ne stane
   ni u jednu ulogu je otvorena stavka `[O]` — ne preoblikuj je silom.
2. Ciljni scenarij (zadani ulazi) i gdje je u Masteru.
3. Uvjetni prekidač i zajednički resurs — postoje li.
4. Pretpostavke dashboarda `[P]` — samo ono čega u Masteru nema, s vrijednošću i izvorom.
5. Brzi scenariji i pokazatelji kontrole naspram Mastera.

Zatim popuni `definicija_grada.py` (svako `POPUNI`). Svaka brojka je formula na ćeliju Mastera. Pokaži korisniku
`ULAZI_MOTORA.md` (nastaje u sljedećem koraku) i zatraži potvrdu popisa ulaza.

## 2. Motor: gradnja i provjere jednom naredbom

```
python skripte\izgradi.py --podaci "<mapa podataka>" --master "<Master grada>"
```

Radi isključivo na kopijama u `C:\pgh-rad\<grad>`. Mora završiti sa svih šest kvačica. Zatim:

- Svako `odstupa` u kontroli naspram Plana objasni s korisnikom i upiši u dnevnik (najčešće: godišnja bilanca naspram
  satnog ili dnevnog modela u Planu). Ako je uzrok greška u definiciji, ispravi i ponovi. Tolerancija se ne širi.
- Pokreni aplikaciju nad kopijom i provjeri `…/?paritet=1` → `U REDU`.
- Greške: poruka skripte kaže što nije u redu; česti uzroci su u `UPUTA.md`, dio G.

## 3. Upis u kanonski Master (kapija K2) — samo uz izričito odobrenje

Korisniku pokaži numerirani popis izmjena (četiri nova lista `DB_*`, imenovani rasponi, zapisi u evidenciji) i
rezultate provjera. Nakon odobrenja: sigurnosna kopija kanonskog Mastera → gradnja na svježoj kopiji s
`--zamijeni --log "odobrio Ime Prezime, datum"` → `usporedi_listove.py … --dopusti <list evidencije>` → kopirati na
mjesto dok Master nitko nema otvoren (kopiranje, ne premještanje) → korisnik ga otvara i potvrđuje da se otvara
uredno. Zatim `dump_engine.py` nad tom kopijom i pokretač `Pokreni_lokalno_<grad>.cmd`.

## 4. Karta: širenje centraliziranog sustava na GIS podlozi

Dashboard radi i bez karte; karta se dodaje u tri neovisna koraka (`docs/KARTA.md`). Za kartu treba dodatno
`pip install --only-binary=:all: -r requirements-karta.txt`.

**4a. Osnovna karta** — mreža, zone širenja, trase i lokacije mjera iz GIS slojeva grada (EPSG:3765):

1. U `karta_grada.py` popuni `PROSTOR` (obuhvat: `X0`, `Y1`, `RES`, `W`, `H`), `MJERE_SLOJEVI` i `OSNOVNA_KARTA`.
   Slojevi trebaju atribute: lokacije `mjera`, `naziv`; trase `mjera`, `naziv`; zone `zona` (i po mogućnosti `tip`,
   `povrsina_ha`). Oznake u atributu `mjera` moraju biti oznake mjera iz definicije (`'C1'`, `'C2 + S1'`).
2. `python skripte\karta_osnovna.py "<mapa podataka>" --grad "<mapa podataka>\karta_grada.py"` — skripta provjerava
   oznake i zone prema definiciji; upozorenja riješi prije nastavka.
3. Logika širenja: u `SUCELJE['zone']` definicije navedi zone redom priključenja, s indikativnom toplinom zone (`g`,
   GWh) i mjerom-uvjetom (`uvjet`), ili ih daj kao atribute sloja zona (`toplina_gwh`, `uvjet_mjera`). Toplina zone je
   planska veličina s izvorom — ako je nema, pitaj korisnika; ne procjenjuj je sam.

Ako slojevi mjera ne postoje, oni su posao prostorne analize Plana (agent `pgh-prostorni` iz PGH toolkita), ne
dashboarda — reci to korisniku umjesto da crtaš okvirne zone.

**4b. Slojevi prostornih planova i preklop ograničenja** — lanac `skripte\karta_pp\` (PDF sa slojevima →
georeferenciranje → površine → karta), `docs/KARTA.md`, dio 2:

1. Provjeri s korisnikom imaju li PDF-ovi listova slojeve (skenirani list ide u `NEDOSTAJE`, ne ucrtava se okvirno).
2. U `karta_grada.py` upiši `PLANOVI`, `LISTOVI`, `PDF_MAPA`, `PDF_PODLOGA`, pa pokreni
   `python skripte\karta_pp\izgradi_kartu.py C:\pgh-rad\<grad>\karta "<mapa podataka>" --grad "<mapa podataka>\karta_grada.py"`.
   Prvi prolaz izvlači slojeve i staje na georeferenciranju.
3. Georeferenciranje (`georef_mreze.py … --slicnost`) radi s korisnikom: koja mreža s lista, s kojom mrežom poznatih
   koordinata. Pokaži medijan odstupanja i razliku transformacija iz dviju mreža; bez korisnikove potvrde ne nastavljaj.
4. Ponovi naredbu iz točke 2. Iz popisa „slojevi PDF-a kojih nema u katalogu” i tumača znakova na listu složi
   `NAZIVI`; razine (`RAZINE`) predloži s obrazloženjem (propis ili odredba plana) i daj ih korisniku na potvrdu —
   to su prijedlozi `[P]` dok ih ne potvrdi pravna analiza. Ponavljaj naredbu dok katalog nije potpun.
5. Usporedi površine zona s tekstom plana i pregledaj kartu u dashboardu („Slojevi”, „Preklop ograničenja”).

**4c. Veza s GIS poslužiteljem** — `karta_postavke.json` i `Pohrani_GIS_prijavu.cmd`. Prijavu pokreće isključivo
korisnik; lozinka se ne upisuje nigdje osim u Windows dijalog.

## 5. Objava preslike (kapija K3)

Uvjeti: svježi parametri (`dump_engine.py`) i paritet `U REDU`. Zatim:

```
python prototip\build_artifact.py --podaci "<mapa podataka>"
```

Izlaz je potpuna stranica spremna za objavu (`<!DOCTYPE html>`, naslov, opis za pretragu `claude:search` koji
skripta sastavlja sama; drukčiji tekst: `--opis "…"`, dvije do četiri rečenice, manje od 600 znakova, samo ono što
stranica prikazuje). Ako tvoj alat za objavu kostur stranice dodaje sam, gradi s `--bez-kostura`.

Pročitaj izgrađenu stranicu, provjeri s korisnikom da ne nosi ništa povjerljivo, pa je objavi kao artefakt: stranica
`preslika\<grad>_dashboard.html` kao `index.html`, prateće datoteke iz `<grad>_dashboard_files.json` (objavljena
putanja → lokalna datoteka). Pri svakoj novoj verziji ažuriraj **isti** artefakt da poveznica ostane ista i šalji
samo datoteke karte koje su se promijenile; adresu upiši u dnevnik. Dijeljenje poveznicom uključuje vlasnik.

## 6. Na kraju svake sesije

Ažuriraj `DNEVNIK_GRADA.md`: stanje, odluke, otvorene stavke, objašnjenja odstupanja, adresa preslike. U repozitorij
ne ide ništa iz mape podataka grada; prije `git add` pogledaj `git status`.
