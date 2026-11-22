# Détection de transactions financières frauduleuses (PaySim, Hadoop, Kafka, Lambda)

Projet **P02** — Big Data et Machine Learning, 3ème année GLSI, ISIMa.
Réalisé par Fatma Ezzahra Nasr et Fatma M'Barek, encadré par Mme Takwa Ben Aycha (novembre 2026).

Système de détection de fraude sur le jeu simulé **PaySim** (6 362 620 transactions, 8 213 fraudes) avec une
architecture **Lambda** : deux jobs **Hadoop MapReduce** calculent des profils historiques sur HDFS, et un service
**Kafka** note chaque transaction avec un modèle figé (règle, régression logistique, forêt aléatoire).

## Résultats

Test chronologique (steps 601 à 743, 103 573 événements dont 1 600 fraudes), modèle gelé, test évalué une seule fois.

| Détecteur | Précision | Rappel | F1 | PR-AUC |
| --- | --- | --- | --- | --- |
| Forêt aléatoire (alerte du service) | 0,580 | 0,387 | 0,464 | 0,467 |
| Régression logistique | 0,473 | 0,355 | 0,405 | 0,348 |
| Règle explicable | 0,646 | 0,256 | 0,367 | 0,299 |

Rejeu Kafka complet : 103 573 reçus, 103 573 notés, 0 doublon, 0 invalide ; écart maximal avec l'évaluation hors
ligne 4,4e-16, mêmes 1 067 alertes. Test de doublons : 1 000 messages republiés, 1 000 ignorés.

## Architecture

```mermaid
flowchart LR
  subgraph Batch["Couche batch (Hadoop)"]
    H[HDFS train steps 1-500] --> M1[MR1 agrégats] --> M2[MR2 profils] --> V[(Vue batch SQLite v1, as_of=500)]
  end
  subgraph Rapide["Couche rapide"]
    P[Producteur rejeu] --> K[Kafka 1 partition] --> C[Consommateur scoring]
    MOD[Modèle v1 figé] --> C
  end
  V -->|profil par type| C
  C --> S[(SQLite du service scores, dead_letter)] --> R[Rapport et alertes]
```

## Structure du dépôt

| Dossier | Contenu |
| --- | --- |
| `audit_paysim.py`, `split_paysim.py` | Audit du jeu et découpage temporel train / validation / test |
| `infra/` | Cluster Hadoop 3 (docker compose) et configuration |
| `mapreduce/mr1`, `mapreduce/mr2` | Jobs Java (Maven) : agrégats puis variables historiques et vue batch |
| `scripts/` | `run_batch.ps1` (chaîne batch), `export_features.sh` (export HDFS) |
| `ml/` | Construction du jeu, entraînement, évaluation sur le test |
| `stream/` | Vue batch SQLite, producteur, consommateur, rapport et tableau de bord |
| `tests/` | Jeux jouets avec sorties calculées à la main |
| `docs/` | Cahier des charges, rapport (LaTeX), présentation |

## Prérequis

Windows 11 (testé), Docker, JDK 17, Maven 3.9, Python 3.12 (64 bits). Mémoire : 16 Go (4 Go alloués à YARN).

## Démarrage rapide

Les données ne sont pas dans le dépôt : télécharger **PaySim** (Kaggle, licence CC BY-SA 4.0) dans `data/raw/`.

```powershell
# 1. Environnement Python
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt

# 2. Audit et découpage (voir l'en-tête de chaque script pour les options)
.\.venv\Scripts\python.exe audit_paysim.py
.\.venv\Scripts\python.exe split_paysim.py

# 3. Cluster Hadoop et jobs MapReduce
cd infra; docker compose up -d; cd ..
cd mapreduce\mr1; mvn -q package; cd ..\mr2; mvn -q package; cd ..\..
powershell -File scripts\run_batch.ps1
bash scripts/export_features.sh   # puis docker cp vers data\export

# 4. Machine Learning (le test n'est évalué qu'une fois)
.\.venv\Scripts\python.exe ml\build_dataset.py
.\.venv\Scripts\python.exe ml\train_model.py
.\.venv\Scripts\python.exe ml\evaluate_test.py

# 5. Flux Kafka (broker apache/kafka:3.9.0, topic à une partition)
.\.venv\Scripts\python.exe stream\build_batch_view_db.py
.\.venv\Scripts\python.exe stream\consumer_scoring.py --run full --topic p02-full
.\.venv\Scripts\python.exe stream\producer_replay.py --run full --topic p02-full --rate 400
.\.venv\Scripts\python.exe stream\report_stream.py --run full
```

> Utiliser `docker compose stop` / `start` pour arrêter et relancer le cluster, jamais `down` : il efface HDFS.

## Garanties anti-fuite

- Découpage strictement chronologique (train 1-500, validation 501-600, test 601-743).
- Variables calculées uniquement avec des steps strictement antérieurs ; vue batch figée à `as_of = 500`.
- Le service rejette les événements de step inférieur ou égal à `as_of`.
- Seuils choisis sur la validation ; test évalué une seule fois ; scripts qui refusent d'écraser leurs sorties.

## Limites

Données simulées ; rappel de 0,39 (981 fraudes sur 1 600 non détectées) ; taux de fraude qui dérive
(0,09 % → 0,53 % → 1,55 %) ; 99,7 % des événements sans profil de compte (le système repose sur le profil par type) ;
latences mesurées sur un rejeu simulé à un seul nœud. Non réalisés : changement de version de la vue batch en cours de
flux, comparaison de cluster.

## Licence

Code : à choisir par les auteures. Données PaySim : CC BY-SA 4.0 (Lopez-Rojas, Elmir, Axelsson, EMSS 2016).
