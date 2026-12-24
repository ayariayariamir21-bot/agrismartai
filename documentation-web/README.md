# Project Documentation Portal — AgriSmart AI

Portail web statique, léger et sans backend présentant l'intégralité de **`RAPPORT_COMPLET_PROJET.md`** (source de vérité unique).

## 1. Ouvrir localement

Double-cliquez simplement sur `documentation-web/index.html` (fonctionne même sans serveur grâce à `js/report-data.js`), ou lancez un serveur local :

```powershell
cd E:\agr1812\AgriSmartAI\documentation-web
..\.venv\Scripts\python.exe -m http.server 8090
```

Puis ouvrez **`http://127.0.0.1:8090`**.

## 2. Mettre à jour après modification du Markdown

`RAPPORT_COMPLET_PROJET.md` est la **source unique de vérité**. Après toute édition, régénérez les données du portail :

```powershell
cd E:\agr1812\AgriSmartAI
.\.venv\Scripts\python.exe scripts\build_docs_portal.py
```

## 3. Héberger sur GitHub Pages

1. Poussez le dossier `documentation-web/` dans votre dépôt GitHub.
2. Dans **Settings → Pages**, sélectionnez la branche principale et le dossier `/documentation-web` (ou copiez son contenu dans `docs/` / branche `gh-pages`).
3. Le portail est 100 % statique : aucun serveur ni clé API requis.

## Fonctionnalités incluses

- Sidebar groupée, page d'accueil et navigation Précédent / Suivant.
- Recherche plein texte instantanée (raccourci clavier `/`).
- Table des matières dynamique à droite.
- Mode sombre / clair persistant (`localStorage`).
- Bouton de copie sur tous les blocs de code.
- Rendu des diagrammes **Mermaid.js** (avec repli lisible hors-ligne).
- Barre de progression de lecture, retour en haut, impression PDF et responsive mobile.
