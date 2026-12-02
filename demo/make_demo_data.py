#!/usr/bin/env python3
"""Génère un mois de télémétrie 100 % INVENTÉE (1 Hz) au même format que les exports Xpeng.

Ce n'est pas un enregistrement : c'est une simulation physique simple (traction, aéro, régénération,
batterie 80 kWh, recharges AC/DC, veille, températures, pneus) avec un graine fixe, pour pouvoir
montrer le rapport sans exposer de données réelles. VIN fictif, aucune donnée personnelle.

Usage : python make_demo_data.py <dossier_sortie>
"""
import os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

OUT = sys.argv[1] if len(sys.argv) > 1 else 'demo_csv'
os.makedirs(OUT, exist_ok=True)
TZ = ZoneInfo('Europe/Paris')
R = np.random.default_rng(2026)
CAP = 80.0                      # énergie utile simulée (kWh)
VIN = 'DEMO0000000000001'
MASS, CDA, RHO = 2150.0, 0.68, 1.2
FIRST, NDAYS = datetime(2026, 4, 1, tzinfo=TZ), 30
T_START = int(FIRST.timestamp())
T_END = T_START + NDAYS * 86400
day_mean = 10 + 3 * np.sin(np.arange(NDAYS + 2) / 4.5) + R.normal(0, 1.8, NDAYS + 2)

