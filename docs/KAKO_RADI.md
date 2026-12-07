# Kako dashboard radi — tehnički opis

Opis vrijedi za svaki grad. U repozitoriju nema podataka nijednog grada: popis mjera, reference na Master, zadani
ulazi i tekstovi sučelja dolaze iz **definicije grada** (`definicija_grada.py` u mapi podataka grada; polja opisuje
`docs/DEFINICIJA_GRADA.md`).

## 1. Načela

1. **Sve kalkulacije su u Master tablici grada.** Motor su četiri nova lista (`DB_Ulazi`, `DB_Motor`, `DB_Izlazi`,
   `DB_Scenariji`) i imenovani rasponi `DB_*`. Listovi motora samo čitaju postojeće listove; nijedna postojeća
   ćelija se ne mijenja.
2. **Dashboard prikazuje sve mjere koje Plan identificira, i samo njih.**
3. **Jedan kanonski Master.** Motor se gradi na kopiji izvan OneDrivea, provjerava i uz izričito odobrenje ugrađuje u
   kanonski Master, sa zapisom u evidenciji izmjena.
4. **Odstupanje od Plana se ne skriva.** Usporedba motora s ciljnim scenarijem Plana stalno je vidljiva.

## 2. Slojevi

| Sloj | Rješenje | Zašto |
|---|---|---|
| Definicija grada | Python modul u mapi podataka grada; čita je i provjerava `skripte/pgh_definicija.py` | jedno mjesto za sve gradsko; kod ostaje isti za sve gradove |
| Motor | formule u Excelu; gradi ih `skripte/build_engine.py` preko COM-a iz definicije | brojke računa Master, ne kopija logike |
| Opis strukture (meta) | JSON koji gradnja upisuje u Master (imenovani raspon `DB_meta`) | aplikacija i skripte ne nose popis mjera ni raspored listova |
| Aplikacija | `app/app.py`: poslužitelj iz standardne biblioteke Pythona, samo `127.0.0.1`; `app/excel_motor.py`: jedna skrivena instanca Excela nad lokalnom snimkom Mastera, jedna radna dretva; `app/db_listovi.py`: čitanje i pisanje listova `DB_*` | radi na prijenosnom računalu uz projektor, i bez interneta |
| Sučelje | `app/static/index.html`, `app.js`, `karta_pp.js`; grafovi Chart.js iz `static/vendor/` | klizači → izračun → grafovi, ulaganja i karta; sve nazive puni iz meta |
| Rezerva | JS preslika motora (`run` u `app.js`), automatski kad Excel nije dostupan, uz jasnu oznaku | sastanak ne smije stati |
| Preslika | samostalna stranica (`prototip/build_artifact.py`) s ugrađenim parametrima, bez Excela | brzo dijeljenje poveznicom |
| Podaci grada | mapa podataka grada (`--podaci` / `PGH_PODACI`), dio 7 | podaci su izvan koda |

## 3. Motor

**Ulazi (`DB_Ulazi`, žuta polja):** naziv scenarija (C5), prosječna stopa energetske obnove (C6) i njezina dinamika
(ravnomjerno ili po profilu skaliranom na prosjek), isporuka centraliziranog sustava u 2050. (C7), razina
zajedničkog resursa (C8), godina do koje je dopušten fosilni vršni plin (C9), obračun izravnog električnog grijanja
(C10), uvjetni prekidač (C11); za svaku mjeru način (`auto` / `fiks` / `isklj`) i udio potencijala (od retka 13);
intenziteti potpora po nositelju. Od stupca N je tablica brzih scenarija (`DB_preseti`) — vrijednosti smiju biti
formule na Master.

**Pravila (`DB_Motor`), redom kako se računaju:**

- Godišnja bilanca 2026.–2050. Udio obnovljenog fonda je zbroj godišnjih stopa (najviše 100 %); potreba za
  grijanjem = bazna potreba − ušteda pri 100 % × udio.
- Isporuka centraliziranog sustava raste **po obliku referentne putanje** iz Mastera prema vrijednosti s klizača:
  napredak = (referentna putanja − njezina vrijednost u prvoj kontrolnoj godini) / (zadnja − prva), ograničen na
  0–1; isporuka = bazna + napredak × (ciljna − bazna). Proizvodnja = isporuka / (1 − gubici).
- Električni kotao (ako postoji) radi prvi, s planskom toplinom zadanom klizačem; njegova toplina **nije OIE**.
  Traži uključen spremnik.
- Izvori centraliziranog sustava biraju se **redom po LCOH-u** (najjeftiniji prvi), svaki do dopuštene količine
  (udio × potencijal, uz godinu pogona i faze). Fiksirane mjere imaju prednost; kad premaše potrebu, smanjuju se
  razmjerno. Ostatak do dopuštene godine pokriva plin, nakon toga se iskazuje kao nepokriveno.
