---
name: xpeng-monthly-report
description: Produit le bilan mensuel d'une Xpeng (rapport HTML et résumé) à partir de l'export de télémétrie Data Act (CSV à 1 Hz, ZIP « DA2026… ») - km, consommation, coût de recharge à domicile, recharges, santé de la batterie, pneus, historique. Testé uniquement sur la G6 Long Range 2026. À utiliser quand l'utilisateur fournit ou pointe les fichiers de données de sa Xpeng, demande comment les obtenir, ou parle de bilan mensuel, de consommation ou de recharge de sa voiture, même sans dire « skill ».
---

# Bilan mensuel Xpeng

`scripts/run.py` fait tout le calcul : exécute-le, sans lire les scripts, le modèle de page ni le JSON (sa sortie suffit).

**Compatibilité** : testé uniquement sur une Xpeng G6 Long Range 2026. Pour un autre modèle, préviens que le rapport n'est pas garanti et que des colonnes peuvent différer. En cas d'erreur ou de section vide, ne devine pas : lance `scripts/extract_headers.py <dossier>` (il n'affiche que des noms de colonnes, jamais de valeurs ni de VIN) et invite l'utilisateur à en coller le résultat dans une issue du dépôt.

## Environnement

| | Claude Code (poste de l'utilisateur) | Claude Desktop / claude.ai (sandbox) |
|---|---|---|
| `<SKILL_DIR>` | `~/.claude/skills/xpeng-monthly-report/` | `/mnt/skills/user/xpeng-monthly-report/` |
| Fichiers fournis | sur le disque, chemin donné par l'utilisateur | `/mnt/user-data/uploads/` |
| `<SORTIE>` | dossier choisi avec l'utilisateur (défaut : dossier courant) | `/mnt/user-data/outputs/` |

Lance les scripts avec `uv run` s'il est installé (pandas et numpy sont déclarés dans les scripts) ; sinon `python3`. Sur Desktop avec un ordinateur lié, lis `references/desktop.md` pour transférer les fichiers.

L'utilisateur n'est pas supposé technique : phrases simples, une question à la fois, « fichiers de données » plutôt que CSV ou JSON. S'il n'a pas encore ses données ou ne sait pas où elles sont, lis `references/accompagnement.md`.

## Étapes

Copie cette liste et coche-la au fil du travail :

```
- [ ] 1. Fichiers du mois (3 familles présentes)
- [ ] 2. Tarif et chimie de la batterie
- [ ] 3. Historique (optionnel)
- [ ] 4. Lancer run.py et vérifier le résumé
- [ ] 5. Livrer les 2 fichiers
- [ ] 6. Interpréter et répondre
```

### 1. Fichiers du mois

Il faut les 3 familles `operation`, `power_energy` et `status` (les `_part1`, `_part2` sont fusionnés automatiquement). Donne au script le dossier de CSV, un dossier contenant des `.zip` (plusieurs exports qui se chevauchent sont fusionnés et dédoublonnés) ou un `.zip` : il extrait lui-même les CSV, ne décompresse pas à la main. Si plusieurs mois sont mélangés, ne passe qu'un sous-dossier du mois. S'il manque une famille, dis laquelle.

**Fenêtre d'analyse.** Par défaut, le rapport couvre tout ce que contient le dossier ; les exports qui se chevauchent sont fusionnés. Pour un suivi régulier, préfère une **fenêtre glissante** : `--last-days 30` ne garde que les 30 derniers jours de données, ce qui exploite toute la période disponible et rend deux rapports successifs comparables. `--month AAAA-MM` limite au contraire l'analyse à un mois civil (heure locale), utile pour constituer un historique mensuel.

### 2. Tarif et chimie de la batterie

Si tu disposes d'une mémoire persistante, cherche-y d'abord le tarif et la chimie : réutilise-les sans les redemander. Sinon, demande (en expliquant que c'est sur la facture ou dans l'espace client, lignes « kWh heures creuses » et « kWh heures pleines », prix TTC) :

- la **plage d'heures creuses** (ex. 22h30-06h30), le **prix du kWh en heures creuses** et en **heures pleines** (`--hc --hp --hc-hours`) ;
- ou un **prix unique** s'il n'a pas d'heures creuses (`--price`).

**Chimie (facultatif)** : ne pose jamais de question ouverte. Présente un **choix** (outil de questions à choix si disponible, sinon liste numérotée) : **NMC** (aussi écrite NCM), **LFP**, **Je ne sais pas**. Si tu as une supposition fondée (modèle, version et année donnés par l'utilisateur, fiche technique), place-la en premier avec « supposé, à confirmer » et dis d'où elle vient. C'est une hypothèse, pas un fait : la chimie varie selon la version et l'année, et la capacité estimée ne permet pas de la déduire. Si l'utilisateur te corrige, prends sa réponse sans discuter. Raison à donner en une phrase : en NMC, rester souvent à 100 % use davantage la batterie ; en LFP, charger à 100 % est sans souci. S'il ne sait pas, lance sans `--chem`.

Une fois les réponses données, enregistre-les en mémoire si elle existe (lignes factuelles, mises à jour si le tarif change). Sans tarif, lance sans coût : il pourra l'ajouter plus tard.

### 3. Historique (optionnel)

Les mois précédents sont les `data_AAAA-MM.json` déjà produits. Cherche-les sur le disque (ou dans le dossier parent des mois) et passe leur dossier à `--hist` : le script en déduit le mois précédent (écarts) et l'historique. Sans JSON, lance sans : ne recalcule jamais une ancienne période depuis ses CSV, sauf si l'utilisateur te demande de constituer cet historique. Le script retient comme **fenêtre précédente** le JSON dont la période se termine au moins 25 jours avant la fin de la période analysée (le plus récent), et en tire l'historique, au plus une fenêtre par tranche de 25 jours. Les fichiers sont nommés `data_AAAA-MM-JJ.json` (date de fin) : conserve-les tous dans un même dossier d'historique. Dès qu'il y a deux périodes, le rapport affiche une section « Historique » : mentionne-la à l'utilisateur ; sinon, dis quand elle apparaîtra. Le script écrit aussi `jours.json` (une ligne par jour) dans le dossier `--hist` : à conserver avec les `data_*.json`. Avec au moins 21 jours complets, la section montre la consommation et le coût domicile par semaine, plus un tableau mois par mois ; sinon un petit tableau par période.

### 4. Lancer et vérifier

```bash
uv run <SKILL_DIR>/scripts/run.py <dossier_csv> <SORTIE> [--hist <dossier_json>] \
  [--price 0.25 | --hc 0.14 --hp 0.18 --hc-hours 22:00-06:00] \
  [--public-price 0.55 | --public-eur 31] [--home-max-kw 7.4] [--chem NMC|LFP] [--last-days 30] [--month AAAA-MM] [--tz Europe/Paris]
```

Compte 1 à 3 minutes (plus pour plusieurs centaines de Mo : préviens l'utilisateur). Le script écrit `xpeng_AAAA-MM.html` et `data_AAAA-MM.json`, et affiche un résumé d'environ 15 lignes. Les heures creuses sont arrondies à la demi-heure (début vers le bas, fin vers le haut).

**Vérifie le résumé avant de continuer** : il doit contenir au moins les lignes `PERIODE`, `ROUTE`, `CONSO` et `RECHARGE`. Cas d'erreur connus :

- « Il manque au moins un des 3 jeux » : dis quelle famille manque (étape 1) ;
- « Aucun trajet détecté » : la période ne contient pas de trajet, ou les colonnes diffèrent (autre modèle) : lance `extract_headers.py` (voir Compatibilité) ;
- le script affiche `VIN analysé : … (autres : [...])` avec une liste non vide : l'export contient plusieurs véhicules ; demande lequel analyser et relance avec `--vin` suivi du VIN complet tel qu'affiché (donnée personnelle : ne le recopie pas dans ta réponse).

**Relancer sans refaire l'analyse** (quelques secondes) quand le tarif, la chimie ou le prix des bornes arrive après coup :
`uv run <SKILL_DIR>/scripts/run.py x <SORTIE> --from-json <data_AAAA-MM.json> --hist <dossier_json> --price 0.25 --chem LFP`

**Domicile ou borne publique.** Une recharge est « à domicile » si sa puissance maximale ne dépasse pas 7,4 kW (monophasé 32 A) ; au-delà, c'est une borne publique. Le coût affiché est celui du domicile (€/100 km estimé sur les km faits avec l'énergie de la maison), comparable d'un mois à l'autre. Le prix des bornes varie trop (opérateur, heure, abonnement) pour être réclamé : si le résumé contient une ligne « publique … non compté », dis que ces kWh sont à part et propose, sans insister, `--public-eur X` (total payé) ou `--public-price X`. Avec une borne domestique plus puissante (11 ou 22 kW triphasé), relance l'analyse complète avec `--home-max-kw 11` (ou 22).

### 5. Livrer

Donne le chemin des 2 fichiers (déjà écrits dans `<SORTIE>` sur Claude Code ; procédure Desktop dans `references/desktop.md`). Explique en deux phrases comment lire le rapport (les chiffres du haut, puis « Ce que racontent tes données ») et dis de garder le `data_AAAA-MM.json` : il permet de comparer d'un mois à l'autre.

### 6. Interpréter et répondre

Le script calcule sans raisonner : ses « insights » sont des règles fixes. La valeur ajoutée est de relier les chiffres du résumé (sans relire le JSON ni recalculer). Lis `references/interpretation.md` pour les définitions et les croisements utiles. Puis :

1. choisis les 2 ou 3 signaux marquants (écart fort avec le mois précédent, valeur atypique, deux indicateurs qui s'expliquent) ;
2. pour chacun, pose **au moins 2 hypothèses concurrentes**, dis ce qui permettrait de les départager et le niveau de certitude (« probable », « à vérifier ») ; une hypothèse n'est jamais un fait ;
3. termine par **une action concrète et mesurable** pour le mois suivant.

Compare à l'historique de l'utilisateur, jamais à une valeur « normale » inventée.

**Période différente de la précédente.** Les totaux (km, trajets, coût) ne sont comparables que si les deux périodes ont une durée proche (écart de quelques jours au plus). Sinon, ou pour un `--month` incomplet, compare des **taux** (kWh/100 km, veille, part de récupération, €/100 km, vitesse moyenne), dis quelle durée est couverte, et préviens que les écarts ne sont pas significatifs sous une semaine de données (le coût au 100 km est alors faussé par la veille). Les mentions « (préc. …) » du résumé portent sur des totaux : ne les cite pas telles quelles dans ce cas.

Réponds en français, concis, avec ce plan :

```
**Bilan AAAA-MM** (période, km) - tableau court : chiffres clés et écart avec le mois précédent
**Ce que racontent les données** - 2 à 3 constats, hypothèses incluses, avec leur certitude
**Limites** - seulement celles qui changent la lecture
**À essayer le mois prochain** - une action mesurable
Une question qui fait réfléchir.
```

## À éviter

- Capture d'écran ou test navigateur : Chart.js ne se charge pas dans le sandbox.
- Relire le JSON ou recalculer « pour vérifier » : les chiffres sortent directement de `run.py`.
- Réécrire un graphique à la main : tout est dans le modèle de page.
