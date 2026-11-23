# PGH scenarijski dashboard — upute za Claude Code

Ovaj repozitorij je **neutralni predložak** scenarijskog dashboarda Plana grijanja i hlađenja (PGH): računski motor
kao listovi `DB_*` u Master tablici grada (Excel preko COM-a), lokalna web-aplikacija i objavljiva preslika
(artefakt). Kolege ga koriste da izgrade dashboard za **svoj** grad.

**U repozitoriju su samo kod, obrasci, upute i izmišljeni demo-primjer. Podaci nijednog grada ne ulaze u
repozitorij** — ni Master, ni definicija grada, ni parametri, ni karta, ni izgrađena preslika, ni dnevnik. Sve
gradsko živi u *mapi podataka grada* i čita se iz *definicije grada*.

Prije bilo kakvog rada pročitaj:
- `UPUTA.md` — postupak korak po korak (postavljanje, demo, novi grad, karta, objava, održavanje);
- `docs/DEFINICIJA_GRADA.md` — sva polja definicije grada;
- `docs/KAKO_RADI.md` — pravila motora, ključevi, aplikacija, provjere, zamke;
- dnevnik grada (`DNEVNIK_GRADA.md` u mapi podataka grada), ako postoji — tamo su odluke i stanje.

## Kako voditi korisnika

Na početku utvrdi: koji grad, gdje je Master, gdje je mapa podataka grada, tko je voditelj plana, je li prošao demo
(UPUTA, dio B). Zatim idi redom po dijelu C. Odluke iz C-2 postavljaj **u krugovima pitanja**, svako s preporukom i
kratkim obrazloženjem; dogovoreno zapiši u dnevnik grada prije gradnje. Ne preskači kapije:

| Kapija | Prije čega | Što korisnik odobrava |
|---|---|---|
| K1 — definicija | gradnje motora | popis mjera i uloga, ciljni scenarij, pretpostavke `[P]`, popis ulaza (`ULAZI_MOTORA.md`) |
| K2 — Master | upisa u kanonski Master | numerirani popis izmjena, rezultate provjera, objašnjenja odstupanja kontrole |
| K3 — objava | dijeljenja preslike | da stranica ne nosi ništa povjerljivo i tko dobiva poveznicu |

## Pravila koja se ne krše

1. **Sve brojke računa Master grada.** Motor su novi listovi `DB_Ulazi`, `DB_Motor`, `DB_Izlazi`, `DB_Scenariji` i
   imenovani rasponi `DB_*`; samo referenciraju postojeće listove. Nijedna postojeća ćelija Mastera se ne mijenja.
2. **Dashboard prikazuje sve mjere koje Plan i Master grada identificiraju — i nijednu drugu.** Mjera koje nema u
   Masteru ne dodaje se, ni s parametrima „posuđenima” od srodne mjere, iz demo-primjera ili iz drugoga grada.
3. **Ne izmišljaj brojke, propise ni izvore.** Svaki parametar je formula na ćeliju Mastera. Ako podatka nema:
   oznaka `[O]` i pitanje korisniku. Pretpostavka dashboarda dopuštena je samo uz izričitu odluku korisnika, označena
   `[P]`, s izvorom. Demo-brojke su izmišljene i nikad nisu izvor.
4. **Kanonski Master se mijenja samo uz izričito odobrenje korisnika.** Redoslijed: kopija izvan OneDrivea → gradnja →
   `test_engine.py` → `usporedi_listove.py` → numerirani popis izmjena → odobrenje → sigurnosna kopija → gradnja s
   `--log` → kopiranje na mjesto → provjera otvaranja. Bez odobrenja se u mapu projekta na SharePointu ne piše ništa.
5. **Excel i Word datoteke mijenjaj samo preko COM-a** (`DispatchEx`, vlastita skrivena instanca); `openpyxl` samo za
   čitanje. Master ima grafikone i pivot-tablice koje `openpyxl` pri spremanju uništava.
6. **Nikad ne gasi Office procese koje nisi sam pokrenuo.** Vlastitu instancu zatvaraj s `Quit`. Lokalnu aplikaciju
   gasi preko `POST /api/zatvori` (zaglavlje `X-PGH-Dashboard: 1`), ne prekidom procesa. Gumbe u Officeovim
   dijalozima ne klikaj bez korisnikove odluke.
7. **Master se u Excelu ne otvara izravno iz sinkronizirane mape.** Aplikacija radi na lokalnoj snimci
   (`~/.pgh_dashboard/snimka`), a skripte na kopiji izvan OneDrivea (`C:\pgh-rad\<grad>`).
