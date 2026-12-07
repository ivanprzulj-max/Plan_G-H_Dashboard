# Scenarijski dashboard Plana grijanja i hlađenja — neutralni predložak

Alat za izradu **scenarijskog dashboarda Plana grijanja i hlađenja (PGH)** za bilo koji grad: klizačima se mijenjaju
stopa energetske obnove, širenje centraliziranog toplinskog sustava i angažman mjera, a dashboard odmah pokazuje
pokrivenost potrebe obnovljivim izvorima, udio OIE u centraliziranom sustavu, sistemski LCOH, snagu, ulaganja po
nositelju i kartu.

Tri dijela:

1. **Računski motor u Master tablici grada** — listovi `DB_*` s formulama koje samo čitaju postojeće listove
   Mastera. Brojke računa Excel, ne kopija logike.
2. **Lokalna web-aplikacija** — sučelje u pregledniku koje upravlja Excelom u pozadini; radi na prijenosnom
   računalu, i bez interneta.
3. **Objavljiva preslika** — samostalna stranica s JS preslikom motora (dokazano jednakom Excelu), za dijeljenje
   poveznicom, npr. kao Claude artefakt.

**U repozitoriju su samo kod, obrasci, upute i izmišljeni demo-primjer. Nema podataka nijednog grada.** Sve što je
vezano uz grad — popis mjera, reference na Master, ciljni scenarij, tekstovi, karta — živi u *mapi podataka grada*
izvan repozitorija, a jezgra to čita iz *definicije grada*.

## Brzi početak — tri koraka

Treba: Windows, Microsoft Excel (desktop), Python 3.12 ili noviji, Git i Claude Code.

1. **Klonirajte repozitorij izvan OneDrivea:**

   ```powershell
   git clone https://github.com/ivanprzulj-max/Plan_G-H_Dashboard.git C:\repos\Plan_G-H_Dashboard
   ```

2. **Dvoklik na `Postavi.cmd`.** Stvara Python okruženje, instalira pakete i na izmišljenom gradu „Demograd” prolazi
   cijeli postupak (Master, gradnja motora, provjere, parametri). Mora završiti sa šest kvačica i porukom „Sve
   radi”; zatim nudi demo dashboard na `http://127.0.0.1:8765/`.
3. **Otvorite mapu repozitorija u Claude Codeu i napišite `/pgh-dashboard <grad>`.** Claude vas vodi kroz odluke,
   definiciju grada, gradnju motora na kopiji Mastera, kartu i objavu preslike, držeći se pravila iz `CLAUDE.md`.

Isti postupak ručno, korak po korak: **[UPUTA.md](UPUTA.md)**. Repozitorij i radne mape držite izvan OneDrivea.

## Što daje predložak, a što donosite vi

| Daje predložak — isto za sve gradove | Donosite vi — podaci vašega grada, ostaju izvan repozitorija |
|---|---|
| računski motor: izbor izvora po LCOH-u, godišnja bilanca do 2050., snaga, ulaganja po nositelju, potpore | **Master tablica grada** s mjerama, potencijalima, troškovima i ciljnim scenarijem |
| sučelje: klizači, brzi scenariji, spremanje i usporedba scenarija, grafovi, stalna kontrola naspram Plana | **odluke voditelja plana**: mjere i njihove uloge, ciljni scenarij, pretpostavke |
| karta širenja centraliziranog sustava: zone se priključuju kako raste isporuka, trase i lokacije mjera pale se s mjerama, ulaganje u mrežu | **GIS slojevi grada**: toplinska mreža, lokacije i trase mjera, zone širenja (izlaz prostorne analize Plana) |
| slojevi prostornih planova, razine ograničenja i preklop s mjerama | **PDF-ovi prostornih planova** sa sačuvanim slojevima i katalog slojeva s razinama |
| provjere: Excel = neovisni Python izračun = JS preslika; ostatak Mastera netaknut | — |
| objavljiva preslika (artefakt) s istom kartom i istim brojkama | odluka što se smije dijeliti |

## Za svoj grad — četiri naredbe

