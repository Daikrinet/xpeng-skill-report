#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pandas", "numpy"]
# ///
"""Analyse mensuelle Xpeng : CSV bruts (1 Hz) -> data.json.
Usage: python analyze.py <dossier_csv> <sortie.json> [--tz Europe/Paris] [--vin VIN] [--prev data_prev.json]"""
import argparse, atexit, glob, json, os, shutil, sys, tempfile, zipfile
import numpy as np, pandas as pd

COLS = {
 'op': ['timer','vin','esp_vehspd','cdcu_totalodometer','ldcu_accpedalsig','ldcu_brkpedalst','ldcu_currentgearlev','esp_vehlongaccel'],
 'pe': ['timer','vin','ipur_acttorq','ipur_actrotspd','bms_battvolt','bms_battcurr','ldcu_chrgpwr','ldcu_bms_soc_disp',
        'bms_batttempmax_gb','bms_batttempmin_gb','ldcu_dstbatdisp_dynamic'],
 'st': ['timer','vin','ldcu_driverdoorajarst','ldcu_tpmsprfl','ldcu_tpmsprfr','ldcu_tpmsprrl','ldcu_tpmsprrr'],
}
SIG = {'op': 'esp_vehspd', 'pe': 'bms_battvolt', 'st': 'ldcu_tpmsprfl'}
r = lambda x, n=1: round(float(x), n)

def unzip_inputs(folder):
    """Accepte un dossier de CSV, un dossier contenant des .zip, ou un .zip : extrait seulement les .csv dans un dossier temporaire."""
    zips = [folder] if os.path.isfile(folder) and folder.lower().endswith('.zip') else \
        sorted(glob.glob(os.path.join(folder, '**', '*.zip'), recursive=True)) if os.path.isdir(folder) else []
    if not zips: return folder
    tmp = tempfile.mkdtemp(prefix='xpeng_csv_'); atexit.register(shutil.rmtree, tmp, True)
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.lower().endswith('.csv') and not os.path.basename(n).startswith('.'):
                    with zf.open(n) as src, open(os.path.join(tmp, os.path.basename(n)), 'wb') as dst:
                        while True:
                            b = src.read(1 << 20)
                            if not b: break
                            dst.write(b)
    print('ZIP décompressé(s) :', len(zips), '->', len(os.listdir(tmp)), 'fichier(s) CSV')
    return tmp

def load(folder, vin=None):
    folder = unzip_inputs(folder)
    files = sorted(glob.glob(os.path.join(folder, '**', '*.csv'), recursive=True))
    parts = {k: [] for k in COLS}
    for f in files:
        head = pd.read_csv(f, encoding='utf-8-sig', nrows=0).columns
        for k, sig in SIG.items():
            if sig in head:
                use = [c for c in COLS[k] if c in head]
                parts[k].append(pd.read_csv(f, encoding='utf-8-sig', usecols=use)); break
    if not all(parts.values()):
        sys.exit('Il manque au moins un des 3 jeux (operation / power_energy / status).')
    out = {}
    for k, lst in parts.items():
        d = pd.concat(lst)
        if vin is None:
            vin = d.vin.value_counts().index[0]
            print('VIN analysé :', vin, '(autres :', [v for v in d.vin.unique() if v != vin], ')')
        d = d[d.vin == vin].drop_duplicates('timer').sort_values('timer').drop(columns='vin').set_index('timer')
        out[k] = d
    m = out['op'].join(out['pe'], how='outer').join(out['st'], how='outer').reset_index()
    return m, vin

