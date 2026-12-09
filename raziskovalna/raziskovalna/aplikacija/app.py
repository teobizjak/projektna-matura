from flask import Flask, render_template, request, jsonify, send_from_directory, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
import json
import os
import subprocess
import sys
import threading
import time

from vprasanja import VPRASANJA, IMENA_SKUPIN, NAJDALJSE_VPRASANJE, preveri_vprasanja


app = Flask(__name__)

# Nastavitve streznika
PODATKI = Path(
    os.environ.get("DATA_DIR", Path(__file__).resolve().parent)
).resolve()
NAJVEC_PROSTORA = int(os.environ.get("MAX_DATA_MB", "1500")) * 1024 * 1024
HRAMBA_UR = float(os.environ.get("RETENTION_HOURS", "24"))
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024

NAJVEC_V_VRSTI = 5
NAJDALJSA_OBDELAVA = 4 * 3600

zaklep = threading.Lock()
novo_opravilo = threading.Event()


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


def zdaj():
    # Cas v UTC brez casovnega pasu (tako ga hrani SQLite)
    return datetime.now(timezone.utc).replace(tzinfo=None)


def besedilo_hrambe():

    # "24 urah", "1 uri" ... za besedilo na strani
    ure = int(HRAMBA_UR) if HRAMBA_UR == int(HRAMBA_UR) else HRAMBA_UR
    return f"{ure} uri" if ure == 1 else f"{ure} urah"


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
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "connect_args": {"timeout": 30}
}

db = SQLAlchemy(app)


class Posnetek(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(36), nullable=False)
    skupina = db.Column(db.String(30), nullable=False)
    vprasanje = db.Column(db.Integer, nullable=False)
    datoteka = db.Column(db.String(100), nullable=False)


# Opravilo montaze (preživi ponovni zagon streznika)
class Opravilo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(36), nullable=False, unique=True, index=True)
    # caka, obdelava, koncano ali napaka
    stanje = db.Column(db.String(10), nullable=False, default="caka")
    stopnja = db.Column(db.String(100), nullable=True)
    odstotek = db.Column(db.Integer, nullable=True)
    # JSON: poti posnetkov, skupina in vprasanja
    opis = db.Column(db.Text, nullable=False)
    datoteka = db.Column(db.String(100), nullable=True)
    ustvarjeno = db.Column(db.DateTime, nullable=False, default=zdaj)
    posodobljeno = db.Column(db.DateTime, nullable=False, default=zdaj)
    koncano = db.Column(db.DateTime, nullable=True)


# Zacetna stran
@app.route("/")
def home():
    return render_template(
        "index.html",
        vprasanja=VPRASANJA,
        najdaljse_vprasanje=NAJDALJSE_VPRASANJE,
        hramba=besedilo_hrambe()
    )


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

    if skupina not in VPRASANJA:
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

    skupina = izbrani_posnetki[5].skupina

    # Vprasanja (lahko jih je uporabnik uredil)
    vprasanja = preveri_vprasanja(podatki.get("vprasanja"), skupina)

    if vprasanja is None:
        return jsonify(
            error=f"Vprašanja niso veljavna (največ {NAJDALJSE_VPRASANJE} znakov)."
        ), 400

    # Priprava poti do posnetkov
    datoteke = [
        izbrani_posnetki[i].datoteka
        for i in range(1, 6)
    ]

    # Preverjanje obstoja datotek
    for datoteka in datoteke:

        if not (UPLOAD_FOLDER / datoteka).is_file():
            return jsonify(
                error="Eden izmed videoposnetkov manjka."
            ), 404

    opis = json.dumps({
        "datoteke": datoteke,
        "skupina": IMENA_SKUPIN.get(skupina, ""),
        "vprasanja": vprasanja
    }, ensure_ascii=False)

    # Dodajanje v cakalno vrsto (naenkrat se obdeluje en video)
    with zaklep:

        opravilo = Opravilo.query.filter_by(session_id=session_id).first()

        if opravilo and opravilo.stanje in ("caka", "obdelava"):
            return jsonify(success=True, stanje=opravilo.stanje), 202

        if Opravilo.query.filter_by(stanje="caka").count() >= NAJVEC_V_VRSTI:
            return jsonify(
                error="Strežnik je zaseden. Poskusi kasneje."
            ), 503

        if opravilo is None:
            opravilo = Opravilo(session_id=session_id)
            db.session.add(opravilo)

        elif opravilo.datoteka:
            # Nova montaza nadomesti prejsnji video
            (OUTPUT_FOLDER / opravilo.datoteka).unlink(missing_ok=True)

        opravilo.stanje = "caka"
        opravilo.stopnja = None
        opravilo.odstotek = None
        opravilo.opis = opis
        opravilo.datoteka = None
        opravilo.koncano = None
        opravilo.ustvarjeno = zdaj()
        opravilo.posodobljeno = zdaj()

        db.session.commit()

    novo_opravilo.set()

    return jsonify(success=True, stanje="caka"), 202


