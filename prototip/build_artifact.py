# -*- coding: utf-8 -*-
"""Gradi samostalnu stranicu za objavu (presliku dashboarda) iz lokalne aplikacije i podataka grada.

Stranica nosi isto sučelje kao lokalna aplikacija (app/static/index.html + app.js + karta_pp.js), s ugrađenim
parametrima motora (params_lokalno.json) i kartom (mapdata_lokalno.json) iz MAPE PODATAKA GRADA. Na objavljenoj
stranici brojke računa JS preslika Excel motora; nema poslužitelja, veze s GIS-om ni upisa u Master. Slojevi
prostornih planova i podloge (karta/*) objavljuju se kao prateće datoteke pod putanjom karta/….

Upotreba: python prototip/build_artifact.py --podaci <mapa podataka grada> [izlaz.html] [--samostalno]
  izlaz          zadano <mapa podataka>/preslika/<oznaka grada>_dashboard.html (izvan repozitorija)
  --samostalno   potpuna HTML datoteka (s kostururom <html>…) za bilo koji statički poslužitelj; bez te opcije nastaje
                 sadržaj bez kostura, kakav traži objava kao Claude artefakt (kostur dodaje objava)
Uz stranicu nastaje <izlaz>_files.json: popis pratećih datoteka karte (objavljena putanja → lokalna datoteka).

Prije objave: parametri moraju biti svježe izvezeni iz Mastera (skripte/dump_engine.py) i JS preslika provjerena
(adresa lokalne aplikacije …/?paritet=1). Podaci označeni kao povjerljivi ne smiju u objavljenu stranicu.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ST = os.path.join(HERE, '..', 'app', 'static')
SRI = 'sha512-ZwR1/gSZM3ai6vCdI+LVF1zSq/5HznD3ZSTk7kajkaj4D292NLuduDCO1c/NT8Id+jE58KYLKT7hXnbtryGmMg=='   # Chart.js 4.4.1 (cdnjs)
OD, DO = '/*<<POSLUZITELJ*/', '/*POSLUZITELJ>>*/'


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


def main():
    argv = sys.argv[1:]
    podaci = argv[argv.index('--podaci') + 1] if '--podaci' in argv else os.environ.get('PGH_PODACI')
    if not podaci:
        raise SystemExit(__doc__)
    podaci = os.path.abspath(podaci)
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] != '--podaci')]
    samostalno = '--samostalno' in argv
    html = open(os.path.join(ST, 'index.html'), encoding='utf-8').read()
    js = open(os.path.join(ST, 'app.js'), encoding='utf-8').read()
    kjs = open(os.path.join(ST, 'karta_pp.js'), encoding='utf-8').read()
    params = json.load(open(os.path.join(podaci, 'params_lokalno.json'), encoding='utf-8'))
    try:
        mapdata = json.load(open(os.path.join(podaci, 'mapdata_lokalno.json'), encoding='utf-8'))
    except OSError:
        mapdata = None       # karta grada još nije pripremljena — stranica radi s praznom kartom
    grad = params['meta']['grad']

    naslov = f'{grad["naziv"]} scenarijski dashboard'
    html = rep(html, '<title>Scenarijski dashboard</title>', f'<title>{naslov}</title>')
    html = rep(html, '<script src="/static/vendor/chart.umd.js"></script><!-- Chart.js 4.4.1 (MIT), lokalna kopija s cdnjs, vidi vendor/IZVOR.txt -->\n',
               f'<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js" integrity="{SRI}" crossorigin="anonymous" '
               'referrerpolicy="no-referrer"></script>\n')
    kjs = rep(kjs, "const BASE = window.__KARTA_BASE || '/static/karta/';", "const BASE = 'karta/';")
    js = bez_posluzitelja(js)
    js = rep(js, "'use strict';\n", "'use strict';\ndocument.documentElement.lang = 'hr';\n")
    emb = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    script = f'<script>\nwindow.__EMBED = {{params: {emb(params)}, map: {emb(mapdata)}}};\n</script>\n<script>\n{kjs}\n</script>\n<script>\n{js}</script>\n'
    html = rep(html, '<script src="/static/karta_pp.js"></script>\n<script src="/static/app.js"></script>\n', script)
    if not samostalno:      # objava kao artefakt: bez vlastitog kostura
        html = html[html.index('<title>'):]
        html = rep(html, '</head>\n<body>\n', '')
        html = rep(html, '</body>\n</html>\n', '')
    assert '/static/' not in html and '/api/' not in html, 'u stranici je ostala putanja lokalnog poslužitelja'

    out = os.path.abspath(pos[0]) if pos else os.path.join(podaci, 'preslika', f'{grad.get("oznaka") or "grad"}_dashboard.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8', newline='\n').write(html)
    print('zapisano:', out, f'{len(html.encode("utf-8")) / 1024:.1f} KB;', 'potpuna HTML datoteka' if samostalno else 'sadržaj za objavu kao artefakt',
          f'· {grad["naziv"]}, motor v{params.get("verzija")}, Master spremljen {(params.get("master") or {}).get("spremljen")}')
    kd = os.path.join(podaci, 'karta')
    if os.path.isdir(kd):
        prateci = {f'karta/{f}': os.path.normpath(os.path.join(kd, f)) for f in sorted(os.listdir(kd))}
        popis = os.path.splitext(out)[0] + '_files.json'
        json.dump(prateci, open(popis, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('prateće datoteke karte:', len(prateci), f'{sum(os.path.getsize(p) for p in prateci.values()) / 1e6:.1f} MB →', popis)
        if samostalno:
            print('Za statički poslužitelj: mapu karta/ iz mape podataka grada kopirajte uz izlaznu datoteku.')
    else:
        print('Karta prostornih planova nije pripremljena (nema mape karta/) — stranica radi bez slojeva planova.')


if __name__ == '__main__':
    main()
