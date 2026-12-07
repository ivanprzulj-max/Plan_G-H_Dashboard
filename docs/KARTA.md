# Karta dashboarda — podaci i postupak

Karta ima tri sloja podataka, svaki neovisan o ostalima. Sve datoteke žive u **mapi podataka grada**, ne u
repozitoriju.

| Sloj | Datoteke | Kako nastaje | Bez njega |
|---|---|---|---|
| 1. Osnovna karta (mreža, zone, trase, lokacije mjera) | `mapdata_lokalno.json` | `skripte/karta_osnovna.py` iz GIS slojeva grada | karta je prazna, ostatak dashboarda radi |
| 2. Slojevi prostornih planova i preklop ograničenja | `karta/pp_index.json`, `pp_<list>.json`, `pp_ogranicenja.json`, `podloge.json`, slike podloga | `skripte/karta_pp/izgradi_kartu.py` iz PDF-ova planova | nema gumba „Slojevi” i „Preklop ograničenja” ni tablice preklopa |
| 3. Osvježavanje s GIS poslužitelja | `karta_postavke.json` (+ vjerodajnica u Windows Credential Manageru) | korisnik, gumbom u sučelju | karta radi s lokalnim slojevima |

Prostor karte su pikseli: `x = (E − X0) / RES`, `y = (Y1 − N) / RES`, gdje su `E`, `N` koordinate u HTRS96/TM
(EPSG:3765), `X0` zapadni i `Y1` sjeverni rub obuhvata, a `RES` metara po pikselu. Karta je široka 1000 px. Obuhvat
zadaje `PROSTOR` u modulu karte grada (`karta_grada.py`; obrazac u `predlozak/`) i zajednički je svim slojevima.

Za kartu trebaju dodatni paketi: `.venv\Scripts\python -m pip install --only-binary=:all: -r requirements-karta.txt`.

## 1. Osnovna karta — širenje centraliziranog sustava

### 1.1 Što karta pokazuje i kako reagira na klizače

Karta nije slika, nego prikaz stanja scenarija u odabranoj godini. Pravila su u `renderMap` (`app/static/app.js`) i
ista su u aplikaciji i u preslici:

| Element | Pravilo |
|---|---|
| **Zone širenja** | Dodatna isporuka = isporuka centraliziranog sustava u odabranoj godini − bazna isporuka. Zone se priključuju **redom kojim su navedene**: svaka prima toplinu do svoje indikativne topline `g` (GWh), ostatak ide sljedećoj. Popunjenost zone vidi se intenzitetom boje, a oblačić navodi postotak i GWh. |
| **Uvjetna zona** | Zona s poljem `uvjet` (oznaka mjere) dolazi na red tek kad je ta mjera u toj godini angažirana ili se u nju ulaže; dotad se preskače i oblačić navodi uvjet. |
| **Trase** | Trasa čiji je `id` oznaka mjere iscrtava se punom linijom u boji mjere kad je mjera angažirana, inače iscrtkano. Zbroj duljina aktivnih trasa je pokazatelj „Nove trase”. |
| **Lokacije mjera** | Veličina i boja kruga prate angažiranu energiju mjere u odabranoj godini; mjera na više lokacija dijeli se poljem `udio`. |
| **Pokazatelji ispod karte** | priključene zone (ha i GWh), nove trase (km), ulaganje u mrežu do odabrane godine, decentralizirana opskrba. |

Ulaganje u mrežu **ne računa karta, nego motor** (ključ `cx_net`, zbirno `k_net`): ulaganje u širenje mreže do
referentne isporuke iz Mastera grada (`mreza_capex`, raspoređeno po GWh prirasta isporuke između `d_ref0` i `d_ref1`)
i jedinični trošak iznad referentne isporuke (`jed_mreze_iznad`, često pretpostavka `[P]`) — `docs/DEFINICIJA_GRADA.md`,
skalari. Karta je prikaz toga gdje se ta isporuka prostorno ostvaruje; duljine trasa i površine zona ne ulaze u
izračun ulaganja.

Zone, njihov redoslijed, toplina i uvjet zadaju se u definiciji grada:

```python
SUCELJE = {…, 'zone': [{'id': 'Naziv zone kao u sloju', 'g': 12.0, 'uvjet': None},
                       {'id': 'Koridor uz novi izvor', 'g': 8.0, 'uvjet': 'C3'}]}
```

Ako `SUCELJE['zone']` nije zadan, uzimaju se zone iz karte koje nose toplinu (atribut sloja `toplina_gwh`, neobavezno
`uvjet_mjera`), redom kojim su u sloju. Zone bez topline se crtaju, ali se ne priključuju.

