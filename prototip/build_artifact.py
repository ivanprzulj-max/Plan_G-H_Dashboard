# -*- coding: utf-8 -*-
"""Gradi samostalnu stranicu za objavu (presliku dashboarda) iz lokalne aplikacije i podataka grada.

Stranica nosi isto sučelje kao lokalna aplikacija (app/static/index.html + app.js + karta_pp.js), s ugrađenim
parametrima motora (params_lokalno.json) i kartom (mapdata_lokalno.json) iz MAPE PODATAKA GRADA. Na objavljenoj
stranici brojke računa JS preslika Excel motora; nema poslužitelja, veze s GIS-om ni upisa u Master. Slojevi
prostornih planova i podloge (karta/*) objavljuju se kao prateće datoteke pod putanjom karta/….

Upotreba: python prototip/build_artifact.py --podaci <mapa podataka grada> [izlaz.html] [--opis "<tekst>"] [--bez-kostura]
  izlaz           zadano <mapa podataka>/preslika/<oznaka grada>_dashboard.html (izvan repozitorija)
  --opis          opis stranice za pretragu (oznaka <meta name="claude:search">) umjesto onoga koji skripta sastavlja
                  sama: dvije do četiri rečenice, manje od 600 znakova, samo ono što stranica sama prikazuje
  --bez-kostura   samo sadržaj, bez kostura <html>…</html> — za alat za objavu koji kostur stranice dodaje sam
  --samostalno    prihvaća se radi starijih uputa; potpuna stranica je sada zadani izlaz
Zadani izlaz je potpuna HTML stranica (<!DOCTYPE html>, naslov, opis za pretragu): takvu traži objava kao Claude
artefakt (stranica kao index.html), a radi i na bilo kojem statičkom poslužitelju.
Uz stranicu nastaje <izlaz>_files.json: popis pratećih datoteka karte (objavljena putanja → lokalna datoteka).

Prije objave: parametri moraju biti svježe izvezeni iz Mastera (skripte/dump_engine.py) i JS preslika provjerena
(adresa lokalne aplikacije …/?paritet=1). Podaci označeni kao povjerljivi ne smiju u objavljenu stranicu.
"""
import json
import os
import sys
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ST = os.path.join(HERE, '..', 'app', 'static')
SRI = 'sha512-ZwR1/gSZM3ai6vCdI+LVF1zSq/5HznD3ZSTk7kajkaj4D292NLuduDCO1c/NT8Id+jE58KYLKT7hXnbtryGmMg=='   # Chart.js 4.4.1 (cdnjs)
OD, DO = '/*<<POSLUZITELJ*/', '/*POSLUZITELJ>>*/'
OPIS_MAX = 600        # gornja granica duljine opisa za pretragu (znakova)


def rep(text, a, b, count=1):
    n = text.count(a)
    assert n == count, (n, a[:90])
    return text.replace(a, b)


def bez_posluzitelja(js):
    """Izbacuje dijelove koda koji trebaju lokalni poslužitelj (Excel, GIS, upis u Master, provjera pariteta)."""
    out, i = [], 0
    while True:
        a = js.find(OD, i)
        if a < 0:
            out.append(js[i:])
            break
        b = js.index(DO, a)
        out.append(js[i:a])
        i = b + len(DO)
    return ''.join(out)


def opis_stranice(params, ima_kartu, ima_planove):
    """Opis za pretragu: što je stranica, što se na njoj radi, kako izgleda i kako se još zove.

    Navodi samo ono što stranica sama prikazuje (naziv grada je u naslovu stranice); bez imena osoba i bez podataka
    kojih na stranici nema. Ako bi tekst bio predug, izostavljaju se zadnje rečenice (najmanje dvije ostaju)."""
    grad = params['meta']['grad']
    naziv = grad.get('puni_naziv') or grad['naziv']
    godine = [g for g in (params['meta'].get('godine') or []) if isinstance(g, int)]
    raspon = f' {min(godine)}.–{max(godine)}.' if godine else '.'
    if ima_kartu:
        izgled = 'Stranica ima ploču s ulazima, grafikone i kartu širenja toplinske mreže' + (' sa slojevima prostornih planova.' if ima_planove else '.')
    else:
        izgled = 'Stranica ima ploču s ulazima i grafikone.'
    recenice = [
        f'Scenarijski dashboard Plana grijanja i hlađenja — {naziv}: interaktivni kalkulator scenarija dekarbonizacije grijanja{raspon}',
        'Klizačima se mijenjaju stopa energetske obnove, isporuka centraliziranog toplinskog sustava i mjere opskrbe, a stranica odmah '
        'pokazuje pokrivenost potreba obnovljivim izvorima, ulaganja, potpore i trošak topline.',
        izgled,
        'Drugi nazivi: scenarijska analiza, energetski planer, alat za plan grijanja i hlađenja.',
    ]
    while len(' '.join(recenice)) >= OPIS_MAX and len(recenice) > 2:
        recenice.pop()
    return ' '.join(recenice)