# Stanje montaze
@app.route("/stanje/<session_id>")
def stanje_montaze(session_id):

    if not veljaven_id(session_id):
        return jsonify(error="Neveljaven session ID."), 400

    opravilo = Opravilo.query.filter_by(session_id=session_id).first()

    if opravilo is None:
        return jsonify(error="Montaža ni bila najdena."), 404

    if opravilo.stanje == "napaka":
        return jsonify(
            stanje="napaka",
            error="Napaka pri montaži videoposnetka."
        )

    if opravilo.stanje == "koncano":

        if not opravilo.datoteka or not (OUTPUT_FOLDER / opravilo.datoteka).is_file():
            return jsonify(error="Video ni več na voljo."), 404

        return jsonify(
            stanje="koncano",
            download_url=url_for(
                "prenesi_video",
                filename=opravilo.datoteka
            )
        )

    if opravilo.stanje == "caka":

        pred_njim = Opravilo.query.filter(
            Opravilo.stanje == "caka",
            Opravilo.ustvarjeno < opravilo.ustvarjeno
        ).count()

        v_obdelavi = Opravilo.query.filter_by(stanje="obdelava").count()

        mesto = pred_njim + v_obdelavi

        return jsonify(
            stanje="caka",
            stopnja=(
                f"V čakalni vrsti (pred tabo: {mesto})"
                if mesto
                else "Obdelava se bo kmalu začela"
            ),
            odstotek=None
        )

    stopnja = opravilo.stopnja or "Začenjam obdelavo"

    if opravilo.odstotek is not None:
        stopnja = f"{stopnja} ({opravilo.odstotek} %)"

    return jsonify(
        stanje="obdelava",
        stopnja=stopnja,
        odstotek=opravilo.odstotek
    )


