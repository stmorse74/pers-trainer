# pers-trainer

Script del trainer personale (progetto pers-trainer di The Core Personale).

- `scripts/garmin_tcx_export.py`: TCX delle attività recenti da Garmin Connect
- `scripts/garmin_fit_download.py`: FIT originali delle corse (dinamiche di corsa)
- `scripts/garmin_wellness.py`: sonno, HRV, FC a riposo, Body Battery, stress, SpO2
- `scripts/mfp_weight_export.py`: pesate da MyFitnessPal in peso.csv

Regole (DEC-015, DEC-017):
- niente credenziali, token o cookie nel repository: solo nei segreti dell'ambiente cloud;
- niente dati personali (csv, fit, tcx): stanno su Google Drive;
- niente contenuti di lavoro.

Stato: copia degli script del PC, non ancora adattati al cloud. Il sistema ufficiale resta quello sul PC fino al superamento della prova in parallelo.

## Withings (peso)
`scripts/withings_weight.py` legge le pesate dall'API ufficiale Withings e sostituisce MyFitnessPal per il cloud.
Il refresh token Withings ruota a ogni rinnovo: lo script lo riscrive in `withings_token.json`, che chi esegue deve conservare.
