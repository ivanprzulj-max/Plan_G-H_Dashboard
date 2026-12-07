# Definicija grada — referenca polja

Definicija grada je Python modul `definicija_grada.py` u **mapi podataka grada** (izvan repozitorija). Iz nje
`skripte/build_engine.py` gradi motor u Masteru; aplikacija i ostale skripte zatim sve čitaju iz Mastera. Obrazac je
`predlozak/definicija_grada.py`, a radni primjer s izmišljenim podacima `demo/definicija_grada.py`.

Putanja se skriptama zadaje opcijom `--definicija <datoteka>`, varijablom `PGH_DEFINICIJA` ili se uzima
`<PGH_PODACI>/definicija_grada.py`.

## 1. Kako se pišu vrijednosti

| Oblik | Značenje |
|---|---|
| `'=NazivLista!C12'` | formula na ćeliju Mastera — **pravilo za svaku brojku** |
| `"='Naziv s razmakom'!C12"` | list s razmakom u nazivu ide u jednostruke navodnike |
| `12.5` | broj upisan izravno — samo kao pretpostavka dashboarda uz odluku voditelja plana |
| `(vrijednost, 'izvor', 'M')` | trojka: vrijednost ili formula, opis izvora, kvaliteta `M` (iz Mastera / mjereno), `P` (pretpostavka ili procjena), `O` (otvoreno) |
| `{S:kljuc}` u formuli | ćelija skalara s tim ključem (npr. `{S:prekidac_godina}`, `{S:hl_snaga}`, ključ iz `DODATNI_SKALARI`) |
| `{PREKIDAC}` u formuli | uvjet „prekidač je uključen” — npr. `=IF({PREKIDAC},ListA!C7,ListB!H11)` |
| `{polje}` u formuli mjere | ćelija istog retka mjere — npr. `'capex_var': '=Plan!E25-{capex_fiksni}'`, `'strop_faze1': '={maks}/2'` |

Brojke napisane izravno u definiciji motor boja narančasto ako je kvaliteta `P` (skalari) ili ako je polje navedeno u
`'pretpostavke': [...]` mjere. Obrazac s neispunjenim `POPUNI` skripte odbijaju.

## 2. Opća polja

| Polje | Obavezno | Sadržaj |
|---|---|---|
| `GRAD` | da | `naziv`, `puni_naziv` (za zaglavlje), `oznaka` (mala slova bez razmaka; za nazive datoteka) |
| `MASTER` | ne | `list_evidencije` (list u koji `--log` dodaje zapise), `tko` (izvršitelj u evidenciji), `preimenovani_stupci` (novi → stari naziv stupca `DB_Scenariji` pri zamjeni starijeg motora) |
| `ULAZI` | da | zadani ulazi = **ciljni scenarij Plana**: `naziv`, `r`, `isporuka`, `plin_do` (obavezni), `dinamika`, `el_obracun`, `resurs`, `prekidac`; svaki kao `(vrijednost, 'napomena')` |
| `PREKIDAC` | ne | jedan uvjetni prekidač: `naziv`, `godina`, `opis_da`, `opis_ne`; bez njega `None` |
| `RESURS` | ne | jedan zajednički resurs: `naziv`, `jedinica`, `cts` i `dec` (oznake mjera koje ga dijele), `donja`, `srednja`, `gornja` |
| `PROFIL_OBNOVE` | da | `naziv`, `kratko` (kratica u sučelju), `koraci`: `[(godina do uključivo, %/god), …, (None, zadnja)]` |
| `PRAGOVI_UCINKOVITOG_CTS` | ne | `[(godina do isključivo, prag %), …, (None, zadnji)]`; zadano `[(2040, 50), (2050, 75), (None, 100)]` |
| `SKALARI` | da | opći parametri (dio 3) |
| `DODATNI_SKALARI` | ne | `(ključ, naziv, vrijednost/formula, jedinica, izvor, kvaliteta)` — za pozive `{S:ključ}` |
| `NOSITELJI` | da | klase nositelja ulaganja (dio 5) |
| `MJERE` | da | popis mjera (dio 4) |
| `KONTROLNE_GODINE` | da | putanje po kontrolnim godinama (dio 6) |
| `KONTROLA`, `KONTROLA_OPIS` | preporučeno | usporedba motora s Masterom za ciljni scenarij (dio 7) |
| `PRESETI` | ne | brzi scenariji (dio 8) |
| `SUCELJE` | preporučeno | tekstovi i prikaz (dio 9) |
| `RIZIK` | ne | istražni rizik izvan zbroja: `mjera`, `naziv`, `tekst` s `{trosak_min}` …, `trosak_min`, `trosak_max`, `gubitak_min`, `gubitak_max` |

