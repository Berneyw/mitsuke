import http.server, os, subprocess, sys, tempfile, threading, types
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, root)
from dictcore import Dictionary


def build():
    out = os.path.join(tempfile.mkdtemp(), "t.sqlite")
    subprocess.check_call([sys.executable, os.path.join(root, "build_dict.py"), "--en", os.path.join(root, "tests/sample_en.jsonl"),
                           "--de", os.path.join(root, "tests/sample_de.jsonl"), "--out", out], stdout=subprocess.DEVNULL)
    return Dictionary(out)


def test_lookup():
    d = build()
    e = d.lookup("Häuser,")[0]
    assert (e.word, e.gender, e.plural, e.article) == ("Haus", "n", "Häuser", "das") and e.via
    assert d.lookup("ging")[0].word == "gehen"
    assert d.lookup("haus")[0].word == "Haus"
    # an unknown compound: one entry for the whole word (gender / plural from its last part), then the parts
    k = d.lookup("Küchentisch")
    assert [x.word for x in k] == ["Küchentisch", "Tisch", "Küche"] and k[0].parts == ["Küche", "Tisch"]
    assert k[0].gender == k[1].gender
    assert d.lookup("Quatsch") == []
    assert d.lookup("Haus")[0].de == ["Gebäude, das Menschen als Wohnung oder Arbeitsstätte dient"]  # без «Genitiv … Hau»
    assert len(d.lookup("Häuser")) == 1                                  # без дублей
    assert d.lookup("Schrank")[0].plural == "Schränke"                   # мн. число даже с лишними тегами
    assert d.lookup("Kühlschrank")[0].plural == "Kühlschränke"           # мн. число из заголовка


def ctx(d, text, word, tight=None):
    toks = text.split()
    return d.lookup_context(toks, toks.index(word), tight)


def test_context():
    d = build()
    # раздельный глагол: курсор на глаголе и на приставке
    ents, w = ctx(d, "Ich räume das Zimmer auf.", "räume")
    assert ents[0].word == "aufräumen" and ents[0].match == "räume … auf"
    assert ctx(d, "Ich räume das Zimmer auf.", "auf.")[0][0].word == "aufräumen"
    assert ctx(d, "Er räumt heute auf, weil", "räumt")[0][0].word == "aufräumen"
    # через лемму, без таблицы форм: rufe + an -> anrufen
    assert ctx(d, "Ich rufe dich morgen an.", "rufe")[0][0].word == "anrufen"
    # «auf» не в конце предложения — это предлог, а не приставка
    ents, _ = ctx(d, "Ich räume auf den Tisch.", "räume")
    assert ents[0].word == "räumen"
    # фраза
    ents, _ = ctx(d, "Das mache ich auf jeden Fall morgen.", "jeden")
    assert ents[0].word == "auf jeden Fall" and ents[0].match == "auf jeden Fall"
    ents, _ = ctx(d, "Das mache ich auf jeden Fall morgen.", "Fall")
    assert ents[0].word == "auf jeden Fall" and any(e.word == "Fall" for e in ents)
    # глагол + предлог: нужное значение первым
    ents, _ = ctx(d, "Ich warte auf dich.", "warte")
    assert ents[0].word == "warten" and ents[0].en[0]["gloss"] == "to wait (for)  [+ auf + Akk.]" and ents[0].hint == "warten auf …"
    # обрывки слова от OCR склеиваются
    ents, w = ctx(d, "Der Küch entisch ist", "Küch", [False, True, False])
    assert w == "Küchentisch" and ents[0].word == "Küchentisch"
    ents, w = ctx(d, "Der Kühl schrank ist", "schrank", [False, True, False])
    assert w == "Kühlschrank" and ents[0].word == "Kühlschrank"
    # обычный пробел между известными словами не склеивается
    assert ctx(d, "Das Haus Tisch", "Haus")[1] == "Haus"
    # ручной ввод фразы
    assert d.lookup("auf jeden Fall")[0].word == "auf jeden Fall"
    assert d.lookup("räumt auf")[0].word == "aufräumen"


def test_card_layout_and_config():
    import render as R
    from config import Config
    d = build()
    ents, _ = ctx(d, "Ich räume das Zimmer auf.", "räume")
    full = R.build(ents, "räume", opts={"entries": 6})
    compact = R.build(ents, "räume", opts={"entries": 6, "compact_rest": True, "examples": False})
    assert full[0][0] == "title" and any(l[0] == "sep" for l in full)
    assert len(compact) <= len(full)
    assert any(l[0] == "para" and "räume … auf" in l[1] for l in compact)
    haus = d.lookup("Haus")[0]
    assert R.forms_line(haus) == "plural Häuser · genitive Hauses"
    p = tempfile.mkdtemp()
    cfg = Config(p + "/c.json")
    cfg.set("card_width", 500)
    cfg.export(p + "/x.json")
    cfg.reset()
    assert cfg["card_width"] == 440
    assert cfg.import_(p + "/x.json") >= 1 and cfg["card_width"] == 500


