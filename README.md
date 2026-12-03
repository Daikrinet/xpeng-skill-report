<p align="center"><img src="docs/img/logo.png" alt="Logo Bilan mensuel Xpeng" width="120"></p>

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
- **Coût de l'électricité** : tarif heures creuses / pleines, €/100 km à domicile ; les recharges sur borne publique (au-delà de 7,4 kW) sont comptées à part, leur prix est facultatif. Un graphique empilé et un donut montrent la part domicile (creuses / pleines) et bornes publiques.
- Consommation selon la vitesse et la température de la batterie, style de conduite, heures de conduite.
- Recharges : puissance, heures, temps passé à 99 % avant le départ, courbe de recharge rapide.
- Santé de la batterie (capacité utile estimée), pression des pneus avec alerte, consommation à l'arrêt.
- Conseils adaptés à la chimie de la batterie (NMC ou LFP, facultatif).
- Historique : consommation et coût de la recharge à domicile par semaine, et un tableau mois par mois (km, kWh/100 km, recharge en €, €/100 km, veille), dès que trois semaines de données sont conservées (voir [Suivre l'évolution dans le temps](#suivre-lévolution-dans-le-temps)).

Les capacités et autonomies sont des **estimations** déduites des données, pas des mesures constructeur.

## Voir un exemple

Un rapport complet est fourni dans [`docs/demo/rapport_demo.html`](docs/demo/rapport_demo.html) (à télécharger puis ouvrir dans un navigateur ; connexion internet requise pour les graphiques). **Toutes les données sont inventées** : un mois simulé (physique simplifiée, VIN fictif, tarif fictif). Ce n'est la voiture de personne.

![Synthèse du mois](docs/img/01-synthese.png)
![Où part l'énergie](docs/img/02-energie.png)
![Recharge : domicile (heures creuses / pleines) et bornes publiques](docs/img/03-recharge.png)
![Batterie, pneus et records](docs/img/04-batterie-pneus.png)

## 1. Récupérer vos données

Xpeng fournit les données de votre véhicule sur demande (Data Act européen) : <https://www.xpeng.com/fr/data-act/>

### Pas à pas

1. Ouvrez la page ci-dessus, cliquez sur **« Get my data »** et connectez-vous avec votre compte Xpeng.
2. Dans le centre de données, repérez votre véhicule, puis sous **« Download my vehicle data »** cliquez sur **« Go to download »**.
3. **Sélectionnez toutes les catégories de données** (« Select all ») : une sélection partielle donne un export incomplet.
4. Choisissez la période : **30 jours** (le maximum). Les données vont jusqu'à la veille.
5. Envoyez la demande. Elle apparaît dans « Recent activity » avec le statut « Processing » ; le bouton **« Download »** apparaît en général au bout de quelques minutes.
6. Téléchargez le ZIP (nom du type `DA2026…`, environ 10 à 20 Mo). **Inutile de le décompresser** : le skill et le script lisent directement le ZIP. Ne renommez pas les fichiers, leurs noms indiquent le type de données et la partie.

### À savoir

- **Le lien de téléchargement expire 7 jours** après la demande.
- **Une demande couvre au maximum les 30 derniers jours** : ce qui sort de cette fenêtre ne peut plus être demandé. Pour un historique continu, refaites une demande **chaque mois**.
- Il n'y a pas de limite au nombre de demandes.
- Si la demande reste en « Processing » plusieurs jours, contactez le support : `eu.data.support@xpeng.com` (indiquez la date et l'heure de la demande).
- Les données sont des signaux bruts (environ un par seconde) : **pas de GPS, pas de liste de trajets ni de recharges**. Le skill les reconstitue à partir des signaux.
- Un mois décompressé pèse environ 340 Mo. Un fichier est limité à un million de lignes, d'où les suffixes `_part1`, `_part2`, etc.

L'interface peut évoluer : en cas de doute, fiez-vous au site officiel.

### Les fichiers attendus

Il faut les 3 familles de fichiers (avec leurs éventuels `_part1`, `_part2`) :
`..._driving_operation_di`, `..._driving_power_energy_di`, `..._driving_status_di`.

## 2. Installer le skill dans Claude

Le skill est le dossier `xpeng-monthly-report/` (il contient `SKILL.md`, ses fichiers de référence, les scripts et le modèle de page). Prérequis : l'exécution de code activée dans Claude.

### Claude Desktop (et claude.ai)

1. Téléchargez ce dépôt (bouton **Code → Download ZIP**) ou clonez-le.
2. Compressez le dossier `xpeng-monthly-report/` en `xpeng-monthly-report.zip`. Le `SKILL.md` doit se trouver **dans** ce dossier, au premier niveau du zip.
3. Dans Claude : **Réglages → Capacités** (ou **Customize**), activez l'exécution de code si besoin, puis section **Skills → Importer un skill** et choisissez le zip. L'intitulé exact des menus varie selon la version de l'application.
4. Ouvrez une nouvelle conversation, joignez vos fichiers CSV (ou indiquez le dossier qui les contient si vous utilisez l'app de bureau) et demandez : « Fais-moi le bilan mensuel de ma Xpeng ».

### Ensuite

Le skill vous guide : il demande où sont vos fichiers, votre tarif d'électricité (plage d'heures creuses, prix du kWh en creuses et en pleines) et, si vous le souhaitez, ce que vous avez payé aux bornes publiques (facultatif). Il peut aussi vous demander la chimie de votre batterie (NMC ou LFP), également facultative : si vous ne la connaissez pas, les conseils sur la charge à 100 % restent simplement conditionnels. En ligne de commande : `--chem NMC` ou `--chem LFP`.

**Coût de recharge :** le chiffre mis en avant est celui de la recharge **à domicile** (€/100 km estimé sur les km faits avec l'énergie de la maison), car il reste comparable d'un mois à l'autre. Les recharges sur borne (au-dessus de 7,4 kW) sont comptées en kWh à part ; leur prix varie trop (opérateur, heure, abonnement) pour être imposé. Si vous le renseignez, un total « bornes publiques comprises » s'ajoute.

> **Pourquoi du Python plutôt que laisser Claude lire les données ?** Votre voiture enregistre chaque signal (vitesse, batterie, pneus…) **une fois par seconde** (« 1 Hz » dans le jargon), jour et nuit. Un mois de données, c'est donc environ 2,6 millions de lignes par fichier, réparties sur plusieurs fichiers : bien trop pour passer dans la conversation, et ce serait extrêmement coûteux en tokens (et peu fiable pour de l'arithmétique). Le calcul est donc fait par les scripts, dans l'environnement d'exécution de Claude, de façon reproductible ; Claude ne lit pas les millions de lignes, seulement un résumé d'une quinzaine de lignes qu'il interprète. Résultat : peu de tokens consommés et des chiffres identiques d'une exécution à l'autre. Attention : vos fichiers sont tout de même transmis à cet environnement pour être traités (voir « Vie privée »).

> **Script seul ou skill ?** Le script produit les chiffres et le tableau de bord (règles fixes). Le skill ajoute ce qu'un script ne fait pas : accompagner un débutant, mémoriser le tarif, puis **interpréter** les résultats (croiser les indicateurs, proposer des hypothèses concurrentes, suggérer une action) et répondre à vos questions de suivi.

### Et avec ChatGPT, Gemini ou un autre assistant ?

**Non testé.** Le format de skill (un dossier avec un fichier `SKILL.md`) devient un standard ouvert, et d'après plusieurs sources (non officielles) Gemini et ChatGPT en acceptent une forme, sous conditions (offre, import d'un dossier ou d'un zip, exécution de scripts). Mais ce skill a été écrit pour Claude : certaines consignes s'appuient sur ses outils (accès au dossier de l'ordinateur, mémoire, questions à choix). Je ne peux donc pas promettre qu'il fonctionne ailleurs. Dans tous les cas, **les scripts Python marchent seuls** avec n'importe quel assistant capable d'exécuter du code, ou sans assistant (section ci-dessous). Si vous l'essayez, un retour via une « issue » est bienvenu.

## Sans Claude : en ligne de commande

Python 3.9+ avec `pandas` et `numpy` :

```bash
python xpeng-monthly-report/scripts/run.py <dossier_des_csv> <dossier_de_sortie> \
  --hc 0.14 --hp 0.18 --hc-hours 22:30-06:30 \
  --hist <dossier_contenant_les_data_AAAA-MM.json_precedents>
```

Avec [uv](https://docs.astral.sh/uv/), pas besoin d'installer `pandas` ni `numpy` : les dépendances sont déclarées dans les scripts, il suffit de remplacer `python` par `uv run` (`uv run xpeng-monthly-report/scripts/run.py …`).

Cela produit `xpeng_AAAA-MM.html` (le tableau de bord, qui charge Chart.js depuis un CDN : connexion internet nécessaire pour voir les graphiques) et `data_AAAA-MM.json` (à conserver pour comparer le mois suivant). Options : `--last-days 30` (fenêtre glissante : ne garde que les 30 derniers jours), `--month AAAA-MM` (limite l'analyse à un mois civil), `--price` (prix unique), `--public-price` ou `--public-eur` (bornes publiques), `--home-max-kw` (seuil domicile, 7,4 par défaut), `--tz`, `--vin`.

Les signaux utilisés sont décrits dans [docs/COLONNES.md](docs/COLONNES.md).

## Suivre l'évolution dans le temps

Un seul export donne une photo. Pour voir l'évolution, refaites un export régulièrement (toutes les semaines ou tous les mois) et conservez les JSON produits.

**Principe**
- Chaque analyse produit `data_AAAA-MM-JJ.json` et `xpeng_AAAA-MM-JJ.html`, nommés d'après la **date de fin de période**. Deux analyses faites le même mois ne s'écrasent donc pas.
- Avec `--last-days 30`, le rapport ne garde que les 30 derniers jours de données, quel que soit le mois : on exploite toute la période disponible, y compris la fin du mois précédent, et deux rapports successifs ont la même durée. Les exports qui se chevauchent (par exemple un export de 14 jours chaque semaine) sont fusionnés et dédoublonnés sur l'horodatage.
- `--month AAAA-MM` fait l'inverse : il limite l'analyse à un mois civil, utile pour constituer un historique mensuel.
- Placez tous les `data_*.json` dans un même dossier et passez-le à `--hist`. Le script choisit comme **fenêtre précédente** le JSON dont la période se termine au moins 25 jours avant la fin de la période analysée (le plus récent), et affiche les écarts (« préc. ») dans le résumé et le rapport. L'historique contient au plus une fenêtre par tranche de 25 jours. Les anciens JSON mensuels restent compatibles : seule la date de fin de leur période compte.

```bash
python xpeng-monthly-report/scripts/run.py exports/ sortie/ --last-days 30 --hist historique/
cp sortie/data_*.json historique/      # à conserver pour la prochaine comparaison
```

**Ce que ça ne fait pas (encore)**
- La première comparaison n'apparaît qu'une fois qu'une fenêtre se terminant au moins 25 jours plus tôt est dans l'historique.
- L'historique jour par jour est conservé dans `jours.json`, écrit automatiquement dans le dossier `--hist` (une ligne par jour : km, kWh, recharge à la prise, € à domicile, veille ; un jour partiel n'écrase jamais un jour complet). Il faut au moins 21 jours complets ; une semaine compte à partir de 5 jours, un mois à partir de 7. Conservez ce fichier avec les `data_*.json`. Sans lui, le rapport se limite à un petit tableau « période par période ».
- Si les deux périodes n'ont pas la même durée, comparez les taux (kWh/100 km, veille, €/100 km) plutôt que les totaux.

## Vie privée

- Vos fichiers contiennent le **numéro de série du véhicule (VIN)**, vos horaires et vos habitudes de recharge. **Ne les publiez pas**, ni dans une issue, ni ailleurs.
- Ce dépôt ne contient aucune donnée ; le `.gitignore` bloque les CSV, les `data_*.json` et les rapports générés.
- Avec Claude, les fichiers que vous joignez ou dont vous indiquez le dossier sont transmis à l'environnement d'exécution de Claude pour être analysés : ils ne restent pas uniquement sur votre ordinateur. Appliquez vos propres règles de confidentialité. Si vous préférez que rien ne quitte votre machine, utilisez le script en ligne de commande (section ci-dessous).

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
