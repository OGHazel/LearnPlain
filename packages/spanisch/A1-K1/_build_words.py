# Erzeugt words.json für Cluster A1-K1 (Vorlage). Felder siehe README.md.
import json, re, unicodedata

CL, LVL = "A1-K1", "A1"
W = []

def slug(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"^(el|la|los|las) ", "", s)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")

def add(es, de, wt, scen, ex, *, g=None, pl=None, kind="core", pcic=None, e=None, mn=None,
        ff=None, syn=None, vt=None, forms=None, id=None, f=None, noart=False):
    w = {"id": id or slug(es), "es": es, "de": de if isinstance(de, list) else [de], "wt": wt}
    if g: w["g"] = g
    if f: w["f"] = f            # weibliche Form bei Personen/Adjektiven
    if pl: w["pl"] = pl
    if vt: w["vt"] = vt
    if forms: w["forms"] = forms
    if noart: w["noart"] = True
    w.update({"lvl": LVL, "cl": CL, "scen": scen, "kind": kind, "pcic": pcic or [], "ex": ex})
    if e: w["e"] = e
    if mn: w["mn"] = mn
    if ff: w["ff"] = ff
    if syn: w["syn"] = syn
    W.append(w)

# ---------- Begrüßen und Höflichkeit (Szenario 1, 2, 6) ----------
add("hola", "hallo", "Chunk", [1, 2, 6], ["Hola, ¿qué tal?", "Hallo, wie geht's?"], e="👋", pcic=[4])
add("buenos días", "guten Morgen / guten Tag", "Chunk", [1, 2], ["Buenos días, un café, por favor.", "Guten Morgen, einen Kaffee, bitte."], e="🌅", mn="Bis zum Mittagessen (ca. 14 Uhr) sagt man buenos días.", pcic=[4])
add("buenas tardes", "guten Tag (nachmittags)", "Chunk", [1, 2], ["Buenas tardes, ¿qué le pongo?", "Guten Tag, was darf es sein?"], e="☀️", mn="Ab dem Mittagessen bis zum Abend: buenas tardes.", pcic=[4])
add("buenas noches", "guten Abend / gute Nacht", "Chunk", [1, 6], ["Buenas noches, hasta mañana.", "Gute Nacht, bis morgen."], e="🌙", pcic=[4])
add("adiós", "tschüss / auf Wiedersehen", "Chunk", [1, 2], ["Adiós, hasta luego.", "Tschüss, bis später."], e="👋", pcic=[4])
add("hasta luego", "bis später", "Chunk", [1, 2, 6], ["Gracias, hasta luego.", "Danke, bis später."], pcic=[4])
add("hasta mañana", "bis morgen", "Chunk", [6], ["Vale, hasta mañana.", "Okay, bis morgen."], pcic=[4])
add("por favor", "bitte", "Chunk", [2], ["Un agua, por favor.", "Ein Wasser, bitte."], e="🙏", pcic=[4])
add("gracias", "danke", "Chunk", [1, 2, 6], ["Muchas gracias.", "Vielen Dank."], e="🙏", pcic=[4])
add("muchas gracias", "vielen Dank", "Chunk", [2], ["Aquí tiene. — Muchas gracias.", "Bitte schön. — Vielen Dank."], pcic=[4])
add("de nada", "gern geschehen", "Chunk", [2], ["Gracias. — De nada.", "Danke. — Gern geschehen."], pcic=[4])
add("perdón", "Entschuldigung", "Chunk", [1, 2], ["Perdón, ¿cómo te llamas?", "Entschuldigung, wie heißt du?"], pcic=[4])
add("lo siento", "es tut mir leid", "Chunk", [6], ["Lo siento, el sábado no puedo.", "Tut mir leid, am Samstag kann ich nicht."], pcic=[2])
add("qué tal", "wie geht's?", "Chunk", [1, 6], ["Hola, Ana, ¿qué tal?", "Hallo Ana, wie geht's?"], id="que_tal", pcic=[2])
add("bien", "gut", "Adv", [1, 6], ["¿Qué tal? — Bien, gracias.", "Wie geht's? — Gut, danke."], pcic=[2])
add("muy bien", "sehr gut", "Chunk", [1], ["¿Qué tal? — Muy bien.", "Wie geht's? — Sehr gut."], pcic=[2])
add("encantado", ["freut mich", "sehr erfreut"], "Chunk", [1], ["Me llamo Jonas. — Encantada.", "Ich heiße Jonas. — Freut mich."], f="encantada", mn="Ein Mann sagt encantado, eine Frau encantada.", pcic=[4])
add("mucho gusto", ["sehr erfreut", "freut mich"], "Chunk", [1], ["Soy Lucía. — Mucho gusto.", "Ich bin Lucía. — Sehr erfreut."], pcic=[4])
add("sí", "ja", "Adv", [1, 2, 6], ["¿Eres de Alemania? — Sí.", "Bist du aus Deutschland? — Ja."], mn="Mit Akzent heißt es ja; si ohne Akzent heißt wenn.", pcic=[2])
add("vale", "okay / in Ordnung", "Chunk", [2, 6], ["¿A las cinco? — Vale.", "Um fünf? — Okay."], e="👍", mn="Typisch Spanien; in Lateinamerika eher bueno oder dale.", pcic=[2])