def test_reflexive_and_free_phrases():
    d = build()
    e = ctx(d, "Ich freue mich auf das Wochenende.", "freue")[0][0]
    assert e.word == "freuen" and e.hint == "sich freuen auf …" and e.en[0]["gloss"].startswith("to look forward")
    e = ctx(d, "Das freut mich sehr.", "freut")[0][0]           # object, not reflexive
    assert e.en[0]["gloss"].startswith("to gladden") and not e.hint
    ents, _ = ctx(d, "Ich weiß davon Bescheid.", "weiß")
    assert ents[0].word == "Bescheid wissen" and ents[0].match == "weiß … Bescheid"
    assert ctx(d, "Ich räume heute das Zimmer und den Flur auf.", "räume")[0][0].word == "aufräumen"
    assert ctx(d, "Ich räume auf und er kocht.", "räume")[0][0].word == "aufräumen"


def test_build_context_multiline():
    from ocrword import Box, build_context
    boxes = [Box("Ich", 10, 0, 30, 12, 0), Box("räume", 46, 0, 50, 12, 0),
             Box("heute", 10, 20, 50, 12, 1), Box("das", 66, 20, 30, 12, 1),
             Box("Zimmer", 10, 40, 60, 12, 2), Box("auf.", 76, 40, 30, 12, 2)]
    c = build_context(boxes, 70, 6, 400, img_h=100)
    assert c.tokens == ["Ich", "räume", "heute", "das", "Zimmer", "auf."] and c.word == "räume"
    c = build_context(boxes, 90, 46, 400, img_h=53)                  # cursor on the particle, verb two lines up
    assert c.word == "auf." and c.tokens[1] == "räume" and c.cut_bottom
    d = build()
    assert d.lookup_context(c.tokens, c.idx)[0][0].word == "aufräumen"
    assert d.lookup_context(c.tokens, 1)[0][0].word == "aufräumen"


def test_word_store():
    from words import WordStore, DAY
    d = build()
    s = WordStore(os.path.join(tempfile.mkdtemp(), "w.sqlite"))
    e = d.lookup("Haus")[0]
    wid, created = s.add_entry(e, "Das Haus ist groß.")
    assert created and s.has("Haus", "noun") and not s.add_entry(e)[1]
    assert s.due_count() == 1
    iv = s.review(wid, "good")
    assert iv == 1.0 and s.due_count() == 0 and s.due_count(now=__import__("time").time() + 2 * DAY) == 1
    card = s.all()[0]
    assert s.schedule(card, "again")[0] < 0.01 and s.schedule(card, "easy")[0] > s.schedule(card, "good")[0]
    p = os.path.join(tempfile.mkdtemp(), "anki.txt")
    assert s.export_anki(p) == 1
    lines = open(p, encoding="utf-8").read().splitlines()
    assert lines[0] == "#separator:tab" and lines[3].split("\t")[0] == "das Haus" and "Das Haus ist groß." in lines[3]
    s.remove(wid)
    assert s.count() == 0


def test_updater():
    import hashlib, io, json, zipfile
    import updater as up
    assert up.parse_version("2.10") > up.parse_version("2.9") and up.parse_version("v2.0") == (2, 0)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Mitsuke/Mitsuke.exe", b"MZ fake")
    payload = buf.getvalue()
    good_sha = hashlib.sha256(payload).hexdigest()
    state = {"sha": good_sha}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_GET(self):
            base = f"http://127.0.0.1:{self.server.server_port}"
            if self.path.endswith("/releases/latest"):
                body = json.dumps({"tag_name": "v9.1", "body": "notes", "html_url": base, "assets": [
                    {"name": "Mitsuke-9.1-win64.zip", "browser_download_url": base + "/z", "size": len(payload)},
                    {"name": "Mitsuke-9.1-win64.zip.sha256", "browser_download_url": base + "/s"}]}).encode()
            elif self.path == "/z":
                body = payload
            else:
                body = state["sha"].encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    up.API = f"http://127.0.0.1:{srv.server_port}"
    os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
    assert up.check("me/mitsuke", "9.1") is None                       # already current
    info = up.check("me/mitsuke", "2.0")
    assert info["version"] == "9.1"
    new = up.download(info)
    assert os.path.exists(os.path.join(new, "Mitsuke.exe"))
    state["sha"] = "0" * 64                                              # tampered download is refused
    try:
        up.download(info)
        assert False, "checksum mismatch not detected"
    except ValueError:
        pass
    try:
        up.check("not a repo", "1.0")
        assert False
    except ValueError:
        pass
    srv.shutdown()


