# Signaux utilisés

Colonnes lues par `scripts/analyze.py`, toutes enregistrées une fois par seconde (1 Hz). Les colonnes absentes sont ignorées (la section correspondante du rapport peut alors être vide).

| Fichier | Colonne | Usage |
|---|---|---|
| operation | `esp_vehspd` | vitesse (255 = valeur invalide) |
| operation | `ldcu_currentgearlev` | rapport engagé (4 = Park, 1 = Drive) |
| operation | `ldcu_accpedalsig` | pédale d'accélérateur, 0 à 100 % |
| operation | `ldcu_brkpedalst` | pédale de frein (0/1) |
| operation | `esp_vehlongaccel` | accélération longitudinale (relevée par moments seulement) |
| power_energy | `bms_battvolt`, `bms_battcurr` | puissance batterie = tension × courant (courant positif = décharge) |
| power_energy | `ldcu_chrgpwr` | puissance de recharge |
| power_energy | `ldcu_bms_soc_disp` | niveau de batterie affiché (255 = invalide) |
| power_energy | `bms_batttempmax_gb`, `bms_batttempmin_gb` | températures batterie max / min |
| power_energy | `ldcu_dstbatdisp_dynamic` | autonomie affichée |
| power_energy | `ipur_acttorq`, `ipur_actrotspd` | couple et régime du moteur arrière |
| status | `ldcu_tpmsprfl`, `ldcu_tpmsprfr`, `ldcu_tpmsprrl`, `ldcu_tpmsprrr` | pression des pneus (kPa, affichée en bar) |
| status | `ldcu_driverdoorajarst` | porte conducteur ouverte |

Hypothèses vérifiées sur une G6 Long Range uniquement : un seul moteur arrière renseigné (colonnes avant vides), le champ `ds` est décalé en UTC+8 (le script utilise `timer`, en secondes Unix, et recalcule les jours locaux).
