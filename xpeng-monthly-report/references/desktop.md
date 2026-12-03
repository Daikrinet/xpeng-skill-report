# Claude Desktop avec ordinateur lié

À lire seulement si la conversation se déroule dans Claude Desktop / claude.ai et que l'ordinateur de l'utilisateur est lié (outils `device_*` disponibles). Sur Claude Code, ces outils n'existent pas : les fichiers sont lus et écrits directement sur le disque.

## Transférer les fichiers (étape 1)

`device_stage_files` accepte 500 Mo par appel : fais 2 appels, (a) les 6 fichiers `operation` et `status`, (b) les 3 fichiers `power_energy`. Ils arrivent dans `/mnt/user-data/uploads/<nom_du_dossier>/`.

Fichiers joints au chat : ils sont dans `/mnt/user-data/uploads/`. Si plusieurs mois s'y mélangent, ne passe au script qu'un sous-dossier du mois (liens symboliques).

## Historique (étape 3)

Cherche les `data_AAAA-MM.json` avec `device_list_dir` (récursif, depuis le dossier parent des mois s'il est connecté), puis stage-les (fichiers minuscules). Sinon, demande à l'utilisateur de les joindre ou de connecter le dossier parent.

## Livrer (étape 5)

`device_commit_files` des 2 fichiers dans le dossier du mois, puis envoie le HTML (aperçu intégré). Sans ordinateur lié, envoie simplement les 2 fichiers.
