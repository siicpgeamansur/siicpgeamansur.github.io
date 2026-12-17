# SII & ITC en CPGE — simulateurs et ateliers interactifs

Page d'accueil : **[siicpgeamansur.github.io](https://siicpgeamansur.github.io/)**

Ce dépôt contient la page d'accueil qui regroupe toutes les ressources interactives publiées par les autres dépôts du compte. Chaque ressource est une page HTML autonome (aucune installation), utilisable sur ordinateur, tablette ou téléphone. Les podcasts s'écoutent directement dans le navigateur.

| Domaine | Public | Dépôt |
|---|---|---|
| Mécanique (géométrie, liaisons, cinématique, cinétique, dynamique, actionneurs, circuits hydrauliques) | CPGE 1re et 2e année | [mecanique](https://github.com/siicpgeamansur/mecanique) |
| SLCI : automatique, capteurs, énergie et actionneurs | CPGE 1re et 2e année | [SLCI](https://github.com/siicpgeamansur/SLCI) |
| Ingénierie système : chaînes fonctionnelles, diagrammes d’états | CPGE 1re année | [ingenierie_systeme](https://github.com/siicpgeamansur/ingenierie_systeme) |
| Ingénierie numérique | CPGE | [ingenierie_numerique](https://github.com/siicpgeamansur/ingenierie_numerique) |
| Jumeaux numériques | CPGE | [jumeaux_numeriques](https://github.com/siicpgeamansur/jumeaux_numeriques) |
| Informatique (ITC) | CPGE 1re et 2e année | [ITC](https://github.com/siicpgeamansur/ITC) |
| Podcasts : synthèses audio ITC (1re et 2e année) et série de cours SII (15 épisodes) | CPGE 1re et 2e année | [podcasts](https://github.com/siicpgeamansur/podcasts) |
| Gestion : compétences et révisions | CPGE | [gestion](https://github.com/siicpgeamansur/gestion) |
| SNT | Seconde | [SNT](https://github.com/siicpgeamansur/SNT) |

## Fonctionnement de la page d'accueil

- **Filtrage instantané** par discipline, par thématique (menus SII et ITC) et par niveau.
- **Podcasts** : une carte par épisode ; elle ouvre le lecteur audio directement sur cet épisode (`podcasts/#SII_2A_11_dynamique_PFD`, par exemple).
- **Recherche plein texte** : la barre de recherche porte sur les titres et sur le contenu de toutes les pages (cours, activités, quiz). Plusieurs mots possibles, accents facultatifs ; un extrait surligné indique où le mot a été trouvé. Raccourcis : <kbd>/</kbd> pour rechercher, <kbd>Échap</kbd> pour effacer.
- **Lien partageable** : l'adresse reflète la sélection (`?q=bode&n=2`, `?t=itc-graphes`…) ; le bouton « Copier le lien » la copie.
- **Thème sombre** partagé avec toutes les pages du site.

## Ajouter ou modifier une page

La liste des pages n'est écrite qu'à un seul endroit : **`catalogue.json`** (domaines → groupes → pages, avec titre, adresse, niveau et description).

1. Modifier `catalogue.json`.
   Pour un épisode de podcast, l'adresse est `https://siicpgeamansur.github.io/podcasts/#<fichier sans extension>` et la clé `texte` donne le texte indexé par la recherche (la page du lecteur n'est pas téléchargée).
2. Lancer `python3 outils/construire.py` (Python 3.8+, aucune dépendance).
   Le script régénère `index.html` (cartes, menus, compteurs) et `search-index.json` (texte de chaque page, téléchargé depuis le site).
   Avec des clones locaux des dépôts : `python3 outils/construire.py --sources chemin/vers/les/clones`.
   Pour ne régénérer que la page : `--sans-index`.
3. Publier `catalogue.json`, `index.html` et `search-index.json`.

Le gabarit de la page se trouve dans `outils/modele.html` ; ne pas modifier `index.html` à la main (il serait écrasé à la prochaine génération).

## Licence

Utilisation libre à des fins pédagogiques.