- Decentralizirani izvori uvode se linearno do 2050. i biraju istim pravilom nad preostalom potrebom (potreba −
  isporuka − uračunato električno grijanje). Zajednički resurs dijele jedan centralizirani i jedan decentralizirani
  izvor: decentraliziranom ostaje granica umanjena za proizvodnju centraliziranog.
- Hlađenje i industrija računaju se izvan bilance grijanja.
- Udio OIE i otpadne topline u centraliziranom sustavu uspoređuje se s pragovima po godinama (pojednostavljeno
  prema čl. 26. Direktive (EU) 2023/1791; pragove zadaje definicija).
- Ulaganje u izvor centraliziranog sustava knjiži se u prvoj godini proizvodnje (fiksni dio + dio razmjeran
  izgrađenom), druga faza u godini kad proizvodnja prvi put prijeđe strop prve faze. Decentralizirana ulaganja prate
  prirast instalirane snage. Mreža: jedinični trošak do referentne isporuke i (pretpostavka) iznad nje.
- Čvrsta snaga = snaga u pogonu × zimski faktor; uspoređuje se s vršnim opterećenjem. Spremnik nije čvrsta snaga.
- Sistemski LCOH centraliziranog sustava: anuitet ulaganja + fiksni pogonski troškovi + spremnik + zadržana rezerva
  − prihod fleksibilnosti + granični trošak × proizvodnja + plin, podijeljeno s proizvodnjom. LCOH pojedine mjere
  služi samo za redoslijed.
- Ulaganja po godinama i kumulativno po klasama nositelja, uz sloj potpora. Istražni rizik (ako je definiran)
  iskazuje se zasebno, izvan zbroja.
- Električna bilanca (informativno): energija dizalica topline i pomoćnih pogona, fotonapon, hlađenje.
- Svaki parametar je formula na list Mastera. Pretpostavke dashboarda kojih u Masteru nema označene su `[P]` i
  narančastom ćelijom; uvode se samo uz odluku voditelja Plana.

**Godišnji blok** ima jedan redak po veličini; stupac AD nosi **ključ** retka. Ključevi su isti u Excelu, Python
referenci i JS preslici (`k` = oznaka mjere bez točaka i razmaka, npr. `M2.1` → `M21`):

| Ključevi | Značenje |
|---|---|
| `prof`, `rate`, `share`, `sav`, `Q`, `cool` | profil i stopa obnove, udio fonda, ušteda, potreba za grijanjem i hlađenjem |
| `frac`, `D`, `prevD`, `P`, `Pn` | napredak širenja, isporuka, proizvodnja (i bez električnog kotla) |
| `cap_<k>`, `a_<k>`, `fixC`, `kfixC`, `remC` | dopušteno i proizvedeno po izvoru; fiksirane mjere (centralizirano) |
| `a_ek`, `n_ek`, `el_ek`, `cx_ek`, `k_ek`, `mw_ek` | električni kotao |
| `gas`, `unC`, `resC`, `shareC`, `thr`, `stat` | plin, nepokriveno, OIE, udio, prag i status učinkovitog sustava |
| `decD`, `ramp`, `elT`, `elC`, `decR`, `capraw_<k>`, `resCut`, `fixD`, `kfixD`, `remD`, `unD`, `resD` | decentralizirano |
| `cov`, `covP`, `gap` | pokriveno OIE-om, pokrivenost, jaz |
| `hl`, `mw_hl`, `hl_p`, `el_hl`, `cx_hl` · `h_ind`, `el_ind`, `mw_ind`, `cx_ind` | hlađenje · industrija |
| `cx_<k>`, `k_<k>`, `mw_<k>`, `mwr_<k>` | ulaganje, kumulativno ulaganje, snaga u pogonu (centralizirano), instalirana snaga (dec.) |
| `cx_sp`, `k_sp`, `mw_sp` · `cx_pve`, `cx_pvz` · `cx_net`, `k_net` | spremnik · fotonapon · mreža |
| `peak`, `firm`, `defMW`, `resMW` · `fixM`, `varM`, `lcoh` | snaga · sistemski LCOH |
| `cx_ren`, `cx_renP`, `cx_renV`, `c_ren` | obnova (ukupno, javno, privatno, kumulativno) |
| `cx_op`, `cx_dn`, `cx_kom`, `cx_dec` | ulaganja operatora, drugog nositelja, komunalnog društva, decentralizirano |
| `o_<n>`, `c_<n>`, `o_tot`, `c_tot`, `s_tot` | ulaganja po nositelju godišnje i kumulativno (`n`: `grad`, `op`, `dn`, `kom`, `pz`, `po`, `ind`), potpore |
| `elHP`, `pvMW`, `pvG`, `pvS` | električna bilanca |

