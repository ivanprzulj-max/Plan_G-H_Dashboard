# Karta dashboarda — podaci i postupak

Karta ima tri sloja podataka, svaki neovisan o ostalima. Sve datoteke žive u **mapi podataka grada**, ne u
repozitoriju.

| Sloj | Datoteke | Bez njega |
|---|---|---|
| 1. Osnovna karta (mreža, zone, trase, lokacije mjera) | `mapdata_lokalno.json` | karta je prazna, ostatak dashboarda radi |
| 2. Slojevi prostornih planova i preklop ograničenja | `karta/pp_index.json`, `pp_<list>.json`, `pp_ogranicenja.json`, `podloge.json`, slike podloga | nema gumba „Slojevi” i „Preklop ograničenja” ni tablice preklopa |
| 3. Osvježavanje s GIS poslužitelja | `karta_postavke.json` (+ vjerodajnica u Windows Credential Manageru) | karta radi s lokalnim slojevima |

Prostor karte su pikseli: `x = (E − X0) / RES`, `y = (Y1 − N) / RES`, gdje su `E`, `N` koordinate u HTRS96/TM
(EPSG:3765), `X0` zapadni i `Y1` sjeverni rub obuhvata, a `RES` metara po pikselu. Karta je široka 1000 px.

## 1. Osnovna karta — `mapdata_lokalno.json`

Primjer oblika s izmišljenim podacima: `demo/podaci/mapdata_lokalno.json`. Putanje (`d`) su SVG putanje u pikselima
karte.

| Polje | Sadržaj |
|---|---|
| `W`, `H`, `scale_m_per_px` | širina i visina u pikselima, metara po pikselu |
| `obuhvat` | `[X0, Y0, X1, Y1]` u EPSG:3765 (treba za osvježavanje s GIS poslužitelja) |
| `net`, `net_km` | postojeća toplinska mreža (jedna putanja) i duljina trase |
| `roads`, `rivers` | podloga za orijentaciju: ceste (jedna putanja), rijeke `[{name, d, w}]` |
| `zones`, `zones_s4` | zone širenja `[{id, tip, ha, d}]`; `id` mora odgovarati `SUCELJE['zone']` u definiciji grada |
| `routes` | trase mjera `[{id, km, d, indikativno}]`; `id` je oznaka mjere |
| `pts` | lokacije mjera (tablica ispod) |
| `constr` | pojednostavljeni sloj ograničenja `[{id, vrsta, opis, d}]`; `vrsta`: `priroda` / `bastina` / `vojno` |

Lokacija (`pts`):

| Polje | Sadržaj |
|---|---|
| `id` | oznaka mjere ili više njih: `'C1'`, `'C2 + S1'` |
| `naziv` | puni naziv lokacije (u oblačiću) |
| `x`, `y` | položaj u pikselima karte |
| `oznaka` | natpis na karti (ako ga nema, koristi se `id`) |
| `mjere` | popis oznaka mjera na lokaciji, ako se razlikuje od `id` |
| `dx`, `dy` | pomak natpisa i kruga kad se lokacije preklapaju |
| `vrsta: 'pomocna'` | alternativna ili indikativna lokacija (mali iscrtkani krug) |
| `udio` | dio mjere na toj lokaciji kad je mjera na više lokacija (npr. `0.5`) |
| `napomena` | dodatni redak u oblačiću |
| `spoj_na_mrezu` | oznaka mjere za koju se pri osvježavanju iz GIS-a crta indikativni najkraći spoj na mrežu |

**Kako nastaje.** Iz GIS slojeva grada (GeoPackage, GML, shapefile u EPSG:3765): toplinska mreža, lokacije i trase
mjera, zone širenja. U Claude Codeu zatražite: *„Iz ovih slojeva izradi `mapdata_lokalno.json` u obliku iz
`docs/KARTA.md`, s obuhvatom …”* — pretvorba je preslikavanje koordinata u piksele i pojednostavljenje geometrije
(funkcije `Platno`, `simplify` u `app/pipgis.py`). Ceste i rijeke za orijentaciju mogu doći iz OpenStreetMapa
(uz navođenje izvora, © OpenStreetMap, ODbL).

## 2. Slojevi prostornih planova — lanac `skripte/karta_pp/`

Kartografski prikazi prostornih planova često su PDF-ovi u kojima je sačuvan izvorni CAD: svaki tematski sloj je
imenovana skupina vektora. Lanac ih izvlači, georeferencira i pretvara u slojeve karte s **razinama ograničenja**.

> **Stanje provjere.** Algoritmi su razvijeni i provjereni na jednom gradu. Pri izdvajanju u ovaj repozitorij sve
> gradsko premješteno je u modul `karta_grada.py`; nakon tog preoblikovanja lanac **nije ponovno pokrenut od početka
> do kraja**. Pri prvoj upotrebi očekujte dorade i svaki korak provjerite na ispisu.

