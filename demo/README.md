# Demo — izmišljeni grad „Demograd”

Primjer za isprobavanje alata od početka do kraja. **Sve brojke i nazivi su izmišljeni** i ne opisuju nijedan
stvarni grad; ne koristite ih kao izvor ni kao zadane vrijednosti za svoj grad.

| Datoteka | Što je |
|---|---|
| `izradi_demo_master.py` | stvara `MasterSheet_Demo.xlsx` (tri lista s podacima i prazan list evidencije izmjena) |
| `definicija_grada.py` | definicija izmišljenoga grada — radni primjer svih polja |
| `podaci/mapdata_lokalno.json` | shematska karta — primjer oblika datoteke osnovne karte |

Demo namjerno ima drukčiju strukturu od stvarnih planova: tri izvora centraliziranog sustava (jedan uvjetovan
prekidačem), spremnik bez električnog kotla, dva decentralizirana izvora sa zajedničkim resursom, hlađenje,
fotonapon na zgradama i izravno električno grijanje — bez industrije, sunčane elektrane i slojeva prostornih
planova. Služi i kao provjera jezgre: izmjena pravila izračuna mora proći i na njemu.

## Pokretanje

Najjednostavnije: dvoklik na `Postavi.cmd` u korijenu repozitorija — radi sve navedeno i na kraju nudi dashboard.

Ručno, iz korijena repozitorija (PowerShell):

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python demo\izradi_demo_master.py C:\pgh-rad\demo
.venv\Scripts\python skripte\izgradi.py --podaci C:\pgh-rad\demo\podaci --master C:\pgh-rad\demo\MasterSheet_Demo.xlsx --definicija demo\definicija_grada.py --rad C:\pgh-rad\demo
.venv\Scripts\python app\app.py --master C:\pgh-rad\demo\poslije\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
```

Prva naredba stvara demo Master (mapa ga ne smije unaprijed sadržavati), druga ga kopira u `prije\` i `poslije\`,
gradi motor u kopiji, provjerava ga i izvozi parametre.

Očekivano: šest kvačica u sažetku, gradnja bez grešaka u ćelijama, četiri retka kontrole sa statusom ✓; u pregledniku
se otvara dashboard; `http://127.0.0.1:8765/?paritet=1` javlja `U REDU`.

Što isprobati u sučelju: gumb „S otpadnom toplinom” (uključuje prekidač i mjeru C3), promjena razine resursa
biomase u „Pretpostavke i sloj potpora” (reže decentralizirane kotlove), fiksiranje izvora preko potrebe (poruka o
skaliranju), spremanje i usporedba scenarija.

Presliku demo-primjera gradi `python prototip\build_artifact.py --podaci C:\pgh-rad\demo\podaci` (potpuna stranica,
spremna za objavu ili za bilo koji statički poslužitelj).
