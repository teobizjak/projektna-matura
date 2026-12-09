import os
import subprocess
from pathlib import Path


# Oblikovanje podnapisov - belo besedilo s senco
STIL = (
    "FontName=Arial,"
    "FontSize=22,"
    "PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H40000000,"
    "BackColour=&H80000000,"
    "BorderStyle=1,"
    "Outline=1.5,"
    "Shadow=0.5,"
    "Alignment=2,"
    "MarginV=25"
)


def filter_podnapisov(ime_datoteke):

    # Ime datoteke brez posebnih znakov; ffmpeg zazenemo v njeni mapi
    return f"subtitles='{ime_datoteke}':force_style='{STIL}'"


def dodaj_podnapise(pot_videa, pot_podnapisov, izhodna_pot):

    pot_videa = Path(pot_videa).resolve()
    pot_podnapisov = Path(pot_podnapisov).resolve()
    izhodna_pot = Path(izhodna_pot).resolve()

    ukaz = [
        "ffmpeg", "-y",
        "-i", str(pot_videa),
        "-vf",
        filter_podnapisov(pot_podnapisov.name),
        "-c:v", "libx264",
        "-preset", os.environ.get("FFMPEG_PRESET", "fast"),
        "-crf", "18",
        "-c:a", "copy",
        str(izhodna_pot)
    ]

    subprocess.run(
        ukaz,
        cwd=pot_podnapisov.parent,
        check=True
    )

    print("Podnapisi so uspesno dodani!")


if __name__ == "__main__":

    pot = input("Vnesi pot do videoposnetka: ").strip().strip('"')

    video = Path(pot)
    podnapisi = video.with_suffix(".srt")
    izhod = video.with_name("video_s_podnapisi.mp4")

    dodaj_podnapise(video, podnapisi, izhod)