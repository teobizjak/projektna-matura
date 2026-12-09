# Privzeta vprasanja za vsako skupino (uporabljata jih streznik in spletna stran)

VPRASANJA = {

    "stars": [
        "Kdaj si bil/a prvič zares ponosen/ponosna name?",
        "Kateri moj spomin iz otroštva ti je najbolj ostal v spominu?",
        "Kaj je nekaj, česar mi mogoče še nikoli nisi povedal/a?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da si vedno zapomnim o tebi in najinem odnosu?"
    ],

    "sorojenec": [
        "Kateri najin skupni spomin ti je najljubši?",
        "Kaj sva kot otroka najraje počela skupaj?",
        "Kateri moj trenutek te je najbolj nasmejal?",
        "Kaj najbolj ceniš pri najinem odnosu?",
        "Kaj bi želel/a, da nikoli ne pozabim?"
    ],

    "stariStarsi": [
        "Katerega trenutka z mano se najraje spominjaš?",
        "Kako je izgledalo tvoje otroštvo?",
        "Kaj je najpomembnejša stvar, ki si se je naučil/a v življenju?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da o tebi vedo tudi prihodnje generacije?"
    ],

    "partner": [
        "Kaj si si mislil/a, ko sva se prvič spoznala?",
        "Kateri najin skupni trenutek ti je najljubši?",
        "Kaj pri meni najbolj ceniš?",
        "Kje naju vidiš čez nekaj let?",
        "Kaj bi želel/a, da se vedno spominjam o najinem odnosu?"
    ],

    "prijatelj": [
        "Kako se spominjaš najinega prvega srečanja?",
        "Katera skupna dogodivščina ti je najbolj ostala v spominu?",
        "Kateri trenutek z mano te je najbolj nasmejal?",
        "Kaj najbolj ceniš pri najinem prijateljstvu?",
        "Kaj bi mi želel/a povedati za prihodnost?"
    ],

    "drugo": [
        "Katerega skupnega trenutka se najraje spominjaš?",
        "Kaj pri meni najbolj ceniš?",
        "Kateri dogodek z mano ti je najbolj ostal v spominu?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da si vedno zapomnim?"
    ]
}

# Ime skupine na uvodni kartici videa
IMENA_SKUPIN = {
    "stars": "Mama ali oče",
    "sorojenec": "Brat ali sestra",
    "stariStarsi": "Babica in dedek",
    "partner": "Partner",
    "prijatelj": "Prijatelj",
    "drugo": "Nekdo poseben"
}

NAJDALJSE_VPRASANJE = 200


def preveri_vprasanja(vprasanja, skupina):

    # Vrne seznam petih vprasanj ali None, ce niso veljavna
    if vprasanja is None:
        return list(VPRASANJA[skupina])

    if not isinstance(vprasanja, list) or len(vprasanja) != 5:
        return None

    rezultat = []

    for besedilo in vprasanja:

        if not isinstance(besedilo, str):
            return None

        # Odstranimo kontrolne znake in odvecne presledke
        besedilo = " ".join(
            "".join(
                znak if znak.isprintable() else " "
                for znak in besedilo
            ).split()
        )

        if not besedilo or len(besedilo) > NAJDALJSE_VPRASANJE:
            return None

        rezultat.append(besedilo)

    return rezultat