def test_block_and_highlight_spans():
    from ocrword import Box, build_context
    from render import linked_spans
    # our paragraph on the left; another window's text on the same lines far to the right
    boxes = [Box("Ich", 10, 0, 30, 12, 0), Box("räume", 46, 0, 50, 12, 0), Box("Zimmer", 102, 0, 60, 12, 0),
             Box("Fremd", 900, 0, 60, 12, 0), Box("auf.", 10, 18, 30, 12, 1), Box("Text", 900, 18, 40, 12, 1)]
    c = build_context(boxes, 70, 6, 1200)
    assert c.tokens == ["Ich", "räume", "Zimmer", "auf."] and len(c.rects) == len(c.tokens)
    d = build()
    ents, word = d.lookup_context(c.tokens, c.idx, c.tight)
    assert ents[0].word == "aufräumen"
    prim, sec = linked_spans(c, ents, word)
    assert prim == [1] and sec == [3]                    # the verb filled, its particle outlined


def test_build_context():
    from ocrword import Box, build_context
    # «Ich räume das» / «Zim-» на 1-й строке, «mer auf.» на 2-й; «Küch»+«entisch» почти без зазора
    boxes = [Box("Ich", 10, 0, 30, 12, 0), Box("räume", 46, 0, 50, 12, 0), Box("Küch", 102, 0, 40, 12, 0),
             Box("entisch", 143, 0, 60, 12, 0), Box("Zim-", 210, 0, 40, 12, 0),
             Box("mer", 10, 20, 30, 12, 1), Box("auf.", 46, 20, 30, 12, 1)]
    c = build_context(boxes, 70, 6, 400)
    assert c.word == "räume" and c.tokens[-2:] == ["mer", "auf."] and c.tight[:4] == [False, False, True, False]
    assert not c.cut_left and not c.cut_right
    assert build_context(boxes, 230, 6, 400).word == "Zimmer"           # перенос склеен
    assert build_context(boxes, 20, 26, 400).word == "Zimmer"
    c = build_context(boxes, 70, 6, 251)                                  # «Zim-» упирается в край — выброшен
    assert c.cut_right and "Zim-" not in c.tokens
    c = build_context([Box("ame", 0, 0, 30, 12, 0), Box("Zimmer", 40, 0, 60, 12, 0), Box("auf.", 106, 0, 30, 12, 0)],
                      120, 6, 400)
    assert c.cut_left and c.tokens == ["Zimmer", "auf."]


def test_pick_word():
    from ocrword import Box, part_under_cursor, pick_word
    # две строки: «Das Haus ist groß» (y 0..12) и «Küche/Bad» (y 20..32)
    boxes = [Box("Das", 0, 0, 30, 12), Box("Haus", 35, 0, 40, 12), Box("ist", 80, 0, 20, 12),
             Box("Küche/Bad", 0, 20, 90, 12)]
    assert pick_word(boxes, 50, 6) == "Haus"
    assert pick_word(boxes, 36, 6) == "Haus"          # самый край слова
    assert pick_word(boxes, 32.5, 6) is None          # промежуток между словами — ничего, не соседнее
    assert pick_word(boxes, 50, 16) is None           # между строками — ничего
    assert pick_word(boxes, 300, 100) is None
    assert pick_word(boxes, 20, 26) == "Küche"        # склейка: левая часть
    assert pick_word(boxes, 80, 26) == "Bad"          # склейка: правая часть
    assert part_under_cursor("Haus,", 0, 50, 10) == "Haus"
    assert part_under_cursor("Sims", 0, 40, 20) == "Sims"
    assert part_under_cursor("E-Mail", 0, 60, 50) == "E-Mail"   # дефис внутри слова не режем


