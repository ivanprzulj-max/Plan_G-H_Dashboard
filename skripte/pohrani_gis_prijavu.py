# -*- coding: utf-8 -*-
"""Sprema prijavu za GIS poslužitelj grada u Windows Credential Manager.

Otvara standardni Windows dijalog za korisničko ime i lozinku. Lozinku ne ispisuje i ne sprema nigdje osim u
Credential Manager ovog računala (za trenutačnog korisnika Windowsa). Dashboard je kasnije čita pod imenom koje
zadaje karta_postavke.json (gis.vjerodajnica) u mapi podataka grada. Pokrenite ponovno ako promijenite lozinku.

Upotreba: python skripte/pohrani_gis_prijavu.py --podaci <mapa podataka grada>     (ili varijabla PGH_PODACI)
Skriptu pokreće isključivo korisnik; lozinka se nikad ne upisuje u naredbu, datoteku ni razgovor.
"""
import json
import os
import sys
from urllib.parse import urlparse

import pywintypes
import win32cred

ERROR_CANCELLED = 1223


def main():
    argv = sys.argv[1:]
    podaci = argv[argv.index('--podaci') + 1] if '--podaci' in argv else os.environ.get('PGH_PODACI')
    if not podaci:
        raise SystemExit(__doc__)
    path = os.path.join(os.path.abspath(podaci), 'karta_postavke.json')
    try:
        gis = (json.load(open(path, encoding='utf-8')) or {}).get('gis') or {}
    except (OSError, ValueError) as e:
        raise SystemExit(f'Ne mogu pročitati {path}: {e}. Obrazac: predlozak/karta_postavke.json.')
    target, dom = gis.get('vjerodajnica'), gis.get('domacin')
    if not target or not dom or 'POPUNI' in f'{target}{dom}':
        raise SystemExit(f'{path}: popunite gis.domacin i gis.vjerodajnica.')
    host = urlparse(dom).hostname or dom
    flags = (win32cred.CREDUI_FLAGS_GENERIC_CREDENTIALS | win32cred.CREDUI_FLAGS_ALWAYS_SHOW_UI
             | win32cred.CREDUI_FLAGS_DO_NOT_PERSIST | win32cred.CREDUI_FLAGS_EXCLUDE_CERTIFICATES)
    ui = {'CaptionText': 'GIS — prijava za scenarijski dashboard',
          'MessageText': f'Upišite korisničko ime i lozinku za {host}. Spremaju se samo u Windows Credential Manager ovog računala.'}
    try:
        user, pwd, _ = win32cred.CredUIPromptForCredentials(target, 0, None, None, False, flags, ui)
    except pywintypes.error as e:
        if e.winerror == ERROR_CANCELLED:
            print('Odustali ste — ništa nije spremljeno.')
            return 1
        raise
    if not user or not pwd:
        print('Korisničko ime i lozinka su obavezni — ništa nije spremljeno.')
        return 1
    win32cred.CredWrite({'Type': win32cred.CRED_TYPE_GENERIC, 'TargetName': target, 'UserName': user, 'CredentialBlob': pwd,
                         'Persist': win32cred.CRED_PERSIST_LOCAL_MACHINE, 'Comment': 'GIS prijava — scenarijski dashboard PGH-a'}, 0)
    pwd = None
    print(f'Spremljeno u Windows Credential Manager pod imenom {target} (korisnik: {user[:2]}…).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