# ---------- Identität (Szenario 1) ----------
add("me llamo", "ich heiße", "Chunk", [1], ["Me llamo Jonas.", "Ich heiße Jonas."], pcic=[3])
add("cómo te llamas", "wie heißt du?", "Chunk", [1], ["Hola, ¿cómo te llamas?", "Hallo, wie heißt du?"], id="como_te_llamas", pcic=[3])
add("ser", "sein", "V", [1, 2, 6], ["Soy de Alemania.", "Ich bin aus Deutschland."], vt="irr",
    forms=["soy", "eres", "es", "somos", "sois", "son"], mn="Wer bist du, woher kommst du, was machst du: dafür steht ser.", pcic=[3])
add("de dónde eres", "woher kommst du?", "Chunk", [1], ["¿De dónde eres? — Soy de Hamburgo.", "Woher kommst du? — Ich bin aus Hamburg."], id="de_donde_eres", pcic=[3])
add("tener", "haben", "V", [1], ["Tengo treinta años.", "Ich bin dreißig Jahre alt."], vt="irr",
    forms=["tengo", "tienes", "tiene", "tenemos", "tenéis", "tienen"], mn="Alter mit tener: Tengo 30 años – ich HABE 30 Jahre.", pcic=[3])
add("cuántos años tienes", "wie alt bist du?", "Chunk", [1], ["¿Cuántos años tienes? — Tengo treinta.", "Wie alt bist du? — Dreißig."], id="cuantos_anos_tienes", pcic=[3])
add("vivir", "wohnen, leben", "V", [1], ["Vivo en Valencia.", "Ich wohne in Valencia."], pcic=[3, 10])
add("trabajar", "arbeiten", "V", [1], ["Trabajo en un café.", "Ich arbeite in einem Café."], pcic=[7])
add("hablar", "sprechen", "V", [1], ["Hablo alemán y un poco de español.", "Ich spreche Deutsch und ein bisschen Spanisch."], pcic=[3])
add("estudiar", "lernen, studieren", "V", [1], ["Estudio español.", "Ich lerne Spanisch."], pcic=[6])
add("a qué te dedicas", "was machst du beruflich?", "Chunk", [1], ["¿A qué te dedicas? — Soy ingeniero.", "Was machst du beruflich? — Ich bin Ingenieur."], id="a_que_te_dedicas", pcic=[7])
add("un poco", "ein bisschen", "Chunk", [1], ["Hablo un poco de español.", "Ich spreche ein bisschen Spanisch."], pcic=[3])
add("el nombre", "der Vorname, der Name", "N", [1], ["Mi nombre es Lucía.", "Mein Name ist Lucía."], g="m", pcic=[3])
add("el apellido", "der Nachname", "N", [1], ["Mi apellido es García.", "Mein Nachname ist García."], g="m", mn="In Spanien hat man zwei apellidos: den des Vaters und den der Mutter.", pcic=[3])
add("la dirección", "die Adresse", "N", [1], ["¿Cuál es tu dirección?", "Wie ist deine Adresse?"], g="f", pl="las direcciones", ff="Nicht nur „Richtung“: im Formular meist die Adresse.", pcic=[3])
add("el teléfono", "das Telefon, die Telefonnummer", "N", [1, 6], ["Mi teléfono es el 612 45 78 90.", "Meine Telefonnummer ist 612 45 78 90."], g="m", e="📱", pcic=[3, 9])
add("el número", "die Nummer, die Zahl", "N", [1], ["¿Cuál es tu número de teléfono?", "Wie ist deine Telefonnummer?"], g="m", pcic=[3])
add("el correo electrónico", "die E-Mail(-Adresse)", "N", [1], ["¿Cuál es tu correo electrónico?", "Wie ist deine E-Mail-Adresse?"], g="m", e="📧", syn="el email", pcic=[3, 9])
add("la edad", "das Alter", "N", [1], ["Edad: 29 años.", "Alter: 29 Jahre."], g="f", pcic=[3])
add("el país", "das Land", "N", [1], ["¿De qué país eres?", "Aus welchem Land kommst du?"], g="m", pl="los países", pcic=[20])
add("la ciudad", "die Stadt", "N", [1], ["Vivo en una ciudad de España.", "Ich wohne in einer Stadt in Spanien."], g="f", pl="las ciudades", e="🏙️", pcic=[20])
add("Alemania", "Deutschland", "N", [1], ["Soy de Alemania.", "Ich bin aus Deutschland."], g="f", kind="topic", e="🇩🇪", pcic=[20])
add("España", "Spanien", "N", [1], ["Vivo en España.", "Ich lebe in Spanien."], g="f", kind="topic", e="🇪🇸", pcic=[20])
add("alemán", "deutsch / Deutscher", "Adj", [1], ["Soy alemán, de Berlín.", "Ich bin Deutscher, aus Berlin."], f="alemana", kind="topic", mn="Nationalitäten schreibt man klein: alemán, española.", pcic=[3])
add("español", "spanisch / Spanier", "Adj", [1], ["Lucía es española.", "Lucía ist Spanierin."], f="española", kind="topic", pcic=[3])
add("el alemán", "Deutsch (Sprache)", "N", [1], ["Hablo alemán.", "Ich spreche Deutsch."], g="m", kind="topic", id="aleman_idioma", pcic=[3])
add("el español", "Spanisch (Sprache)", "N", [1], ["Estudio español.", "Ich lerne Spanisch."], g="m", kind="topic", id="espanol_idioma", pcic=[3])
add("el inglés", "Englisch (Sprache)", "N", [1], ["¿Hablas inglés?", "Sprichst du Englisch?"], g="m", kind="topic", pcic=[3])
add("el profesor", "der Lehrer", "N", [1], ["Soy profesora de inglés.", "Ich bin Englischlehrerin."], g="m", f="la profesora", kind="topic", ff="Nicht nur Professor: an jeder Schule heißt der Lehrer profesor.", pcic=[7])
add("el médico", "der Arzt", "N", [1], ["Ana es médica.", "Ana ist Ärztin."], g="m", f="la médica", kind="topic", e="🩺", pcic=[7, 13])
add("el estudiante", "der Student", "N", [1], ["Soy estudiante.", "Ich bin Student."], g="m", f="la estudiante", kind="topic", mn="el estudiante / la estudiante – gleiche Form, nur der Artikel wechselt.", pcic=[6])
add("el camarero", "der Kellner", "N", [1, 2], ["El camarero trabaja en el Café Mercat.", "Der Kellner arbeitet im Café Mercat."], g="m", f="la camarera", kind="topic", e="🧑‍🍳", pcic=[7])
add("el ingeniero", "der Ingenieur", "N", [1], ["Soy ingeniero.", "Ich bin Ingenieur."], g="m", f="la ingeniera", kind="topic", pcic=[7])
add("el trabajo", "die Arbeit", "N", [1], ["Hoy no tengo trabajo.", "Heute habe ich keine Arbeit."], g="m", pcic=[7])

