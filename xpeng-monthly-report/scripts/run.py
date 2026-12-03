#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pandas", "numpy"]
# ///
"""Tout-en-un : CSV du mois -> data_<AAAA-MM-JJ>.json + xpeng_<AAAA-MM-JJ>.html (date de fin de période) + résumé court sur stdout.
Usage: python run.py <dossier_csv> <dossier_sortie> [--prev data_mois_prec.json] [--price 0.25 | --hc 0.20 --hp 0.27 --hc-hours 22:30-06:30] [--last-days 30 | --month AAAA-MM] [--from-json data.json] [--tz Europe/Paris] [--vin VIN]"""
import argparse, json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(); ap.add_argument('folder'); ap.add_argument('out')
ap.add_argument('--prev'); ap.add_argument('--hist'); ap.add_argument('--month'); ap.add_argument('--last-days', type=int); ap.add_argument('--home-max-kw', type=float, default=7.4); ap.add_argument('--public-price', type=float); ap.add_argument('--public-eur', type=float); ap.add_argument('--from-json'); ap.add_argument('--chem', choices=['NMC', 'LFP'], help='chimie de la batterie si connue'); ap.add_argument('--price', type=float); ap.add_argument('--hc', type=float); ap.add_argument('--hp', type=float); ap.add_argument('--hc-hours'); ap.add_argument('--tz', default='Europe/Paris'); ap.add_argument('--vin')
A = ap.parse_args(); os.makedirs(A.out, exist_ok=True)
tmp = os.path.join(A.out, '_tmp.json')
if A.from_json:
    D = json.load(open(A.from_json))
