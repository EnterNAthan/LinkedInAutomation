# LinkedIn Automation

Outil local d'automatisation LinkedIn. Backend Flask + extension Chrome qui exécute les actions sur LinkedIn (visites de profil, demandes de connexion, messages).

## Installation

```bash
# Environnement virtuel
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Dépendances
pip install -r requirements.txt

# Configuration
cp .env.example .env
# Éditer .env → définir FLASK_SECRET_KEY
```

## Extension Chrome

1. Ouvrir `chrome://extensions/`
2. Activer le **Mode développeur**
3. **Charger l'extension non empaquetée** → sélectionner le dossier `extension/`

## Lancement

```bash
python run.py
```

Dashboard : [http://localhost:5000](http://localhost:5000)

## Structure

```
app/
├── models.py          # Modèles BDD (prospects, campagnes, stats)
├── web/               # Routes Flask (dashboard, API, WebSocket)
├── worker/            # Moteur d'automatisation (queue, limites, scheduler)
├── templates/         # Pages HTML (Jinja2)
└── static/            # CSS, JS

extension/
├── background.js      # Service worker (WebSocket vers le backend)
├── content.js         # Script injecté dans LinkedIn (actions DOM)
└── manifest.json      # Config extension (Manifest V3)
```

## Fonctionnement

1. Tu crées une **campagne** avec des étapes (visite → connexion → message)
2. Tu importes des **prospects** (listes de profils LinkedIn)
3. Le **worker** envoie les tâches à l'extension via **WebSocket**
4. L'extension exécute les actions directement dans Chrome sur LinkedIn
5. Les résultats remontent au backend → logs, stats, avancement

## Sécurités anti-détection

- Délais aléatoires entre chaque action (3-8s) et entre profils (30-120s)
- Limites journalières (20 connexions, 30 messages, 80 visites par défaut)
- Heures creuses (pause entre 1h et 7h)
- Période de warmup progressive sur 4 semaines