# ---------- Café (Szenario 2) ----------
add("el café", "der Kaffee, das Café", "N", [2, 6], ["Un café, por favor.", "Einen Kaffee, bitte."], g="m", e="☕", pcic=[5])
add("el café solo", "der Espresso", "N", [2], ["Un café solo, por favor.", "Einen Espresso, bitte."], g="m", pl="los cafés solos", kind="topic", e="☕", pcic=[5])
add("el café con leche", "der Milchkaffee", "N", [2], ["Para mí, un café con leche.", "Für mich einen Milchkaffee."], g="m", pl="los cafés con leche", kind="topic", e="☕", pcic=[5])
add("el cortado", "der Kaffee mit wenig Milch", "N", [2], ["Un cortado y un té, por favor.", "Einen Cortado und einen Tee, bitte."], g="m", kind="topic", pcic=[5])
add("el té", "der Tee", "N", [2], ["Un té con leche, por favor.", "Einen Tee mit Milch, bitte."], g="m", pl="los tés", e="🍵", mn="té mit Akzent ist der Tee; te ohne Akzent heißt dich/dir.", pcic=[5])
add("el agua", "das Wasser", "N", [2], ["Un agua, por favor.", "Ein Wasser, bitte."], g="f", e="💧", mn="Weiblich, aber el agua – wegen des betonten a am Anfang. Plural: las aguas.", pcic=[5])
add("con gas", "mit Kohlensäure", "Chunk", [2], ["¿El agua con gas o sin gas?", "Das Wasser mit oder ohne Kohlensäure?"], kind="topic", pcic=[5])
add("el zumo", "der Saft", "N", [2], ["Un zumo de naranja, por favor.", "Einen Orangensaft, bitte."], g="m", kind="topic", e="🧃", syn="el jugo", mn="In Lateinamerika sagt man jugo.", pcic=[5])
add("la naranja", "die Orange", "N", [2], ["Un zumo de naranja.", "Ein Orangensaft."], g="f", kind="topic", e="🍊", pcic=[5])
add("la cerveza", "das Bier", "N", [2], ["Una cerveza, por favor.", "Ein Bier, bitte."], g="f", e="🍺", pcic=[5])
add("la caña", "das kleine Bier vom Fass", "N", [2], ["Dos cañas, por favor.", "Zwei kleine Bier, bitte."], g="f", kind="topic", e="🍺", pcic=[5])
add("el vino", "der Wein", "N", [2], ["Un vino tinto, por favor.", "Einen Rotwein, bitte."], g="m", e="🍷", pcic=[5])
add("tinto", "rot (Wein)", "Adj", [2], ["¿Vino tinto o blanco?", "Rotwein oder Weißwein?"], kind="topic", mn="Beim Wein heißt rot tinto, nicht rojo.", pcic=[5])
add("blanco", "weiß", "Adj", [2], ["Un vino blanco, por favor.", "Einen Weißwein, bitte."], pcic=[1, 5])
add("la leche", "die Milch", "N", [2], ["Un té con leche.", "Ein Tee mit Milch."], g="f", e="🥛", mn="Die Milch ist auch im Spanischen weiblich: la leche.", pcic=[5])
add("el azúcar", "der Zucker", "N", [2], ["¿Con azúcar? — No, gracias.", "Mit Zucker? — Nein, danke."], g="m", kind="topic", pcic=[5])
add("el vaso", "das Glas (zum Trinken)", "N", [2], ["Un vaso de agua, por favor.", "Ein Glas Wasser, bitte."], g="m", kind="topic", e="🥛", ff="Nicht die Vase! Die Vase heißt el jarrón.", pcic=[5])
add("la taza", "die Tasse", "N", [2], ["Una taza de té.", "Eine Tasse Tee."], g="f", kind="topic", e="☕", pcic=[5])
add("la botella", "die Flasche", "N", [2], ["Una botella de agua.", "Eine Flasche Wasser."], g="f", kind="topic", e="🍾", pcic=[5])
add("el bocadillo", "das belegte Brötchen", "N", [2], ["Un bocadillo de tortilla, por favor.", "Ein Brötchen mit Tortilla, bitte."], g="m", kind="topic", e="🥖", pcic=[5])
add("la tostada", "der Toast (mit Belag)", "N", [2], ["Una tostada con tomate.", "Ein Toast mit Tomate."], g="f", kind="topic", e="🍞", pcic=[5])
add("el tomate", "die Tomate", "N", [2], ["Una tostada con tomate.", "Ein Toast mit Tomate."], g="m", kind="topic", e="🍅", mn="Die Tomate ist männlich: el tomate.", pcic=[5])
add("la tortilla", "das Kartoffelomelett", "N", [2], ["Un bocadillo de tortilla, por favor.", "Ein Tortilla-Brötchen, bitte."], g="f", kind="topic", e="🍳", ff="In Mexiko ist tortilla ein Maisfladen.", pcic=[5])
add("el cruasán", "das Croissant", "N", [2], ["Un café y un cruasán.", "Einen Kaffee und ein Croissant."], g="m", pl="los cruasanes", kind="topic", e="🥐", pcic=[5])
add("caliente", "heiß, warm", "Adj", [2], ["Un té muy caliente, por favor.", "Einen sehr heißen Tee, bitte."], pcic=[1, 5])
add("frío", "kalt", "Adj", [2], ["Una cerveza fría, por favor.", "Ein kaltes Bier, bitte."], pcic=[1, 5])
add("me pone", "ich hätte gern (bestellen)", "Chunk", [2], ["¿Me pone un café con leche?", "Ich hätte gern einen Milchkaffee."], mn="Wörtlich: Stellen Sie mir hin …? Typisch an der Theke in Spanien.", pcic=[5])
add("qué le pongo", "was darf es sein?", "Chunk", [2], ["Buenos días, ¿qué le pongo?", "Guten Morgen, was darf es sein?"], id="que_le_pongo", pcic=[5])
add("para mí", "für mich", "Chunk", [2], ["Para mí, una caña.", "Für mich ein kleines Bier."], pcic=[5])
add("algo más", "sonst noch etwas?", "Chunk", [2], ["¿Algo más? — No, nada más.", "Sonst noch etwas? — Nein, nichts weiter."], pcic=[12])
add("nada más", "nichts weiter, das war's", "Chunk", [2], ["Nada más, gracias.", "Das war's, danke."], pcic=[12])
add("la cuenta", "die Rechnung", "N", [2], ["La cuenta, por favor.", "Die Rechnung, bitte."], g="f", e="🧾", pcic=[5, 12])
add("cuánto es", "wie viel macht das?", "Chunk", [2], ["¿Cuánto es? — Tres euros.", "Wie viel macht das? — Drei Euro."], id="cuanto_es", pcic=[12])
add("cuánto cuesta", "wie viel kostet …?", "Chunk", [2], ["¿Cuánto cuesta un cortado?", "Wie viel kostet ein Cortado?"], id="cuanto_cuesta", pcic=[12])
add("aquí tiene", "bitte schön (beim Geben)", "Chunk", [2], ["Aquí tiene su café.", "Hier ist Ihr Kaffee."], pcic=[12])
add("para llevar", "zum Mitnehmen", "Chunk", [2], ["Un café para llevar, por favor.", "Einen Kaffee zum Mitnehmen, bitte."], kind="topic", pcic=[5])
add("con tarjeta", "mit Karte", "Chunk", [2], ["¿Puedo pagar con tarjeta?", "Kann ich mit Karte zahlen?"], e="💳", pcic=[12, 15])
add("en efectivo", "bar", "Chunk", [2], ["Pago en efectivo.", "Ich zahle bar."], e="💶", pcic=[12, 15])
add("pagar", "bezahlen", "V", [2], ["¿Puedo pagar con tarjeta?", "Kann ich mit Karte zahlen?"], pcic=[12])
add("tomar", "nehmen, trinken", "V", [2], ["¿Qué quieres tomar?", "Was möchtest du trinken?"], mn="Im Café heißt tomar meist trinken oder essen.", pcic=[5])
add("querer", "wollen, möchten", "V", [2, 6], ["Quiero un café.", "Ich möchte einen Kaffee."], vt="e→ie", pcic=[2])
add("poder", "können", "V", [2, 6], ["¿Puedo pagar con tarjeta?", "Kann ich mit Karte zahlen?"], vt="o→ue", pcic=[2])
add("el euro", "der Euro", "N", [2], ["Son tres euros.", "Das sind drei Euro."], g="m", e="💶", pcic=[15])
add("el céntimo", "der Cent", "N", [2], ["Un euro y cincuenta céntimos.", "Ein Euro fünfzig."], g="m", kind="topic", pcic=[15])
add("la mesa", "der Tisch", "N", [2], ["Una mesa para dos, por favor.", "Einen Tisch für zwei, bitte."], g="f", e="🍽️", mn="Der Tisch ist im Spanischen weiblich: la mesa.", pcic=[10, 5])
add("la carta", "die Speisekarte, der Brief", "N", [2], ["La carta, por favor.", "Die Karte, bitte."], g="f", e="📋", ff="Im Restaurant ist la carta die Speisekarte; die Fahrkarte ist el billete.", pcic=[5])
add("la terraza", "die Terrasse (draußen sitzen)", "N", [2, 6], ["Una mesa en la terraza, por favor.", "Einen Tisch auf der Terrasse, bitte."], g="f", kind="topic", pcic=[5, 8])