Redci za uloge koje grad nema ne postoje (npr. bez električnog kotla nema `a_ek`).

**Izlazi (`DB_Izlazi`):** godišnji niz, tablica mjera (izgrađeno, prva godina, snaga, ulaganje, LCOH, nositelj),
pokazatelji i zastavice, te **kontrola naspram ciljnog scenarija Plana** (motor / Master / razlika / tolerancija /
status / izvor u Masteru) — vrijedi za zadane ulaze.

**Scenariji (`DB_Scenariji`):** jedan redak po spremljenom scenariju — ulazi i ključni rezultati 2050.

**Imenovani rasponi:** `DB_ulaz_skalari`, `DB_ulaz_dinamika`, `DB_ulaz_mjere`, `DB_ulaz_potpore`, `DB_preseti`,
`DB_motor_parametri` (naziv, vrijednost, jedinica, izvor, kvaliteta, ključ), `DB_motor_mjere`, `DB_motor_kontrolne`,
`DB_motor_blok`, `DB_motor_kljucevi`, `DB_izlaz_godisnje`, `DB_izlaz_mjere`, `DB_izlaz_pokazatelji`,
`DB_izlaz_kontrola`, `DB_scenariji`, `DB_meta`.

## 4. Tri implementacije istih pravila

| Gdje | Uloga |
|---|---|
| `skripte/build_engine.py` (`Plan._godisnji_blok`) | formule u Excelu — **izvor istine** |
| `skripte/test_engine.py` (`reference`) | neovisan Python izračun; mora se poklapati s Excelom |
| `app/static/app.js` (`run`) | JS preslika za rad bez Excela i za objavljenu presliku; mora se poklapati s Excelom |

Svaka izmjena pravila radi se u sve tri. Sve tri čitaju strukturu iz meta, pa promjena popisa mjera u definiciji
ne traži izmjenu koda.

## 5. Aplikacija

- **Tijek:** pomak klizača šalje ulaze poslužitelju; ulazi se upisuju u `DB_Ulazi` snimke (samo u memoriji), Excel
  preračuna, cijeli godišnji blok se čita preko imenovanih raspona i sučelje ga iscrta. U letu je najviše jedan
  zahtjev, pa pri povlačenju pobjeđuje zadnje stanje. Odziv je nekoliko desetaka milisekundi.
- **Snimka Mastera:** pri pokretanju se Master kopira u `~/.pgh_dashboard/snimka` (izvan OneDrivea; mijenja se
  varijablom `PGH_SNIMKA`) i Excel otvara kopiju samo za čitanje. Kad se Master promijeni na disku, snimka se
  obnavlja. Kanonski Master ostaje slobodan. Zadano stanje (ciljni scenarij) čita se iz snimke prije prvog upisa.
- **Upis:** „Upiši u Master” dodaje redak u `DB_Scenariji` kanonskog Mastera zasebnom, kratkotrajnom instancom
  Excela; odbija ako je Master otvoren.
- **Zaštita:** poslužitelj sluša samo na `127.0.0.1`; zahtjevi koji nešto pokreću traže zaglavlje `X-PGH-Dashboard`
  i provjeru hosta i porijekla; GIS vjerodajnica čita se iz Windows Credential Managera samo u memoriju, a prijavu
  pokreće korisnik gumbom.
- **Bez Excela** aplikacija radi na JS preslici ako su u mapi podataka izvezeni parametri; **bez mape podataka** radi
  uz Excel s motorom u Masteru, a karta je prazna.
- **Gašenje:** Ctrl+C u prozoru, zatvaranje prozora ili `POST /api/zatvori` (uz zaglavlje `X-PGH-Dashboard: 1`).

## 6. Provjere

| Provjera | Čime | Mjerilo |
|---|---|---|
| Definicija je potpuna i dosljedna | `pgh_definicija.py` (pri svakoj skripti) | popis svih grešaka odjednom; obrazac s `POPUNI` se odbija |
| Excel = neovisni Python izračun | `skripte/test_engine.py <kopija>` | razlika < 10⁻⁶ u cijelom godišnjem bloku (tipično 10⁻¹²), svi ključevi pokriveni |
| Ostatak Mastera netaknut | `skripte/usporedi_listove.py <prije> <poslije> --dopusti <list evidencije>` | nema razlika izvan listova `DB_*` |
| JS preslika = Excel | `dump_engine.py` + adresa aplikacije `…/?paritet=1` | isto, nad svim redcima bloka |
| Motor naspram Plana | kontrolna tablica u `DB_Izlazi` i u sučelju | svako odstupanje ima objašnjenje u dnevniku grada |

## 7. Mapa podataka grada