def clean(m, tz):
    m['ltime'] = pd.to_datetime(m.timer, unit='s', utc=True).dt.tz_convert(tz)
    g = lambda c: m[c] if c in m else pd.Series(np.nan, index=m.index)
    m['spd'] = g('esp_vehspd').where(g('esp_vehspd') <= 220)
    m['spd0'] = m.spd.fillna(0)
    m['soc'] = g('ldcu_bms_soc_disp').where(g('ldcu_bms_soc_disp') <= 100)
    V = g('bms_battvolt').where(g('bms_battvolt').between(400, 900))
    I = g('bms_battcurr').where(g('bms_battcurr').between(-400, 500))
    m['P'] = V * I / 1000; m['P0'] = m.P.fillna(0)
    m['tmax'] = g('bms_batttempmax_gb').where(g('bms_batttempmax_gb').between(-30, 70))
    m['tmin'] = g('bms_batttempmin_gb').where(g('bms_batttempmin_gb').between(-30, 70))
    m['rng'] = g('ldcu_dstbatdisp_dynamic').where(g('ldcu_dstbatdisp_dynamic') <= 700)
    m['chg'] = g('ldcu_chrgpwr').where(g('ldcu_chrgpwr') <= 200)
    m['gear'] = g('ldcu_currentgearlev')
    for c in ['fl', 'fr', 'rl', 'rr']:
        x = g('ldcu_tpmspr' + c); m['tp_' + c] = x.where(x.between(100, 450))
    return m

def segments(mask, times, gap):
    idx = np.flatnonzero(mask); seg = []
    if not len(idx): return seg
    s = prev = idx[0]
    for i in idx[1:]:
        if times[i] - times[prev] > gap: seg.append((s, prev)); s = i
        prev = i
    seg.append((s, prev)); return seg

def trips(m):
    rows = []
    for a, b in segments((m.gear != 4).values, m.timer.values, 300):
        t = m.iloc[a:b + 1]; dist = t.spd0.sum() / 3600
        if dist < 0.5: continue
        dur = (t.timer.iloc[-1] - t.timer.iloc[0]) / 60
        kwh = t.P0.sum() / 3600
        rows.append(dict(start=t.ltime.iloc[0], t0=t.timer.iloc[0], dist=dist, dur=dur, kwh=kwh, pos=t.P0.clip(lower=0).sum() / 3600,
                         regen=-t.P0.clip(upper=0).sum() / 3600, tb=t.tmax.mean(), whkm=kwh / dist * 100, vavg=dist / (dur / 60) if dur else 0))
    return pd.DataFrame(rows)

def sessions(m):
    rows = []
    for a, b in segments((m.chg > 0).values, m.timer.values, 600):
        t = m.iloc[a:b + 1]; dur = (t.timer.iloc[-1] - t.timer.iloc[0]) / 60
        if dur < 5: continue
        s = t.soc.dropna()
        if s.empty: continue
        rows.append(dict(start=t.ltime.iloc[0], end=t.ltime.iloc[-1], a=a, b=b, dur=dur, soc0=s.iloc[0], soc1=s.iloc[-1],
                         kwh_batt=-t.P0.sum() / 3600, kwh_grid=t.chg.fillna(0).sum() / 3600, pmax=t.chg.max(), pmed=t.chg[t.chg > 0].median()))
    C = pd.DataFrame(rows)
    if len(C): C['dc'] = C.pmax > 20; C['dsoc'] = C.soc1 - C.soc0
    return C

def edges(b):
    b = b.fillna(False).astype(bool)
    return int((b & ~b.shift(1, fill_value=False)).sum())