> Toplina zone je planska veličina s izvorom (prostorna analiza Plana: potražnja zgrada u zoni koja se realno
> priključuje). Ako je nema, to je otvorena stavka `[O]` — ne procjenjuje se napamet. Vrijednosti koje nisu izračunate
> iz prostorno vezane potražnje označite kao indikativne `[P]`.

### 1.2 Ulazni slojevi

GeoPackage, GML, GeoJSON ili shapefile; koordinatni sustav zapisan u datoteci (drugi sustavi preračunavaju se u
EPSG:3765). To su u pravilu izlazi prostorne analize Plana — dashboard ih prikazuje, ne izrađuje.

| Sloj | Geometrija | Atributi | Obavezno |
|---|---|---|---|
| toplinska mreža | linije | po želji atribut kojim se povratni vod isključuje iz duljine trase | da (za prikaz mreže) |
| lokacije mjera | točke | `mjera` (oznaka ili više njih: `C1`, `C2 + S1`), `naziv` | da |
| trase mjera | linije | `mjera`, `naziv` (duljina se računa iz geometrije) | ako Plan ima nove vodove |
| zone širenja | poligoni | `zona` (naziv), po želji `tip`, `povrsina_ha`, `toplina_gwh`, `uvjet_mjera` | za prikaz širenja |
| uvjetne zone | poligoni | `zona` | ne |
| ograničenja (pojednostavljeno) | poligoni | `tip` | ne |
| ceste, rijeke | linije | rijeke: atribut naziva | ne (orijentacija; npr. OpenStreetMap, © OpenStreetMap, ODbL) |

Oznake u atributu `mjera` moraju biti **oznake mjera iz definicije grada**, a nazivi zona oni iz `SUCELJE['zone']`.

### 1.3 Izrada

1. U `karta_grada.py` popunite `PROSTOR` (`X0`, `Y1`, `RES`, `W`, `H`), `MJERE_SLOJEVI` (lokacije, trase, zone) i
   `OSNOVNA_KARTA` (mreža, po želji ograničenja, ceste, rijeke i prikaz lokacija).
2. Pokrenite:

   ```powershell
   .venv\Scripts\python skripte\karta_osnovna.py "<mapa podataka>" --grad "<mapa podataka>\karta_grada.py" --definicija "<mapa podataka>\definicija_grada.py"
   ```

3. Ispis navodi duljinu mreže, broj lokacija, trase s duljinama, zone s površinom i rezultat provjere prema
   definiciji. Upozorenja (oznaka koja nije mjera, zona koje nema u karti) riješite prije nastavka.

Postojeća karta sprema se kao `mapdata_lokalno.prije.json`. Opcija `--zadrzi-podlogu` preuzima ceste i rijeke iz
postojeće karte kad za njih nema sloja.

`OSNOVNA_KARTA['prikaz_lokacija']` uređuje prikaz bez diranja GIS sloja — ključ je `(oznaka iz atributa mjera, redni
broj lokacije s tom oznakom)`:

| Polje | Učinak |
|---|---|
| `oznaka` | natpis na karti (inače oznaka mjere) |
| `mjere` | popis oznaka mjera na lokaciji, ako se razlikuje od atributa |
| `dx`, `dy` | pomak natpisa i kruga kad se lokacije preklapaju |
| `vrsta: 'pomocna'` | alternativna ili indikativna lokacija (mali iscrtkani krug) |
| `udio` | dio mjere na toj lokaciji kad je mjera na više lokacija (npr. `0.5`) |
| `napomena` | dodatni redak u oblačiću |
| `spoj_na_mrezu` | oznaka mjere za koju se crta indikativni najkraći spoj lokacije na mrežu (trasa označena kao indikativna) |

### 1.4 Oblik datoteke `mapdata_lokalno.json`

Primjer s izmišljenim podacima: `demo/podaci/mapdata_lokalno.json`. Putanje (`d`) su SVG putanje u pikselima karte.

| Polje | Sadržaj |
|---|---|
| `W`, `H`, `scale_m_per_px` | širina i visina u pikselima, metara po pikselu |
| `obuhvat` | `[X0, Y0, X1, Y1]` u EPSG:3765 (treba za osvježavanje s GIS poslužitelja) |
| `net`, `net_km` | postojeća toplinska mreža (jedna putanja) i duljina trase |
| `roads`, `rivers` | podloga za orijentaciju: ceste (jedna putanja), rijeke `[{name, d, w}]` |
| `zones`, `zones_s4` | zone širenja i uvjetne zone `[{id, tip, ha, d, g?, uvjet?}]` |
| `routes` | trase mjera `[{id, km, d, indikativno}]`; `id` je oznaka mjere |
| `pts` | lokacije mjera `[{id, naziv, x, y, oznaka?, mjere?, dx?, dy?, vrsta?, udio?, napomena?, spoj_na_mrezu?}]` |
| `constr` | pojednostavljeni sloj ograničenja `[{id, vrsta, opis, d}]`; `vrsta`: `priroda` / `bastina` / `vojno` |
| `podrijetlo` | datum izrade i nazivi ulaznih slojeva |