else:
    cmd = [sys.executable, '-I', os.path.join(here, 'analyze.py'), A.folder, tmp, '--tz', A.tz, '--home-max-kw', str(A.home_max_kw)]
    if A.vin: cmd += ['--vin', A.vin]
    if A.prev: cmd += ['--prev', A.prev]
    if A.month: cmd += ['--month', A.month]
    if A.last_days: cmd += ['--last-days', str(A.last_days)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit((r.stdout + r.stderr)[-1500:])
    D = json.load(open(tmp))
g = D.get('grid_half'); pub = D.get('public') or {}
home_ok = A.price is not None or (A.hc is not None and A.hp is not None and A.hc_hours)
if home_ok: D.pop('cost', None)
if g and home_ok:
    tot = sum(g); hcs = None; slots = None
    if A.price is not None: eur = tot * A.price
    else:
        s, e = [x.split(':') for x in A.hc_hours.replace('h', ':').split('-')]
        s = int(s[0]) * 2 + int(s[1] or 0) // 30; e = int(e[0]) * 2 + (int(e[1] or 0) + 29) // 30  # grille 30 min : début arrondi vers le bas, fin vers le haut
        inhc = lambda i: (s <= i < e) if s < e else (i >= s or i < e)
        hc = sum(g[i] for i in range(48) if inhc(i)); hcs = hc / tot * 100 if tot else 0; slots = [1 if inhc(i) else 0 for i in range(48)]
        eur = hc * A.hc + (tot - hc) * A.hp
    pk = pub.get('kwh_grid', 0); pe = None
    if pub.get('n', 0) > 0:
        pe = A.public_eur if A.public_eur is not None else (pk * A.public_price if A.public_price is not None else None)
    total = eur + (pe or 0)
    kmh = D['km'] * tot / (tot + pk) if (tot + pk) > 0 else D['km']   # km estimés faits avec l'énergie du domicile (au prorata des kWh)
    D['cost'] = {'eur': round(total, 1), 'home_eur': round(eur, 1), 'pub_eur': None if pe is None else round(pe, 1), 'kwh': round(tot + pk),
                 'home_kwh': round(tot), 'pub_kwh': round(pk), 'per100': round(eur / kmh * 100, 2), 'total100': None if pe is None else round(total / D['km'] * 100, 2), 'km_home': round(kmh), 'avg': round(eur / tot, 4) if tot else None,
                 'pub_avg': round(pe / pk, 4) if pe is not None and pk else None, 'pub_missing': bool(pub.get('n', 0) > 0 and pe is None),
                 'hc_share': None if hcs is None else round(hcs, 0), 'hc_slots': slots}
dd, mm, yy = D['period'][1].split('/'); lab = f'{yy}-{mm}-{dd}'
import datetime, glob
end = datetime.date(int(yy), int(mm), int(dd))
hist = []
if A.hist:
    cand = []
    for fp in glob.glob(os.path.join(A.hist, '**', 'data_*.json'), recursive=True):
        try: H = json.load(open(fp))
        except Exception: continue
        if not isinstance(H, dict) or 'period' not in H: continue
        d_, m_, y_ = H['period'][1].split('/'); e = datetime.date(int(y_), int(m_), int(d_))
        if (end - e).days >= 25: cand.append((e, H))  # fenêtre précédente : pas de chevauchement notable
    kept = []
    for e, H in sorted(cand, key=lambda x: x[0], reverse=True):  # une fenêtre par tranche de ~25 jours
        if not kept or (kept[-1][0] - e).days >= 25: kept.append((e, H))
    hist = [(e.isoformat(), H) for e, H in sorted(kept, key=lambda x: x[0])]
if A.chem: D['chem'] = A.chem
D['hist'] = [dict(l=l, km=H.get('km'), c=H.get('kwh100'), cap=H.get('cap'), stby=H.get('stby_kw'), cost100=(H.get('cost') or {}).get('per100'), avg=(H.get('cost') or {}).get('avg')) for l, H in hist]
if hist and not D.get('prev'):
    H = hist[-1][1]; D['prev'] = {k: H.get(k) for k in ['kwh100', 'regen_share', 'chg_kwh', 'km', 'trips', 'hours', 'vavg', 'med_trip', 'soc_ge95', 'soc_med', 'cap']}
# coût domicile par jour : énergie tirée à la prise (par demi-heure) x tarif ; ligne = [date, km, kWh net, trajets, kWh prise, € domicile, kWh veille, partiel]
price48 = None
if A.price is not None: price48 = [A.price] * 48
elif A.hc is not None and A.hp is not None and (D.get('cost') or {}).get('hc_slots'): price48 = [A.hc if (D['cost']['hc_slots'][i]) else A.hp for i in range(48)]
gday = D.get('grid_day') or {}
if D.get('dayrows') and len(D['dayrows'][0]) == 6:
    rows8 = []
    for d, km, kwh, n, sb, p in D['dayrows']:
        v = gday.get(d, [0] * 48); gk = round(sum(v), 2)
        rows8.append([d, km, kwh, n, gk, None if price48 is None else round(sum(a * b for a, b in zip(v, price48)), 3), sb, p])
    D['dayrows'] = rows8

def consolidate(D, hist_dir):
    """Ajoute les jours de cette analyse à <hist>/jours.json (dédoublonné par date) et en tire l'évolution par semaine et par mois.
    Seuls les jours complets comptent ; un jour partiel ne remplace jamais un jour complet."""
    rows = D.get('dayrows') or []
    if not hist_dir: return None
    os.makedirs(hist_dir, exist_ok=True); fp = os.path.join(hist_dir, 'jours.json')
    try: store = json.load(open(fp))
    except Exception: store = {}
    for row in rows:
        old = store.get(row[0])
        if old and old[7] == 0 and row[7] == 1: continue   # un jour partiel ne remplace pas un jour complet
        store[row[0]] = row
    json.dump(dict(sorted(store.items())), open(fp, 'w'), separators=(',', ':'))
    full = [v for v in store.values() if len(v) == 8 and v[7] == 0]
    if len(full) < 21: return None
    def agg(key):
        g = {}
        for d, km, kwh, n, gk, eur, sb, p in full:
            a = g.setdefault(key(d), dict(km=0, kwh=0, days=0, gk=0, eur=0, ed=0, sb=0))
            a['km'] += km; a['kwh'] += kwh; a['days'] += 1; a['sb'] += sb
            if eur is not None: a['eur'] += eur; a['gk'] += gk; a['ed'] += 1
        return g
    def out(g, min_days):
        res = []
        for k, a in sorted(g.items()):
            if a['days'] < min_days: continue
            eur = round(a['eur'], 1) if a['ed'] == a['days'] else None   # coût seulement si le tarif est connu pour tous les jours
            res.append(dict(l=k, km=round(a['km']), days=a['days'], c=round(a['kwh'] / a['km'] * 100, 1) if a['km'] >= 30 else None,
                            eur=eur, p100=round(eur / a['km'] * 100, 2) if eur is not None and a['km'] >= 30 else None,
                            avg=round(a['eur'] / a['gk'] * 100, 1) if eur is not None and a['gk'] > 0 else None, stby=round(a['sb'] / a['days'], 1)))
        return res
    monday = lambda d: (datetime.date.fromisoformat(d) - datetime.timedelta(days=datetime.date.fromisoformat(d).weekday())).isoformat()
    return dict(weeks=out(agg(monday), 5), months=out(agg(lambda d: d[:7]), 7), days=len(full))
D['evo'] = consolidate(D, A.hist)
dj = os.path.join(A.out, f'data_{lab}.json'); json.dump(D, open(dj, 'w'), separators=(',', ':'), ensure_ascii=False)
if os.path.exists(tmp): os.remove(tmp)
hp = os.path.join(A.out, f'xpeng_{lab}.html')
tpl = open(os.path.join(here, '..', 'assets', 'template.html'), encoding='utf-8').read()
open(hp, 'w', encoding='utf-8').write(tpl.replace('/*DATA*/', open(dj, encoding='utf-8').read()))
P = D.get('prev') or {}
def v(k, u=''):
    s = f"{D[k]}{u}"; p = P.get(k)
    return s + (f" (préc. {p}{u})" if p is not None else '')
print(f"FICHIERS {hp} | {dj}")
print(f"PERIODE {D['period'][0]}-{D['period'][1]} ({D['days']} j, {D['active_days']} actifs) VIN …{D['vin']}")
print(f"ROUTE km {v('km')} | trajets {v('trips')} | h {v('hours')} | vmoy {v('vavg')} | vmax {D['vmax']} | médian {v('med_trip')} km | plus long {D['long'][0]} km le {D['long'][1]}")
print(f"CONSO kWh/100 {v('kwh100')} | récup {v('regen_share','%')}")
print("VITESSE kWh/100 (part km): " + ' ; '.join(f"{l} {c} ({s:.0f}%)" for l, c, s in zip(D['bins']['l'], D['bins']['c'], D['bins']['share'])))
tb = D.get('tbins')
if tb: print("TEMP batterie kWh/100 (km): " + ' ; '.join(f"{l} {c} ({k:.0f})" for l, c, k in zip(tb['l'], tb['c'], tb['km'])))
print(f"RECHARGE AC {D['n_ac']} + DC {D['n_dc']} | kWh {v('chg_kwh')} | rendement {D['eff']}% | capacité utile ≈ {v('cap')} kWh | pic AC {D['ac_pmed']} kW | préchauffage branché {D['n_precond']}x ({D['precond_kwh']} kWh)")
if D['dc']: print(f"DC {D['dc']['date']}: {D['dc']['s0']}→{D['dc']['s1']}% en {D['dc']['min']} min, pic {D['dc']['pk']} kW")
print(f"BATTERIE soc médian {v('soc_med','%')} | ≥95% {v('soc_ge95','%')} du temps | ≥99% {D['soc_ge99']}% | veille {D['stby_kw']} kW ({D['stby_kw']*24:.1f} kWh/j)")
C = D.get('cost'); Pu = D.get('public') or {}
if C:
    print(f"COUT domicile {C['home_eur']} € = {C['per100']} €/100 km (estimé sur ~{C['km_home']} km faits avec l'énergie du domicile) pour {C['home_kwh']} kWh, prix moyen {C['avg']*100:.1f} c€/kWh" + (f", {C['hc_share']:.0f}% en heures creuses" if C['hc_share'] is not None else "")
          + (f" | publique {C['pub_eur']} € pour {C['pub_kwh']} kWh (total {C['eur']} € = {C['total100']} €/100 km)" if C['pub_eur'] is not None else (f" | publique {C['pub_kwh']} kWh, prix non renseigné : non compté (optionnel)" if C['pub_missing'] else "")))
if Pu.get('n'): print(f"PUBLIQUE {Pu['n']} recharge(s) au-dessus de {Pu['home_max_kw']} kW : {Pu['kwh_grid']} kWh, pic {Pu['pmax']} kW")
print(f"PNEUS bar {D['tyre_last']} | records {D['pmax']} kW, récup {D['regmax']} kW, {D['torq']} Nm")
B = D.get('bilan')
if B: print(f"BILAN prise {B['grid']} kWh ({B['grid100']}/100 km) = roulage {B['drive']} + veille {B['stby']} + pertes {B['losses']} + variation batterie {B['delta']}")
if D.get('range'): print("AUTONOMIE (niveau: affichée/réelle km) " + ' ; '.join(f"{a}%: {b}/{c}" for a, b, c in D['range']))
S = D.get('style')
if S: print(f"STYLE pédale>=80%: {S['acc80']} | accél>0,3g: {S.get('acc_g')} | décél>0,3g: {S.get('dec_g')} | freins pédale/100km: {S['brk100']} | trajets<5km: {S['short_n']} ({S['short_share']}%, {S['short_c']} vs {S['long_c']} kWh/100)")
Pl = D.get('plein')
if Pl: print(f"PLEIN départs précédés de 99%+: {Pl['n_full']}/{Pl['n_dep']} | attente moy {Pl['wait_avg']} h, max {Pl['wait_max']} h")
Hh = D.get('health')
if Hh: print(f"SANTE écart cellules médian {Hh['dt_med']} °C, max {Hh['dt_max']} °C | capacité par recharge {[c for _, c in Hh['cap_sess']]}")
TA = D.get('tyre_alert')
if TA: print(f"PNEUS alerte {'OUI' if TA['flag'] else 'non'} | écart max {TA['gap']} bar | pente vs autres roues (bar/mois) {TA['slopes']}")
print('CHIMIE', D.get('chem') or 'inconnue (conseils sur le 100 % conditionnels)')
if D['hist']: print(f"HISTORIQUE {len(D['hist'])} fenêtres précédentes : " + ' ; '.join(f"{x['l']} {x['km']} km {x['c']} kWh/100" for x in D['hist']))
