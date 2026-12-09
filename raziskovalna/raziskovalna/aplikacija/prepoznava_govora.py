import os
from faster_whisper import WhisperModel

# Nalaganje AI modela
model = WhisperModel(
    os.environ.get("WHISPER_MODEL", "large-v3-turbo"),
    device="cpu",
    cpu_threads=int(os.environ.get("WHISPER_THREADS", "0")),
    compute_type="int8"
)


def prepoznaj_govor(pot_videa):

    segments, info = model.transcribe(
        str(pot_videa),
        language="sl",
        task="transcribe",
        beam_size=5,
        temperature=0.0,
        vad_filter=True,
        vad_parameters={
            "min_silence_duration_ms": 500,
            "speech_pad_ms": 400
        },
        word_timestamps=True,
        condition_on_previous_text=False,
        initial_prompt=(
            "Posnetek je v slovenskem jeziku. "
            "Oseba pripoveduje o družini, otroštvu, "
            "življenju, ljubezni in svojih spominih."
        )
    )

    rezultati = []

    for segment in segments:

        rezultati.append({
            "zacetek": segment.start,
            "konec": segment.end,
            "besedilo": segment.text.strip(),
            "besede": [
                {
                    "beseda": word.word.strip(),
                    "zacetek": word.start,
                    "konec": word.end
                }
                for word in (segment.words or [])
            ]
        })

        print(
            f"[{segment.start:.2f}s - {segment.end:.2f}s] "
            f"{segment.text}"
        )

    return rezultati


if __name__ == "__main__":

    pot = input(
        "Vnesi pot do videoposnetka: "
    ).strip().strip('"')

    prepoznaj_govor(pot)