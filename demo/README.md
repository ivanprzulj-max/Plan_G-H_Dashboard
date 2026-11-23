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

Iz korijena repozitorija (PowerShell; mapa `C:\pgh-rad\demo` ne smije unaprijed sadržavati demo Master):

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python demo\izradi_demo_master.py C:\pgh-rad\demo
.venv\Scripts\python skripte\build_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --definicija demo\definicija_grada.py
.venv\Scripts\python skripte\test_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --tiho
.venv\Scripts\python skripte\dump_engine.py C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
.venv\Scripts\python app\app.py --master C:\pgh-rad\demo\MasterSheet_Demo.xlsx --podaci C:\pgh-rad\demo\podaci
```

Očekivano: gradnja bez grešaka u ćelijama i četiri retka kontrole sa statusom ✓; test završava s `U REDU`; u
pregledniku se otvara dashboard; `http://127.0.0.1:8765/?paritet=1` javlja `U REDU`.

Što isprobati u sučelju: gumb „S otpadnom toplinom” (uključuje prekidač i mjeru C3), promjena razine resursa
biomase u „Pretpostavke i sloj potpora” (reže decentralizirane kotlove), fiksiranje izvora preko potrebe (poruka o
skaliranju), spremanje i usporedba scenarija.

Presliku demo-primjera gradi `python prototip\build_artifact.py --podaci C:\pgh-rad\demo\podaci --samostalno`.
