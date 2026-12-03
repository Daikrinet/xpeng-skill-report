# Repères d'interprétation

À lire à l'étape 6, avant de rédiger la réponse.

## Définitions

- **Période** : le dossier peut couvrir un autre intervalle qu'un mois civil (ex. 27/10 → 26/11) : le dire.
- **Consommation** = énergie nette de la batterie (récupération déduite), hors pertes de charge ; elle diffère de l'affichage de la voiture.
- **Bilan « de la prise à la route »** : kWh à la prise = roulage + veille + pertes de charge et auxiliaires branchés + variation du niveau de batterie (poste de réconciliation, il absorbe aussi les trous de mesure). Il additionne domicile et public.
- **Autonomie réelle** = capacité utile estimée × niveau ÷ consommation du mois ; l'affichée est la médiane relevée à ce niveau.
- **Capacité utile** : estimation sur les recharges lentes d'au moins 20 points. C'est un ordre de grandeur, dispersé par l'arrondi du niveau affiché.
- **Préchauffage branché** : voiture garée et branchée dont la batterie se vide. Probable clim ou préchauffage sur secteur, à présenter comme une hypothèse.
- **Veille** : puissance médiane en Park hors charge. Un point à vérifier, pas un défaut.
- **Style de conduite** : accélérations latérales et longitudinales relevées seulement par moments, donc comptes minorants. Les freinages à la pédale sont rares quand la récupération fait le travail.
- **Attente à 99 %** : temps entre l'atteinte de 99 % et le départ suivant.
- **Pneus** : alerte si l'écart entre deux roues dépasse 0,2 bar, ou si une roue perd plus de 0,05 bar par mois par rapport aux autres (la température commune s'annule).
- **Température** : celle de la batterie, pas de l'air. Pas de GPS dans les données : rien sur les lieux ni la météo.
- **Coût domicile** = kWh tirés à la prise à domicile (veille, préchauffage et pertes compris) × tarif, par tranche de 30 min. **Coût public** (optionnel) = kWh de la session × prix payé, affiché à part avec un total.
- **Chimie inconnue** : tout conseil sur le 100 % est conditionnel (NMC ou LFP). Une seule recharge rapide donne une courbe, pas une tendance.
- Le champ `ds` est en UTC+8 : jamais utilisé, les jours sont recalculés depuis `timer`.

## Croisements utiles

- veille élevée × trajets courts × préchauffage branché ;
- consommation × température batterie × part de vitesse au-dessus de 110 km/h ;
- coût au 100 km × part d'heures creuses × recharge publique ;
- autonomie réelle vs affichée × consommation du mois ;
- pente de pression d'un pneu vs écart avec les autres roues.
