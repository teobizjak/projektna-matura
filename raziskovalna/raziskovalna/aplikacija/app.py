from flask import Flask, render_template, request, jsonify, send_from_directory, url_for
from flask_sqlalchemy import SQLAlchemy
from pathlib import Path
from uuid import UUID, uuid4
import os
import queue
import subprocess
import sys
import threading
import time


app = Flask(__name__)

# Nastavitve streznika
PODATKI = Path(
    os.environ.get("DATA_DIR", Path(__file__).resolve().parent)
).resolve()
NAJVEC_PROSTORA = int(os.environ.get("MAX_DATA_MB", "1500")) * 1024 * 1024
HRAMBA_UR = float(os.environ.get("RETENTION_HOURS", "24"))
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024

vrsta = queue.Queue(maxsize=5)
opravila = {}
zaklep = threading.Lock()


def veljaven_id(vrednost):
    try:
        return str(UUID(vrednost)) == vrednost
    except (ValueError, TypeError, AttributeError):
        return False


def zasedenost():
    return sum(
        pot.stat().st_size
        for mapa in (UPLOAD_FOLDER, OUTPUT_FOLDER)
        for pot in mapa.glob("*")
        if pot.is_file()
    )

# Mapa za originalne posnetke
UPLOAD_FOLDER = PODATKI / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

# Mapa za koncne obdelane videoposnetke
OUTPUT_FOLDER = PODATKI / "outputs"
OUTPUT_FOLDER.mkdir(exist_ok=True)

# Podatkovna baza
app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"sqlite:///{(PODATKI / 'spomini.db').as_posix()}"
    if "DATA_DIR" in os.environ
    else "sqlite:///spomini.db"
)

db = SQLAlchemy(app)


class Posnetek(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(36), nullable=False)
    skupina = db.Column(db.String(30), nullable=False)
    vprasanje = db.Column(db.Integer, nullable=False)
    datoteka = db.Column(db.String(100), nullable=False)


# Zacetna stran
@app.route("/")
def home():
    return render_template("index.html")


# Shranjevanje posameznih videoposnetkov
@app.route("/upload", methods=["POST"])
def upload_video():

    video = request.files.get("video")
    session_id = request.form.get("session_id")
    skupina = request.form.get("skupina")
    vprasanje = request.form.get("vprasanje")

    if not session_id or not skupina or not vprasanje:
        return jsonify(error="Manjkajo podatki o posnetku."), 400

    if not veljaven_id(session_id):
        return jsonify(error="Neveljaven session ID."), 400

    if zasedenost() + (request.content_length or 0) > NAJVEC_PROSTORA:
        return jsonify(error="Na strežniku ni dovolj prostora."), 507

    if skupina not in [
        "stars",
        "sorojenec",
        "stariStarsi",
        "partner",
        "prijatelj",
        "drugo"
    ]:
        return jsonify(error="Neveljavna skupina."), 400

    try:
        vprasanje = int(vprasanje)
    except ValueError:
        return jsonify(error="Številka vprašanja ni veljavna."), 400

    if vprasanje not in range(1, 6):
        return jsonify(error="Vprašanje mora biti med 1 in 5."), 400

    if video is None or not video.filename:
        return jsonify(error="Videoposnetek manjka."), 400

    koncnica = Path(video.filename).suffix.lower()

    if koncnica not in [".webm", ".mp4"]:
        return jsonify(error="Nepodprt videoformat."), 400

    ime_datoteke = f"{uuid4().hex}{koncnica}"

    pot = UPLOAD_FOLDER / ime_datoteke

    video.save(pot)

    nov_posnetek = Posnetek(
        session_id=session_id,
        skupina=skupina,
        vprasanje=vprasanje,
        datoteka=ime_datoteke
    )

    db.session.add(nov_posnetek)
    db.session.commit()

    return jsonify(
        success=True,
        filename=ime_datoteke
    )


