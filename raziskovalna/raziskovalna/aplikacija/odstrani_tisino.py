import os
import subprocess
from pathlib import Path
from prepoznava_govora import prepoznaj_govor


def izracunaj_intervale(segmenti, trajanje=None):

    # Deli posnetka, ki jih obdrzimo (govor z 0,3 s roba)
    intervali = []

    for segment in segmenti:

        zacetek = max(0, segment["zacetek"] - 0.3)
        konec = segment["konec"] + 0.3

        if trajanje is not None:
            konec = min(konec, trajanje)

        if konec <= zacetek:
            continue

        # Ohrani naravne premore, krajše od 1,5 sekunde
        if intervali and zacetek - intervali[-1][1] < 1.5:
            intervali[-1][1] = max(intervali[-1][1], konec)
        else:
            intervali.append([zacetek, konec])

    return intervali


def odstrani_tisino(pot_videa, izhodna_pot):

    segmenti = prepoznaj_govor(pot_videa)

    if not segmenti:
        print("Govor ni bil zaznan.")
        return

    intervali = izracunaj_intervale(segmenti)

    filtri = []

    for i, (zacetek, konec) in enumerate(intervali):

        filtri.append(
            f"[0:v]trim=start={zacetek}:end={konec},"
            f"setpts=PTS-STARTPTS[v{i}]"
        )

        filtri.append(
            f"[0:a]atrim=start={zacetek}:end={konec},"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )

    povezave = "".join(
        f"[v{i}][a{i}]" for i in range(len(intervali))
    )

    filtri.append(
        f"{povezave}concat=n={len(intervali)}:"
        "v=1:a=1[v][a]"
    )

    ukaz = [
        "ffmpeg", "-y",
        "-i", str(pot_videa),
        "-filter_complex", ";".join(filtri),
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", os.environ.get("FFMPEG_PRESET", "fast"),
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(izhodna_pot)
    ]

    subprocess.run(ukaz, check=True)

    print("Video je uspesno obdelan!")


if __name__ == "__main__":

    pot = input("Vnesi pot do videoposnetka: ").strip().strip('"')

    izhod = Path(pot).with_name("video_brez_tisine.mp4")

    odstrani_tisino(pot, izhod)