# ---------- Zahlen ----------
nums = [("cero", "null"), ("uno", "eins"), ("dos", "zwei"), ("tres", "drei"), ("cuatro", "vier"), ("cinco", "fünf"), ("seis", "sechs"),
        ("siete", "sieben"), ("ocho", "acht"), ("nueve", "neun"), ("diez", "zehn"), ("once", "elf"), ("doce", "zwölf"), ("trece", "dreizehn"),
        ("catorce", "vierzehn"), ("quince", "fünfzehn"), ("dieciséis", "sechzehn"), ("diecisiete", "siebzehn"), ("dieciocho", "achtzehn"),
        ("diecinueve", "neunzehn"), ("veinte", "zwanzig"), ("veintiuno", "einundzwanzig"), ("treinta", "dreißig"), ("cuarenta", "vierzig"),
        ("cincuenta", "fünfzig"), ("sesenta", "sechzig"), ("setenta", "siebzig"), ("ochenta", "achtzig"), ("noventa", "neunzig"), ("cien", "hundert")]
NUM_EX = {"uno": ["Un café y una tostada.", "Ein Kaffee und ein Toast."], "dos": ["Dos cañas, por favor.", "Zwei kleine Bier, bitte."],
          "dieciséis": ["Tengo dieciséis años.", "Ich bin sechzehn."], "veintiuno": ["Tengo veintiún años.", "Ich bin einundzwanzig."],
          "treinta": ["Treinta y dos euros.", "Zweiunddreißig Euro."], "cien": ["Cien euros.", "Hundert Euro."]}