# AI montaza vseh petih odgovorov
@app.route("/montaza", methods=["POST"])
def montaza_videa():

    podatki = request.get_json(silent=True) or {}

    session_id = podatki.get("session_id")

    if not session_id:
        return jsonify(error="Manjka session ID."), 400

    if not veljaven_id(session_id):
        return jsonify(error="Neveljaven session ID."), 400

    # Pridobivanje posnetkov iz podatkovne baze
    posnetki = Posnetek.query.filter_by(
        session_id=session_id
    ).order_by(
        Posnetek.vprasanje.asc(),
        Posnetek.id.desc()
    ).all()

    # Za vsako vprasanje vzamemo zadnji posnetek
    izbrani_posnetki = {}

    for posnetek in posnetki:

        if posnetek.vprasanje not in izbrani_posnetki:

            izbrani_posnetki[posnetek.vprasanje] = posnetek

    # Preverjanje vseh petih odgovorov
    if not all(i in izbrani_posnetki for i in range(1, 6)):
        return jsonify(
            error="Manjka kateri od petih odgovorov."
        ), 400

    # Priprava poti do posnetkov
    poti_posnetkov = [
        UPLOAD_FOLDER / izbrani_posnetki[i].datoteka
        for i in range(1, 6)
    ]

    # Preverjanje obstoja datotek
    for pot in poti_posnetkov:

        if not pot.is_file():
            return jsonify(
                error="Eden izmed videoposnetkov manjka."
            ), 404

    # Dodajanje v cakalno vrsto (naenkrat se obdeluje en video)
    with zaklep:

        opravilo = opravila.get(session_id)

        if opravilo and opravilo["stanje"] in ("caka", "obdelava"):
            return jsonify(success=True, stanje=opravilo["stanje"]), 202

        if vrsta.full():
            return jsonify(
                error="Strežnik je zaseden. Poskusi kasneje."
            ), 503

        opravila[session_id] = {"stanje": "caka", "cas": time.time()}

        vrsta.put_nowait((
            session_id,
            poti_posnetkov,
            f"{uuid4().hex}.mp4"
        ))

    return jsonify(success=True, stanje="caka"), 202


# Stanje montaze
@app.route("/stanje/<session_id>")
def stanje_montaze(session_id):

    opravilo = opravila.get(session_id)

    if opravilo is None:
        return jsonify(error="Montaža ni bila najdena."), 404

    if opravilo["stanje"] == "napaka":
        return jsonify(
            stanje="napaka",
            error="Napaka pri montaži videoposnetka."
        )

    if opravilo["stanje"] == "koncano":
        return jsonify(
            stanje="koncano",
            download_url=url_for(
                "prenesi_video",
                filename=opravilo["datoteka"]
            )
        )

    return jsonify(stanje=opravilo["stanje"])


# Obdelava v locenem procesu, da se pomnilnik po koncu sprosti
def delavec():

    while True:

        session_id, poti, ime = vrsta.get()
        izhod = OUTPUT_FOLDER / ime
        opravilo = opravila[session_id]
        opravilo["stanje"] = "obdelava"

        try:

            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve().parent / "montaza.py"),
                    str(izhod),
                    *map(str, poti)
                ],
                check=True,
                timeout=4 * 3600
            )

            if not izhod.is_file() or izhod.stat().st_size == 0:
                raise RuntimeError("Koncni video ni bil ustvarjen.")

            opravilo.update(datoteka=ime, cas=time.time())
            opravilo["stanje"] = "koncano"

        except Exception:

            app.logger.exception("Napaka pri AI montazi")
            izhod.unlink(missing_ok=True)
            opravilo["stanje"] = "napaka"

        finally:
            vrsta.task_done()


# Brisanje starih posnetkov in videov (privzeto po 24 urah)
def cistilec():

    while True:

        try:

            meja = time.time() - HRAMBA_UR * 3600

            for mapa in (UPLOAD_FOLDER, OUTPUT_FOLDER):
                for pot in mapa.glob("*"):
                    if pot.is_file() and pot.stat().st_mtime < meja:
                        pot.unlink(missing_ok=True)

            for kljuc, opravilo in list(opravila.items()):
                if (
                    opravilo["stanje"] in ("koncano", "napaka")
                    and opravilo["cas"] < meja
                ):
                    opravila.pop(kljuc, None)

        except OSError:
            app.logger.exception("Napaka pri brisanju starih datotek")

        time.sleep(1800)


# Prenos koncnega videoposnetka
@app.route("/download/<filename>")
def prenesi_video(filename):

    return send_from_directory(
        OUTPUT_FOLDER,
        filename,
        as_attachment=True,
        download_name="trenutki_za_vedno.mp4"
    )


# Ustvarjanje podatkovne baze
with app.app_context():
    db.create_all()


threading.Thread(target=delavec, daemon=True).start()

# Stare datoteke brisemo samo na strezniku
if "DATA_DIR" in os.environ:
    threading.Thread(target=cistilec, daemon=True).start()


# Zagon aplikacije
if __name__ == "__main__":
    app.run(debug=False, use_reloader=False)