# Jeu de jouet MR1 (test T02)

Lancer avec `p02.min.step=1` et `p02.max.step=500`. Format de sortie :
`compte,step,n,somme,moyenne,max,n_PAYMENT,n_TRANSFER,n_CASH_OUT,n_CASH_IN,n_DEBIT`

## Calcul a la main
| (compte, step) | transactions | n | somme | moyenne | max |
|---|---|---|---|---|---|
| (C_A,1) | 100.50 PAYMENT, 250.00 TRANSFER, 49.50 PAYMENT | 3 | 400.00 | 400/3 = 133.3333 | 250.00 |
| (C_A,2) | 300.00 CASH_OUT | 1 | 300.00 | 300.0000 | 300.00 |
| (C_B,1) | 20.00 PAYMENT | 1 | 20.00 | 20.0000 | 20.00 |
| (C_B,3) | 1000.00 CASH_IN, 15.25 DEBIT, 0.75 CASH_IN | 3 | 1016.00 | 1016/3 = 338.6667 | 1000.00 |
| (C_C,5) | 5000.00 TRANSFER, 5000.00 CASH_OUT (isFraud=1, ignore) | 2 | 10000.00 | 5000.0000 | 5000.00 |

## Lignes ecartees attendues
- event 11 : step 600 > 500 -> OUT_OF_WINDOW = 1 (garde-fou anti-fuite)
- event 12 : montant negatif -> REJECTED_NEGATIVE_AMOUNT = 1
- event 13 : 5 champs -> REJECTED_WRONG_FIELD_COUNT = 1
- event 14 : type FOO -> REJECTED_UNKNOWN_TYPE = 1
- en-tete : HEADER_SKIPPED = 1 ; RECORDS_READ = 15 ; VALID_RECORDS = 10 ; GROUPS_OUT = 5 ; GROUPS_SINGLE_TX = 2
