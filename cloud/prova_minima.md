# Prova minima nel cloud (DEC-015)

Istruzioni per l'attività pianificata di prova. SCRATCH è la cartella scratchpad della sessione indicata nel system prompt: usala al posto di /tmp, perché il caricamento su Drive per riferimento funziona solo da lì. Scrive SOLO in pers-trainer/cloud-test su Google Drive.
Non tocca peso.csv, wellness.csv, l'artefatto ufficiale né altri file del trainer sul PC.

1. `python -m pip install -r requirements.txt` (non `pip`: punta a un altro interprete)
2. `python cloud/garmin_restore.py`
3. `python scripts/garmin_fit_download.py --days 3 --out-dir SCRATCH/fit`
4. Withings: leggi con il connettore Google Drive il file più recente in pers-trainer/_auth il cui nome
   inizia con withings_token, salvalo come SCRATCH/withings_token.json, poi
   `python scripts/withings_weight.py --csv SCRATCH/peso_cloud.csv --token-file SCRATCH/withings_token.json`
5. Con il connettore Google Drive, nella cartella pers-trainer/cloud-test (creala se manca):
   - carica un FIT da SCRATCH/fit (se ce n'è almeno uno);
   - carica SCRATCH/peso_cloud.csv;
   - carica SCRATCH/withings_token.json in pers-trainer/_auth con nome withings_token_<AAAAMMGG_HHMM>.json
     (il refresh token è cambiato: senza questo passo il giro successivo fallisce);
   - crea esito_<AAAAMMGG_HHMM>.md con: esito di ogni passo, eventuali domini bloccati o errori 429,
     numero di FIT e di pesate. Nessuna credenziale nel file.
6. Non stampare mai token o secret nel log della sessione.

7. In pers-trainer/_auth metti nel cestino i file withings_token_*.json creati dai giri precedenti, tenendo il più recente appena caricato.
