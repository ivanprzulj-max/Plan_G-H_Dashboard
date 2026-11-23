# -*- coding: utf-8 -*-
"""Stvara MasterSheet_Demo.xlsx — malu Master tablicu IZMIŠLJENOG grada za isprobavanje alata od početka do kraja.

Sve brojke su izmišljene (okrugle, pregledne) i ne opisuju nijedan stvarni grad. Radna knjiga ima tri lista s
podacima (Pretpostavke_demo, Mjere_demo, Scenarij_demo) i prazan list evidencije izmjena (LOG_IZMJENA). Motor
(listove DB_*) u nju zatim gradi skripte/build_engine.py prema demo/definicija_grada.py.

Pokretanje: python demo/izradi_demo_master.py <izlazna mapa izvan OneDrivea>
  → <mapa>/MasterSheet_Demo.xlsx i <mapa>/podaci/ (kopija demo/podaci: shematska karta izmišljenog grada)
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UPOZORENJE = 'IZMIŠLJENI PODACI — primjer za isprobavanje alata; ne opisuju nijedan stvarni grad.'

PRETPOSTAVKE = [   # redak, naziv, vrijednost, jedinica
    (5, 'Bazna potreba za grijanjem', 180, 'GWh'), (6, 'Potencijal uštede pri obnovi 100 % fonda', 90, 'GWh'),
    (7, 'Bazna isporuka centraliziranog sustava', 30, 'GWh'), (8, 'Gubici toplinske mreže (udio)', 0.12, '–'),
    (9, 'Diskontna stopa', 0.04, '–'), (10, 'CAPEX obnove pri referentnom udjelu fonda', 400, 'mil. EUR'),
    (11, 'Referentni udio obnovljenog fonda', 80, '%'), (12, 'Udio javnih zgrada u CAPEX-u obnove', 0.10, '–'),
    (13, 'Trošak plina po MWh topline', 60, '€/MWh'), (14, 'Rezervni (vršni) kotlovi', 25, 'MW'),
    (15, 'Trošak zadržane rezervne snage', 5, '€/kW·god'), (16, 'Širenje mreže do referentne isporuke — CAPEX', 12, 'mil. EUR'),
    (17, 'Jedinični trošak mreže iznad referentne isporuke', 0.6, 'mil. EUR/GWh'), (18, 'Vršno opterećenje po GWh proizvodnje', 0.4, 'MW/GWh'),
    (19, 'Specifični prinos fotonapona', 1.15, 'GWh/MWp'), (20, 'Biomasa — donja granica', 20, 'GWh'), (21, 'Biomasa — srednja granica', 30, 'GWh'),
    (22, 'Biomasa — gornja granica', 45, 'GWh'), (23, 'Godina od koje vrijedi ugovor o otpadnoj toplini', 2032, 'god'),
    (24, 'Snaga spremnika pri punom kapacitetu', 10, 'MW'), (25, 'Rashladna snaga pri punom opsegu', 20, 'MWc'),
]
MJERE_HEAD = ['Oznaka', 'Naziv', 'LCOH (€/MWh)', 'Potencijal', 'Jedinica', 'Od godine', 'Strop faze I', 'Faza II od', 'CAPEX fiksni (mil. EUR)',
              'CAPEX var. pri punom potencijalu (mil. EUR)', 'CAPEX (€/kW)', 'OPEX (€/kW·god)', 'SRMC (€/MWh)', 'Vijek (god)', 'Sati (h/god)',
              'Zimski faktor', 'SPF / SEER']
N = None
MJERE = [   # B..R
    ('C1', 'Dizalica topline na otpadnu vodu', 62, 35, 'GWh', 2030, N, N, 2, 10, N, 12, 28, 20, 5000, 1, 3.4),
    ('C2', 'Kotao na biomasu', 74, 30, 'GWh', 2028, 15, 2034, N, 9, N, 15, 38, 20, 4500, 1, N),
    ('C3', 'Otpadna toplina industrije', 45, 8, 'GWh', N, N, N, N, 3, N, 8, 10, 20, 6000, 0.5, N),
    ('S1', 'Spremnik topline', N, 100, 'MWh', 2029, N, N, N, 3, N, N, N, 30, N, N, N),
    ('D1', 'Dizalice topline zrak–voda', 88, 80, 'GWh', 2027, N, N, N, N, 900, N, N, 18, 1800, N, 3.0),
    ('D2', 'Kotlovi na pelete', 97, 40, 'GWh', 2027, N, N, N, N, 500, N, N, 20, 1800, N, N),
    ('H1', 'Učinkoviti rashladni uređaji', N, 14, 'GWh hl.', 2027, N, N, N, N, 400, 6, N, 15, N, N, 4.5),
    ('P1', 'Fotonapon na zgradama', N, 20, 'MWp', 2027, N, N, N, N, 900, N, N, 25, N, N, N),
    ('E1', 'Izravno električno grijanje (preostalo)', N, N, 'GWh', N, N, N, N, N, N, N, N, N, N, N, N),
]
GODINE = [2028, 2030, 2035, 2040, 2045, 2050]
NIZOVI = [   # redak, naziv, vrijednosti po kontrolnim godinama, bazna (2024.)
    (6, 'Potreba za hlađenjem (GWh)', [9, 10, 12, 14, 16, 18], 8),
    (7, 'Isporuka centraliziranog sustava — referentna putanja (GWh)', [30, 33, 42, 48, 52, 55], 30),
    (8, 'Izravno električno grijanje (GWh)', [12, 11, 10, 8, 7, 6], 12),
]


def main():
    import win32com.client as w32
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    out_dir = os.path.abspath(sys.argv[1])
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'MasterSheet_Demo.xlsx')
    if os.path.exists(path):
        raise SystemExit(f'{path} već postoji — obrišite je ili odaberite drugu mapu.')
    xl = w32.DispatchEx('Excel.Application'); xl.Visible = False; xl.DisplayAlerts = False
    wb = None
    try:
        wb = xl.Workbooks.Add()
        while wb.Worksheets.Count > 1:
            wb.Worksheets(wb.Worksheets.Count).Delete()
        ws = wb.Worksheets(1); ws.Name = 'Pretpostavke_demo'
        ws.Range('A1').Value = 'Pretpostavke — Demograd'; ws.Range('A2').Value = UPOZORENJE
        ws.Range('B4:D4').Value = (('Parametar', 'Vrijednost', 'Jedinica'),)
        for r, naziv, v, jed in PRETPOSTAVKE:
            ws.Range(f'B{r}:D{r}').Value = ((naziv, v, jed),)
        ws.Columns('B').ColumnWidth = 52

        ws2 = wb.Worksheets.Add(None, wb.Worksheets(wb.Worksheets.Count)); ws2.Name = 'Mjere_demo'
        ws2.Range('A1').Value = 'Mjere — Demograd'; ws2.Range('A2').Value = UPOZORENJE
        ws2.Range('B4:R4').Value = (tuple(MJERE_HEAD),)
        for i, row in enumerate(MJERE):
            ws2.Range(f'B{5 + i}:R{5 + i}').Value = (row,)
        ws2.Range('E13').Formula = '=Scenarij_demo!H8'      # preostalo izravno električno grijanje u zadnjoj godini
        ws2.Columns('C').ColumnWidth = 38

        ws3 = wb.Worksheets.Add(None, wb.Worksheets(wb.Worksheets.Count)); ws3.Name = 'Scenarij_demo'
        ws3.Range('A1').Value = 'Putanje po kontrolnim godinama i ciljni scenarij — Demograd'; ws3.Range('A2').Value = UPOZORENJE
        ws3.Range('B4').Value = 'Putanje'; ws3.Range('J4').Value = 'Bazna godina 2024.'
        ws3.Range('B5').Value = 'Godina'; ws3.Range('C5:H5').Value = (tuple(GODINE),); ws3.Range('J5').Value = 2024
        for r, naziv, vals, bazna in NIZOVI:
            ws3.Range(f'B{r}').Value = naziv; ws3.Range(f'C{r}:H{r}').Value = (tuple(vals),); ws3.Range(f'J{r}').Value = bazna
        ws3.Range('B10').Value = 'Ciljni scenarij'
        ws3.Range('B11').Value = 'Stopa energetske obnove (%/god)'; ws3.Range('C11').Value = 2.0
        ws3.Range('B12').Value = 'Udio obnovljenog fonda (%)'; ws3.Range('C12:H12').Formula = '=MIN(100,$C$11*(C5-2025))'
        ws3.Range('B13').Value = 'Potreba za grijanjem (GWh)'
        ws3.Range('C13:H13').Formula = '=Pretpostavke_demo!$C$5-Pretpostavke_demo!$C$6*C12/100'
        ws3.Columns('B').ColumnWidth = 58

        ws4 = wb.Worksheets.Add(None, wb.Worksheets(wb.Worksheets.Count)); ws4.Name = 'LOG_IZMJENA'
        ws4.Range('A1:I1').Value = (('Datum', 'Tko', 'List', 'Ćelija / raspon', 'Stara vrijednost', 'Nova vrijednost', 'Izvor', 'Odobrio', 'Napomena'),)
        for w in (ws, ws2, ws3, ws4):
            w.Range('A1').Font.Bold = True; w.Range('A2').Font.Color = 0x2424D0
            w.Rows(4 if w.Name != 'LOG_IZMJENA' else 1).Font.Bold = True
        wb.SaveAs(path, 51)   # xlsx
        print('stvoreno:', path)
    finally:
        if wb is not None:
            wb.Close(False)
        xl.Quit()
    src = os.path.join(HERE, 'podaci')
    if os.path.isdir(src):
        dst = os.path.join(out_dir, 'podaci')
        shutil.copytree(src, dst, dirs_exist_ok=True)
        print('kopirano:', dst, '(shematska karta izmišljenog grada)')
    print('Dalje: skripte/build_engine.py <ta datoteka> --definicija demo/definicija_grada.py  (vidi demo/README.md)')


if __name__ == '__main__':
    main()