## 2. Slojevi prostornih planova — lanac `skripte/karta_pp/`

Kartografski prikazi prostornih planova često su PDF-ovi u kojima je sačuvan izvorni CAD: svaki tematski sloj je
imenovana skupina vektora. Lanac ih izvlači, georeferencira i pretvara u slojeve karte s **razinama ograničenja** te
računa presjeke s lokacijama, trasama i zonama mjera.

> **Stanje provjere.** Nakon izdvajanja u ovaj repozitorij lanac je jednom naredbom (`izgradi_kartu.py`) ponovno
> pokrenut od PDF-a do karte na stvarnom gradu (dva plana, 10 listova, 163 sloja): geometrija svih slojeva, površine
> po razinama ograničenja, presjeci s mjerama i rasterske podloge jednaki su izvornoj izvedbi. Georeferenciranje
> (zaseban korak, 2.2) ponovno je izračunato istim alatima i dalo je istu transformaciju. Drugi gradovi imaju
> drukčije nazive CAD slojeva i drukčije načine crtanja površina — svaki ispis zato provjerite prema tumaču znakova
> i tekstu plana.

Sve gradsko zadaje `karta_grada.py` u mapi podataka grada; skriptama se predaje opcijom `--grad`. Radna mapa za
međurezultate je izvan OneDrivea (npr. `C:\pgh-rad\<grad>\karta`).

### 2.1 Postupak

| Korak | Što radite | Što provjeriti |
|---|---|---|
| 0. Ima li PDF slojeve? | otvorite list u pregledniku PDF-a, ploča „Slojevi” | skenirani list nema slojeve — lanac tada ne pomaže; navedite ga u `NEDOSTAJE` |
| 1. Listovi u modul grada | u `karta_grada.py` upišite `PLANOVI`, `LISTOVI` (oznaka, naziv, datoteka PDF-a, okvir karte na stranici), `PDF_MAPA`, `PDF_PODLOGA` | okvir bez tumača znakova i pečata |
| 2. Prvi prolaz | `python skripte\karta_pp\izgradi_kartu.py <radna> <mapa podataka> --grad <karta_grada.py>` — izvlači slojeve svih listova i staje na georeferenciranju | broj crtanja i slika po listu u `<radna>\zapisnik\slojevi_<LIST>.txt` |
| 3. Georeferenciranje | `georef_mreze.py` (ili `georef_zgrade.py`) po planu — vidi 2.2 | medijan odstupanja; dvije neovisne mreže daju istu transformaciju |
| 4. Drugi prolaz | ista naredba kao u koraku 2 — sastavnice, površine, karta, podloge | popis „slojevi PDF-a kojih nema u katalogu” |
| 5. Katalog | u `karta_grada.py` dopunite `NAZIVI` (naziv iz tumača znakova, skupina), `RAZINE` (razina i obrazloženje), `PRESKOCI`; ponovite naredbu (traje koliko gradnja karte) | površine zona prema tekstu plana; presjeke s mjerama u `<radna>\zapisnik\karta.txt` |
| 6. Pregled u dashboardu | gumbi „Slojevi” i „Preklop ograničenja” | podloga se poklapa s mrežom; slojevi leže gdje i na listu plana |

`izgradi_kartu.py` preskače međurezultate koji postoje i noviji su od svojih ulaza. Opcije: `--pdf <mapa>` (ako
`PDF_MAPA` nije u modulu), `--listovi A,B` (samo neki listovi), `--od sastavnice` (ponovi od tog koraka, npr. nakon
izmjene okvira lista, `PRESKOCI` ili `VRSTE_SLOJEVA`), `--procesa N`. Na primjeru s 10 listova (tri procesa
istodobno): izvlačenje slojeva oko 4 minute, sastavnice 1–2 minute, površine 5–6 minuta, karta 2–3 minute, podloge
pola minute — ukupno oko 14 minuta od PDF-a do karte; nakon izmjene kataloga ponavlja se samo gradnja karte.

Radnu mapu prenosite **cijelu**: uz `<LIST>.pkl` idu slike šrafura, ploha i podloga istog lista (`<LIST>_Xop*.jpg`,
`*.npy`). Ako nedostaju, skripte staju s porukom koji list treba ponovno izvući (`--od slojevi --listovi <LIST>`) —
bez njih bi slojevi ostali bez ploha.

Pojedinačne skripte (`pdf_slojevi.py`, `slojevi_geo.py`, `povrsine.py`, `gradi_kartu.py`, `podloge.py`) mogu se
pokretati i zasebno; upotreba je u zaglavlju svake.

