---
name: xpeng-monthly-report
description: Bilan mensuel d’une Xpeng (testé uniquement sur la G6 Long Range ; autres modèles non vérifiés) à partir des CSV de télémétrie 1 Hz (dwd_opp_gdpr_veh_driving_operation / power_energy / status, avec leurs _part1, _part2). Produit un tableau de bord HTML (km, consommation, bilan énergétique de la prise à la route, autonomie réelle, coût de l’électricité, style de conduite, recharges, santé de la batterie, pneus, historique mois par mois) et un résumé. À utiliser dès que l’utilisateur envoie ou pointe des CSV de sa voiture, demande comment récupérer ses données Xpeng, parle de bilan mensuel, de consommation, de recharge ou de données véhicule, même sans dire « skill ».
---

# Bilan mensuel Xpeng

## Compatibilité

Testé uniquement sur une Xpeng G6 Long Range 2026. Aucune donnée de P7+, G9, L03 ou d’autres modèles n’a été testée : si l’utilisateur a un autre modèle, préviens-le que le rapport n’est pas garanti et que des colonnes peuvent différer. En cas d’erreur ou de section vide, ne devine pas : lance `scripts/extract_headers.py <dossier>` (il n’affiche que les noms de colonnes, jamais de valeurs ni de numéro de série) et invite l’utilisateur à coller le résultat dans une « issue » sur le dépôt du projet.

Tout le calcul est dans `scripts/run.py`. Ne lis ni les scripts, ni le template, ni le JSON : la sortie de `run.py` suffit.

## Environnement d’exécution (Claude Desktop ou Claude Code)

Le skill tourne dans deux contextes ; repère lequel dès le début :

- **Claude Desktop / claude.ai (sandbox)** : le skill est dans `/mnt/skills/user/xpeng-monthly-report/`, les fichiers joints dans `/mnt/user-data/uploads/`, les livrables vont dans `/mnt/user-data/outputs/`. Les outils `device_*` existent si l’ordinateur est lié.
- **Claude Code (poste de l’utilisateur)** : le skill est dans `~/.claude/skills/xpeng-monthly-report/` (ou `.claude/skills/` du projet). Pas d’outils `device_*` : les fichiers sont lus directement sur le disque et les résultats écrits dans un dossier choisi avec l’utilisateur (par défaut le dossier courant).

Dans la suite, `<SKILL_DIR>` désigne le dossier du skill et `<SORTIE>` le dossier des livrables, selon le contexte ci-dessus. Pour lancer un script, préfère `uv run` s’il est installé (les dépendances pandas et numpy sont déclarées dans les scripts, rien à installer) ; sinon `python3` (pandas et numpy doivent être présents ; dans le sandbox Desktop ils le sont).

## Accompagner un utilisateur débutant

Pars du principe que l’utilisateur n’est pas technique : phrases simples, pas de jargon (explique « fichiers de données » plutôt que CSV ou JSON), une question à la fois.

- **Il n’a ni joint de fichiers ni connecté de dossier** : demande-lui où sont ses données (reçues par e-mail ? téléchargées ? dans Téléchargements, sur le bureau, dans une archive .zip ?). S’il hésite, propose-lui de chercher avec lui dossier par dossier. Une archive .zip se décompresse dans le sandbox.
- **Il n’a pas encore ses données** : donne-lui le site de Xpeng pour en faire la demande (accès aux données du véhicule, Data Act européen) : https://www.xpeng.com/fr/data-act/ . Explique en une phrase que Xpeng envoie ensuite les fichiers de données de sa voiture, à rapporter ici, et ne promets aucun délai.
- **Ses fichiers sont sur son ordinateur mais la conversation n’y a pas accès** : dis-lui d’ouvrir cette conversation dans l’application de bureau Claude et d’ajouter le dossier (« Add folder » / « Link to this computer »), ou de glisser directement les fichiers dans la conversation.
- **Il manque une des 3 familles** (operation, power_energy, status) : dis laquelle manque et renvoie-le au site ci-dessus ou à son e-mail de réception.
- **Fichiers volumineux** (plusieurs centaines de Mo) : prévenir que l’analyse prend quelques minutes.
- **Après la livraison** : explique en deux phrases comment lire la page (les chiffres du haut, puis « Ce que racontent tes données ») et dis-lui de garder le fichier `data_AAAA-MM.json` : il permet de comparer d’un mois à l’autre.

## Étapes