NUM_MN = {"uno": "Vor männlichen Nomen un, vor weiblichen una: un café, una caña.",
          "dieciséis": "16–19 als ein Wort: dieci + seis. 16 trägt einen Akzent.", "veintiuno": "21–29 als ein Wort: veinti + uno. Vor Nomen: veintiún años.",
          "treinta": "Ab 31 mit y getrennt: treinta y uno.", "cien": "Genau 100 = cien; 101 = ciento uno."}
for es, de in nums:
    add(es, de, "Num", [1, 2, 6], NUM_EX.get(es, [f"Número {es}.", f"Nummer {de}."]), pcic=[3], mn=NUM_MN.get(es),
        forms=(["un", "una"] if es == "uno" else ["veintiún", "veintiuna"] if es == "veintiuno" else None),
        id="num_" + slug(es))

# ---------- Uhrzeit, Tage, Datum (Szenario 6) ----------
add("la hora", "die Stunde, die Uhrzeit", "N", [6], ["¿A qué hora quedamos?", "Um wie viel Uhr treffen wir uns?"], g="f", e="🕐", pcic=[8])
add("qué hora es", "wie spät ist es?", "Chunk", [6], ["¿Qué hora es? — Son las cinco.", "Wie spät ist es? — Fünf Uhr."], id="que_hora_es", pcic=[8])
add("es la una", "es ist ein Uhr", "Chunk", [6], ["Es la una y media.", "Es ist halb zwei."], mn="Nur bei 1 Uhr: es la una. Sonst: son las dos, son las tres …", pcic=[8])
add("son las", "es ist … Uhr", "Chunk", [6], ["Son las siete y cuarto.", "Es ist Viertel nach sieben."], pcic=[8])
add("a las", "um … Uhr", "Chunk", [6], ["Quedamos a las ocho.", "Wir treffen uns um acht."], pcic=[8])
add("y media", "halb (+30 Min.)", "Chunk", [6], ["A las siete y media.", "Um halb acht."], mn="Spanisch zählt von der vollen Stunde: siete y media = 7:30 = halb ACHT.", pcic=[8])
add("y cuarto", "Viertel nach", "Chunk", [6], ["A las cinco y cuarto.", "Um Viertel nach fünf."], pcic=[8])
add("menos cuarto", "Viertel vor", "Chunk", [6], ["A las nueve menos cuarto.", "Um Viertel vor neun."], pcic=[8])
add("de la mañana", "morgens (bei Uhrzeiten)", "Chunk", [6], ["A las diez de la mañana.", "Um zehn Uhr morgens."], pcic=[8])
add("de la tarde", "nachmittags, abends", "Chunk", [6], ["A las seis de la tarde.", "Um sechs Uhr abends."], mn="In Spanien geht la tarde bis etwa 21 Uhr.", pcic=[8])
add("de la noche", "abends, nachts", "Chunk", [6], ["A las diez de la noche.", "Um zehn Uhr abends."], pcic=[8])
add("el día", "der Tag", "N", [6], ["¿Qué día quedamos?", "An welchem Tag treffen wir uns?"], g="m", mn="Männlich, obwohl auf -a: el día.", pcic=[8])
add("la semana", "die Woche", "N", [6], ["Esta semana no puedo.", "Diese Woche kann ich nicht."], g="f", pcic=[8])
add("el fin de semana", "das Wochenende", "N", [6], ["¿Quedamos el fin de semana?", "Treffen wir uns am Wochenende?"], g="m", pl="los fines de semana", pcic=[8])
add("hoy", "heute", "Adv", [6], ["Hoy no puedo.", "Heute kann ich nicht."], pcic=[8])
add("mañana", "morgen", "Adv", [6], ["¿Quedamos mañana?", "Treffen wir uns morgen?"], mn="mañana = morgen; la mañana = der Morgen.", id="manana_adv", pcic=[8])
add("la mañana", "der Morgen, der Vormittag", "N", [6], ["Trabajo por la mañana.", "Ich arbeite vormittags."], g="f", id="manana_n", pcic=[8])
add("la tarde", "der Nachmittag, der frühe Abend", "N", [6], ["¿Quedamos por la tarde?", "Treffen wir uns am Nachmittag?"], g="f", pcic=[8])
add("la noche", "die Nacht, der Abend", "N", [6], ["El sábado por la noche.", "Am Samstagabend."], g="f", e="🌙", pcic=[8])
for es, de in [("lunes", "Montag"), ("martes", "Dienstag"), ("miércoles", "Mittwoch"), ("jueves", "Donnerstag"), ("viernes", "Freitag"), ("sábado", "Samstag"), ("domingo", "Sonntag")]:
    pl = "los " + es + ("s" if es in ("sábado", "domingo") else "")
    add("el " + es, de, "N", [6], [f"¿Quedamos el {es}?", f"Treffen wir uns am {de}?"], g="m", pl=pl, pcic=[8],
        mn="Wochentage klein und mit el: el lunes = am Montag." if es == "lunes" else None)
