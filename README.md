# SII & ITC en CPGE — simulateurs et ateliers interactifs

Page d'accueil : **[siicpgeamansur.github.io](https://siicpgeamansur.github.io/)**

Ce dépôt contient la page d'accueil qui regroupe toutes les ressources interactives publiées par les autres dépôts du compte. Chaque ressource est une page HTML autonome (aucune installation), utilisable sur ordinateur, tablette ou téléphone. Les podcasts s'écoutent directement dans le navigateur.

| Domaine | Public | Dépôt |
|---|---|---|
| Mécanique (géométrie, liaisons, cinématique, cinétique, dynamique, actionneurs, circuits hydrauliques) | CPGE 1re et 2e année | [mecanique](https://github.com/siicpgeamansur/mecanique) |
| SLCI : automatique, capteurs, énergie et actionneurs | CPGE 1re et 2e année | [SLCI](https://github.com/siicpgeamansur/SLCI) |
| Ingénierie système : chaînes fonctionnelles, diagrammes d’états | CPGE 1re année | [ingenierie_systeme](https://github.com/siicpgeamansur/ingenierie_systeme) |
| Ingénierie numérique | CPGE | [ingenierie_numerique](https://github.com/siicpgeamansur/ingenierie_numerique) |
| Informatique (ITC) | CPGE 1re et 2e année | [ITC](https://github.com/siicpgeamansur/ITC) |
| Podcasts : synthèses audio ITC (1re et 2e année) et série de cours SII (21 épisodes) | CPGE 1re et 2e année | [podcasts](https://github.com/siicpgeamansur/podcasts) |
| Gestion : compétences et révisions | CPGE | [gestion](https://github.com/siicpgeamansur/gestion) |

La **SNT** (classe de seconde) a son propre site : page d’accueil [siicpgeamansur.github.io/SNT](https://siicpgeamansur.github.io/SNT/), catalogue, recherche et suivi dans le dépôt [SNT](https://github.com/siicpgeamansur/SNT). L’accueil CPGE n’y renvoie que par le bouton « SNT (2de) » (liste `liens` de `catalogue.json`).

## Fonctionnement de la page d'accueil

- **Filtrage instantané** par discipline, par thématique (menus SII et ITC) et par niveau.
- **Programme déroulant** : domaine, puis sous-rubrique, puis pages. Colonne de gauche sur ordinateur, bouton « Programme » sur téléphone.
- **Parcours guidés** : podcasts et simulateurs d’un même chapitre, dans l’ordre. Chaque parcours a son lien (`?p=reducteurs-dynamique`).
- **Suivi de l’élève** : pages vues, faites ou à revoir, favoris, progression et pages récentes. Tout reste dans le navigateur (clé `sii-accueil` de `localStorage`), rien n’est envoyé.
- **Groupes repliables**, avec « Tout replier / Tout déplier ».
- **Podcasts** : une ligne par épisode ; elle ouvre le lecteur audio directement sur cet épisode (`podcasts/#SII_2A_14_dynamique_PFD`, par exemple).
- **Recherche plein texte** : la barre de recherche porte sur les titres et sur le contenu de toutes les pages (cours, activités, quiz). Plusieurs mots possibles, accents facultatifs ; un extrait surligné indique où le mot a été trouvé. Raccourcis : <kbd>/</kbd> pour rechercher, <kbd>Échap</kbd> pour effacer.
- **Lien partageable** : l'adresse reflète la sélection (`?q=bode&n=2`, `?t=itc-graphes`…) ; le bouton « Copier le lien » la copie.
- **Thème sombre** partagé avec toutes les pages du site.

## Ajouter ou modifier une page

La liste des pages n'est écrite qu'à un seul endroit : **`catalogue.json`** (domaines → groupes → pages, avec titre, adresse, niveau et description).

1. Modifier `catalogue.json`.
   Pour un épisode de podcast, l'adresse est `https://siicpgeamansur.github.io/podcasts/#<fichier sans extension>` et la clé `texte` donne le texte indexé par la recherche (la page du lecteur n'est pas téléchargée).
   Champs facultatifs d'une page : `motif` (dessin en filigrane, à choisir parmi les `<symbol id="m-…">` de `outils/modele.html`), `type` (icône, à choisir dans `types` ; par défaut celui du domaine), `podcasts` (épisodes associés) et `duree` (épisodes).
   Les parcours guidés se modifient dans la liste `parcours` : chaque étape est l'adresse d'une page sans `https://siicpgeamansur.github.io/`. La couleur et la pastille (Méca, SLCI, ITC…) viennent du domaine du premier simulateur ; `motif` choisit le dessin. Le script signale toute adresse inexistante.
2. Lancer `python3 outils/construire.py` (Python 3.8+, aucune dépendance).
   Le script régénère `index.html` (cartes, menus, compteurs) et `search-index.json` (texte de chaque page, téléchargé depuis le site).
   Avec des clones locaux des dépôts : `python3 outils/construire.py --sources chemin/vers/les/clones`.
   Pour ne régénérer que la page : `--sans-index`.
3. Publier `catalogue.json`, `index.html`, `search-index.json` et `sitemap.xml`.

## Référencement dans Google

- `sitemap.xml` (généré par le script) liste l’accueil et les pages du catalogue, sauf les podcasts (leur page demande à Google de ne pas l’afficher) ; `robots.txt` le signale, ainsi que celui de la SNT. Une page absente du catalogue n’y figure pas.
- Chaque page porte dans son `<head>` un `<title>` qui commence par les mots que l’on cherche (« Diagramme de Bode : traceur en ligne… — SII CPGE »), une `description` d’environ 150 caractères, son adresse `canonical`, les balises `og:` et un bloc `application/ld+json` (fil d’Ariane). Pour une nouvelle page, copier ce bloc depuis une page voisine et adapter les textes et les adresses.
- Le titre affiché dans la barre du haut est un `<h1>`.
- Une page déplacée garde une redirection immédiate avec l’adresse `canonical` de la nouvelle page, sans `noindex`.

Le gabarit de la page se trouve dans `outils/modele.html` ; ne pas modifier `index.html` à la main (il serait écrasé à la prochaine génération).

## Licence

Utilisation libre à des fins pédagogiques.
