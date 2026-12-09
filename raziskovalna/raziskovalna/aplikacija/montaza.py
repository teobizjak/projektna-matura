import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from moviepy import VideoFileClip, concatenate_videoclips

from odstrani_tisino import odstrani_tisino
from podnapisi import ustvari_podnapise
from dodaj_podnapise import dodaj_podnapise


def zdruzi_posnetke(poti_posnetkov, izhodna_pot):

    posnetki = []
    koncni_video = None

    izhodna_pot = Path(izhodna_pot).resolve()

    izhodna_pot.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with TemporaryDirectory() as zacasna_mapa:

        mapa = Path(zacasna_mapa)

        try:

            # 1. AI odstranjevanje tisine

            print("AI odstranjuje tisino...")

            for i, pot in enumerate(poti_posnetkov):

                obdelan_video = mapa / f"obdelan_{i}.mp4"

                odstrani_tisino(
                    str(pot),
                    str(obdelan_video)
                )

                if obdelan_video.exists():
                    posnetek = VideoFileClip(
                        str(obdelan_video)
                    )
                else:
                    posnetek = VideoFileClip(str(pot))

                posnetki.append(posnetek)

            if not posnetki:
                raise ValueError("Ni posnetkov za montazo.")

            # 2. Zdruzevanje posnetkov

            print("Zdruzevanje posnetkov...")

            koncni_video = concatenate_videoclips(
                posnetki,
                method="compose"
            )

            zdruzen_video = mapa / "zdruzen_video.mp4"

            koncni_video.write_videofile(
                str(zdruzen_video),
                codec="libx264",
                audio_codec="aac",
                temp_audiofile_path=str(mapa),
                preset=os.environ.get("FFMPEG_PRESET", "fast"),
                ffmpeg_params=["-crf", "18"]
            )

            # 3. AI ustvarjanje podnapisov

            print("AI ustvarja podnapise...")

            podnapisi = mapa / "podnapisi.srt"

            ustvari_podnapise(
                str(zdruzen_video),
                str(podnapisi)
            )

            # 4. Vstavljanje podnapisov

            print("Dodajanje podnapisov...")

            if podnapisi.exists() and podnapisi.stat().st_size > 0:

                dodaj_podnapise(
                    zdruzen_video,
                    podnapisi,
                    izhodna_pot
                )

            else:

                import shutil

                shutil.copyfile(
                    zdruzen_video,
                    izhodna_pot
                )

            print("Koncni video je pripravljen!")
            print(izhodna_pot)

        finally:

            if koncni_video is not None:
                koncni_video.close()

            for posnetek in posnetki:
                posnetek.close()


if __name__ == "__main__":
    zdruzi_posnetke(sys.argv[2:], sys.argv[1])
