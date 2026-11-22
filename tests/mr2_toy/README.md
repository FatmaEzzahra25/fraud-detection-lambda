# Jeu de jouet MR2 (tests T03 + T04)

Parametres : `p02.window=2`, `p02.as.of.step=10`, `p02.view.version=v1`.
Entree = format de sortie MR1 : `entite,step,n,somme,moyenne,max,nPAY,nTRANSFER,nCASH_OUT,nCASH_IN,nDEBIT`.

## Definitions
- `features_history` (une ligne par (entite, step)) :
  `entite,step,n_w,somme_w,n_hist,somme_hist,moyenne_hist,max_hist,taux_TC_hist,dernier_step_passe,has_history`
  - `*_w` : steps dans [step-window, step-1] ; `*_hist` : TOUS les steps < step (strictement passes).
  - Sans historique : champs VIDES et `has_history=0` (jamais de zero fictif).
  - taux_TC = (nb TRANSFER + nb CASH_OUT) / nb transactions.
- `batch_view` (gele a `as.of.step`) :
  `entite,as_of_step,n_hist,somme_hist,moyenne_hist,max_hist,taux_TC_hist,dernier_step,n_w,somme_w,version`
  - `*_hist` : steps <= as_of ; `*_w` : [as_of-window+1, as_of].

## Calcul a la main (window = 2)
Compte A : (1: n=2, 30.00, max 20, TC=1) ; (2: n=1, 100.00, max 100, TC=1) ; (4: n=3, 60.00, max 40, TC=0)
| ligne | calcul |
|---|---|
| A@1 | aucun step < 1 -> manquant, has_history=0 |
| A@2 | passe = {1} : n_hist=2, somme 30.00, moyenne 15.0000, max 20.00, taux 1/2=0.5000, dernier 1 ; fenetre [0,1] = {1} -> n_w=2, 30.00 |
| A@4 | passe = {1,2} : n_hist=3, somme 130.00, moyenne 43.3333, max 100.00, taux 2/3=0.6667, dernier 2 ; fenetre [2,3] = {2} (step 3 absent, step 1 hors fenetre) -> n_w=1, 100.00 |
| B@3 | aucun passe -> manquant |
| C@1 | aucun passe -> manquant |
| C@9 | passe = {1} : n_hist=1, 7.00, moyenne 7.0000, max 7.00, taux 0/1=0.0000, dernier 1 ; fenetre [7,8] vide -> n_w=0, 0.00 |

Vue batch (as_of=10, fenetre [9,10]) :
- A : steps 1,2,4 -> n=6, somme 190.00, moyenne 31.6667, max 100.00, taux 2/6=0.3333, dernier 4, n_w=0, 0.00
- B : n=1, 5.00, 5.0000, 5.00, taux 0.0000, dernier 3, n_w=0
- C : steps 1,9 -> n=3, somme 57.00, moyenne 19.0000, max 30.00, taux 2/3=0.6667, dernier 9, fenetre {9} -> n_w=2, 50.00

## Compteurs attendus
RECORDS_READ=8, VALID_RECORDS=6, REJECTED_BAD_STEP=1, REJECTED_WRONG_FIELD_COUNT=1,
ENTITIES=3, FEATURE_ROWS=6, FEATURE_ROWS_NO_HISTORY=3, SNAPSHOT_ROWS=3.

## Test anti-fuite T03 (sur le cluster)
`toy_mr1_modified.csv` change UNIQUEMENT la ligne (A, step 4) : n=9, somme 900.00, max 500.00.
Apres execution des deux jeux :
- `features_history` doit etre **strictement identique** (les caracteristiques d'un step ne dependent
  que des steps strictement anterieurs ; modifier le step 4 ne change meme pas la ligne `A,4`) ;
- `batch_view` (gele a as_of=10, donc APRES le step 4) est la seule sortie qui change, et seulement pour A.