Živi izvan repozitorija (preporuka: u mapi grada na SharePointu, npr. `…\8_Radno\Dashboard_podaci`). Aplikaciji i
skriptama zadaje se s `--podaci` ili varijablom `PGH_PODACI`.

| Datoteka | Nastaje | Sadržaj |
|---|---|---|
| `definicija_grada.py` | `skripte/novi_grad.py` (iz `predlozak/`), popunjava se uz odluke voditelja plana | sve gradsko za motor i sučelje |
| `DNEVNIK_GRADA.md` | `skripte/novi_grad.py` (iz `predlozak/`) | odluke, stanje, otvorene stavke, objašnjenja odstupanja |
| `ULAZI_MOTORA.md` | `skripte/izgradi.py` (`popis_ulaza.py`) | popis svih referenci motora na Master („ugovor o ulazima”) |
| `params_lokalno.json` | `skripte/izgradi.py` (`dump_engine.py`) | meta, skalari `P` i tablica mjera `T` (za oba stanja prekidača), `ctrl`, zadano stanje, brzi scenariji, kontrola |
| `engine_dump.json` | `skripte/izgradi.py` (`dump_engine.py`) | rezultati Excela za provjeru JS preslike (`?paritet=1`) |
| `karta_grada.py` | `skripte/novi_grad.py` (iz `predlozak/`) | obuhvat karte, slojevi mjera i mreže, listovi i katalog prostornih planova — za kartu |
| `mapdata_lokalno.json` | `skripte/karta_osnovna.py` iz GIS slojeva grada | osnovna karta u pikselima: mreža, zone, trase, lokacije |
| `karta/…` | `skripte/karta_pp/izgradi_kartu.py` | slojevi prostornih planova, razine ograničenja, presjeci s mjerama, podloge |
| `karta_postavke.json` | `skripte/novi_grad.py` (iz `predlozak/`) | veza s GIS poslužiteljem (bez lozinke) — neobavezno |
| `preslika/…` | `prototip/build_artifact.py` | stranica za objavu i popis pratećih datoteka |

## 8. Tehničke zamke

- **Excel i sinkronizirane mape.** Datoteku u OneDrive/SharePoint mapi Excel otvara kao dokument u oblaku (AutoSave,
  suautorstvo, usklađivanje verzija); dijalog u skrivenoj instanci blokira automatizaciju. Automatizacija zato radi
  samo nad kopijom ili snimkom izvan sinkronizirane mape.
- **Zauzet Excel.** `RPC_E_CALL_REJECTED` i `RPC_E_SERVERCALL_RETRYLATER` znače „pokušaj ponovno” — pozivi nakon
  otvaranja knjige omotani su ponavljanjem (`_retry`).
- **Gašenje.** Vlastita instanca gasi se s `Quit`; ako ne odgovori, prekida se samo taj proces preko ručke otvorene
  pri pokretanju. Tuđi Office procesi se nikad ne gase. Nakon `Quit` Excel se zna gasiti i do minute (izmjereno 3–60 s);
  to nije zaostala instanca.
- **Pomak redaka u Masteru.** Umetnuti redak u izvornom listu pomiče ono što formule motora čitaju. Nakon svake
  revizije Mastera provjeriti reference (`ULAZI_MOTORA.md`) i ponovno izgraditi motor.
- **Kontrolne godine.** Bazna godina putanja mora biti ≤ 2026.; referentna putanja isporuke u prvoj kontrolnoj
  godini treba biti jednaka baznoj isporuci, inače motor ne reproducira putanju Mastera (vidi se u kontroli).
- **Redoslijed po LCOH-u u formulama** koristi `COUNTIF` s kriterijem sastavljenim od broja. Provjereno uz regionalne
  postavke s decimalnim zarezom; kad bi rang pri drugim postavkama bio drukčiji, `test_engine.py` to javlja kao razliku.
- **Tekst koji počinje znakom „=”** upisan u ćeliju izvan Excela postaje neispravna formula i knjiga se ne otvara
  bez popravka. Takav tekst upisivati kao tekst.
- **`openpyxl` samo za čitanje.** Spremanje knjige s grafikonima i pivot-tablicama kroz `openpyxl` ih uništava.
- **Virtualizirane mape.** Procesi pokrenuti iz aplikacija instaliranih kao Windows paket vide `%LOCALAPPDATA%` kao
  privatnu kopiju koju Excel ne vidi; radne datoteke držati u korisničkoj mapi ili u `C:\pgh-rad`.
- **Kodna stranica.** Na Windowsu postaviti `PYTHONIOENCODING=utf-8` prije ispisa s dijakriticima.
- **Preslika.** Stranica za objavu ima ograničenje veličine, pa se rasteri podloga smanjuju; skripte samo s
  dopuštenih CDN-ova; provjeriti svijetlu i tamnu temu i širinu mobitela.
