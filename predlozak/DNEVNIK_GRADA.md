# Dnevnik grada — scenarijski dashboard PGH-a (obrazac)

> Kopirajte u mapu podataka svojega grada (izvan repozitorija) i vodite ga od prvog dana. Dnevnik je podatak grada:
> u repozitorij koda ne ulazi. Claude Code ga čita na početku svake sesije i dopunjuje nakon svake odluke.

Grad: …  ·  Voditelj plana: …  ·  Master: … (putanja na SharePointu)  ·  Verzija Plana: …

## 1. Stanje

| Što | Stanje | Datum | Napomena |
|---|---|---|---|
| Definicija grada (`definicija_grada.py`) | nije započeta / u izradi / potvrđena | | |
| Motor u kopiji Mastera (gradnja, test, usporedba listova) | | | najveća razlika motor–referenca: … |
| Motor u kanonskom Masteru | nije upisan / upisan uz odobrenje … | | redci evidencije izmjena: … |
| Parametri izvezeni (`params_lokalno.json`), JS paritet | | | |
| Karta: osnovni slojevi (`mapdata_lokalno.json`) | | | |
| Karta: slojevi prostornih planova (`karta/`) | | | |
| Objavljena preslika | | | poveznica: … |

## 2. Odluke (krugovi pitanja)

Svaka odluka: pitanje → mogućnosti → preporuka → odluka voditelja plana → datum. Bez odluke nema gradnje.

| # | Datum | Pitanje | Odluka | Tko |
|---|---|---|---|---|
| 1 | | Koje mjere Plana ulaze u dashboard i u kojoj ulozi (cts / dec / spremnik / …)? | | |
| 2 | | Koji je ciljni scenarij (zadani ulazi) i gdje je u Masteru? | | |
| 3 | | Postoji li uvjetni prekidač i zajednički resurs? | | |
| 4 | | Pretpostavke dashboarda `[P]` koje Master nema (vrijednost, izvor) | | |
| 5 | | Brzi scenariji (gumbi) i pokazatelji kontrole naspram Mastera | | |
| 6 | | Razine prostornih ograničenja (zabrana / uvjet / preporuka) — tko ih potvrđuje? | | |

## 3. Ugovor o ulazima

Popis svega što motor čita iz Mastera generira `skripte/popis_ulaza.py` u ovu mapu (`ULAZI_MOTORA.md`). Nakon svake revizije
Mastera provjeriti da reference i dalje pokazuju na iste podatke (umetnuti redak tiho pomiče ono što motor čita).

## 4. Otvorene stavke `[O]`

| Stavka | Što nedostaje | Od koga se traži | Rok |
|---|---|---|---|

## 5. Odstupanja kontrole i njihovo objašnjenje

| Pokazatelj | Motor | Master | Zašto odstupa | Prihvatio (tko, kada) |
|---|---|---|---|---|

## 6. Kronologija

- GGGG-MM-DD — …
