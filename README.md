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

## Brzi početak (demo, oko 10 minuta)

Treba: Windows, Microsoft Excel (desktop), Python 3.12 ili noviji, Git.

```powershell
git clone https://github.com/ivanprzulj-max/Plan_G-H_Dashboard.git C:\repos\Plan_G-H_Dashboard
cd C:\repos\Plan_G-H_Dashboard
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python demo\izradi_demo_master.py C:\pgh-rad\demo
.venv\Scripts\python skripte\build_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --definicija demo\definicija_grada.py
.venv\Scripts\python skripte\test_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --tiho
.venv\Scripts\python skripte\dump_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
.venv\Scripts\python app\app.py --master C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
```

Otvara se `http://127.0.0.1:8765/` s izmišljenim gradom „Demograd”. Repozitorij i radne mape držite **izvan
OneDrivea** (vidi uputu).

## Za svoj grad

Slijedite **[UPUTA.md](UPUTA.md)**. Ukratko: mapa podataka grada → definicija grada (uz odluke voditelja plana) →
gradnja motora na kopiji Mastera → provjere → odobrenje i upis u kanonski Master → izvoz parametara → karta →
objava preslike. U Claude Codeu otvorite ovaj repozitorij kao projekt — [CLAUDE.md](CLAUDE.md) nosi pravila rada.

## Sadržaj

| Putanja | Što je |
|---|---|
| `UPUTA.md` | postupak korak po korak za kolege |
| `CLAUDE.md` | pravila i redoslijed rada za Claude Code |
| `docs/KAKO_RADI.md` | tehnički opis: pravila motora, ključevi, aplikacija, provjere, zamke |
| `docs/DEFINICIJA_GRADA.md` | referenca svih polja definicije grada |
| `docs/KARTA.md` | podaci karte, lanac slojeva prostornih planova, veza s GIS poslužiteljem |
| `predlozak/` | obrasci za mapu podataka grada: definicija, modul karte, GIS postavke, dnevnik, osobni pokretač |
| `demo/` | izmišljeni grad: definicija, generator Mastera, shematska karta |
| `skripte/` | gradnja motora, neovisna provjera, izvoz parametara, usporedba listova, popis ulaza, lanac karte |
| `app/` | lokalna aplikacija (poslužitelj, Excel most, sučelje) |
| `prototip/build_artifact.py` | gradnja objavljive preslike |

## Što je provjereno, a što nije

Stanje pri objavi predloška (motor v4.0):

| Provjera | Rezultat |
|---|---|
| Jezgra naspram prethodne, jednogradske izvedbe motora (isti Master, isti ulazi) | 61 scenarij, 202 825 vrijednosti, najveća razlika 5,7 · 10⁻¹⁴ |
| Excel naspram neovisnog Python izračuna — stvarni grad (16 mjera) | 110 scenarija, 371 250 vrijednosti, najveća razlika 1,4 · 10⁻¹² |
| Excel naspram neovisnog Python izračuna — demo (9 mjera, druga struktura) | 87 scenarija, 210 975 vrijednosti, najveća razlika 2,8 · 10⁻¹³ |
| JS preslika naspram Excela — stvarni grad / demo | 73 700 / 50 400 vrijednosti, najveća razlika 1,1 · 10⁻¹³ / 2,8 · 10⁻¹⁴ |
| Aplikacija u pregledniku (Excel način, rad bez Excela, objavljiva preslika) | provjereno na oba primjera |
| Lanac karte prostornih planova (`skripte/karta_pp`) | algoritmi provjereni u izvornoj izvedbi; **nakon preoblikovanja na modul grada nije ponovno pokrenut od početka do kraja** |
| Veza s GIS poslužiteljem | spajanje slojeva provjereno na umjetnim podacima; **prijava nakon preoblikovanja nije ponovno isprobana** |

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

Chart.js 4.4.1 u `app/static/vendor/` je pod licencom MIT (vidi `IZVOR.txt`).
