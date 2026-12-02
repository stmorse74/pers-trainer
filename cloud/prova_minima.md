# Prova minima nel cloud (DEC-015)

Istruzioni per l'attività pianificata di prova. Scrive SOLO in pers-trainer/cloud-test su Google Drive.
Non tocca peso.csv, wellness.csv, l'artefatto ufficiale né altri file del trainer sul PC.

1. `python -m pip install -r requirements.txt` (non `pip`: punta a un altro interprete)
2. `python cloud/garmin_restore.py`
3. `python scripts/garmin_fit_download.py --days 3 --out-dir /tmp/fit`
4. Withings: leggi con il connettore Google Drive il file più recente in pers-trainer/_auth il cui nome
   inizia con withings_token, salvalo come /tmp/withings_token.json, poi
   `python scripts/withings_weight.py --csv /tmp/peso_cloud.csv --token-file /tmp/withings_token.json`
5. Con il connettore Google Drive, nella cartella pers-trainer/cloud-test (creala se manca):
   - carica un FIT da /tmp/fit (se ce n'è almeno uno);
   - carica /tmp/peso_cloud.csv;
   - carica /tmp/withings_token.json in pers-trainer/_auth con nome withings_token_<AAAAMMGG_HHMM>.json
     (il refresh token è cambiato: senza questo passo il giro successivo fallisce);
   - crea esito_<AAAAMMGG_HHMM>.md con: esito di ogni passo, eventuali domini bloccati o errori 429,
     numero di FIT e di pesate. Nessuna credenziale nel file.
6. Non stampare mai token o secret nel log della sessione.
