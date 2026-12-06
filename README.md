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

Stato: dal 06/12/2026 il brief serale ufficiale gira in cloud; sul PC resta solo l'allineamento del calendario Garmin.

## Withings (peso)
`scripts/withings_weight.py` legge le pesate dall'API ufficiale Withings e sostituisce MyFitnessPal per il cloud.
Il refresh token Withings ruota a ogni rinnovo: lo script lo riscrive in `withings_token.json`, che chi esegue deve conservare.

## Analisi e consegna (copiati dal PC il 02/12/2026)
`tcx_analyze.py`, `metrics_advanced.py`, `peso_analyze.py`, `make_trainer_artifact.py`, `trainer_esercizi.py`, `make_brief_html.py`.

## Cloud
- `cloud/garmin_restore.py`: ricrea i token Garmin dalla variabile GARMIN_TOKENS_B64.
- `cloud/prova_minima.md`: prova tecnica (superata il 02/12/2026).
- `cloud/brief_serale_cloud.md`: brief serale UFFICIALE dal 06/12/2026 (pagina ufficiale, file vivi su Drive sostituiti con la regola del punto 0).
- `cloud/comandi_telefono.md`: procedura dei comandi da telefono (copia su Drive in pers-trainer).