# Obdelava enega opravila v locenem procesu, da se pomnilnik po koncu sprosti
def obdelaj(opravilo_id):

    with app.app_context():

        opravilo = db.session.get(Opravilo, opravilo_id)
        opis = json.loads(opravilo.opis)

        ime = f"{uuid4().hex}.mp4"
        izhod = OUTPUT_FOLDER / ime
        datoteka_stanja = OUTPUT_FOLDER / f"{ime}.stanje.json"

        opravilo.stanje = "obdelava"
        opravilo.stopnja = "Začenjam obdelavo"
        opravilo.odstotek = None
        opravilo.posodobljeno = zdaj()
        db.session.commit()

        try:

            proces = subprocess.Popen([
                sys.executable,
                str(Path(__file__).resolve().parent / "montaza.py"),
                str(izhod),
                *[str(UPLOAD_FOLDER / d) for d in opis["datoteke"]],
                "--opis", json.dumps({
                    "skupina": opis.get("skupina", ""),
                    "vprasanja": opis.get("vprasanja", [])
                }, ensure_ascii=False),
                "--stanje", str(datoteka_stanja)
            ])

            zacetek = time.monotonic()
            zadnje = None

            # Sproten prenos napredka iz datoteke v bazo
            while proces.poll() is None:

                time.sleep(2)

                if time.monotonic() - zacetek > NAJDALJSA_OBDELAVA:
                    proces.kill()
                    proces.wait()
                    raise RuntimeError("Montaza je trajala predolgo.")

                try:
                    novo = json.loads(
                        datoteka_stanja.read_text(encoding="utf-8")
                    )
                except (OSError, ValueError):
                    continue

                if novo != zadnje:
                    zadnje = novo
                    opravilo.stopnja = str(novo.get("stopnja") or "")[:100]
                    opravilo.odstotek = novo.get("odstotek")
                    opravilo.posodobljeno = zdaj()
                    db.session.commit()

            if proces.returncode != 0:
                raise RuntimeError(f"Montaza se je koncala s kodo {proces.returncode}.")

            if not izhod.is_file() or izhod.stat().st_size == 0:
                raise RuntimeError("Koncni video ni bil ustvarjen.")

            opravilo.datoteka = ime
            opravilo.stanje = "koncano"
            opravilo.koncano = zdaj()

        except Exception:

            app.logger.exception("Napaka pri AI montazi")
            izhod.unlink(missing_ok=True)
            opravilo.stanje = "napaka"

        finally:

            datoteka_stanja.unlink(missing_ok=True)
            datoteka_stanja.with_name(datoteka_stanja.name + ".tmp").unlink(
                missing_ok=True
            )
            opravilo.stopnja = None
            opravilo.odstotek = None
            opravilo.posodobljeno = zdaj()
            db.session.commit()


# En sam delavec, ki po vrsti obdeluje cakajoca opravila
def delavec():

    while True:

        novo_opravilo.clear()

        try:

            with app.app_context():

                opravilo = Opravilo.query.filter_by(
                    stanje="caka"
                ).order_by(
                    Opravilo.ustvarjeno.asc(),
                    Opravilo.id.asc()
                ).first()

                opravilo_id = opravilo.id if opravilo else None

            if opravilo_id is None:
                novo_opravilo.wait(30)
                continue

            obdelaj(opravilo_id)

        except Exception:
            app.logger.exception("Napaka v delavcu")
            time.sleep(10)


# Brisanje starih posnetkov in videov (privzeto po 24 urah)
def cistilec():

    while True:

        try:

            meja = time.time() - HRAMBA_UR * 3600

            for mapa in (UPLOAD_FOLDER, OUTPUT_FOLDER):
                for pot in mapa.glob("*"):
                    if pot.is_file() and pot.stat().st_mtime < meja:
                        pot.unlink(missing_ok=True)

            with app.app_context():

                meja_baze = zdaj() - timedelta(hours=HRAMBA_UR)

                Opravilo.query.filter(
                    Opravilo.stanje.in_(("koncano", "napaka")),
                    Opravilo.posodobljeno < meja_baze
                ).delete(synchronize_session=False)

                # Zapisi o posnetkih, katerih datoteke so ze izbrisane
                for posnetek in Posnetek.query.all():
                    if not (UPLOAD_FOLDER / posnetek.datoteka).is_file():
                        db.session.delete(posnetek)

                db.session.commit()

        except Exception:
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


# Ustvarjanje podatkovne baze in nadaljevanje prekinjenih opravil
with app.app_context():

    db.create_all()

    prekinjena = Opravilo.query.filter_by(stanje="obdelava").all()

    for opravilo in prekinjena:
        opravilo.stanje = "caka"
        opravilo.stopnja = None
        opravilo.odstotek = None

    db.session.commit()

    if prekinjena:
        app.logger.warning(
            "Ponovno v vrsti: %d prekinjenih montaz", len(prekinjena)
        )


threading.Thread(target=delavec, daemon=True).start()

# Stare datoteke brisemo samo na strezniku
if "DATA_DIR" in os.environ:
    threading.Thread(target=cistilec, daemon=True).start()


# Zagon aplikacije
if __name__ == "__main__":
    app.run(debug=False, use_reloader=False)