def extras(m, T, C, D):
    """Bilan énergétique, autonomie, style de conduite, habitudes de recharge, santé batterie, alerte pneus."""
    drv = m.gear != 4; plug = m.chg > 0
    e_drive = m.P0[drv & ~plug].sum() / 3600; e_stby = m.P0[~drv & ~plug].sum() / 3600; e_plug = -m.P0[plug].sum() / 3600
    grid = sum(D['grid_half']) + D['public']['kwh_grid']
    D['bilan'] = {'grid': r(grid), 'drive': r(e_drive), 'stby': r(e_stby), 'losses': r(grid - e_plug),
                  'delta': r(e_plug - e_drive - e_stby), 'grid100': r(grid / D['km'] * 100)}
    rows = []
    for s in (100, 80):
        sh = m.rng[m.soc == s].median()
        if sh == sh and D['cap'] and D['kwh100']: rows.append([s, r(sh, 0), r(D['cap'] * s / 100 / D['kwh100'] * 100, 0)])
    D['range'] = rows
    st = {'acc80': edges(m.ldcu_accpedalsig >= 80), 'brk100': r(edges((m.ldcu_brkpedalst == 1) & (m.spd0 > 1)) / D['km'] * 100, 0)}
    if 'esp_vehlongaccel' in m and m.esp_vehlongaccel.notna().any():
        st['acc_g'] = edges(m.esp_vehlongaccel > 0.3); st['dec_g'] = edges(m.esp_vehlongaccel < -0.3)
    sh_ = T[T.dist < 5]; lg_ = T[T.dist >= 5]
    cc = lambda x: r(x.kwh.sum() / x.dist.sum() * 100) if len(x) and x.dist.sum() > 0 else None
    st.update(short_n=len(sh_), short_share=r(len(sh_) / len(T) * 100, 0), short_km=r(sh_.dist.sum(), 0), short_c=cc(sh_), long_c=cc(lg_))
    D['style'] = st
    if len(C):
        t0s = np.sort(T.t0.values); first = {}; deps = set()
        for x in C.itertuples():
            w = m.iloc[int(x.a):int(x.b) + 1]; i = int(np.searchsorted(t0s, w.timer.iloc[-1]))
            if i >= len(t0s): continue
            deps.add(i); w99 = w[w.soc >= 99]
            if not w99.empty: first[i] = min(first.get(i, 1e18), w99.timer.iloc[0])
        waits = [(t0s[i] - ts) / 3600 for i, ts in first.items() if 0 <= (t0s[i] - ts) / 3600 <= 24]
        D['plein'] = {'n_dep': len(deps), 'n_full': len(waits), 'wait_avg': r(np.mean(waits)) if waits else None, 'wait_max': r(max(waits)) if waits else None}
    dT = (m.tmax - m.tmin).dropna()
    h = {'dt_med': r(dT.median(), 1) if len(dT) else None, 'dt_max': r(dT.quantile(.99), 0) if len(dT) else None, 'cap_sess': []}
    if len(C): h['cap_sess'] = [[x.start.strftime('%d/%m'), r(x.kwh_batt / x.dsoc * 100, 0)] for x in C[(~C.dc) & (C.dsoc >= 20)].itertuples()]
    D['health'] = h
    d = m.set_index('ltime')[['tp_fl', 'tp_fr', 'tp_rl', 'tp_rr']].resample('1D').median().dropna()
    if len(d) >= 5:
        dev = d.sub(d.mean(axis=1), axis=0) / 100; x = np.arange(len(d))
        slopes = {c[3:]: r(np.polyfit(x, dev[c].values, 1)[0] * 30, 3) for c in d}
        last = d.iloc[-1] / 100; gap = last.max() - last.min()
        D['tyre_alert'] = {'gap': r(gap, 2), 'slopes': slopes, 'flag': bool(gap > 0.2 or any(s < -0.05 for s in slopes.values()))}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('folder'); ap.add_argument('out')
    ap.add_argument('--tz', default='Europe/Paris'); ap.add_argument('--vin'); ap.add_argument('--prev'); ap.add_argument('--home-max-kw', type=float, default=7.4)
    ap.add_argument('--last-days', type=int, help='ne garde que les N derniers jours des données (fenêtre glissante)')
    ap.add_argument('--month', help='limite l\'analyse à un mois civil AAAA-MM (heure locale) ; le dossier peut en contenir davantage')
    A = ap.parse_args()
    m, vin = load(A.folder, A.vin); m = clean(m, A.tz)
    if A.last_days:
        m = m[m.ltime > m.ltime.max() - pd.Timedelta(days=A.last_days)].reset_index(drop=True)
    if A.month:
        try: start = pd.Timestamp(A.month + '-01', tz=A.tz)
        except ValueError: sys.exit(f'--month attend AAAA-MM, reçu : {A.month}')
        m = m[(m.ltime >= start) & (m.ltime < start + pd.offsets.MonthBegin(1))].reset_index(drop=True)
        if m.empty: sys.exit(f'Aucune donnée pour {A.month} dans ce dossier.')
    T = trips(m); C = sessions(m); D = {'vin': vin[-6:]}
    D['n_precond'] = 0; D['precond_kwh'] = 0
    if len(C):
        pc = C[C.kwh_batt < 0]; D['n_precond'] = len(pc); D['precond_kwh'] = r(-pc.kwh_batt.sum())
        C = C[C.kwh_batt >= 0].reset_index(drop=True)
        C['pub'] = C.pmax > A.home_max_kw
    if T.empty: sys.exit('Aucun trajet détecté.')
    D['period'] = [m.ltime.iloc[0].strftime('%d/%m/%Y'), m.ltime.iloc[-1].strftime('%d/%m/%Y')]
    if 'cdcu_totalodometer' in m:  # compteur total (km) : valeurs début/fin de période
        od = pd.to_numeric(m.cdcu_totalodometer, errors='coerce'); od = od[od > 0]
        if len(od): D['odo'] = r(od.max(), 0); D['odo_start'] = r(od.min(), 0)
    D['km'] = r(T.dist.sum(), 0); D['trips'] = len(T); D['hours'] = r(T.dur.sum() / 60)
    D['kwh100'] = r(T.kwh.sum() / T.dist.sum() * 100); D['regen_share'] = r(T.regen.sum() / T.pos.sum() * 100, 0)
    D['vavg'] = r(T.dist.sum() / (T.dur.sum() / 60), 0); D['vmax'] = r(m.spd.max(), 0); D['med_trip'] = r(T.dist.median())
    D['long'] = [r(T.dist.max(), 0), T.loc[T.dist.idxmax(), 'start'].strftime('%d/%m')]
    D['pmax'] = r(m.P.max(), 0); D['regmax'] = r(-m.P.min(), 0)
    D['torq'] = r(m.ipur_acttorq.max(), 0) if 'ipur_acttorq' in m else 0
    D['rpm'] = int(m.ipur_actrotspd.where(m.ipur_actrotspd < 20000).max()) if 'ipur_actrotspd' in m else 0
    D['doors'] = int((m.ldcu_driverdoorajarst.diff() == 1).sum()) if 'ldcu_driverdoorajarst' in m else 0
    # jours
    T['d'] = T.start.dt.strftime('%Y-%m-%d')
    dd = T.groupby('d').agg(km=('dist', 'sum'), kwh=('kwh', 'sum'))
    days = pd.date_range(m.ltime.iloc[0].normalize(), m.ltime.iloc[-1].normalize()).strftime('%Y-%m-%d')
    dd = dd.reindex(days); dd['c'] = dd.kwh / dd.km * 100
    D['days'] = len(days); D['active_days'] = int((dd.km > 0).sum())
    D['daily'] = {'d': [x[8:] + '/' + x[5:7] for x in days], 'km': [r(x, 0) if x == x else 0 for x in dd.km], 'c': [r(x) if x == x else None for x in dd.c]}
    # lignes quotidiennes pour l'historique consolidé : [date, km, kWh net, trajets, kWh de veille, partiel]
    gd = T.groupby('d').agg(km=('dist', 'sum'), kwh=('kwh', 'sum'), n=('dist', 'size')).reindex(days)
    act = (m.gear != 4) | (m.chg > 0)   # même définition que la veille globale (stby_kw)
    sb = (m.P0.where(~act, 0) / 3600).groupby(m.ltime.dt.strftime('%Y-%m-%d')).sum().reindex(days)
    first_partial = m.ltime.iloc[0].hour >= 1; last_partial = m.ltime.iloc[-1].hour < 23   # jour tronqué aux bords de l'export
    D['dayrows'] = [[d, r(row.km, 1) if row.km == row.km else 0, r(row.kwh, 2) if row.kwh == row.kwh else 0, int(row.n) if row.n == row.n else 0,
                     r(sb.iloc[i], 2) if sb.iloc[i] == sb.iloc[i] else 0, int((i == 0 and first_partial) or (i == len(days) - 1 and last_partial))]
                    for i, (d, row) in enumerate(gd.iterrows())]
    # vitesses
    mv = m[m.spd0 > 1]; bins = [1, 30, 50, 70, 90, 110, 300]; lab = ['<30', '30-50', '50-70', '70-90', '90-110', '>110']
    g = mv.groupby(pd.cut(mv.spd0, bins, labels=lab, right=False), observed=False).agg(km=('spd0', lambda s: s.sum() / 3600), kwh=('P0', lambda s: s.sum() / 3600))
    g = g.replace(0, np.nan)
    D['bins'] = {'l': [l + ' km/h' for l in lab], 'c': [r(a / b * 100) if b == b and b > 0 else 0 for a, b in zip(g.kwh, g.km)],
                 'share': [r(x / g.km.sum() * 100, 0) if x == x else 0 for x in g.km]}
    tb = T.dropna(subset=['tb'])
    tg = tb.groupby(pd.cut(tb.tb, [-40, 12, 16, 20, 80], labels=['<12 °C', '12-16 °C', '16-20 °C', '>20 °C']), observed=False).agg(km=('dist', 'sum'), kwh=('kwh', 'sum'))
    D['tbins'] = {'l': [str(x) for x in tg.index], 'km': [r(x, 0) for x in tg.km], 'c': [r(a / b * 100) if b > 0 else None for a, b in zip(tg.kwh, tg.km)]}
    # heures
    mv2 = m[m.spd0 > 0]; h = mv2.groupby([mv2.ltime.dt.dayofweek >= 5, mv2.ltime.dt.hour]).spd0.sum() / 3600
    nd = m.ltime.dt.date.groupby(m.ltime.dt.dayofweek >= 5).nunique()
    D['hours_wd'] = [r(h.get((False, i), 0) / max(nd.get(False, 1), 1)) for i in range(24)]
    D['hours_we'] = [r(h.get((True, i), 0) / max(nd.get(True, 1), 1)) for i in range(24)]
    # SOC
    s = m.set_index('ltime')[['soc', 'chg']].resample('3h').agg({'soc': 'last', 'chg': 'max'})
    D['soc'] = {'t': [x.strftime('%d/%m %Hh') for x in s.index], 'v': [None if x != x else int(x) for x in s.soc], 'ch': [1 if x > 0 else 0 for x in s.chg]}
    D['soc_ge99'] = r((m.soc >= 99).mean() * 100); D['soc_ge95'] = r((m.soc >= 95).mean() * 100); D['soc_med'] = r(m.soc.median(), 0)
    # recharges
    D['sess'] = []; D['dc'] = None; D['cap'] = None; D['eff'] = None; D['chg_kwh'] = 0; D['dc_kwh'] = 0; D['n_ac'] = 0; D['n_dc'] = 0; D['ac_pmed'] = 0
    if len(C):
        D['sess'] = [[x.start.strftime('%d/%m'), x.start.strftime('%Hh%M'), int(round(x.dur)), int(x.soc0), int(x.soc1), r(x.kwh_batt), r(x.pmax), 'DC' if x.dc else 'AC', int(x.pub)] for x in C.itertuples()]
        ac = C[(~C.dc) & (C.dsoc >= 20)]
        if len(ac): D['cap'] = r((ac.kwh_batt / ac.dsoc * 100).median(), 0)
        D['eff'] = r(C.kwh_batt.sum() / C.kwh_grid.sum() * 100, 0)
        D['chg_kwh'] = r(C.kwh_batt.sum(), 0); D['dc_kwh'] = r(C[C.dc].kwh_batt.sum(), 0)
        D['n_ac'] = int((~C.dc).sum()); D['n_dc'] = int(C.dc.sum()); D['ac_pmed'] = r(C[~C.dc].pmed.median())
        if C.dc.any():
            x = C[C.dc].sort_values('pmax', ascending=False).iloc[0]; w = m.iloc[int(x.a):int(x.b) + 1]; w = w[w.chg > 0].iloc[::20]
            D['dc'] = {'soc': [r(v, 0) for v in w.soc], 'p': [r(v, 0) for v in w.chg], 't': [r(v, 0) if v == v else None for v in w.tmax],
                       'min': r(x.dur, 0), 's0': int(x.soc0), 's1': int(x.soc1), 'kwh': r(x.kwh_batt, 0), 'pk': r(x.pmax, 0),
                       'date': x.start.strftime('%d/%m'), 'avg': r(x.kwh_grid / (x.dur / 60), 0)}
    D['cap'] = D['cap'] or 0
    act = (m.gear != 4) | (m.chg > 0); D['stby_kw'] = r(m[~act].P0.median(), 2)
    P_ = C[C.pub] if len(C) else C
    pub = np.zeros(len(m), bool)
    for x in P_.itertuples(): pub[int(x.a):int(x.b) + 1] = True
    slot = m.ltime.dt.hour * 2 + (m.ltime.dt.minute >= 30).astype(int)
    gh = m.chg.where(~pub).fillna(0).groupby(slot).sum() / 3600
    D['grid_half'] = [r(gh.get(i, 0), 3) for i in range(48)]
    gdm = (m.chg.where(~pub).fillna(0) / 3600).groupby([m.ltime.dt.strftime('%Y-%m-%d'), slot]).sum().unstack(fill_value=0).reindex(columns=range(48), fill_value=0)
    D['grid_day'] = {d: [r(v, 3) for v in row] for d, row in gdm.iterrows() if row.sum() > 0}
    gp = m.chg.where(pub).fillna(0).groupby(slot).sum() / 3600
    D['grid_half_pub'] = [r(gp.get(i, 0), 3) for i in range(48)]
    D['public'] = {'n': int(len(P_)), 'kwh_grid': r(P_.kwh_grid.sum()) if len(P_) else 0, 'kwh_batt': r(P_.kwh_batt.sum()) if len(P_) else 0,
                   'pmax': r(P_.pmax.max()) if len(P_) else 0, 'home_max_kw': A.home_max_kw}
    # pneus
    tp = m.set_index('ltime')[['tp_fl', 'tp_fr', 'tp_rl', 'tp_rr']].resample('1D').median()
    D['tyre'] = {'d': [x.strftime('%d/%m') for x in tp.index]}
    for c in tp: D['tyre'][c[3:]] = [None if x != x else r(x / 100, 2) for x in tp[c]]
    last = m[['tp_fl', 'tp_fr', 'tp_rl', 'tp_rr']].dropna().iloc[-3600:].median() / 100
    D['tyre_last'] = {c[3:]: r(v, 2) for c, v in last.items()}
    tt = T.sort_values('dist', ascending=False).head(5)
    D['top'] = [[x.start.strftime('%d/%m'), r(x.dist, 0), int(round(x.dur)), r(x.whkm), r(x.vavg, 0)] for x in tt.itertuples()]
    extras(m, T, C, D)
    if A.prev and os.path.exists(A.prev):
        p = json.load(open(A.prev)); D['prev'] = {k: p.get(k) for k in ['kwh100', 'regen_share', 'chg_kwh', 'km', 'trips', 'hours', 'vavg', 'med_trip', 'soc_ge95', 'soc_med', 'cap']}
    json.dump(D, open(A.out, 'w'), separators=(',', ':'), ensure_ascii=False)
    print(f"OK -> {A.out} | {D['km']} km, {D['trips']} trajets, {D['kwh100']} kWh/100 km, {D['n_ac']} AC + {D['n_dc']} DC")

if __name__ == '__main__': main()
