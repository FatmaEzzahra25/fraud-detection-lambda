# Tableau de bord (Streamlit)

Lecture seule : il lit `results/`, `serving/`, `logs/` et `models/`, qui ne sont pas dans le dépôt.
Il faut donc d'abord lancer la chaîne complète (batch, ML, rejeu Kafka).

Depuis la racine du projet :

    .\.venv\Scripts\python.exe -m pip install -r dashboard\requirements.txt
    .\.venv\Scripts\python.exe -m streamlit run dashboard\app.py

Les couleurs sont dans `PALETTE` (en haut de `app.py`) et dans `.streamlit/config.toml`.