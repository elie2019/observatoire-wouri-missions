# Observatoire du SI de la Librairie Wouri : missions 1 à 4

TP de scraping de données, Master 1 KEYCE 2026-2027. Rapport : [Rapport_Missions_1-4.pdf](Rapport_Missions_1-4.pdf).

| Fichier | Mission | Rôle |
|---|---|---|
| `mission2.py` + `schema_livre.py` | 2 | catalogue (20 pages, 400 fiches), validation Pydantic, JSON Lines + SQLite, jetons de contrôle |
| `stats_categorie.py` | 2 | titres, prix moyen, ruptures et top 3 de la catégorie suivie |
| `mission3.py` | 3 | connexion Playwright, factures PDF (pypdf), inventaire via l'API interne, journaux |
| `mission4.py` | 4 | rapprochement factures/catalogue, fin de vie (endoflife.ai), avis CERT-FR, trafic → `rapport_quotidien.md` |
| `TESTS_MISSIONS.md` | 2 à 4 | tests pas à pas et résultats attendus |

## Installation
```
pip install requests beautifulsoup4 "pydantic>=1.10,<2" playwright pypdf
copy .env.example .env     puis compléter .env
```
Le site du TP doit tourner sur http://127.0.0.1:8000 (fiche `fiche.env` dans le dossier du site).

## Lancement
```
python mission2.py        (PAGES = 20 pour la collecte complète)
python stats_categorie.py
python mission3.py
python mission4.py
```

*Rédaction et code réalisés avec l'assistance de Claude (Anthropic).*
