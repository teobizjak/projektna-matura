import argparse
import gc
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap

from odstrani_tisino import izracunaj_intervale
from podnapisi import razdeli_besedilo, zapisi_srt
from dodaj_podnapise import filter_podnapisov


# Nastavitve koncnega videa
SIRINA = 1280
VISINA = 720
FPS = 30
VZORCENJE = 48000

TRAJANJE_UVODA = 3.0
TRAJANJE_VPRASANJA = 2.5
TRAJANJE_ZAKLJUCKA = 3.0
PRELIV = 0.4

BARVA_OZADJA = "0x131d2c"
BARVA_BESEDILA = "0xf3ede3"
BARVA_POUDARKA = "0xd2bb95"

MESECI = [
    "januar", "februar", "marec", "april", "maj", "junij",
    "julij", "avgust", "september", "oktober", "november", "december"
]


# ---------------------------------------------------------
# Stanje obdelave (bere ga app.py)
# ---------------------------------------------------------

class Stanje:

    def __init__(self, pot):
        self.pot = Path(pot) if pot else None
        self.zadnjic = 0

    def zapisi(self, stopnja, odstotek=None, vedno=True):

        print(stopnja if odstotek is None else f"{stopnja} {odstotek} %")

        if self.pot is None:
            return

        # Odstotke zapisujemo najvec enkrat na sekundo
        if not vedno and time.monotonic() - self.zadnjic < 1:
            return

        self.zadnjic = time.monotonic()

        zacasna = self.pot.with_name(self.pot.name + ".tmp")

        try:
            zacasna.write_text(
                json.dumps(
                    {"stopnja": stopnja, "odstotek": odstotek},
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )
            os.replace(zacasna, self.pot)
        except OSError:
            pass


# ---------------------------------------------------------
# Podatki o posnetku
# ---------------------------------------------------------

def podatki_posnetka(pot):

    rezultat = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries",
            "format=duration:stream=codec_type",
            "-of", "json",
            str(pot)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    podatki = json.loads(rezultat.stdout)

    vrste = [
        tok.get("codec_type")
        for tok in podatki.get("streams", [])
    ]

    if "video" not in vrste:
        raise ValueError(f"Posnetek nima slike: {Path(pot).name}")

    try:
        trajanje = float(podatki["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        trajanje = None

    # Posnetki iz brskalnika (webm) pogosto nimajo zapisanega trajanja
    if not trajanje or trajanje <= 0:
        trajanje = trajanje_iz_paketov(pot)

    return trajanje, "audio" in vrste


def trajanje_iz_paketov(pot):

    rezultat = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "packet=pts_time,duration_time",
            "-of", "csv=p=0",
            str(pot)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    konec = 0.0

    for vrstica in rezultat.stdout.splitlines():

        deli = vrstica.strip().strip(",").split(",")

        try:
            zacetek = float(deli[0])
        except (ValueError, IndexError):
            continue

        try:
            dolzina = float(deli[1])
        except (ValueError, IndexError):
            dolzina = 0.0

        konec = max(konec, zacetek + dolzina)

    if konec <= 0:
        raise ValueError(f"Trajanja ni mogoce dolociti: {Path(pot).name}")

    return konec


def na_slicico(cas, navzgor=False):

    # Zaokrozevanje na celo slicico, da se casi tocno ujemajo
    funkcija = math.ceil if navzgor else math.floor
    return funkcija(round(cas * FPS, 6)) / FPS


# ---------------------------------------------------------
# Casi besed na koncni casovnici
# ---------------------------------------------------------

def preslikaj_cas(cas, intervali, zamik):

    # intervali: [(zacetek, konec, zacetek_na_casovnici)]
    for zacetek, konec, nov_zacetek in intervali:
        if cas < konec:
            return zamik + nov_zacetek + max(0.0, cas - zacetek)

    zacetek, konec, nov_zacetek = intervali[-1]
    return zamik + nov_zacetek + (konec - zacetek)


def preslikaj_segmente(segmenti, intervali, zamik):

    preslikani = []

    for segment in segmenti:

        besede = []

        for beseda in segment["besede"]:

            if beseda["zacetek"] is None or beseda["konec"] is None:
                continue

            zacetek = preslikaj_cas(beseda["zacetek"], intervali, zamik)
            konec = preslikaj_cas(beseda["konec"], intervali, zamik)

            besede.append({
                "beseda": beseda["beseda"],
                "zacetek": zacetek,
                "konec": max(konec, zacetek)
            })

        preslikani.append({
            "zacetek": preslikaj_cas(segment["zacetek"], intervali, zamik),
            "konec": preslikaj_cas(segment["konec"], intervali, zamik),
            "besedilo": segment["besedilo"],
            "besede": besede
        })

    return preslikani


def podaljsaj_podnapise(podnapisi, meja):

    # Kratki podnapisi ostanejo na zaslonu vsaj 1,2 s,
    # kratke vrzeli med njimi pa zapolnimo (ne cez konec odgovora)
    for i, podnapis in enumerate(podnapisi):

        naslednji = (
            podnapisi[i + 1]["zacetek"]
            if i + 1 < len(podnapisi)
            else meja
        )

        konec = max(podnapis["konec"], podnapis["zacetek"] + 1.2)

        if naslednji - konec < 0.8:
            konec = naslednji

        podnapis["konec"] = max(
            podnapis["zacetek"] + 0.1,
            min(konec, naslednji, meja)
        )

    return podnapisi


# ---------------------------------------------------------
# Kartice z besedilom (uvod, vprasanja, zakljucek)
# ---------------------------------------------------------

def najdi_pisavo(krepka=True):

    ime = "Liberation Sans:bold" if krepka else "Liberation Sans"

    try:
        pot = subprocess.run(
            ["fc-match", "-f", "%{file}", ime],
            capture_output=True,
            text=True,
            check=True
        ).stdout.strip()

        if pot and Path(pot).is_file():
            return Path(pot)

    except (OSError, subprocess.CalledProcessError):
        pass

    imena = (
        ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"]
        if krepka
        else ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"]
    )

    for ime_datoteke in imena:
        for pot in Path("/usr/share/fonts").rglob(ime_datoteke):
            return pot

    return None


def filter_kartice(vrstice, trajanje, mapa, oznaka, stevec):

    # vrstice: [(besedilo, velikost, barva, krepka)]
    deli = [
        f"color=c={BARVA_OZADJA}:s={SIRINA}x{VISINA}"
        f":r={FPS}:d={trajanje}",
        "format=yuv420p"
    ]

    razmiki = [round(velikost * 1.3) for _, velikost, _, _ in vrstice]
    visina = sum(razmiki) + 34
    y = (VISINA - visina) // 2

    # Kratka crta v barvi poudarka nad besedilom
    deli.append(
        f"drawbox=x={(SIRINA - 56) // 2}:y={y}:w=56:h=4"
        f":color={BARVA_POUDARKA}:t=fill"
    )

    y += 34

    for (besedilo, velikost, barva, krepka), razmik in zip(vrstice, razmiki):

        if besedilo:

            ime = f"besedilo_{stevec[0]}.txt"
            stevec[0] += 1

            (mapa / ime).write_text(besedilo, encoding="utf-8")

            pisava = "pisava_krepka.ttf" if krepka else "pisava.ttf"

            if (mapa / pisava).is_file():
                vir_pisave = f"fontfile={pisava}"
            else:
                vir_pisave = "font=Sans"

            deli.append(
                f"drawtext={vir_pisave}:textfile={ime}:expansion=none"
                f":fontsize={velikost}:fontcolor={barva}"
                f":x=(w-text_w)/2:y={y}"
            )

        y += razmik

    deli.append(f"fade=t=in:st=0:d={PRELIV}")
    deli.append(f"fade=t=out:st={trajanje - PRELIV}:d={PRELIV}")
    deli.append("setsar=1")

    return [
        ",".join(deli) + f"[{oznaka}v]",
        f"anullsrc=r={VZORCENJE}:cl=stereo,"
        f"atrim=duration={trajanje}[{oznaka}a]"
    ]


def vrstice_vprasanja(stevilka, besedilo):

    velikost, sirina = 56, 30

    if len(wrap(besedilo, sirina)) > 4:
        velikost, sirina = 42, 40

    return [
        (f"VPRAŠANJE {stevilka}", 26, BARVA_POUDARKA, True),
        ("", 10, BARVA_BESEDILA, False),
        *[
            (vrstica, velikost, BARVA_BESEDILA, True)
            for vrstica in wrap(besedilo, sirina)
        ]
    ]


def vrstice_uvoda(ime_skupine, datum):

    naslov = f"Spomini — {ime_skupine}" if ime_skupine else "Spomini"

    return [
        ("TRENUTKI ZA VEDNO", 24, BARVA_POUDARKA, True),
        ("", 10, BARVA_BESEDILA, False),
        *[
            (vrstica, 64, BARVA_BESEDILA, True)
            for vrstica in wrap(naslov, 30)
        ],
        ("", 6, BARVA_BESEDILA, False),
        (datum, 30, BARVA_BESEDILA, False)
    ]


def vrstice_zakljucka():

    return [
        ("Hvala za vse spomine.", 60, BARVA_BESEDILA, True),
        ("", 10, BARVA_BESEDILA, False),
        ("TRENUTKI ZA VEDNO", 24, BARVA_POUDARKA, True)
    ]


def danasnji_datum():

    danes = date.today()
    return f"{danes.day}. {MESECI[danes.month - 1]} {danes.year}"


# ---------------------------------------------------------
# Montaza
# ---------------------------------------------------------

def zdruzi_posnetke(poti_posnetkov, izhodna_pot, opis=None, pot_stanja=None):

    opis = opis or {}
    stanje = Stanje(pot_stanja)

    izhodna_pot = Path(izhodna_pot).resolve()
    izhodna_pot.parent.mkdir(parents=True, exist_ok=True)

    poti_posnetkov = [Path(pot).resolve() for pot in poti_posnetkov]

    if not poti_posnetkov:
        raise ValueError("Ni posnetkov za montazo.")

    vprasanja = opis.get("vprasanja") or []
    kartice = bool(opis)

    stanje.zapisi("Pripravljam posnetke")

    # 1. Trajanje posnetkov in preverjanje zvoka
    podatki = [podatki_posnetka(pot) for pot in poti_posnetkov]

    # 2. AI prepoznava govora (za vsak posnetek samo enkrat)
    stanje.zapisi("Nalagam model za prepoznavo govora")

    import prepoznava_govora

    vsi_segmenti = []

    for i, (pot, (trajanje, ima_zvok)) in enumerate(
        zip(poti_posnetkov, podatki), start=1
    ):

        stanje.zapisi(f"Prepoznavam govor {i}/{len(poti_posnetkov)}")

        if not ima_zvok:
            print("Posnetek nima zvoka.")
            vsi_segmenti.append([])
            continue

        vsi_segmenti.append(prepoznava_govora.prepoznaj_govor(pot))

    # AI model ni vec potreben: sprostimo pomnilnik pred zapisom videa
    prepoznava_govora.model = None
    gc.collect()

    stanje.zapisi("Sestavljam video", 0)

    with TemporaryDirectory() as zacasna_mapa:

        mapa = Path(zacasna_mapa)

        if kartice:
            for krepka, ime in ((True, "pisava_krepka.ttf"), (False, "pisava.ttf")):
                pisava = najdi_pisavo(krepka)
                if pisava:
                    shutil.copyfile(pisava, mapa / ime)

        filtri = []
        deli = []
        stevec = [0]
        cas = 0.0
        podnapisi = []

        def dodaj_kartico(vrstice, trajanje):

            nonlocal cas

            oznaka = f"k{len(deli)}"
            filtri.extend(
                filter_kartice(vrstice, trajanje, mapa, oznaka, stevec)
            )
            deli.append(oznaka)
            cas += trajanje

        if kartice:
            dodaj_kartico(
                vrstice_uvoda(opis.get("skupina"), danasnji_datum()),
                TRAJANJE_UVODA
            )

        for i, (pot, (trajanje, ima_zvok), segmenti) in enumerate(
            zip(poti_posnetkov, podatki, vsi_segmenti)
        ):

            if kartice and i < len(vprasanja) and vprasanja[i]:
                dodaj_kartico(
                    vrstice_vprasanja(i + 1, vprasanja[i]),
                    TRAJANJE_VPRASANJA
                )

            # 3. Deli posnetka z govorom (brez dolgih tisin)
            konec_posnetka = na_slicico(trajanje)

            intervali = []

            for zacetek, konec in izracunaj_intervale(segmenti, trajanje):

                zacetek = na_slicico(zacetek)
                konec = min(na_slicico(konec, navzgor=True), konec_posnetka)

                if konec - zacetek >= 1 / FPS:
                    intervali.append((zacetek, konec))

            # Brez zaznanega govora obdrzimo cel posnetek
            if not intervali:
                intervali = [(0.0, konec_posnetka)]

            casovnica = []
            skupaj = 0.0

            for zacetek, konec in intervali:
                casovnica.append((zacetek, konec, skupaj))
                skupaj += konec - zacetek

            # 4. Casi besed na koncni casovnici
            podnapisi.extend(podaljsaj_podnapise(
                razdeli_besedilo(
                    preslikaj_segmente(segmenti, casovnica, cas)
                ),
                cas + skupaj
            ))

            # 5. Rezanje in poenotenje slike ter zvoka
            n = len(intervali)

            filtri.append(
                f"[{i}:v]" + (f"split={n}" if n > 1 else "null")
                + "".join(f"[p{i}v{j}]" for j in range(n))
            )

            if ima_zvok:
                filtri.append(
                    f"[{i}:a]aresample={VZORCENJE},"
                    f"aformat=sample_rates={VZORCENJE}"
                    ":channel_layouts=stereo,"
                    + (f"asplit={n}" if n > 1 else "anull")
                    + "".join(f"[p{i}a{j}]" for j in range(n))
                )

            for j, (zacetek, konec) in enumerate(intervali):

                dolzina = round(konec - zacetek, 6)
                oznaka = f"d{i}_{j}"

                filtri.append(
                    f"[p{i}v{j}]trim=start={zacetek}:end={konec},"
                    f"setpts=PTS-{zacetek}/TB,"
                    f"fps={FPS}:start_time=0,"
                    f"scale={SIRINA}:{VISINA}"
                    ":force_original_aspect_ratio=decrease"
                    ":force_divisible_by=2,"
                    f"pad={SIRINA}:{VISINA}:(ow-iw)/2:(oh-ih)/2:color=black,"
                    "setsar=1,format=yuv420p,"
                    f"trim=end={dolzina}[{oznaka}v]"
                )

                if ima_zvok:
                    filtri.append(
                        f"[p{i}a{j}]atrim=start={zacetek}:end={konec},"
                        "asetpts=PTS-STARTPTS,"
                        f"apad=whole_dur={dolzina},"
                        f"atrim=end={dolzina}[{oznaka}a]"
                    )
                else:
                    filtri.append(
                        f"anullsrc=r={VZORCENJE}:cl=stereo,"
                        f"atrim=duration={dolzina}[{oznaka}a]"
                    )

                deli.append(oznaka)

            cas += skupaj

        if kartice:
            dodaj_kartico(vrstice_zakljucka(), TRAJANJE_ZAKLJUCKA)

        # 6. Zdruzevanje in podnapisi v enem koraku
        filtri.append(
            "".join(f"[{d}v][{d}a]" for d in deli)
            + f"concat=n={len(deli)}:v=1:a=1[zv][za]"
        )

        if podnapisi:
            zapisi_srt(podnapisi, mapa / "podnapisi.srt")
            filtri.append(f"[zv]{filter_podnapisov('podnapisi.srt')}[izv]")
        else:
            filtri.append("[zv]null[izv]")

        (mapa / "filter.txt").write_text(
            ";\n".join(filtri), encoding="utf-8"
        )

        zacasni_izhod = izhodna_pot.with_name(
            izhodna_pot.stem + ".delno.mp4"
        )

        ukaz = ["ffmpeg", "-y", "-nostdin", "-nostats", "-loglevel", "error"]

        for pot in poti_posnetkov:
            ukaz += ["-i", str(pot)]

        ukaz += [
            "-filter_complex_script", "filter.txt",
            "-map", "[izv]",
            "-map", "[za]",
            "-c:v", "libx264",
            "-preset", os.environ.get("FFMPEG_PRESET", "fast"),
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-c:a", "aac",
            "-b:a", "160k",
            "-movflags", "+faststart",
            "-progress", "pipe:1",
            str(zacasni_izhod)
        ]

        # 7. En sam zapis videa z merjenjem napredka
        napake = mapa / "ffmpeg.log"

        try:

            with open(napake, "w", encoding="utf-8") as dnevnik:

                proces = subprocess.Popen(
                    ukaz,
                    cwd=mapa,
                    stdout=subprocess.PIPE,
                    stderr=dnevnik,
                    text=True
                )

                for vrstica in proces.stdout:

                    kljuc, _, vrednost = vrstica.strip().partition("=")

                    if kljuc == "out_time_us" and vrednost.isdigit() and cas:
                        odstotek = min(
                            99, int(int(vrednost) / 1e6 / cas * 100)
                        )
                        stanje.zapisi("Sestavljam video", odstotek, vedno=False)

                proces.wait()

            if proces.returncode != 0:
                print(napake.read_text(encoding="utf-8")[-4000:], file=sys.stderr)
                raise RuntimeError("ffmpeg ni uspel sestaviti videa.")

            os.replace(zacasni_izhod, izhodna_pot)

        finally:
            zacasni_izhod.unlink(missing_ok=True)

    stanje.zapisi("Sestavljam video", 100)

    print("Koncni video je pripravljen!")
    print(izhodna_pot)


if __name__ == "__main__":

    # Uporaba: python montaza.py <izhod> <posnetek1> ... <posnetek5>
    parser = argparse.ArgumentParser(description="AI montaza posnetkov")
    parser.add_argument("izhod")
    parser.add_argument("posnetki", nargs="+")
    parser.add_argument("--opis", help="JSON s skupino in vprasanji")
    parser.add_argument("--stanje", help="JSON datoteka za napredek")

    argumenti = parser.parse_args()

    zdruzi_posnetke(
        argumenti.posnetki,
        argumenti.izhod,
        json.loads(argumenti.opis) if argumenti.opis else None,
        argumenti.stanje
    )