months = [("enero", "Januar"), ("febrero", "Februar"), ("marzo", "März"), ("abril", "April"), ("mayo", "Mai"), ("junio", "Juni"), ("julio", "Juli"),
          ("agosto", "August"), ("septiembre", "September"), ("octubre", "Oktober"), ("noviembre", "November"), ("diciembre", "Dezember")]
for es, de in months:
    add(es, de, "N", [1, 6], [f"Mi cumpleaños es en {es}.", f"Mein Geburtstag ist im {de}."], g="m", pcic=[8], noart=True,
        mn="Monate schreibt man klein und meist ohne Artikel: en enero." if es == "enero" else None)
add("el mes", "der Monat", "N", [6], ["El mes de agosto.", "Der Monat August."], g="m", pl="los meses", pcic=[8])
add("el año", "das Jahr", "N", [1], ["Tengo treinta años.", "Ich bin dreißig Jahre alt."], g="m", mn="año mit ñ! Ohne Tilde wird es ein ganz anderes Wort.", pcic=[8])
add("el cumpleaños", "der Geburtstag", "N", [1, 6], ["¿Cuándo es tu cumpleaños?", "Wann hast du Geburtstag?"], g="m", pl="los cumpleaños", e="🎂", pcic=[4, 8])
add("la fecha", "das Datum", "N", [1], ["Fecha: 3 de mayo.", "Datum: 3. Mai."], g="f", pcic=[8])

