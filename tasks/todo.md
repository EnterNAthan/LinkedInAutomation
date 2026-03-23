# TODO — Parallelization: Scrape + Pipeline simultané

## Plan
- [x] `routes_ws.py` — Réponses routées par `task_id` (dict `_pending` au lieu de globaux)
- [x] `background.js` — Deux tabs indépendants (`pipelineTabId` / `scrapeTabId`)
- [x] `worker_thread.py` — Thread séparé pour les tâches manuelles (scrape, accept)
- [x] `content.js` — `visitProfile` ne doit jamais échouer (try/catch sur waitForAnyElement)

## Vérification
- [ ] Lancer Flask + recharger l'extension
- [ ] Démarrer une campagne (pipeline tourne)
- [ ] En même temps, lancer un scrape depuis une liste
- [ ] Vérifier que le scrape trouve des profils ET que la campagne continue
- [ ] Vérifier pas de "task timed out" ni réponses croisées dans les logs