def amb(t):
    t = np.asarray(t, dtype=float)
    d = ((t - T_START) // 86400).astype(int).clip(0, NDAYS)
    h = ((t - T_START) % 86400) / 3600
    return day_mean[d] + 4.5 * np.sin(2 * np.pi * (h - 9.5) / 24)

def lag(x0, target, tau):
    """Filtre du premier ordre vectorisé."""
    s = pd.Series(np.concatenate([[x0], target]))
    return s.ewm(alpha=1 / tau, adjust=False).mean().values[1:]

# ---------- état global -------------------------------------------------------------------------
class S: t = T_START; E = 0.90 * CAP; tb = 9.0; tt = 9.0; odo = 18420.0
chunks = []

def finalize(n, P, chg, spd, gear, acc, brk, lacc, door, mode, v_ms, F):
    """Assemble les colonnes d'un tronçon de n secondes à partir de la puissance batterie P (kW, + = décharge)."""
    t = S.t + np.arange(n)
    a = amb(t)
    tgt_b = {'park': a, 'drive': a + 8, 'ac': a + 5, 'dc': a + 17}[mode]
    tau_b = {'park': 9000, 'drive': 1800, 'ac': 1200, 'dc': 700}[mode]
    tb = lag(S.tb, tgt_b, tau_b)
    tt = lag(S.tt, a + (10 if mode == 'drive' else 0), 700 if mode == 'drive' else 3500)
    E = np.clip(S.E - np.cumsum(P) / 3600, 0, CAP)
    soc = np.round(100 * E / CAP)
    v0 = 500 + 1.1 * soc
    I = P * 1000 / v0
    V = v0 - 0.045 * I + R.normal(0, 0.4, n)
    spread = {'park': 1.0, 'drive': 2.0, 'ac': 2.5, 'dc': 5.0}[mode]
    odo = S.odo + np.cumsum(v_ms) / 1000
    omega = v_ms / 0.35 * 9.0 * 60 / (2 * np.pi)
    torque = np.where(v_ms > 0.3, F * 0.35 / 9.0, 0)
    base = np.array([255, 255, 265, 265]) * (273.15 + tt)[:, None] / 288.15 + np.array([0, 1.5, 2, 0.5])
    tp = np.round(base + R.normal(0, 0.4, (n, 4)))
    ch = pd.DataFrame({
        'timer': t, 'esp_vehspd': np.round(spd), 'cdcu_totalodometer': np.round(odo, 1), 'ldcu_accpedalsig': np.round(acc),
        'ldcu_brkpedalst': brk.astype(int), 'ldcu_currentgearlev': gear.astype(int), 'esp_vehlongaccel': np.round(lacc, 3),
        'ipur_acttorq': np.round(torque, 1), 'ipur_actrotspd': np.round(omega), 'bms_battvolt': np.round(V, 1),
        'bms_battcurr': np.round(I, 1), 'ldcu_chrgpwr': np.round(chg, 2), 'ldcu_bms_soc_disp': soc.astype(int),
        'bms_batttempmax_gb': np.round(tb + spread / 2).astype(int), 'bms_batttempmin_gb': np.round(tb - spread / 2).astype(int),
        'ldcu_dstbatdisp_dynamic': np.round(soc * 4.5).astype(int), 'ldcu_driverdoorajarst': door.astype(int),
        'ldcu_tpmsprfl': tp[:, 0], 'ldcu_tpmsprfr': tp[:, 1], 'ldcu_tpmsprrl': tp[:, 2], 'ldcu_tpmsprrr': tp[:, 3]})
    chunks.append(ch)
    S.t += n; S.E = E[-1]; S.tb = tb[-1]; S.tt = tt[-1]; S.odo = odo[-1]

# ---------- tronçons ------------------------------------------------------------------------------
def parked(until):
    n = int(until - S.t)
    if n <= 0: return
    P = 0.17 + R.normal(0, 0.02, n)
    for k in R.integers(0, n, max(1, n // 9000)):   # réveils ponctuels (appli, serveur)
        P[k:k + 60] += 0.25
    z = np.zeros(n)
    finalize(n, P, z, z, np.full(n, 4), z, z, np.full(n, np.nan), z, 'park', z, z)

def drive(legs):
    """Un trajet = liste de (km, type). Profil de vitesse seconde par seconde, puis puissance batterie."""
    cfg = {'urban': (42, 5, 1.3), 'road': (75, 4, 1.2), 'ring': (100, 6, 1.0), 'hwy': (126, 3, 0.7)}
    v = 0.0; V_, A_, BK = [], [], []
    seq = []
    for km, kind in legs: seq.append([km * 1000.0, kind])
    for _ in range(15): V_.append(0.0); A_.append(0.0); BK.append(0)   # porte, ceinture, démarrage
    tgt = 0.0; hold = 0; stop_wait = 0; hard = 0; grade_ph = R.uniform(0, 6)
    for i, (dist_left, kind) in enumerate(seq):
        base, sd, amax = cfg[kind]
        last = i == len(seq) - 1; cruising = True
        while dist_left > 0:
            braking_d = v * v / (2 * 1.1)
            if last and dist_left < braking_d + 8:
                tgt = 0.0; hold = 3
            elif hold <= 0:
                if kind == 'urban':
                    if tgt > 0: tgt = 0.0; hold = 1; stop_wait = int(R.integers(8, 35))
                    else: tgt = max(25, R.normal(base, sd)); hold = int(R.integers(40, 120))
                else:
                    dip = R.random() < (0.12 if kind != 'hwy' else 0.05)
                    tgt = base * (0.6 if dip else 1) + R.normal(0, sd); hold = int(R.integers(15, 25) if dip else R.integers(20, 70))
            hold -= 1
            if tgt == 0.0 and v < 0.3:
                v = 0.0; stop_wait -= 1
                if last and dist_left < 12: break
                if stop_wait <= 0 and not (last and dist_left < 8): hold = 0
                a = 0.0
                if stop_wait <= 0 and kind == 'urban' and R.random() < 0.12: hard = 3
            else:
                tv = tgt / 3.6
                if tgt == 0.0: a = -min(1.5, max(0.8, 0.45 * v))
                else: a = float(np.clip((tv - v) / 3.0, -1.6, amax))
                a += R.normal(0, 0.05)
                if hard > 0 and v < 14: a = 3.2; hard -= 1
                v = max(0.0, v + a)
                if v == 0.0: a = 0.0
            dist_left -= v
            V_.append(v); A_.append(a); BK.append(1 if (a < -1.0 or (tgt == 0.0 and 0 < v < 3)) else 0)
            if len(V_) > 20000: break
    for _ in range(20): V_.append(0.0); A_.append(0.0); BK.append(0)
    v = np.array(V_); a = np.array(A_); brk = np.array(BK); n = len(v)
    t = S.t + np.arange(n); T = amb(t)
    grade = 0.008 * np.sin(np.arange(n) / 38 + grade_ph) * (v > 1)
    crr = 0.0095 * (1 + 0.006 * (15 - T))
    F = 0.5 * RHO * CDA * v ** 2 + MASS * 9.81 * (crr + grade) + 1.04 * MASS * a
    Pw = F * v / 1000
    aux = 0.45 + np.maximum(0, 17 - T) * 0.11 + np.maximum(0, T - 22) * 0.1
    P = np.where(Pw >= 0, Pw / 0.89, np.maximum(Pw * 0.78, -55.0)) + aux + R.normal(0, 0.05, n)
    acc = np.clip(np.maximum(F, 0) / 6000 * 100, 0, 100)
    gear = np.ones(n); door = np.zeros(n); door[:8] = 1; door[-8:] = 1
    lacc = a / 9.81 + R.normal(0, 0.004, n)
    finalize(n, P, np.zeros(n), v * 3.6, gear, acc, brk, lacc, door, 'drive', v, F)

def charge(kind, target, plug_delay=150):
    """kind : 'home' (AC 7,2 kW), 'pubac' (AC 11 kW), 'dc' (rapide). Charge jusqu'à target % de SOC affiché."""
    parked(S.t + plug_delay)
    P, C = [], []
    E = S.E
    eff = {'home': 0.90, 'pubac': 0.92, 'dc': 0.97}[kind]
    dc_soc = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]; dc_kw = [120, 150, 150, 138, 118, 96, 74, 55, 38, 20]
    cold = 0.92 if S.tb < 12 else 1.0
    while 100 * E / CAP < target and len(P) < 60000:
        s = 100 * E / CAP
        if kind == 'dc': p = float(np.interp(s, dc_soc, dc_kw)) * cold
        else:
            nominal = 7.2 if kind == 'home' else 11.0
            p = nominal if s < 93 else nominal * max(0.3, 1 - (s - 93) / 10)
        p += R.normal(0, 0.04)
        C.append(p); P.append(-p * eff + 0.0); E += p * eff / 3600
    n = len(P); z = np.zeros(n)
    finalize(n, np.array(P), np.array(C), z, np.full(n, 4), z, z, np.full(n, np.nan), z,
             'dc' if kind == 'dc' else 'ac', z, z)

def at(day, hh, mm=0):
    return int((FIRST + timedelta(days=day, hours=hh, minutes=mm)).timestamp())

def jit(m): return int(R.normal(0, m) * 60)

# ---------- calendrier ---------------------------------------------------------------------------
# (date de départ, action, paramètre)
ev = []
rev = lambda legs: legs[::-1]
OUT_ = [(2.5, 'urban'), (6, 'road'), (9, 'ring'), (2.5, 'urban')]
BACK = [(3, 'urban'), (9, 'ring'), (6, 'road'), (2.5, 'urban')]
remote_days = {}
for d in range(NDAYS):
    date = FIRST + timedelta(days=d); wd = date.weekday()          # 0 = lundi
    nxt_long = (d == 16)                                           # veille du week-end long (16 avril → plein à 100 %)
    if wd < 5 and not (date.month == 4 and date.day == 6):        # lundi de Pâques
        week = d // 7
        remote = (wd == [2, 3, 1, 2, 4][week % 5])                  # un jour de télétravail par semaine
        if remote:
            ev.append((at(d, 10, 0) + jit(15), 'trip', [(5, 'urban'), (3, 'road')]))
            ev.append((at(d, 11, 10) + jit(10), 'trip', [(3, 'road'), (5, 'urban')]))
        else:
            ev.append((at(d, 7, 35) + jit(10), 'trip', OUT_))
            if R.random() < 0.4:
                ev.append((at(d, 12, 15) + jit(8), 'trip', [(3, 'urban'), (1.5, 'road')]))
                ev.append((at(d, 13, 5) + jit(8), 'trip', [(1.5, 'road'), (3, 'urban')]))
            ev.append((at(d, 17, 20) + jit(15), 'trip', BACK))
            if R.random() < 0.35:
                ev.append((at(d, 18, 40) + jit(8), 'trip', [(4, 'urban')]))
                ev.append((at(d, 19, 15) + jit(5), 'trip', [(4, 'urban')]))
    elif wd == 5 and d != 17:                                       # samedi
        ev.append((at(d, 10, 0) + jit(20), 'trip', [(6, 'urban'), (5, 'road')]))
        ev.append((at(d, 12, 0) + jit(20), 'trip', [(5, 'road'), (6, 'urban')]))
        if R.random() < 0.6:
            ev.append((at(d, 15, 30) + jit(20), 'trip', [(4, 'urban'), (8, 'road')]))
            ev.append((at(d, 18, 0) + jit(20), 'trip', [(8, 'road'), (4, 'urban')]))
    elif wd == 6 and d != 18 and R.random() < 0.5:                 # dimanche : balade
        ev.append((at(d, 11, 0) + jit(20), 'trip', [(3, 'urban'), (20, 'road'), (5, 'ring')]))
        ev.append((at(d, 15, 0) + jit(20), 'trip', [(5, 'ring'), (20, 'road'), (3, 'urban')]))
    elif d == 5 or d == 6:
        pass
    # recharge du soir à la maison (décision prise au moment de l'événement)
    ev.append((at(d, 20, 15) if R.random() < 0.3 else at(d, 22, 0) + int(R.integers(0, 1500)), 'eod',
               100 if nxt_long else 80))
# week-end long : samedi 18 avril (d = 17) et dimanche 19 (d = 18)
ev = [e for e in ev if not (at(17, 0) <= e[0] < at(19, 0) and e[1] in ('trip',))]
ev = [e for e in ev if not (at(17, 0) <= e[0] < at(19, 0) and e[1] == 'eod')]
ev += [(at(17, 8, 50), 'trip+dc', ([(8, 'urban'), (12, 'ring'), (170, 'hwy')], 80)),
       (None, 'trip', [(135, 'hwy'), (5, 'urban')]),
       (at(17, 16, 0), 'trip', [(6, 'urban'), (4, 'road')]),
       (at(17, 17, 40), 'trip', [(4, 'road'), (6, 'urban')]),
       (at(17, 19, 45), 'pubac', 90),
       (at(18, 10, 30), 'trip+dc', ([(5, 'urban'), (10, 'ring'), (185, 'hwy')], 75)),
       (None, 'trip', [(125, 'hwy'), (12, 'ring'), (6, 'urban')]),
       (at(18, 22, 0) + 600, 'eod', 80)]

# ---------- simulation ---------------------------------------------------------------------------
fixed = sorted([e for e in ev if e[0] is not None], key=lambda e: e[0])
follow = {}   # événement « suite » (sans heure) : il suit immédiatement l'événement précédent de la liste d'origine
order = [e for e in ev]
i_follow = {id(e): True for e in order if e[0] is None}
queue = []
for e in sorted([e for e in order if e[0] is not None], key=lambda e: e[0]):
    queue.append(e)
    idx = order.index(e)
    j = idx + 1
    while j < len(order) and order[j][0] is None:
        queue.append(order[j]); j += 1

for e in queue:
    when, kind, arg = e
    if when is not None: parked(when)
    if kind == 'trip': drive(arg)
    elif kind == 'trip+dc':
        drive(arg[0]); charge('dc', arg[1], 180)
    elif kind == 'pubac': charge('pubac', arg, 240)
    elif kind == 'eod':
        soc = 100 * S.E / CAP
        if arg == 100 or soc < R.uniform(62, 72): charge('home', arg, 120)
parked(T_END)

# ---------- écriture ---------------------------------------------------------------------------
df = pd.concat(chunks, ignore_index=True)
df = df[df.timer < T_END]
df.insert(1, 'vin', VIN)
fam = {
    'dwd_opp_gdpr_veh_driving_operation': ['timer', 'vin', 'esp_vehspd', 'cdcu_totalodometer', 'ldcu_accpedalsig', 'ldcu_brkpedalst',
                                           'ldcu_currentgearlev', 'esp_vehlongaccel'],
    'dwd_opp_gdpr_veh_driving_power_energy': ['timer', 'vin', 'ipur_acttorq', 'ipur_actrotspd', 'bms_battvolt', 'bms_battcurr',
                                              'ldcu_chrgpwr', 'ldcu_bms_soc_disp', 'bms_batttempmax_gb', 'bms_batttempmin_gb',
                                              'ldcu_dstbatdisp_dynamic'],
    'dwd_opp_gdpr_veh_driving_status': ['timer', 'vin', 'ldcu_driverdoorajarst', 'ldcu_tpmsprfl', 'ldcu_tpmsprfr',
                                        'ldcu_tpmsprrl', 'ldcu_tpmsprrr'],
}
for name, cols in fam.items():
    df[cols].to_csv(os.path.join(OUT, name + '_demo.csv'), index=False)
print('lignes', len(df), '| km', round(df.cdcu_totalodometer.iloc[-1] - df.cdcu_totalodometer.iloc[0], 1),
      '| SOC fin', int(df.ldcu_bms_soc_disp.iloc[-1]))
