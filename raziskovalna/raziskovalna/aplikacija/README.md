# Trenutki za vedno

Spletna aplikacija za spominske videe. Uporabnik izbere osebo (starš, brat/sestra,
stari starši ...), potrdi soglasje in v brskalniku posname pet odgovorov na
vprašanja (do 90 sekund na odgovor). Vprašanja lahko pred snemanjem uredi in
pred montažo vse odgovore pregleda ter katerega posname ponovno.

Strežnik (Flask) nato:

1. vsak posnetek enkrat pretvori v besedilo s faster-whisper (slovenščina, časi besed),
2. odreže daljše tišine (premori, krajši od 1,5 s, ostanejo),
3. v enem samem ffmpeg koraku sestavi video: uvodna kartica, kartica z vprašanjem
   pred vsakim odgovorom, odgovori (1280x720, 30 fps), zaključna kartica in
   vžgani slovenski podnapisi.

Končni video se prenese s povezavo ali QR kodo. Posnetki in videi se po 24 urah
samodejno izbrišejo.

## Zagon na svojem računalniku

Potrebno: Python 3.11 in ffmpeg (z libass in freetype, kar imajo običajne različice).

```bash
pip install -r requirements.txt
```

```bash
python app.py
```

Stran je na naslovu <http://127.0.0.1:5000>. Kamera v brskalniku deluje samo na
`localhost` ali prek HTTPS.

Prvi zagon montaže prenese AI model (privzeto `large-v3-turbo`, približno 1,6 GB).
Za hitro preizkušanje uporabi manjši model:

```bash
WHISPER_MODEL=tiny python app.py
```

Montažo lahko poženeš tudi brez strežnika:

```bash
python montaza.py izhod.mp4 odgovor1.webm odgovor2.webm odgovor3.webm odgovor4.webm odgovor5.webm
```

## Okoljske spremenljivke

| Spremenljivka     | Privzeto         | Pomen |
|-------------------|------------------|-------|
| `DATA_DIR`        | mapa aplikacije  | Mapa za `uploads/`, `outputs/` in bazo `spomini.db`. Ko je nastavljena, se vklopi tudi brisanje starih datotek. |
| `MAX_DATA_MB`     | `1500`           | Največ prostora za posnetke in videe (MB). |
| `RETENTION_HOURS` | `24`             | Po koliko urah se posnetki, videi in opravila izbrišejo. |
| `WHISPER_MODEL`   | `large-v3-turbo` | Model faster-whisper (npr. `tiny`, `small`, `large-v3-turbo`). |
| `WHISPER_THREADS` | `0` (samodejno)  | Število niti za prepoznavo govora. |
| `FFMPEG_PRESET`   | `fast`           | Preset za libx264 (`ultrafast` ... `slow`); hitrejši preset pomeni hitrejšo montažo in večjo datoteko. |

## Strežnik (Docker in gunicorn)

Gunicorn mora teči z **enim delavcem** (in več nitmi), ker se opravila montaže
obdelujejo v eni vrsti znotraj tega procesa. Zaženemo ga iz mape aplikacije:

```bash
gunicorn -w 1 --threads 4 -b 0.0.0.0:8000 app:app
```

V mapi je `Dockerfile` (Python 3.11, ffmpeg, `fonts-liberation`, gunicorn).
Podatki in prenesen AI model so v volumnu `/data`, zato ostanejo tudi po ponovni gradnji:

```bash
docker build -t trenutki .
```

```bash
docker run -d --name trenutki --restart unless-stopped --cpus 0.7 --memory 2.5g -p 8000:8000 -v trenutki-podatki:/data -e WHISPER_THREADS=1 trenutki
```

Opravila montaže so shranjena v SQLite (`spomini.db`), zato ponovni zagon
strežnika ne izgubi čakajočih ali končanih videov: prekinjena montaža se ob
zagonu znova uvrsti v vrsto. V vrsti lahko čaka največ 5 montaž, nato strežnik
vrne 503.

## Datoteke

- `app.py`: spletni strežnik, nalaganje posnetkov, vrsta montaž, prenos
- `montaza.py`: prepoznava govora, rezanje tišine, kartice in podnapisi v enem ffmpeg koraku
- `prepoznava_govora.py`: faster-whisper
- `odstrani_tisino.py`: izračun delov posnetka z govorom
- `podnapisi.py`: razdelitev besed v podnapise (SRT)
- `dodaj_podnapise.py`: slog podnapisov
- `vprasanja.py`: privzeta vprašanja za vsako skupino
- `templates/`, `static/`: spletna stran