Sve ostalo su odluke i popunjavanje dviju datoteka grada (`definicija_grada.py`, `karta_grada.py`), kroz koje vas
vodi Claude Code. Postupak s kapijama odobrenja opisuje [UPUTA.md](UPUTA.md).

| Korak | Naredba | Rezultat |
|---|---|---|
| priprema | `python skripte\novi_grad.py "<Grad>" --podaci <mapa podataka> --master <Master>` | mapa podataka s obrascima, radna mapa, osobni pokretač dashboarda |
| motor | `python skripte\izgradi.py --podaci <mapa podataka> --master <Master>` | motor u **kopiji** Mastera, tri provjere, parametri za sučelje |
| karta širenja mreže | `python skripte\karta_osnovna.py <mapa podataka> --grad <karta_grada.py>` | osnovna karta iz GIS slojeva grada |
| prostorni planovi | `python skripte\karta_pp\izgradi_kartu.py <radna mapa> <mapa podataka> --grad <karta_grada.py>` | slojevi planova, razine ograničenja, preklop s mjerama |

Upis motora u kanonski Master i objava preslike rade se tek nakon izričitog odobrenja voditelja plana.

## Sadržaj

| Putanja | Što je |
|---|---|
| `Postavi.cmd` | postavljanje jednom po računalu i proba na demo-gradu |
| `UPUTA.md` | postupak korak po korak za kolege |
| `CLAUDE.md`, `.claude/skills/pgh-dashboard/` | pravila rada i naredba `/pgh-dashboard` za Claude Code |
| `docs/KAKO_RADI.md` | tehnički opis: pravila motora, ključevi, aplikacija, provjere, zamke |
| `docs/DEFINICIJA_GRADA.md` | referenca svih polja definicije grada |
| `docs/KARTA.md` | karta: pravila prikaza širenja mreže, ulazni slojevi, lanac prostornih planova, veza s GIS poslužiteljem |
| `predlozak/` | obrasci za mapu podataka grada: definicija, modul karte, GIS postavke, dnevnik, osobni pokretač |
| `demo/` | izmišljeni grad: definicija, generator Mastera, shematska karta |
| `skripte/` | priprema grada, gradnja i provjere motora, izvoz parametara, osnovna karta, lanac karte prostornih planova |
| `app/` | lokalna aplikacija (poslužitelj, Excel most, sučelje) |
| `prototip/build_artifact.py` | gradnja objavljive preslike |
| `LICENCE` | licencija EUPL-1.2 (službeni engleski tekst) |

## Što je provjereno, a što nije

Stanje pri objavi predloška (motor v4.0):

| Provjera | Rezultat |
|---|---|
| Jezgra naspram prethodne, jednogradske izvedbe motora (isti Master, isti ulazi) | 61 scenarij, 202 825 vrijednosti, najveća razlika 5,7 · 10⁻¹⁴ |
| Excel naspram neovisnog Python izračuna — stvarni grad (16 mjera) | 110 scenarija, 371 250 vrijednosti, najveća razlika 1,4 · 10⁻¹² |
| Excel naspram neovisnog Python izračuna — demo (9 mjera, druga struktura) | 87 scenarija, 210 975 vrijednosti, najveća razlika 2,8 · 10⁻¹³ |
| JS preslika naspram Excela — stvarni grad / demo | 73 700 / 50 400 vrijednosti, najveća razlika 1,1 · 10⁻¹³ / 2,8 · 10⁻¹⁴ |
| Aplikacija u pregledniku (Excel način, rad bez Excela, objavljiva preslika) | provjereno na oba primjera |
| Postavljanje i gradnja jednom naredbom (`Postavi.cmd`, `skripte/izgradi.py`, `skripte/novi_grad.py`) | čist izvoz repozitorija i prazno Python okruženje: `Postavi.cmd` stvara okruženje, preuzima pakete (pywin32 312, openpyxl 3.1.5; oko 7 MB) i na demo-gradu prolazi svih šest provjera — ukupno oko minutu i pol (ponovno pokretanje četvrt minute); aplikacija pokrenuta iz tog okruženja računa preko Excela i potvrđuje paritet. **Paketi za kartu prostornih planova (`requirements-karta.txt`) nisu preuzimani u prazno okruženje** — lanac karte provjeren je s već instaliranim paketima inačica navedenih u toj datoteci |
| Osnovna karta iz GIS slojeva (`skripte/karta_osnovna.py`) | stvarni grad: lokacije jednake postojećoj karti, trase unutar 5 m, mreža 99 % unutar 10 m, zone podudarne (osim jedne čiji je sloj u međuvremenu revidiran) |
| Karta širenja u pregledniku (aplikacija nad Excelom i preslika) | na oba primjera: zone se priključuju redom kako raste isporuka, uvjetna zona tek kad je angažirana njezina mjera, trase i lokacije prate mjere, ulaganje u mrežu jednako je izlazu motora; isto vrijedi kad zone dolaze iz atributa sloja umjesto iz definicije |
| Lanac karte prostornih planova jednom naredbom (`skripte/karta_pp/izgradi_kartu.py`) | od PDF-a do karte na stvarnom gradu (10 listova, 163 sloja, oko 14 minuta), uz georeferenciranje ponovno izračunato alatima predloška (`georef_mreze.py`, `sloj_u_referencu.py`): geometrija svih slojeva, površine po razinama, presjeci s mjerama i podloge jednaki izvornoj izvedbi |
| Veza s GIS poslužiteljem | slaganje karte iz slojeva provjereno na stvarnim slojevima; **prijava na poslužitelj nakon preoblikovanja nije ponovno isprobana** |