0. **Tarif d’électricité (recommandé).** Si un outil de mémoire est disponible, cherche d’abord le tarif de l’utilisateur (par exemple `/topics/electricite.md`) et réutilise-le sans le redemander (idem pour la chimie de batterie). Sinon, pose ces questions pendant que tu commences le staging, en expliquant où trouver la réponse (sur la facture ou dans l’espace client du fournisseur, lignes « kWh heures creuses » et « kWh heures pleines », prix TTC) :
   - la **plage d’heures creuses** (ex. 22h30-06h30) ;
   - le **prix du kWh en heures creuses** et le **prix du kWh en heures pleines**, en €/kWh TTC ;
   - ou un **prix unique** s’il n’a pas d’heures creuses.
   - **Chimie de la batterie (facultatif, à proposer, pas à demander à vide)** : ne pose jamais une question ouverte. Présente un **choix** (outil de questions à choix si disponible, sinon liste numérotée) avec trois réponses : **NMC** (aussi écrite NCM), **LFP**, **Je ne sais pas**. Si tu as une supposition raisonnable (modèle, version et millésime donnés par l'utilisateur, fiche technique), mets-la en premier avec la mention « supposé, à confirmer » et dis d'où elle vient. **C'est une hypothèse, pas un fait** : la chimie varie selon la version et l'année, et la capacité estimée ne permet pas de la déduire. Si l'utilisateur corrige, prends sa réponse sans discuter. Explique en une phrase pourquoi on le demande (en NMC, rester souvent à 100 % use davantage la batterie ; en LFP, charger à 100 % est sans souci). Où trouver l'info : fiche technique ou brochure du modèle, contrat ou site du constructeur, concessionnaire. S'il ne sait pas, lance sans `--chem` : les conseils sur le 100 % restent conditionnels. Si la réponse arrive après le premier lancement, ne refais pas l'analyse : relance avec `--from-json … --chem NMC|LFP` (quelques secondes).
   Une fois la réponse donnée, enregistre-la (tarif et chimie) dans la mémoire si l’outil existe, en lignes factuelles ; si le tarif change, mets la ligne à jour. S’il ne sait pas ou n’a pas d’outil de mémoire, lance sans coût et dis-lui qu’il pourra l’ajouter plus tard.
1. **Fichiers du mois.** Il faut les 3 familles (operation, power_energy, status ; `_part1/_part2` fusionnés automatiquement). L'utilisateur peut fournir le **ZIP tel que téléchargé** (`DA2026….zip`) : le script accepte un dossier de CSV, un dossier contenant des `.zip`, ou un `.zip` directement, et extrait lui-même les CSV (ne décompresse pas à la main).
   - Sur l’ordinateur de l’utilisateur (dossier cité dans la conversation), **Desktop avec ordinateur lié uniquement** : `device_stage_files` en 2 appels (limite 500 Mo par appel) : (a) les 6 fichiers operation + status, (b) les 3 power_energy. Ils arrivent dans `/mnt/user-data/uploads/<nom_du_dossier>/`.
   - Joints au chat : ils sont dans `/mnt/user-data/uploads/`. Si plusieurs mois s’y mélangent, ne passe au script qu’un sous-dossier du mois (liens symboliques).
2. **Historique (optionnel).** Les mois précédents sont les `data_AAAA-MM.json` déjà produits. Cherche-les avec `device_list_dir` (Desktop) ou directement sur le disque (Claude Code) (récursif, dossier parent des mois s’il est connecté), stage-les (fichiers minuscules) ; sinon demande à l’utilisateur de les joindre ou de connecter le dossier parent. Passe `--hist <dossier>` : le script en déduit le mois précédent (écarts affichés) et l’historique. Sans JSON, lance sans : ne recalcule jamais un ancien mois depuis ses CSV.
3. **Lancer** (une seule commande, 1 à 3 min) :
   ```bash
   uv run <SKILL_DIR>/scripts/run.py <dossier_csv> <SORTIE> [--hist <dossier_des_json>] [--price 0.25 | --hc 0.14 --hp 0.18 --hc-hours 22:00-06:00] [--public-price 0.55 | --public-eur 31] [--home-max-kw 7.4] [--chem NMC|LFP] [--tz Europe/Paris] [--vin VIN]
   ```
   (Sans `uv` : remplace `uv run` par `python3`.)
   Elle écrit `xpeng_AAAA-MM.html` + `data_AAAA-MM.json` et affiche un résumé d’environ 15 lignes. Les heures creuses sont arrondies à la demi-heure (début vers le bas, fin vers le haut).
   - **Domicile ou borne publique.** Une recharge est « à domicile » si sa puissance maximale ne dépasse pas 7,4 kW ; au-delà, c'est une borne publique (rapide ou AC puissante). **Le coût affiché est celui du domicile** : €/100 km estimé sur les km faits avec l'énergie de la maison (au prorata des kWh), donc comparable d'un mois à l'autre. Le prix des bornes publiques varie (opérateur, heure, abonnement) : **ne le réclame pas** ; si le résumé contient une ligne « publique … non compté », dis simplement que ces kWh sont à part, et propose (sans insister) de relancer avec `--public-eur X` (total payé) ou `--public-price X` pour ajouter un total. S'il a chez lui une borne plus puissante (11 ou 22 kW triphasé), relance l'analyse complète avec `--home-max-kw 11` (ou 22). Si le tarif arrive après le premier lancement, ne refais pas l'analyse : `uv run <SKILL_DIR>/scripts/run.py x <SORTIE> --from-json <data_AAAA-MM.json> --hist … --price …` (quelques secondes ; redonne aussi le tarif domicile).
4. **Livrer.** Sur Claude Code, les fichiers sont déjà écrits dans `<SORTIE>` : donne simplement leur chemin. Sur Desktop, si l’ordinateur est lié : `device_commit_files` des 2 fichiers dans le dossier du mois, puis envoie le HTML (aperçu intégré). Sinon envoie les 2 fichiers.
5. **Interpréter (c'est la valeur ajoutée par rapport au script seul).** Le script calcule, il ne raisonne pas : ses « insights » sont des règles fixes. Avant de répondre, relie les chiffres du résumé entre eux (sans relire le JSON ni relancer de calcul) :
   - choisis les 2 ou 3 signaux les plus marquants : écart fort avec le mois précédent, valeur atypique, ou deux indicateurs qui s'expliquent mutuellement ;
   - pour chacun, pose **2 hypothèses concurrentes au minimum** et dis ce qui permettrait de les départager, avec le niveau de certitude (« probable », « à vérifier ») ; ne présente jamais une hypothèse comme un fait ;
   - croisements utiles : veille élevée × trajets courts × préchauffage branché ; consommation × température batterie × part de vitesse > 110 km/h ; coût au 100 km × part d'heures creuses × recharge publique ; autonomie réelle vs affichée × consommation du mois ; pente d'un pneu vs écart de pression ;
   - termine par **une action concrète et mesurable** pour le mois suivant (ce qu'on change, ce qu'on regarde dans le prochain rapport).
   Si l'utilisateur a un historique, compare à ses propres mois, jamais à une valeur « normale » inventée.
6. **Répondre** en français, concis et précis : un petit tableau de chiffres clés avec les écarts, les constats de l'étape 5 (hypothèses incluses), les limites utiles, puis une question qui fait réfléchir.

## À ne pas faire (coûte des tokens pour rien)

- Pas de capture d’écran ni de test navigateur : Chart.js ne se charge pas dans le sandbox.
- Pas de relecture du JSON, pas de recalcul « pour vérifier » : les chiffres sortent directement de `run.py`.
- Pas de graphique réécrit à la main : tout est dans le template.

## Repères d’interprétation

- Le dossier peut couvrir un autre intervalle qu’un mois civil (ex. 27/10 → 26/11) : le dire.
- Consommation = énergie nette de la batterie (récupération déduite), hors pertes de charge ; elle diffère de l’affichage voiture.
- Bilan « de la prise à la route » : kWh à la prise = roulage + veille + pertes de charge et auxiliaires branchés + variation du niveau de batterie (poste de réconciliation, il absorbe aussi les trous de mesure).
- Autonomie réelle = capacité utile estimée × niveau ÷ consommation du mois ; l’affichée est la médiane relevée à ce niveau.
- Capacité utile = estimation sur les recharges lentes d’au moins 20 points : un ordre de grandeur, dispersé par l’arrondi du niveau affiché.
- « Préchauffage branché » = voiture garée et branchée dont la batterie se vide : probable clim ou préchauffage sur secteur, à présenter comme hypothèse.
- Veille = puissance médiane en Park hors charge : un point à vérifier, pas un défaut.
- Style de conduite : les accélérations latérales et longitudinales ne sont relevées que par moments, les comptes sont des minorants. Les freinages à la pédale sont rares quand la récupération fait le travail.
- Attente à 99 % = temps entre l’atteinte de 99 % et le départ suivant.
- Pneus : alerte si l’écart entre deux roues dépasse 0,2 bar ou si une roue perd plus de 0,05 bar par mois par rapport aux autres (la température commune s’annule).
- Température = celle de la batterie, pas de l’air. Pas de GPS dans les données : rien sur les lieux ou la météo.
- Coût domicile = kWh tirés à la prise à domicile (veille, préchauffage et pertes comprises) × tarif, par tranche de 30 min ; coût public (optionnel) = kWh de la session × prix payé, affiché à part avec un total. Le bilan énergétique additionne domicile et public.
- Chimie de batterie inconnue : tout conseil sur le 100 % est conditionnel (NMC vs LFP). Une seule recharge rapide donne une courbe, pas une tendance.
- Le champ `ds` est en UTC+8 : jamais utilisé, les jours sont recalculés depuis `timer`.