8. **Vjerodajnice samo u Windows Credential Manageru.** Lozinke, ključevi i tokeni ne ulaze u kod, datoteke,
   zapisnike, naredbe ni razgovor. Prijavu na GIS poslužitelj pokreće isključivo korisnik (gumb u sučelju,
   `Pohrani_GIS_prijavu.cmd`); nikad je ne pokreći sam.
9. **Podaci grada idu u mapu podataka grada, ne u repozitorij.** Repozitorij je javan. `.gitignore` isključuje
   uobičajene datoteke, ali prije svakog `git add` pogledaj `git status`. Ništa označeno kao povjerljivo ne ide ni
   u objavljenu presliku.
10. **Odluke donosi korisnik.** Izbor mjera i uloga, ciljni scenarij, pretpostavke i sve što nije jednoznačno u
    Masteru ide kroz pitanje s preporukom.
11. **Izgled sučelja se zadržava** (raspored, boje, grafovi, karta). Za grad se mijenjaju nazivi, tekstovi i popis
    mjera — kroz definiciju, ne kroz kod. Kod sučelja mijenja se samo kad korisnik izričito traži poboljšanje jezgre.
12. **Prostorna ograničenja su tri razine** (zabrana / uvjet / preporuka) plus planski preduvjet; razine su prijedlog
    `[P]` dok ih ne potvrdi pravna analiza. Sloj koji nedostaje navodi se kao nedostatak, ne ucrtava se okvirno.
13. **Kontrola naspram Plana se ne uljepšava.** Odstupanje se objašnjava i bilježi; tolerancija se ne širi da bi
    kontrola prošla.

## Gdje je što

| Što se mijenja | Gdje |
|---|---|
| Sve vezano uz grad (mjere, reference, scenariji, tekstovi) | `definicija_grada.py` u mapi podataka grada — **ne u kodu** |
| Pravilo izračuna (jezgra) | `skripte/build_engine.py` (formule; izvor istine), `skripte/test_engine.py` (`reference`), `app/static/app.js` (`run`) — uvijek sve tri |
| Raspored listova `DB_*` | `build_engine.py` (`Plan`); čitanje ide preko meta (`app/db_listovi.py`) |
| Sučelje | `app/static/index.html`, `app.js`, `karta_pp.js` |
| Karta grada | `mapdata_lokalno.json`, `karta_grada.py`, `karta_postavke.json` u mapi podataka grada |

## Redoslijed nakon svake izmjene definicije, jezgre ili revizije Mastera

```
kopija Mastera u C:\pgh-rad\<grad>\prije i \poslije      (Master ne smije biti otvoren)
python skripte\popis_ulaza.py   --definicija <definicija>                       → ULAZI_MOTORA.md
python skripte\build_engine.py  <poslije>\<Master>.xlsx --definicija <definicija> [--zamijeni]
python skripte\test_engine.py   <poslije>\<Master>.xlsx                         → U REDU
python skripte\usporedi_listove.py <prije>\<Master>.xlsx <poslije>\<Master>.xlsx [--dopusti <list evidencije>]
python skripte\dump_engine.py   <poslije>\<Master>.xlsx --podaci <mapa podataka>
aplikacija …/?paritet=1                                                          → U REDU
python prototip\build_artifact.py --podaci <mapa podataka>
```

Upis u kanonski Master (gradnja s `--log "odobrio …"`) tek nakon odobrenja. Izmjena jezgre nije gotova dok ne prođu
`test_engine.py` i paritet i na demo-primjeru (`demo/`), jer on ima drukčiju strukturu mjera od bilo kojeg grada.

## Objava preslike

`prototip/build_artifact.py --podaci <mapa>` daje stranicu bez kostura i popis pratećih datoteka karte. Objavi je
alatom za artefakte (`file_path` = stranica, `files` = sadržaj `<grad>_dashboard_files.json`); pri novoj verziji
ažuriraj **postojeći** artefakt da poveznica ostane ista. Prije objave pročitaj stranicu i provjeri K3.

## Konvencije

- Jezik: hrvatski (kod, komentari, sučelje, dokumentacija).
- Brojevi u tekstu i sučelju: `1 586 278,85` (razmak za tisućice, decimalni zarez); jedinica uz brojku; razlikuj
  isporučenu i proizvedenu toplinu, MW toplinski i električni.
- Oznake kvalitete: `[M]` mjereno / iz Mastera, `[P]` pretpostavka ili procjena, `[O]` otvoreno.
- Python na Windowsu: `PYTHONIOENCODING=utf-8` prije ispisa s dijakriticima; virtualno okruženje i repozitorij izvan
  OneDrivea.
- Commit: jedna logička izmjena, poruka na hrvatskom, verzija motora u poruci kad se mijenja motor; samo kod.