# ---------- Verabredung (Szenario 6) ----------
add("quedar", "sich verabreden, sich treffen", "V", [6], ["¿Quedamos el sábado?", "Treffen wir uns am Samstag?"], mn="Quedamos = treffen wir uns? Die wichtigste Frage für Verabredungen.", pcic=[4, 8])
add("dónde quedamos", "wo treffen wir uns?", "Chunk", [6], ["¿Dónde quedamos? — En el Café Mercat.", "Wo treffen wir uns? — Im Café Mercat."], id="donde_quedamos", pcic=[4])
add("te va bien", "passt dir das?", "Chunk", [6], ["¿Te va bien a las seis?", "Passt dir sechs Uhr?"], pcic=[4])
add("no puedo", "ich kann nicht", "Chunk", [6], ["Lo siento, hoy no puedo.", "Tut mir leid, heute kann ich nicht."], pcic=[4])
add("perfecto", "perfekt, super", "Adj", [6], ["¿A las ocho? — Perfecto.", "Um acht? — Perfekt."], pcic=[2])
add("nos vemos", "wir sehen uns", "Chunk", [6], ["Vale, nos vemos mañana.", "Okay, wir sehen uns morgen."], pcic=[4])
add("el mensaje", "die Nachricht", "N", [6], ["Tengo un mensaje de Ana.", "Ich habe eine Nachricht von Ana."], g="m", e="💬", pcic=[9])
add("el amigo", "der Freund (Freundschaft)", "N", [1, 6], ["Ana es mi amiga.", "Ana ist meine Freundin."], g="m", f="la amiga", mn="amigo = guter Bekannter/Freund; für den Partner sagt man novio/novia.", pcic=[4])

# ---------- Aufgabe 14: kommt in Texten vor, fehlte im Wörterbuch ----------
add("la ficha", ["das Formular", "das Datenblatt"], "N", [1], ["Escribo mi nombre en la ficha.", "Ich schreibe meinen Namen ins Formular."], g="f", kind="topic")
add("la profesión", "der Beruf", "N", [1], ["¿Cuál es tu profesión?", "Was ist dein Beruf?"], g="f", pl="las profesiones", kind="topic")

with open("words.json", "w", encoding="utf-8") as f:
    json.dump(W, f, ensure_ascii=False, indent=1)
print(len(W), "Einträge")