Motor je godišnja bilanca s izborom izvora po LCOH-u. To je alat za usporedbu scenarija i razgovor s dionicima, ne
zamjena za satni model sustava ni za proračune u Planu — zato je usporedba s ciljnim scenarijem Plana stalno
vidljiva u sučelju.

## Pravila koja vrijede za sve

- Podaci grada ne ulaze u repozitorij. Prije svakog `git add` pogledajte `git status`.
- Kanonski Master mijenja se samo uz izričito odobrenje voditelja plana, na način opisan u uputi.
- Ne izmišljaju se brojke, propisi ni izvori; svaki parametar je formula na Master ili označena pretpostavka `[P]`.
- Lozinke i ključevi ne ulaze u kod, datoteke ni razgovor — samo u Windows Credential Manager.

## Doprinosi

Poboljšanja jezgre (nova uloga mjere, ispravak pravila, sučelje) šaljite kao pull request ili ih dogovorite s
vlasnikom repozitorija. Izmjena pravila izračuna uvijek ide u sve tri implementacije (`build_engine.py`,
`test_engine.py`, `app.js`) i mora proći provjere iz `docs/KAKO_RADI.md`, dio 6.

## Licenca

```
Copyright © 2026 REGEA — Regionalna energetsko-klimatska agencija Sjeverozapadne Hrvatske
Licensed under the EUPL
```

Kod, obrasci i dokumentacija u ovom repozitoriju dostupni su pod **Javnom licencijom Europske unije, v. 1.2
(European Union Public Licence, EUPL-1.2)**. Puni tekst na engleskom je u datoteci [`LICENCE`](LICENCE); tekst iste
vrijednosti na hrvatskom i ostalim službenim jezicima Europske unije objavljen je u prilogu Provedbene odluke Komisije
(EU) 2017/863: <https://eur-lex.europa.eu/legal-content/HR/TXT/?uri=CELEX:32017D0863>.

Ukratko: alat smijete koristiti, mijenjati i dijeliti. Tko dijeli izvornu ili izmijenjenu inačicu, dijeli je pod
istom licencijom (ili licencijom koju EUPL navodi kao kompatibilnu), uz izvorni kod, i zadržava obavijesti o
autorskom pravu i licenciji. Alat se daje „kakav jest”, bez jamstava. Mjerodavan je tekst licencije, ne ovaj sažetak.

Licencija se odnosi na sadržaj ovog repozitorija. Podaci gradova (Master tablice, parametri, karte, preslike) nisu u
repozitoriju.

Chart.js 4.4.1 u `app/static/vendor/` djelo je trećih osoba pod licencom MIT (vidi `IZVOR.txt`).