def main():
    argv = sys.argv[1:]
    s_vrijednoscu = ('--podaci', '--opis')
    opcije, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in s_vrijednoscu:
            if i + 1 >= len(argv):
                raise SystemExit(f'Uz {a} nedostaje vrijednost.\n\n{__doc__}')
            opcije[a] = argv[i + 1]
            i += 2
        elif a in ('--bez-kostura', '--samostalno'):
            opcije[a] = True
            i += 1
        elif a.startswith('--'):
            raise SystemExit(f'Nepoznata opcija {a}.\n\n{__doc__}')
        else:
            pos.append(a)
            i += 1
    podaci = opcije.get('--podaci') or os.environ.get('PGH_PODACI')
    if not podaci:
        raise SystemExit(__doc__)
    podaci = os.path.abspath(podaci)
    bez_kostura = '--bez-kostura' in opcije
    if bez_kostura and '--samostalno' in opcije:
        raise SystemExit('Opcije --bez-kostura i --samostalno se isključuju.')
    html = open(os.path.join(ST, 'index.html'), encoding='utf-8').read()
    js = open(os.path.join(ST, 'app.js'), encoding='utf-8').read()
    kjs = open(os.path.join(ST, 'karta_pp.js'), encoding='utf-8').read()
    params = json.load(open(os.path.join(podaci, 'params_lokalno.json'), encoding='utf-8'))
    try:
        mapdata = json.load(open(os.path.join(podaci, 'mapdata_lokalno.json'), encoding='utf-8'))
    except OSError:
        mapdata = None       # karta grada još nije pripremljena — stranica radi s praznom kartom
    grad = params['meta']['grad']
    kd = os.path.join(podaci, 'karta')

    opis = ' '.join((opcije.get('--opis') or opis_stranice(params, mapdata is not None, os.path.isfile(os.path.join(kd, 'pp_index.json')))).split())
    if not opis or len(opis) >= OPIS_MAX:
        raise SystemExit(f'Opis stranice za pretragu ima {len(opis)} znakova; treba dvije do četiri rečenice, manje od {OPIS_MAX} znakova (--opis "…").')

    naslov = f'{grad["naziv"]} scenarijski dashboard'
    html = rep(html, '<title>Scenarijski dashboard</title>\n',
               f'<title>{escape(naslov, quote=False)}</title>\n<meta name="claude:search" content="{escape(opis, quote=True)}">\n')
    html = rep(html, '<script src="/static/vendor/chart.umd.js"></script><!-- Chart.js 4.4.1 (MIT), lokalna kopija s cdnjs, vidi vendor/IZVOR.txt -->\n',
               f'<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js" integrity="{SRI}" crossorigin="anonymous" '
               'referrerpolicy="no-referrer"></script>\n')
    kjs = rep(kjs, "const BASE = window.__KARTA_BASE || '/static/karta/';", "const BASE = 'karta/';")
    js = bez_posluzitelja(js)
    js = rep(js, "'use strict';\n", "'use strict';\ndocument.documentElement.lang = 'hr';\n")
    emb = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    script = f'<script>\nwindow.__EMBED = {{params: {emb(params)}, map: {emb(mapdata)}}};\n</script>\n<script>\n{kjs}\n</script>\n<script>\n{js}</script>\n'
    html = rep(html, '<script src="/static/karta_pp.js"></script>\n<script src="/static/app.js"></script>\n', script)
    if bez_kostura:         # alat za objavu sam dodaje kostur stranice
        html = html[html.index('<title>'):]
        html = rep(html, '</head>\n<body>\n', '')
        html = rep(html, '</body>\n</html>\n', '')
    else:                   # potpuna stranica: objava je prepoznaje kao HTML po prvom retku
        prvi, ostatak = html.split('\n', 1)
        assert prvi.strip().lower() == '<!doctype html>', 'app/static/index.html mora početi retkom <!doctype html>'
        html = '<!DOCTYPE html>\n' + ostatak
    assert '/static/' not in html and '/api/' not in html, 'u stranici je ostala putanja lokalnog poslužitelja'

    out = os.path.abspath(pos[0]) if pos else os.path.join(podaci, 'preslika', f'{grad.get("oznaka") or "grad"}_dashboard.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8', newline='\n').write(html)
    print('zapisano:', out, f'{len(html.encode("utf-8")) / 1024:.1f} KB;', 'sadržaj bez kostura' if bez_kostura else 'potpuna stranica',
          f'· {grad["naziv"]}, motor v{params.get("verzija")}, Master spremljen {(params.get("master") or {}).get("spremljen")}')
    print(f'opis za pretragu ({len(opis)} znakova):', opis)
    if os.path.isdir(kd):
        prateci = {f'karta/{f}': os.path.normpath(os.path.join(kd, f)) for f in sorted(os.listdir(kd))}
        popis = os.path.splitext(out)[0] + '_files.json'
        json.dump(prateci, open(popis, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('prateće datoteke karte:', len(prateci), f'{sum(os.path.getsize(p) for p in prateci.values()) / 1e6:.1f} MB →', popis)
        if not bez_kostura:
            print('Objava kao artefakt: stranica kao index.html, prateće datoteke pod putanjama iz popisa. '
                  'Statički poslužitelj: mapu karta/ iz mape podataka grada kopirajte uz stranicu.')
    else:
        print('Karta prostornih planova nije pripremljena (nema mape karta/) — stranica radi bez slojeva planova.')


if __name__ == '__main__':
    main()
