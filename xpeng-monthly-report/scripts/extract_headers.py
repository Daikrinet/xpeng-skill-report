#!/usr/bin/env python3
"""Extrait UNIQUEMENT les en-têtes de colonnes des fichiers Xpeng (aucune mesure, aucun VIN)
pour les coller dans une issue quand le bilan ne marche pas sur un autre modèle.
Usage: python extract_headers.py <dossier_ou_fichiers...>"""
import csv, glob, os, sys

FAMILIES = ('operation', 'power_energy', 'status')
EXPECTED = {
    'operation': ['esp_vehspd', 'cdcu_totalodometer', 'ldcu_accpedalsig', 'ldcu_brkpedalst', 'ldcu_currentgearlev', 'esp_vehlongaccel'],
    'power_energy': ['ipur_acttorq', 'ipur_actrotspd', 'bms_battvolt', 'bms_battcurr', 'ldcu_chrgpwr', 'ldcu_bms_soc_disp',
                     'bms_batttempmax_gb', 'bms_batttempmin_gb', 'ldcu_dstbatdisp_dynamic'],
    'status': ['ldcu_driverdoorajarst', 'ldcu_tpmsprfl', 'ldcu_tpmsprfr', 'ldcu_tpmsprrl', 'ldcu_tpmsprrr'],
}
BASE = ['timer', 'vin', 'vmodel', 'ds']

def files(args):
    out = []
    for a in args:
        out += sorted(glob.glob(os.path.join(a, '**', '*.csv'), recursive=True)) if os.path.isdir(a) else [a]
    return out

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    cols = {f: [] for f in FAMILIES}; codes = set(); other = []
    for fp in files(sys.argv[1:]):
        fam = next((f for f in FAMILIES if f in os.path.basename(fp)), None)
        with open(fp, encoding='utf-8-sig', newline='') as fh:
            rd = csv.reader(fh); head = next(rd, []); row = next(rd, [])
        if 'vmodel' in head and len(row) == len(head): codes.add(row[head.index('vmodel')])  # code modèle, jamais le VIN
        (cols[fam] if fam else other).append(head)
    print('Copiez ce texte dans une issue. Il ne contient aucune valeur de mesure ni numéro de série.\n')
    print(f"Code modèle (colonne vmodel) : {', '.join(sorted(codes)) or 'inconnu'}\n")
    for fam in FAMILIES:
        heads = cols[fam]
        print(f"### {fam} ({len(heads)} fichier(s))")
        if not heads: print('- AUCUN FICHIER de cette famille\n'); continue
        allc = []; [allc.append(c) for h in heads for c in h if c not in allc]
        same = all(h == heads[0] for h in heads)
        print(f"- {len(allc)} colonnes{'' if same else ' (les fichiers n’ont pas tous les mêmes colonnes)'}")
        print(f"- manquantes pour le bilan : {[c for c in EXPECTED[fam] + BASE if c not in allc] or 'aucune'}")
        print(f"- en plus : {[c for c in allc if c not in EXPECTED[fam] + BASE] or 'aucune'}\n")
    if other: print(f"{len(other)} autre(s) fichier(s) CSV non reconnus (nom sans operation / power_energy / status)")

if __name__ == '__main__': main()