### 2.2 Georeferenciranje

Mreža ucrtana na listu (toplovod, plinovod, dalekovod, granica obuhvata) uspoređuje se s istom mrežom poznatih
koordinata; traži se sličnosna transformacija, a točnost se iskazuje medijanom odstupanja.

```powershell
.venv\Scripts\python skripte\karta_pp\georef_mreze.py <radna>\<LIST>.pkl <nazivnik mjerila> <radna>\georef_<plan>.json `
    --par "<CAD sloj mreže na listu>" <mreža poznatih koordinata.gpkg> --par "<drugi sloj>" <druga mreža.gpkg> --slicnost
```

- Koristite barem dvije neovisne mreže; ispis navodi odstupanja po mreži i razliku transformacija.
- `--slicnost` (mjerilo, zakret, pomak) je preporuka za konačnu transformaciju; afina na rubovima lista može
  „razvući” plan. List položen bočno: `--rot 90`.
- Listovi istog plana dijele transformaciju; mali pomak pojedinog lista upisuje se u `LISTOVI[…]['pomak']`.
- Plan šireg područja koji nema vlastitu mrežu poznatih koordinata može se osloniti na već georeferencirani plan:
  `sloj_u_referencu.py` pretvara sloj s georeferenciranog lista (npr. granicu obuhvata) u referentne točke.
- Kad list nema ucrtanih mreža, a ima rastersku podlogu sa zgradama: `georef_zgrade.py` (u pravilu manje točno).

Red veličine iz provjere: plan 1:10 000 medijan odstupanja 2–3 m, plan 1:25 000 6–8 m. Veće vrijednosti znače krivu
mrežu, krivo mjerilo ili list koji nije crtan u mjerilu.

### 2.3 Razine ograničenja

| Razina | Značenje |
|---|---|
| `zabrana` | zahvat u pravilu nije dopušten bez izmjene plana ili posebne odluke |
| `uvjet` | zahvat je moguć uz posebne uvjete ili postupak (ocjena, suglasnost, konzervatorski ili vodopravni uvjeti) |
| `preporuka` | okolnost koju treba uzeti u obzir pri projektiranju |
| `prilika` | planski preduvjet: koridor, lokacija ili prostor koji plan već predviđa za mjeru |

Razine su **prijedlog `[P]`** dok ih ne potvrdi pravna analiza, i ne zamjenjuju posebne uvjete javnopravnih tijela.
Sloj koji nedostaje (list nije dostupan, nema slojeva) navodi se u `NEDOSTAJE` — ne ucrtava se okvirno.

Za slojeve razine `prilika` (koridori koje plan već predviđa) karta dodatno računa **dosljednost**: koliki udio trase
mjere leži unutar 30 m od planiranog koridora. Sloj koji ima vlastitu provjeru navodi se u `DOSLJEDNOST_BEZ`, a
posebni slučajevi (jedan CAD sloj nosi dvije kategorije) rješavaju se funkcijama `dodatni_slojevi` i
`dodatna_dosljednost` u modulu grada.

Izlaz za GIS (`PP_slojevi.gpkg`, `PP_ogranicenja.gpkg`, `PP_preklop_mjere.csv`) služi prostornoj analizi Plana.

## 3. Veza s GIS poslužiteljem — `karta_postavke.json`

Neobavezno. Klijent (`app/pipgis.py`) pisan je za platformu pipGIS: prijava obrascem, popis slojeva iz
konfiguracije karte, dohvat preko WFS-a u EPSG:3765. Za drugu platformu treba prilagoditi `_login` i `_discover`.

1. Kopirajte `predlozak/karta_postavke.json` u mapu podataka grada (to radi i `skripte/novi_grad.py`) i popunite
   adresu poslužitelja, naziv vjerodajnice, obuhvat i ključeve ili uzorke naziva slojeva.
2. **Korisnik** jednom pokreće `skripte\Pohrani_GIS_prijavu.cmd` — Windows dijalog sprema prijavu u Windows
   Credential Manager. Lozinka se ne upisuje ni u jednu datoteku, naredbu ni razgovor.
3. U sučelju se pojavljuje gumb „Spoji GIS”. Prijavu pokreće isključivo korisnik klikom; rezultat se sprema u
   predmemoriju (`~/.pgh_dashboard/predmemorija/<grad>`), pa karta radi i bez mreže.

Osvježavanje zamjenjuje mrežu, položaje lokacija, trase i zone podacima s poslužitelja; natpisi i prikaz lokacija
ostaju iz `mapdata_lokalno.json`. Slaganje karte iz slojeva (`slozi_kartu`) isti je kod kojim radi
`karta_osnovna.py` i provjereno je na stvarnim slojevima; **prijava na poslužitelj nakon preoblikovanja klijenta
nije ponovno isprobana**.
