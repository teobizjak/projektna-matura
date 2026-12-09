from pathlib import Path
from textwrap import wrap


def formatiraj_cas(sekunde):

    milisekunde = round(sekunde * 1000)

    ure = milisekunde // 3600000
    minute = (milisekunde // 60000) % 60
    sekunde = (milisekunde // 1000) % 60
    ms = milisekunde % 1000

    return f"{ure:02}:{minute:02}:{sekunde:02},{ms:03}"


def razdeli_besedilo(segmenti):

    podnapisi = []

    for segment in segmenti:

        besede = segment["besede"]

        if not besede:
            podnapisi.append(segment)
            continue

        skupina = []

        for beseda in besede:

            kandidat = skupina + [beseda]

            besedilo = " ".join(
                b["beseda"] for b in kandidat
            )

            vrstice = wrap(besedilo, width=38)

            trajanje = (
                kandidat[-1]["konec"]
                - kandidat[0]["zacetek"]
            )

            if skupina and (len(vrstice) > 2 or trajanje > 5):

                podnapisi.append({
                    "zacetek": skupina[0]["zacetek"],
                    "konec": skupina[-1]["konec"],
                    "besedilo": "\n".join(wrap(
                        " ".join(b["beseda"] for b in skupina),
                        width=38
                    ))
                })

                skupina = []

            skupina.append(beseda)

        if skupina:

            podnapisi.append({
                "zacetek": skupina[0]["zacetek"],
                "konec": skupina[-1]["konec"],
                "besedilo": "\n".join(wrap(
                    " ".join(b["beseda"] for b in skupina),
                    width=38
                ))
            })

    return podnapisi


def zapisi_srt(podnapisi, izhodna_pot):

    with open(izhodna_pot, "w", encoding="utf-8") as datoteka:

        for i, segment in enumerate(podnapisi, start=1):

            zacetek = formatiraj_cas(segment["zacetek"])
            konec = formatiraj_cas(segment["konec"])

            datoteka.write(f"{i}\n")
            datoteka.write(f"{zacetek} --> {konec}\n")
            datoteka.write(f'{segment["besedilo"]}\n\n')


def ustvari_podnapise(pot_videa, izhodna_pot):

    # Uvozimo sele tukaj, da se AI model ne nalozi po nepotrebnem
    
    segmenti = prepoznaj_govor(str(pot_videa))

    podnapisi = razdeli_besedilo(segmenti)

    zapisi_srt(podnapisi, izhodna_pot)

    print("Podnapisi so uspesno ustvarjeni!")
    print(izhodna_pot)


if __name__ == "__main__":

    pot = input("Vnesi pot do videoposnetka: ").strip().strip('"')

    izhod = Path(pot).with_suffix(".srt")

    ustvari_podnapise(pot, izhod)