Sve gradsko zadaje `karta_grada.py` u mapi podataka grada (obrazac: `predlozak/karta_grada.py`); skriptama se
predaje opcijom `--grad`. Radna mapa za međurezultate je izvan OneDrivea (npr. `C:\pgh-rad\<grad>\karta`).

| Korak | Naredba | Što provjeriti |
|---|---|---|
| 0. Ima li PDF slojeve? | otvorite list u pregledniku PDF-a, ploča „Slojevi” | skenirani list nema slojeve — lanac tada ne pomaže |
| 1. Slojevi lista | `python skripte\karta_pp\pdf_slojevi.py <list.pdf> <radna> <OZNAKA_LISTA> [--podloga "<slojevi podloge>"]` | ispis broja crtanja i slika; nazive CAD slojeva upišite u katalog |
| 2. Georeferenciranje | `python skripte\karta_pp\georef_mreze.py <radna>\<LIST>.pkl <nazivnik mjerila> <radna>\georef_X.json --par "<sloj na listu>" <referentna mreža.gpkg>` (ili `georef_zgrade.py`) | medijan reziduala (m); dvije neovisne mreže trebaju dati istu transformaciju |
| 3. Sastavnice geometrije | `python skripte\karta_pp\slojevi_geo.py <radna> <LIST> … --grad <karta_grada.py>` | popis slojeva i količina po sloju |
| 4. Površine | `python skripte\karta_pp\povrsine.py <radna> <LIST> … --grad <karta_grada.py>` | površine zona usporedite s tumačem i tekstom plana |
| 5. Podloge | `python skripte\karta_pp\podloge.py <radna> <mapa podataka> --grad <karta_grada.py>` | podloga se poklapa s mrežom na karti |
| 6. Karta | `python skripte\karta_pp\gradi_kartu.py <radna> <mapa podataka> <mapa GIS izlaza> --grad <karta_grada.py>` | broj slojeva po listu, slojevi PDF-a kojih nema u katalogu, presjeci s mjerama |

Georeferenciranje preko mreža uspoređuje mrežu ucrtanu na listu (toplovod, plinovod, dalekovod, granica obuhvata) s
istom mrežom poznatih koordinata; traži se sličnosna transformacija, a točnost se iskazuje medijanom odstupanja.
Listovi istog plana dijele transformaciju uz mali pomak (`pomak` u `LISTOVI`).

**Razine ograničenja** (u `RAZINE` modula grada):

| Razina | Značenje |
|---|---|
| `zabrana` | zahvat u pravilu nije dopušten bez izmjene plana ili posebne odluke |
| `uvjet` | zahvat je moguć uz posebne uvjete ili postupak (ocjena, suglasnost, konzervatorski ili vodopravni uvjeti) |
| `preporuka` | okolnost koju treba uzeti u obzir pri projektiranju |
| `prilika` | planski preduvjet: koridor, lokacija ili prostor koji plan već predviđa za mjeru |

Razine su **prijedlog `[P]`** dok ih ne potvrdi pravna analiza, i ne zamjenjuju posebne uvjete javnopravnih tijela.
Sloj koji nedostaje (list nije dostupan, nema slojeva) navodi se u `NEDOSTAJE` — ne ucrtava se okvirno.

Izlaz za GIS (`PP_slojevi.gpkg`, `PP_ogranicenja.gpkg`, `PP_preklop_mjere.csv`) služi prostornoj analizi Plana.

## 3. Veza s GIS poslužiteljem — `karta_postavke.json`

Neobavezno. Klijent (`app/pipgis.py`) pisan je za platformu pipGIS: prijava obrascem, popis slojeva iz
konfiguracije karte, dohvat preko WFS-a u EPSG:3765. Za drugu platformu treba prilagoditi `_login` i `_discover`.

1. Kopirajte `predlozak/karta_postavke.json` u mapu podataka grada i popunite adresu poslužitelja, naziv
   vjerodajnice, obuhvat i ključeve ili uzorke naziva slojeva.
2. **Korisnik** jednom pokreće `skripte\Pohrani_GIS_prijavu.cmd` — Windows dijalog sprema prijavu u Windows
   Credential Manager. Lozinka se ne upisuje ni u jednu datoteku, naredbu ni razgovor.
3. U sučelju se pojavljuje gumb „Spoji GIS”. Prijavu pokreće isključivo korisnik klikom; rezultat se sprema u
   predmemoriju (`~/.pgh_dashboard/predmemorija/<grad>`), pa karta radi i bez mreže.

Osvježavanje zamjenjuje mrežu, položaje lokacija, trase i zone podacima s poslužitelja; natpisi i prikaz lokacija
ostaju iz `mapdata_lokalno.json`. Spajanje slojeva (`slozi_kartu`) provjereno je na umjetnim podacima; prijava nakon
preoblikovanja klijenta nije ponovno isprobana na poslužitelju.