## 3. Skalari

Svi su obavezni osim `pv_prinos` (obavezan uz fotonaponske mjere).

| Ključ | Značenje | Jedinica |
|---|---|---|
| `q0` | bazna potreba za grijanjem | GWh |
| `usteda100` | ušteda pri obnovi 100 % fonda | GWh |
| `d0` | bazna isporuka centraliziranog sustava | GWh |
| `gubici` | gubici toplinske mreže | udio |
| `disk` | diskontna stopa | udio |
| `capex_obnove`, `udio_obnove_ref` | CAPEX obnove pri referentnom udjelu fonda i taj udio | mil. EUR, % |
| `udio_javnih` | udio javnih zgrada u CAPEX-u obnove | udio |
| `trosak_plina` | trošak plina po MWh topline | €/MWh |
| `snaga_rezerve`, `trosak_rezerve_kw` | rezervni kotlovi i trošak zadržane snage | MW, €/kW·god |
| `mreza_capex` | CAPEX širenja mreže od `d_ref0` do `d_ref1` | mil. EUR |
| `d_ref0`, `d_ref1` | referentna isporuka u prvoj kontrolnoj godini i u 2050. | GWh |
| `jed_mreze_iznad` | jedinični trošak mreže iznad referentne isporuke (često pretpostavka `[P]`) | mil. EUR/GWh |
| `vrh_po_gwh` | vršno opterećenje po GWh proizvodnje | MW/GWh |
| `pv_prinos` | specifični prinos fotonapona | GWh/MWp |

Motor sam izvodi: CAPEX obnove po postotnom bodu, godišnji trošak rezerve, jedinični trošak mreže do referentne
isporuke, prosječnu stopu profila obnove, odabranu granicu resursa i stanje prekidača.

## 4. Mjere

Zajednička polja: `oznaka` (jedinstvena, npr. `C1`, `M2.1`), `naziv`, `kratko` (naziv u sučelju), `uloga`,
`nacin` i `udio` (zadano u ciljnom scenariju), `jedinica` (tekst uz potencijal), `opis` (kratki opis u sučelju),
`upozorenje` (poruka kad je mjera aktivna), `boja` (CSS varijabla, npr. `'--s2'`; inače se dodjeljuje sama),
`napomena_ulaza`, `napomena_motora` (napomene u Masteru), `pretpostavke` (popis polja koja su pretpostavka `[P]`).

Polja tablice mjera (stupci E–S lista `DB_Motor`): `lcoh` (E), `maks` (F), `jedinica` (G), `od_godine` (H),
`strop_faze1` (I), `faza2_od` (J), `capex_fiksni` (K), `capex_var` (L), `capex_kw` (M), `opex_kw` (N), `srmc` (O),
`vijek` (P), `sati` (Q), `zimski_faktor` (R), `spf` (S). Stupac V je CRF (iz `vijek` i diskontne stope, ili polje `crf`).