def test_download_resume():
    import build_dict as bd
    payload = os.urandom(3_000_000)

    class H(http.server.BaseHTTPRequestHandler):
        fail_once = [True]
        def log_message(self, *a): pass
        def do_GET(self):
            rng = self.headers.get("Range")
            start = int(rng.split("=")[1].split("-")[0]) if rng else 0
            body = payload[start:]
            self.send_response(206 if rng else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if H.fail_once[0] and not rng:       # обрыв на середине первой попытки
                H.fail_once[0] = False
                self.wfile.write(body[:1_200_000])
                self.wfile.flush()
                self.connection.close()
                return
            self.wfile.write(body)
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    dest = os.path.join(tempfile.mkdtemp(), "f.bin")
    bd.download(f"http://127.0.0.1:{srv.server_port}/f", dest)
    assert open(dest, "rb").read() == payload
    srv.shutdown()


def test_online_and_config():
    from online import Online, parse_response
    from config import Config
    from engine import Engine
    d = tempfile.mkdtemp()
    data = {"de": [{"partOfSpeech": "Noun", "definitions": [{"definition": "<b>house</b>"}]}]}
    o = Online(d + "/c.sqlite"); calls = []
    o._fetch = lambda t: (calls.append(t), data if t == "Haus" else None)[1]
    assert o.lookup("haus")[0].en[0]["gloss"] == "house"
    n = len(calls); o.lookup("haus"); assert len(calls) == n        # из кэша
    cfg = Config(d + "/cfg.json"); cfg.set("key", "alt")
    assert Config(d + "/cfg.json")["key"] == "alt"
    eng = Engine(cfg, d); eng.online._fetch = o._fetch
    assert eng.lookup("Haus")[1] == "online"


def test_recapture_when_word_cut():
    from ocrword import Box, Ocr
    o = Ocr.__new__(Ocr)
    o.scale, o.half_w, o.half_h = 1, 50, 20
    calls = []

    def fake(cx, cy, hw, hh, mode="raw"):
        calls.append(hw)
        if hw == 50:   # узкий снимок: слово упирается в правый край -> обрубок
            return [Box("Küchent", 40, 10, 60, 14)], 50, 20, 100, 40
        return [Box("Küchentisch", 90, 10, 90, 14)], 100, 20, 200, 40
    o._recognize = fake
    assert o.word_at(500, 300) == "Küchentisch" and calls == [50, 100]


def test_prebuilt_dictionary():
    """The ready-made dictionary is downloaded, checked against its SHA-256 and rejected when damaged."""
    import hashlib, json, sqlite3, zipfile, functools
    import dictdl
    tmp = tempfile.mkdtemp()
    srv_dir = os.path.join(tmp, "srv"); os.makedirs(srv_dir)
    db = sqlite3.connect(os.path.join(tmp, "dict.sqlite"))
    db.executescript("CREATE TABLE entries(id INTEGER PRIMARY KEY, word TEXT); CREATE TABLE forms(lower TEXT);")
    db.executemany("INSERT INTO entries(word) VALUES(?)", [(f"w{i}",) for i in range(dictdl.MIN_ENTRIES + 5)])
    db.commit(); db.close()
    zp = os.path.join(srv_dir, "mitsuke-dictionary.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(tmp, "dict.sqlite"), "dict.sqlite")
    meta = {"format": 1, "sha256": hashlib.sha256(open(zp, "rb").read()).hexdigest(), "entries": dictdl.MIN_ENTRIES + 5}
    json.dump(meta, open(os.path.join(srv_dir, "mitsuke-dictionary.json"), "w"))
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=srv_dir)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    work = os.path.join(tmp, "work"); os.makedirs(work)
    try:
        new, m = dictdl.fetch("x/y", work, base=base)
        assert os.path.exists(new) and m["entries"] == dictdl.MIN_ENTRIES + 5
        meta["sha256"] = "0" * 64                                          # damaged download is refused
        json.dump(meta, open(os.path.join(srv_dir, "mitsuke-dictionary.json"), "w"))
        try:
            dictdl.fetch("x/y", work, base=base)
            assert False, "a checksum mismatch must be rejected"
        except ValueError:
            pass
    finally:
        srv.shutdown()


def test_pronunciation_data():
    """IPA and recording names come out of Wiktionary entries; recording URLs follow Commons' layout."""
    import build_dict
    from gui.audio import recording_url
    e = {"sounds": [{"ipa": "[haʊ̯s]"}, {"audio": "De-Haus.ogg"},
                    {"audio": "De-Haus2.ogg", "tags": ["Germany", "Berlin"]}, {"audio": "De-Haus.ogg"}]}
    ipa, audio = build_dict.parse_sounds(e)
    assert ipa == "[haʊ̯s]" and [a["f"] for a in audio] == ["De-Haus.ogg", "De-Haus2.ogg"]
    assert audio[1]["r"] == "Germany, Berlin"
    # the same address Wiktionary itself links to for the MP3 rendition
    assert recording_url("De-Haus.ogg") == \
        "https://upload.wikimedia.org/wikipedia/commons/transcoded/7/7e/De-Haus.ogg/De-Haus.ogg.mp3"


def test_german_only_words():
    """Words only the German Wiktionary has: their own entry with gender, plural, German definition and the
    English translation where it gives one — not a guess assembled from the parts."""
    d = build()
    a = d.lookup("Abschlussball")[0]
    assert (a.word, a.gender, a.plural, a.parts) == ("Abschlussball", "m", "Abschlussbälle", [])
    assert a.en == [] and a.de[0].startswith("Tanz- und Festveranstaltung") and a.ipa == "[ˈapʃlʊsˌbal]"
    assert d.lookup("Abschlussbällen")[0].word == "Abschlussball"          # its forms lead to it
    m = d.lookup("Maustasten")[0]
    assert (m.word, m.gender) == ("Maustaste", "f") and m.en[0]["gloss"] == "mouse button"
    assert m.ipa == "" and m.audio[0]["f"] == "De-Maustaste.ogg"          # the "[…]" placeholder is dropped
    import render as R
    text = R.plain_text(R.build([a], "Abschlussball", opts={"german": False}))
    assert "Tanz- und Festveranstaltung" in text                         # shown even with German definitions off


def test_settings_survive_damage():
    """A power cut in the middle of a write, a deleted file or one bad value must not reset the settings."""
    import json
    from config import Config
    d = tempfile.mkdtemp()
    p = os.path.join(d, "config.json")
    c = Config(p)
    c.set("key", "alt")
    c.set("hold_ms", 160)
    open(p, "w").write('{"key": "al')                                   # cut off mid-write
    c = Config(p)
    assert (c["key"], c["hold_ms"], c.loaded_from) == ("alt", 160, "backup")
    assert any(n.startswith("config.damaged-") for n in os.listdir(d))    # the damaged file is kept, not lost
    os.remove(p)                                                         # deleted
    assert Config(p)["key"] == "alt"
    json.dump({"key": "banana", "hold_ms": 200, "glass": "yes"}, open(p, "w"))
    c = Config(p)                                                        # one bad value doesn't reset the rest
    assert (c["key"], c["hold_ms"], c["glass"]) == ("shift", 200, True)


def test_words_backup_and_restore():
    from words import WordStore
    d = tempfile.mkdtemp()
    p = os.path.join(d, "words.sqlite")
    s = WordStore(p)
    s.add("entdecken", "verb", "", "to discover")
    assert s.backup() and not s.backup()                                 # once a day
    s.db.close()
    open(p, "wb").write(b"not a database at all" * 50)                   # the file gets destroyed
    s = WordStore(p)
    assert s.restored and s.has("entdecken", "verb")


def test_history_and_notfound():
    from words import WordStore
    import notfound
    d = build()
    s = WordStore(os.path.join(tempfile.mkdtemp(), "words.sqlite"))
    e = d.lookup("Kühlschrank")[0]
    t = 1_800_000_000.0
    assert s.seen(e, "Der Kühlschrank ist leer.", now=t) == 1
    assert s.seen(e, "", now=t + 60) == 1                   # same encounter: hovering it again a minute later
    assert s.seen(e, "", now=t + 3600) == 2                 # an hour later: it came up again
    h = s.history()
    assert h[0]["word"] == "Kühlschrank" and h[0]["count"] == 2 and h[0]["context"] == "Der Kühlschrank ist leer."
    assert not h[0]["saved"] and s.save_from_history(h[0]["id"]) and s.history()[0]["saved"]
    assert s.history(since=t + 7200) == []                  # "today" / "week" filters by last_seen
    # the not-found journal keeps only the newest cases
    folder = tempfile.mkdtemp()
    old = notfound.MAX_CASES
    notfound.MAX_CASES = 3
    try:
        for i in range(5):
            notfound.record(folder, f"Wort{i}")
        lines = open(os.path.join(folder, "notfound", "notfound.jsonl"), encoding="utf-8").read().splitlines()
        assert len(lines) == 3 and '"Wort4"' in lines[-1]
    finally:
        notfound.MAX_CASES = old


def test_sentence_key():
    """Sentence key: the sentence is cut from the block, broken words are rejoined, reads come from the paused
    picture, the two keys never clash, and Google's answer is parsed."""
    import main
    from config import Config
    from ocrword import Ocr
    from PIL import Image
    from translate import parse
    toks = ["Das", "ist", "gut.", "Klicke", "im", "Live-", "Modus", "auf", "einen", "Kü-", "chentisch!", "Ja."]
    lo, hi = main.sentence_span(toks, 7)
    assert (lo, hi) == (3, 10)
    assert main.join_lines(toks[lo:hi + 1]) == "Klicke im Live-Modus auf einen Küchentisch!"
    # the paused picture: crops come from it, beyond its edge they are padded
    ocr = Ocr.__new__(Ocr)
    img = Image.new("RGBA", (100, 50), (10, 20, 30, 255))
    ocr.frozen = (1000, 0, img)
    w, h, data = ocr.grab(990, 10, 20, 5)
    assert (w, h) == (20, 5) and data[10 * 4:10 * 4 + 3] == bytes((30, 20, 10))
    ocr.thaw()
    assert ocr.frozen is None
    # word key and sentence key swap instead of clashing
    app = types.SimpleNamespace(cfg=Config(os.path.join(tempfile.mkdtemp(), "c.json")), current_word=None,
                                apply_autostart=lambda: None, refresh_window=lambda: None, ui=None, gui=None)
    app.cfg.set("key", "alt")
    app.cfg.set("sentence_key", "ctrl")
    main.App.set_setting(app, "sentence_key", "alt")
    assert (app.cfg["key"], app.cfg["sentence_key"]) == ("ctrl", "alt")
    main.App.set_setting(app, "key", "alt")
    assert (app.cfg["key"], app.cfg["sentence_key"]) == ("alt", "ctrl")
    assert parse([[["Prom ", "Abschlussball ", None], ["is near.", "ist nah.", None]], None, "de"]) == "Prom is near."


def test_hotkeys():
    from hotkeys import (
        format_hotkey,
        has_cancel_key_pressed,
        is_hotkey_down,
        normalize_hotkey,
        parse_hotkey,
        qt_event_to_hotkey,
        qt_mouse_to_hotkey,
    )
    assert normalize_hotkey("Shift+Ctrl+A") == "ctrl+shift+a"
    assert normalize_hotkey("  Alt + Shift + Ctrl + F8 ") == "ctrl+alt+shift+f8"
    assert normalize_hotkey("shift") == "shift"
    assert normalize_hotkey("ctrl") == "ctrl"
    assert normalize_hotkey("alt") == "alt"
    assert normalize_hotkey("") == "none"
    assert normalize_hotkey("none") == "none"
    assert normalize_hotkey("off") == "none"
    assert normalize_hotkey("Ctrl+Mouse4") == "ctrl+xbutton1"

    for bad in ("banana", "ctrl+", "ctrl+shift", "ctrl+q+w", "unknown+a", 123):
        try:
            normalize_hotkey(bad)
            assert False, f"expected ValueError for {bad!r}"
        except ValueError:
            pass

    assert format_hotkey("ctrl+q") == "Ctrl + Q"
    assert format_hotkey("xbutton1") == "Mouse 4"
    assert format_hotkey("xbutton2") == "Mouse 5"
    assert format_hotkey("mbutton") == "Middle Mouse"
    assert format_hotkey("none") == "Off"
    assert format_hotkey("caps_lock") == "Caps Lock"

    bare = parse_hotkey("shift")
    assert bare.is_bare_modifier and bare.enabled and bare.vk is None and bare.modifiers == frozenset({0x10})
    assert is_hotkey_down(bare, lambda vk: vk == 0x10)
    assert not is_hotkey_down(bare, lambda vk: vk in (0x10, 0x11))

    combo = parse_hotkey("ctrl+q")
    assert not combo.is_bare_modifier and combo.enabled and combo.vk == 0x51 and combo.modifiers == frozenset({0x11})
    assert is_hotkey_down(combo, lambda vk: vk in (0x11, 0x51))
    assert not is_hotkey_down(combo, lambda vk: vk in (0x11, 0x10, 0x51))     # extra Shift must reject Ctrl+Q
    assert not is_hotkey_down(combo, lambda vk: vk == 0x51)                  # missing Ctrl

    xb1 = parse_hotkey("xbutton1")
    xb2 = parse_hotkey("ctrl+xbutton2")
    assert is_hotkey_down(xb1, lambda vk: vk == 0x05)
    assert not is_hotkey_down(xb1, lambda vk: vk in (0x05, 0x11))
    assert is_hotkey_down(xb2, lambda vk: vk in (0x11, 0x06))

    disabled = parse_hotkey("none")
    assert not disabled.enabled
    assert not is_hotkey_down(disabled, lambda _vk: True)

    cancel_vks = [0x01, 0x04, 0x43, 0x51]
    assert has_cancel_key_pressed(parse_hotkey("ctrl"), cancel_vks, lambda vk: vk in (0x11, 0x43))
    assert not has_cancel_key_pressed(combo, cancel_vks, lambda vk: vk in (0x11, 0x51))
    assert has_cancel_key_pressed(combo, cancel_vks, lambda vk: vk in (0x11, 0x51, 0x43))

    assert qt_event_to_hotkey(0x51, 0x04000000) == "ctrl+q"
    assert qt_event_to_hotkey(0x01000020, 0x02000000) == "shift"
    assert qt_event_to_hotkey(0x01000020, 0x04000000 | 0x02000000) is None
    assert qt_event_to_hotkey(0x01000002, 0x02000000) == "shift+tab"
    assert qt_event_to_hotkey(0x7E, 0x02000000) == "shift+grave"
    # non-English layout (e.g. Russian Cyrillic 'Й' 0x0419 with Ctrl + scan code 0x10 -> Q)
    assert qt_event_to_hotkey(0x0419, 0x04000000, scan_code=0x10, vk_from_scan=lambda sc: 0x51 if sc == 0x10 else 0) == "ctrl+q"
    assert qt_event_to_hotkey(0x0419, 0x04000000, scan_code=0x10, vk_from_scan=lambda _sc: 0) is None
    assert qt_mouse_to_hotkey(0x08, 0x04000000) == "ctrl+xbutton1"
    assert qt_mouse_to_hotkey(0x10, 0) == "xbutton2"
    assert qt_mouse_to_hotkey(0x04, 0x08000000) == "alt+mbutton"


def test_hotkey_config_and_conflict():
    import json
    from config import Config
    d = tempfile.mkdtemp()
    p = os.path.join(d, "config.json")
    json.dump({
        "key": "Shift+Ctrl+Q",
        "sentence_key": "bad_hotkey",
        "screen_key": "off",
        "hold_ms": 220,
    }, open(p, "w"))
    c = Config(p)
    assert c["key"] == "ctrl+shift+q"
    assert c["sentence_key"] == "ctrl"           # invalid value fell back to default
    assert c["screen_key"] == "none"             # legacy "off" migrated to "none"
    assert c["hold_ms"] == 220

    assert c.hotkey_conflict("screen_key", "ctrl+shift+q") == "key"
    assert c.hotkey_conflict("screen_key", "none") is None
    assert c.hotkey_conflict("key", "ctrl+shift+q") is None
    c.set("screen_key", "Alt+F4")
    assert c["screen_key"] == "alt+f4"
    try:
        c.set("key", "not_a_key")
        assert False, "expected ValueError on invalid hotkey"
    except ValueError:
        pass
    assert c["key"] == "ctrl+shift+q"

    import main, threading
    app = types.SimpleNamespace(cfg=c, recording_hotkey=threading.Event(), _hotkey_cache={})
    main.App.set_recording_hotkey(app, True)
    assert app.recording_hotkey.is_set()
    main.App.set_recording_hotkey(app, False)
    assert not app.recording_hotkey.is_set()
    spec = main.App._hotkey_spec(app, "screen_key")
    assert spec.spec == "alt+f4" and main.App._spec_down(spec, lambda vk: vk in (0x12, 0x73))


def test_langs_and_config():
    import json
    import translate
    from config import CHOICES, Config
    from langs import LANGUAGES, TARGET_LANGUAGES, dict_path, get_lang, is_valid_lang

    assert set(LANGUAGES) == {"de", "ja", "ko"}
    assert is_valid_lang("de") and is_valid_lang("ja") and is_valid_lang("ko") and not is_valid_lang("fr")
    de, ja, ko = get_lang("de"), get_lang("ja"), get_lang("ko")
    assert (de.bcp47, de.ocr_capability, de.space_delimited) == ("de-DE", "Language.OCR~~~de-DE", True)
    assert (ja.bcp47, ja.ocr_capability, ja.space_delimited) == ("ja-JP", "Language.OCR~~~ja-JP", False)
    assert (ko.bcp47, ko.ocr_capability, ko.space_delimited) == ("ko-KR", "Language.OCR~~~ko-KR", True)
    assert ja.wikimedia_prefix == "Ja-" and ko.wikimedia_prefix == "Ko-"
    assert len(ja.audio_samples) >= 2 and len(ko.audio_samples) >= 2
    assert dict_path("data", "de").name == "dict.sqlite"
    assert dict_path("data", "ja").name == "dict_ja.sqlite"
    assert dict_path("data", "ko").name == "dict_ko.sqlite"
    assert CHOICES["sentence_lang"] == tuple(c for c, _ in TARGET_LANGUAGES)
    assert translate.LANGUAGES == TARGET_LANGUAGES

    d = tempfile.mkdtemp()
    p = os.path.join(d, "config.json")
    json.dump({"lang": "ja"}, open(p, "w"))
    assert Config(p)["lang"] == "ja"
    json.dump({"lang": "ko"}, open(p, "w"))
    assert Config(p)["lang"] == "ko"
    json.dump({"lang": "invalid_lang"}, open(p, "w"))
    assert Config(p)["lang"] == "de"
    c = Config(p)
    try:
        c.set("lang", "fr")
        assert False, "expected ValueError for invalid lang"
    except ValueError:
        pass
    c.set("lang", "ja")
    assert Config(p)["lang"] == "ja"


def test_multilang_cache_isolation():
    import json, sqlite3, time
    from online import Online, parse_response
    from translate import Translator

    d = tempfile.mkdtemp()
    # Pre-seed an existing v2.x online_cache.sqlite with a bare 'de' key ("Haus")
    op = os.path.join(d, "online_cache.sqlite")
    odb = sqlite3.connect(op)
    odb.execute("CREATE TABLE cache(word TEXT PRIMARY KEY, data TEXT, ts REAL)")
    odb.execute("INSERT INTO cache VALUES(?,?,?)", (
        "Haus",
        json.dumps({"de": [{"partOfSpeech": "Noun", "definitions": [{"definition": "house"}]}]}),
        time.time(),
    ))
    odb.commit()
    odb.close()

    o = Online(op)
    calls = []
    payloads = {
        "猫": {"ja": [{"partOfSpeech": "Noun", "definitions": [{"definition": "cat"}]}]},
        "Haus": {"ja": [{"partOfSpeech": "Noun", "definitions": [{"definition": "ja-mock"}]}]},
    }
    o._fetch = lambda t: (calls.append(t), payloads.get(t))[1]
    assert o.lookup("Haus", lang="de")[0].en[0]["gloss"] == "house" and calls == []
    assert o.lookup("Haus", lang="ja")[0].en[0]["gloss"] == "ja-mock" and calls == ["Haus"]
    assert o.lookup("猫", lang="ja")[0].en[0]["gloss"] == "cat"
    assert o.lookup("猫", lang="ko") == []
    assert parse_response(payloads["猫"], lang="ja")[0].en[0]["gloss"] == "cat"
    assert parse_response(payloads["猫"], lang="de") == []

    # Pre-seed an existing translations.sqlite with a bare 'de' src key
    tp = os.path.join(d, "translations.sqlite")
    tdb = sqlite3.connect(tp)
    tdb.execute("CREATE TABLE sentences(src TEXT, lang TEXT, text TEXT, ts REAL, PRIMARY KEY(src, lang))")
    tdb.execute("INSERT INTO sentences VALUES(?,?,?,?)", ("Hallo", "en", "Hello (de)", time.time()))
    tdb.commit()
    tdb.close()

    tr = Translator(tp)
    assert tr.cached("Hallo", "en", source_lang="de") == "Hello (de)"
    assert tr.cached("Hallo", "en", source_lang="ja") is None
    tr.db.execute("INSERT INTO sentences VALUES(?,?,?,?)", ("ja:猫", "en", "Cat", time.time()))
    tr.db.commit()
    assert tr.cached("猫", "en", source_lang="ja") == "Cat"
    assert tr.cached("猫", "en", source_lang="ko") is None
    tr.close()


def test_multilang_engine_and_audio():
    import shutil
    from config import Config
    from engine import Engine
    from gui.audio import Player

    d = tempfile.mkdtemp()
    # Put a German dict.sqlite into data_dir, but NO dict_ja.sqlite
    de_src = build().db.execute("PRAGMA database_list").fetchone()[2]
    shutil.copy2(de_src, os.path.join(d, "dict.sqlite"))
    cfg = Config(os.path.join(d, "config.json"))
    cfg.set("lang", "ja")

    eng = Engine(cfg, d)
    assert not eng.has_offline and eng.dict is None
    seen_calls = []
    eng.online._fetch = lambda t: (seen_calls.append(t), {
        "ja": [{"partOfSpeech": "Noun", "definitions": [{"definition": "house"}]}]
    } if t == "Haus" else None)[1]
    ents, src = eng.lookup("Haus")
    assert src == "online" and ents[0].en[0]["gloss"] == "house" and seen_calls == ["Haus"]

    # Switching back to 'de' opens dict.sqlite and clears cache
    eng.set_lang("de")
    assert eng.has_offline
    ents2, src2 = eng.lookup("Haus")
    assert src2 == "offline" and ents2[0].gender == "n"
    eng.close()

    # Audio cache paths keep 'de' at root and isolate 'ja'/'ko' in subdirs
    pl = Player(d)
    assert os.path.dirname(pl._cache_path("De-Haus.ogg", "de")) == os.path.join(d, "audio")
    assert os.path.dirname(pl._cache_path("Ja-猫.ogg", "ja")) == os.path.join(d, "audio", "ja")
    assert os.path.dirname(pl._cache_path("Ko-사랑.ogg", "ko")) == os.path.join(d, "audio", "ko")
    assert pl._pick_voice([types.SimpleNamespace(language="ja-JP")], "ja").language == "ja-JP"
    assert pl._pick_voice([types.SimpleNamespace(language="de-DE")], "ko") is None

    import main
    ja_toks = ["猫", "だ", "。", "図", "書", "館", "で", "本", "を", "読", "む", "。"]
    assert main.sentence_span(ja_toks, 4) == (3, 11)
    assert main.join_lines(ja_toks[3:12], space_delimited=False) == "図書館で本を読む。"
    assert main.sentence_around(ja_toks, 0, space_delimited=False) == "猫だ。"
    assert main.App._min_alpha(types.SimpleNamespace(cfg={"lang": "de"})) == 2
    assert main.App._min_alpha(types.SimpleNamespace(cfg={"lang": "ja"})) == 1
    assert main.App._min_alpha(types.SimpleNamespace(cfg={"lang": "ko"})) == 1
