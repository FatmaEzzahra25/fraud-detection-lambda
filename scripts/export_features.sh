#!/bin/bash
# Exporte depuis HDFS les sorties MR2 utiles au ML (a lancer DANS le container namenode).
set -e
OUT=/tmp/export
rm -rf $OUT && mkdir -p $OUT

# Profils par compte : on ne garde que les lignes AVEC historique (has_history=1 -> derniere colonne = 1)
hdfs dfs -cat '/p02/mr2/features_history/part-r-*' | grep ',1$' > $OUT/account_features_with_history.csv
# Profils par type (reference globale) : toutes les lignes (~2 500)
hdfs dfs -cat '/p02/mr2_type/features_history/part-r-*' > $OUT/type_features.csv
# Vues batch gelees (as_of=500) : celles que le scoring utilisera
hdfs dfs -cat '/p02/mr2_type/batch_view/part-r-*' > $OUT/type_view.csv
hdfs dfs -cat '/p02/mr2/batch_view/part-r-*'      > $OUT/account_view.csv
hdfs dfs -cat '/p02/mr2/quality/counters.txt'     > $OUT/mr2_counters.txt

wc -l $OUT/*.csv