| Uloga | Koliko | Obavezna polja | Posebno |
|---|---|---|---|
| `cts` — izvor centraliziranog sustava | 1 ili više | `lcoh`, `maks`, `od_godine`, `sati`, `vijek` (ili `crf`) | `nositelj`: `operator` / `drugi` / `komunalno`; `capex_fiksni` + `capex_var` (pri punom potencijalu); `strop_faze1` i `faza2_od` za dvije faze; `zimski_faktor` (zadano 1); `dizalica_topline` + `spf`; `spf_moze_biti_nula`; `pomocna_el` (udio topline); `uvjet_prekidac` |
| `dec` — decentralizirani izvor | 0 ili više | `lcoh`, `maks`, `capex_kw`, `sati` | `dizalica_topline` + `spf`; uvodi se linearno do 2050. |
| `spremnik` | najviše 1 | `maks`, `od_godine`, `capex_var`, `vijek`, `snaga_pri_punom` | `strop_faze1`, `faza2_od` za dvije faze; nije čvrsta snaga |
| `el_kotao` | najviše 1 | `maks` (MW), `od_godine`, `capex_fiksni`, `vijek`, `sati`, `spf`, `prihod`, `prihod_od` | toplina nije OIE; traži uključen spremnik (ako postoji); `udio` = planska toplina |
| `hladjenje` | najviše 1 | `maks`, `capex_kw`, `spf` (SEER), `snaga_pri_punom` | izvan bilance grijanja |
| `pv_zgrade` | najviše 1 | `maks` (MWp), `od_godine`, `capex_kw` | uvodi se linearno do 2050. |
| `pv_elektrana` | najviše 1 | `maks` (MWp), `od_godine`, `capex_fiksni` | `nositelj` kao kod `cts` |
| `el_grijanje` | najviše 1 | `maks` (preostalo u 2050.) | računa se samo uz obračun „niskougljično”; traži niz `el_grijanje` u kontrolnim godinama |
| `industrija` | najviše 1 | `maks`, `od_godine`, `capex_var`, `sati`, `omjer_el` | izvan bilance centraliziranog sustava i zgrada; traži klasu nositelja `industrija` |

Načini: `auto` (ulazi po redoslijedu LCOH-a do udjela), `fiks` (zadana razina, samo `cts` i `dec`), `isklj`.

**Ako Plan ima mjeru koja ne stane ni u jednu ulogu**, ne preoblikujte je silom: zabilježite je kao otvorenu stavku i
dogovorite proširenje jezgre (nova uloga se dodaje u sve tri implementacije pravila — vidi `docs/KAKO_RADI.md`, dio 4).

## 5. Nositelji

Klase su zadane; grad im daje nazive. Obavezne: `grad`, `operator`, `privatno_zgrade`, `privatno_oie`.

| Klasa | Što nosi |
|---|---|
| `grad` | obnovu javnih zgrada |
| `operator` | izvore centraliziranog sustava (zadano), spremnik, električni kotao, sunčanu elektranu i mrežu |
| `drugi` | izvore centraliziranog sustava drugog nositelja (`'nositelj': 'drugi'`) |
| `komunalno` | izvore komunalnog društva (`'nositelj': 'komunalno'`) |
| `privatno_zgrade` | obnovu privatnih zgrada |
| `privatno_oie` | decentralizirane izvore, hlađenje i fotonapon na zgradama |
| `industrija` | mjeru uloge `industrija` |

Polja: `kljuc`, `naziv`, `kratko`, `potpora` (intenzitet 0–1; `None` = nije u sloju potpora), `napomena`.

## 6. Kontrolne godine

```python
KONTROLNE_GODINE = {
    'bazna_godina': 2024,                 # ≤ 2026
    'stupci': list('CDEFGH'),             # stupci Mastera s kontrolnim godinama scenarija
    'godine': '=Scenarij!{s}5',           # '{s}' se zamjenjuje slovom stupca
    'hladjenje': {'naziv': '…', 'bazna': '=…', 'niz': '=Scenarij!{s}6'},
    'isporuka': {'naziv': '…', 'bazna': '=…', 'niz': '=Scenarij!{s}7'},       # referentna putanja isporuke
    'el_grijanje': {'naziv': '…', 'bazna': '=…', 'niz': '=Scenarij!{s}8'},    # samo uz ulogu el_grijanje
}
```

