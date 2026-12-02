# Bilan mensuel Xpeng

Un skill pour [Claude](https://claude.ai) qui transforme les données de télémétrie de votre Xpeng en un tableau de bord lisible : consommation, coût de l'électricité, recharges, santé de la batterie, pneus, historique mois par mois.

> ## ⚠️ Compatibilité : testé uniquement sur la Xpeng G6
>
> Ce skill a été développé et testé **uniquement avec les données d'une Xpeng G6 Long Range 2026**.
> Je n'ai **aucune donnée de P7+, G9, L03 ou d'autres modèles** : je ne peux donc **pas affirmer** que le rapport fonctionne sur ces véhicules. Les noms de colonnes, les unités ou les signaux disponibles peuvent différer.
> Si vous essayez avec un autre modèle, votre retour est précieux (voir [Contribuer](#contribuer)).
>
> Projet communautaire, **non affilié à XPENG**.

## Ce que contient le rapport

- Chiffres clés du mois, avec l'écart par rapport au mois précédent : kilomètres, trajets, consommation (kWh/100 km), énergie récupérée.
- **Où part l'énergie** : de la prise à la route (roulage, veille, pertes de charge) et autonomie réelle comparée à l'autonomie affichée.
- **Coût de l'électricité** : tarif heures creuses / pleines, recharges à domicile et sur borne publique séparées (au-delà de 7,4 kW, une recharge est considérée comme publique).
- Consommation selon la vitesse et la température de la batterie, style de conduite, heures de conduite.
- Recharges : puissance, heures, temps passé à 99 % avant le départ, courbe de recharge rapide.
- Santé de la batterie (capacité utile estimée), pression des pneus avec alerte, consommation à l'arrêt.
- Historique mois par mois.

Les capacités et autonomies sont des **estimations** déduites des données, pas des mesures constructeur.

## Voir un exemple

Un rapport complet est fourni dans [`docs/demo/rapport_demo.html`](docs/demo/rapport_demo.html) (à télécharger puis ouvrir dans un navigateur ; connexion internet requise pour les graphiques). **Toutes les données sont inventées** : un mois simulé (physique simplifiée, VIN fictif, tarif fictif). Ce n'est la voiture de personne.

![Synthèse du mois](docs/img/01-synthese.png)
![Où part l'énergie, conduite](docs/img/02-energie-conduite.png)
![Recharge](docs/img/03-recharge.png)
![Batterie, pneus et records](docs/img/04-batterie-pneus.png)

## 1. Récupérer vos données

Xpeng fournit les données de votre véhicule sur demande (Data Act européen) : <https://www.xpeng.com/fr/data-act/>

Il faut les 3 familles de fichiers (avec leurs éventuels `_part1`, `_part2`) :
`..._driving_operation_di`, `..._driving_power_energy_di`, `..._driving_status_di`.

## 2. Installer le skill

Le skill est le dossier `xpeng-monthly-report/` (il contient `SKILL.md`, les scripts et le modèle de page). Prérequis dans tous les cas : Python 3.9+ avec `pandas` et `numpy`, ou l'exécution de code activée dans Claude.

### Claude Desktop (et claude.ai)

1. Téléchargez ce dépôt (bouton **Code → Download ZIP**) ou clonez-le.
2. Compressez le dossier `xpeng-monthly-report/` en `xpeng-monthly-report.zip`. Le `SKILL.md` doit se trouver **dans** ce dossier, au premier niveau du zip.
3. Dans Claude : **Réglages → Capacités** (ou **Customize**), activez l'exécution de code si besoin, puis section **Skills → Importer un skill** et choisissez le zip. L'intitulé exact des menus varie selon la version de l'application.
4. Ouvrez une nouvelle conversation, joignez vos fichiers CSV (ou indiquez le dossier qui les contient si vous utilisez l'app de bureau) et demandez : « Fais-moi le bilan mensuel de ma Xpeng ».

### Claude Code (terminal)

1. Installez les dépendances : `pip install pandas numpy`.
2. Copiez le dossier dans vos skills personnels (disponible dans tous vos projets) :
   ```bash
   git clone https://github.com/Daikrinet/xpeng-skill-report.git
   mkdir -p ~/.claude/skills
   cp -r xpeng-skill-report/xpeng-monthly-report ~/.claude/skills/
   ```
   Pour un seul projet, copiez-le plutôt dans `.claude/skills/` à la racine du projet.
3. Lancez `claude` depuis le dossier qui contient vos CSV (ou indiquez leur chemin), puis demandez : « Fais-moi le bilan mensuel de ma Xpeng » ou tapez `/xpeng-monthly-report`.

Le skill a été conçu et testé dans Claude (Desktop/web). Dans Claude Code, il doit fonctionner de la même façon, mais ce n'est pas encore vérifié : si un chemin ne correspond pas, ouvrez une issue.

### Ensuite

Le skill vous guide : il demande où sont vos fichiers, votre tarif d'électricité (plage d'heures creuses, prix du kWh en creuses et en pleines) et, s'il y en a, le prix payé aux bornes publiques.

> **Script seul ou skill ?** Le script produit les chiffres et le tableau de bord (règles fixes). Le skill ajoute ce qu'un script ne fait pas : accompagner un débutant, mémoriser le tarif, puis **interpréter** les résultats (croiser les indicateurs, proposer des hypothèses concurrentes, suggérer une action) et répondre à vos questions de suivi.

## Sans Claude : en ligne de commande

Python 3.9+ avec `pandas` et `numpy` :

```bash
python xpeng-monthly-report/scripts/run.py <dossier_des_csv> <dossier_de_sortie> \
  --hc 0.14 --hp 0.18 --hc-hours 22:30-06:30 \
  --hist <dossier_contenant_les_data_AAAA-MM.json_precedents>
```

Cela produit `xpeng_AAAA-MM.html` (le tableau de bord, qui charge Chart.js depuis un CDN : connexion internet nécessaire pour voir les graphiques) et `data_AAAA-MM.json` (à conserver pour comparer le mois suivant). Options : `--price` (prix unique), `--public-price` ou `--public-eur` (bornes publiques), `--home-max-kw` (seuil domicile, 7,4 par défaut), `--tz`, `--vin`.

Les signaux utilisés sont décrits dans [docs/COLONNES.md](docs/COLONNES.md).

## Vie privée

- Vos fichiers contiennent le **numéro de série du véhicule (VIN)**, vos horaires et vos habitudes de recharge. **Ne les publiez pas**, ni dans une issue, ni ailleurs.
- Ce dépôt ne contient aucune donnée ; le `.gitignore` bloque les CSV, les `data_*.json` et les rapports générés.
- Avec Claude, les fichiers que vous joignez sont envoyés dans la conversation : appliquez vos propres règles de confidentialité.

## Contribuer

Vous avez un autre modèle (P7+, G9, L03, X9…) ? Ouvrez une issue avec :
- le modèle et l'année,
- ce qui fonctionne ou non,
- le résultat de `python xpeng-monthly-report/scripts/extract_headers.py <dossier_des_csv>` : il n'affiche que les noms de colonnes (et le code du modèle), jamais de valeurs ni de VIN, et signale les colonnes que le bilan attend et qui manquent.

Les pull requests qui ajoutent la prise en charge d'un autre modèle sont les bienvenues.

## Limites connues

- Pas de GPS dans les données : rien sur les lieux ni la météo ; la température est celle de la batterie.
- Chimie de la batterie inconnue : tout conseil sur le niveau de charge est conditionnel (NMC ou LFP).
- Une seule recharge rapide donne une courbe, pas une tendance.

## English summary

A Claude skill that turns Xpeng telemetry exports (obtained via XPENG's Data Act request page) into a monthly HTML dashboard. **Tested only on a 2026 Xpeng G6 Long Range.** No data from P7+, G9, L03 or other models was available, so compatibility with them is unknown. Not affiliated with XPENG. Never share raw files: they contain your VIN. MIT licensed.

## Licence

[MIT](LICENSE)