Između kontrolnih godina motor linearno interpolira. Referentna putanja isporuke daje **oblik** širenja mreže;
njezina vrijednost u prvoj kontrolnoj godini treba biti jednaka baznoj isporuci (`d0`).

## 7. Kontrola

Svaki redak: `naziv`, `motor` (izraz s `{ključ:godina}`, npr. `'{c_op:2050}+{c_dn:2050}'`), `master` (formula na
vrijednost ciljnog scenarija u Masteru), `tolerancija`, `izvor`. Posebna vrsta `'vrsta': 'udio_obnove'` uspoređuje
udio obnovljenog fonda u svim kontrolnim godinama (`godine`, `vrijednosti` s `{s}`).

Birajte pokazatelje koje Master iskazuje za ciljni scenarij: potrebu i isporuku u 2050., ulaganja, proizvodnju
glavnih izvora. Odstupanje koje proizlazi iz metode (godišnja bilanca naspram satnog ili dnevnog modela) ostaje
vidljivo i dobiva objašnjenje u dnevniku grada — tolerancija se ne širi da bi kontrola „prošla”.

## 8. Brzi scenariji

```python
PRESETI = [
    {'kljuc': 'CILJ', 'naziv': 'Ciljni scenarij', 'zadani': True},                       # = ULAZI i zadani načini mjera
    {'kljuc': 'REF', 'naziv': 'Bez mjera', 'r': 0, 'd': '=List!C7', 'plin': 2050,
     'ostale': ('isklj', 100), 'mjere': {'E1': ('auto', 100)}},
    {'kljuc': 'X', 'naziv': 'Varijanta', 'mjere': {'D2': ('fiks', 100)}},                # mijenja samo navedeno
]
```

Skalarna polja: `r`, `prof`, `d`, `res`, `plin`, `el`, `prek`; izostavljeno polje ne mijenja trenutnu vrijednost.
Mjere koje scenarij ne navodi uzimaju `ostale` ili, ako ga nema, zadano iz `MJERE`. Vrijednosti smiju biti formule
na Master — izračuna ih Excel.

## 9. Sučelje

| Polje | Sadržaj |
|---|---|
| `isporuka_max` | gornja granica klizača isporuke (GWh) — odluka voditelja plana; ako je izostavljena ili manja, uzima se 1,5 × bazna isporuka |
| `naslov` | naslov stranice |
| `oznake_r`, `oznake_isporuke` | oznake na klizačima: `[(vrijednost, 'tekst')]` |
| `plin_godine` | ponuđene godine za fosilni vršni plin: `[(godina, 'tekst')]` |
| `plin_naziv`, `rezerva_naziv` | nazivi u grafu redoslijeda i pločici snage |
| `graf_cts`, `graf_dec` | redoslijed serija u grafovima (popis oznaka) |
| `zone` | zone širenja na karti, **redom kojim se priključuju** kako raste isporuka: `[{'id': naziv zone kao u karti, 'g': indikativna toplina GWh, 'uvjet': oznaka mjere ili None}]`. Zona s `uvjet` dolazi na red tek kad je ta mjera angažirana. Ako polje nije zadano, uzimaju se zone iz karte koje nose toplinu (atribut sloja `toplina_gwh`). Pravila prikaza: `docs/KARTA.md`, 1.1 |
| `plocice` | dodatne pločice pokazatelja: `[{'naziv', 'zbroj': [ključevi bloka], 'jedinica', 'opis': 'tekst s {ključ}'}]` |
| `potpore_napomena`, `kontrola_naslov`, `karta_opis`, `izvori` | tekstovi |

Raspored, boje i grafovi sučelja zajednički su svim gradovima i ne mijenjaju se definicijom.
