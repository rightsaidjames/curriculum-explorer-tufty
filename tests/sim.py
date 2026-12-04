"""Headless desktop simulator for the Curriculum Explorer Badgeware app.

Stubs the Badgeware builtins (screen, badge, color, rect, vec2, font, run, ...)
and the firmware's `wifi` and `fetch` modules, then drives the real app code
with scripted button presses.

    python3 tests/sim.py            # live Oak API if .env has OAK_API_KEY, else sample data
    python3 tests/sim.py --sample   # always use built-in sample data

Nothing is drawn; the simulator records the text each frame would show.
"""

import builtins
import json
import os
import sys
import types
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "curriculum_explorer")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sample_data  # noqa: E402


# --- Badgeware stubs -------------------------------------------------------------

class vec2:
    def __init__(self, x=0, y=0):
        self.x, self.y = x, y


class rect:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class _Color:
    @staticmethod
    def rgb(r, g, b, a=255):
        return (r, g, b, a)


class _Font:
    absolute = "absolute"

    @staticmethod
    def load(path):
        if not os.path.exists(path):
            raise OSError(2, "no font")
        return "vector:" + path


class _Image:
    OFF, X2, X4 = 0, 2, 4


class Screen:
    # Pretend the font lacks these, so the fallback path is exercised
    MISSING = ("√", "≠")

    def __init__(self):
        self.pen = None
        self.font = None
        self.antialias = 0
        self.frame_text = []

    def clear(self):
        self.frame_text = []

    def rectangle(self, *a):
        assert len(a) == 4, a
        assert all(isinstance(v, int) for v in a), a

    def line(self, a, b):
        pass

    def _wrap(self, text, w, pt):
        cw = max(1.0, pt * 0.55)       # rough Lexend average glyph width
        per_line = max(1, int(w / cw))
        lines = 0
        for para in text.split("\n"):
            lines += 1
            cur = 0
            for word in para.split(" "):
                n = len(word) + (1 if cur else 0)
                if cur and cur + n > per_line:
                    lines += 1
                    cur = len(word)
                else:
                    cur += n
        return lines

    @staticmethod
    def _check_markup(text):
        t = text.replace("[[", "")
        assert "[" not in t, "unescaped markup: %r" % text

    def measure_text(self, text, at=None, font_size=0, **kw):
        self._check_markup(text)
        if text in self.MISSING:
            return (0, 0)
        pt = font_size or 12
        if isinstance(at, rect):
            return (at.w, self._wrap(text, at.w, pt) * pt * 1.3)
        return (len(text) * pt * 0.55, pt * 1.3)

    def text(self, text, at=None, font_size=0, align=None, overflow=None, **kw):
        assert isinstance(at, (rect, vec2)), "text() position must be rect or vec2"
        self._check_markup(text)
        for ch in self.MISSING:
            assert ch not in text, "undrawable character reached text(): %r" % text
        self.frame_text.append(text.replace("[[", "["))


class Badge:
    def __init__(self):
        self.ticks = 0
        self._pressed = set()
        self.default_clear = None

    def mode(self, m):
        pass

    def pressed(self, b):
        return b in self._pressed

    def held(self, b):
        return b in self._pressed


def install_builtins():
    b = builtins
    b.vec2, b.rect, b.color, b.font, b.image = vec2, rect, _Color, _Font, _Image
    b.screen = Screen()
    b.badge = Badge()
    b.HIRES, b.VSYNC, b.LORES = 1, 2, 0
    b.CENTER, b.TOP, b.LEFT = "center", "top", "left"
    b.ELLIPSES = "ellipses"
    for name in ("BUTTON_A", "BUTTON_B", "BUTTON_C", "BUTTON_UP", "BUTTON_DOWN", "BUTTON_HOME"):
        setattr(b, name, name)
    b.run = lambda fn: None   # the simulator drives update() itself


def install_wifi():
    m = types.ModuleType("wifi")
    m.connect = lambda *a, **k: True
    m.status = lambda: (3, "Got IP")
    sys.modules["wifi"] = m


DEVICE_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/26.4 Safari/605.1.15")


class LiveData:
    def __init__(self, key):
        self.key = key
        self.paths = []

    def get(self, path):
        self.paths.append(path)
        req = urllib.request.Request("https://open-api.thenational.academy/" + path.lstrip("/"),
                                     headers={"Authorization": "Bearer " + self.key,
                                              "Accept": "application/json",
                                              # Same default as the firmware's fetch.AsyncFetch;
                                              # the API's CDN rejects Python's urllib UA with 403.
                                              "User-Agent": DEVICE_UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                return r.status, json.loads(body), len(body)
        except urllib.error.HTTPError as e:
            return e.code, None, 0


class SampleSource:
    def __init__(self):
        self.paths = []

    def get(self, path):
        self.paths.append(path)
        status, data = sample_data.respond(path)
        return status, data, len(json.dumps(data))


def install_fetch(source, max_seen):
    m = types.ModuleType("fetch")

    class AsyncFetch:
        IDLE, FETCHING, DONE, ERROR = 0, 1, 2, 3

        def __init__(self, host, port=None, use_tls=True, max_bytes=None, timeout=None, **kw):
            assert host == "open-api.thenational.academy"
            self.max_bytes = max_bytes
            self._pending = None
            self._steps = 0
            self.http_status = None
            self._data = None
            self._on_error = None

        def on_error(self, fn):
            self._on_error = fn

        def fetch(self, path, headers=None, **kw):
            if self._pending is not None:
                raise RuntimeError("Cannot interrupt a running fetch...")
            assert headers and headers["Authorization"].startswith("Bearer ")
            assert " " not in path, path
            self._pending = path
            self._steps = 2   # pretend it takes a couple of frames

        def update(self):
            if self._pending is None:
                return self.IDLE
            self._steps -= 1
            if self._steps > 0:
                return self.FETCHING
            path, self._pending = self._pending, None
            self.http_status, self._data, size = source.get(path)
            max_seen[0] = max(max_seen[0], size)
            assert size <= self.max_bytes, "response of %d bytes exceeds max_bytes" % size
            if self.http_status == 200:
                return self.DONE
            assert self._on_error and self._on_error(self)
            return self.ERROR

        def to_json(self):
            return json.loads(json.dumps(self._data))

        def reset(self):
            self._pending = None

    m.AsyncFetch = AsyncFetch
    sys.modules["fetch"] = m


# --- Driver ------------------------------------------------------------------------

class Sim:
    def __init__(self, mod):
        self.mod = mod
        self.app = mod.app
        self.L = mod.L

    def frame(self, *buttons):
        builtins.badge._pressed = set(buttons)
        builtins.badge.ticks += 16
        self.app.update()
        builtins.badge._pressed = set()
        return builtins.screen.frame_text

    def settle(self, limit=500):
        """Run frames until no request is in flight; fail on an error panel."""
        for _ in range(limit):
            if self.app.req is None:
                break
            self.frame()
        assert self.app.req is None, "request never finished"
        assert self.app.err is None, "error: " + self.app.err["msg"]
        return self.frame()

    def view(self):
        return self.app.top()

    def items(self):
        return [it["text"] for it in self.view().spec["items"]]

    def choose(self, text_or_index):
        """Move the selection to an item (by index or text prefix) and press B."""
        v = self.view()
        if isinstance(text_or_index, int):
            target = text_or_index
        else:
            matches = [i for i, t in enumerate(self.items()) if t.startswith(text_or_index)]
            assert matches, "no item %r in %r" % (text_or_index, self.items())
            target = matches[0]
        for _ in range(400):
            if v.index == target:
                break
            self.frame(BUTTON_DOWN if v.index < target else BUTTON_UP)
        assert v.index == target, (v.index, target)
        before = len(self.app.stack)
        self.frame(BUTTON_B)
        self.settle()
        assert len(self.app.stack) == before + 1, "B didn't open a page (%s)" % self.view().title
        return self.view()

    def back(self):
        n = len(self.app.stack)
        self.frame(BUTTON_A)
        assert len(self.app.stack) == n - 1

    def read_to_end(self):
        """Scroll a page to the bottom with C, checking the text is reachable."""
        v = self.view()
        for _ in range(200):
            if v.is_list and v.index >= 0:
                return
            if not v.is_list and v.scroll >= max(0, v.height - self.mod.VIEW_H):
                return
            self.frame(BUTTON_C)
        raise AssertionError("couldn't reach the end of " + v.title)


def load_app(source):
    install_builtins()
    install_wifi()
    max_seen = [0]
    install_fetch(source, max_seen)
    sys.path.insert(0, APP)
    os.chdir(APP)   # like the badge, so the app finds fonts/ relative to itself
    for name in ("ce_logic", "ce_api", "curriculum_explorer_app"):
        sys.modules.pop(name, None)
    import ce_logic
    real = ce_logic.load_api_key
    ce_logic.load_api_key = lambda paths: getattr(source, "key", None) or "sample-key"
    import importlib.util
    spec = importlib.util.spec_from_file_location("curriculum_explorer_app", os.path.join(APP, "__init__.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curriculum_explorer_app"] = mod
    spec.loader.exec_module(mod)
    ce_logic.load_api_key = real
    return mod, max_seen


def show(sim, label):
    v = sim.view()
    print("  %s: %s" % (label, v.title))
    for it in v.spec["items"][:4]:
        print("      - %s%s" % (it["text"], " (%s)" % it["sub"] if it.get("sub") else ""))
    if len(v.spec["items"]) > 4:
        print("      ... %d items" % len(v.spec["items"]))


def blocks_text(view):
    return [t for _, t in view.spec["blocks"]]


def browse_lessons(sim, live):
    """From a unit page: check the info, open the first lesson, step to the next."""
    items = sim.view().spec["items"]
    if items and items[0]["act"] and items[0]["act"][0] == sim.L.A_OPTION:
        print("    unit options:", ", ".join(it["text"] for it in items))
        sim.choose(0)
    unit = sim.view()
    labels = [t for s, t in unit.spec["blocks"] if s == "label"]
    print("    unit sections:", ", ".join(labels))
    assert "Unit description" in labels or not live
    assert any(l.startswith("Lessons") for l in labels)
    if unit.height > sim.mod.VIEW_H:
        assert unit.index == -1, "long unit pages should start reading the text"
    sim.read_to_end()
    assert unit.index == 0
    # UP from the first lesson goes back to reading
    if unit.first_item_row and unit.height > sim.mod.VIEW_H:
        sim.frame(BUTTON_UP)
        assert unit.index == -1
        sim.frame(BUTTON_DOWN)
        sim.read_to_end()
    first = [i for i, it in enumerate(unit.spec["items"]) if it["act"]]
    assert first, "no published lessons"
    lesson = sim.choose(first[0])
    labels = [t for s, t in lesson.spec["blocks"] if s == "label"]
    print("    lesson sections:", ", ".join(labels))
    assert "Key learning points" in labels
    for banned in ("Quiz", "Starter quiz", "Exit quiz", "Downloads", "Slide deck", "Video"):
        assert banned not in labels
    sim.read_to_end()
    if lesson.spec["next"]:
        nxt = lesson.spec["next"][1]
        depth = len(sim.app.stack)
        sim.frame(BUTTON_B)
        sim.settle()
        assert len(sim.app.stack) == depth, "next lesson should replace the lesson page"
        print("    next lesson:", sim.view().spec["blocks"][0][1])
        sim.back()
        assert sim.view() is unit and unit.index == nxt, (unit.index, nxt)
    else:
        sim.back()


def main():
    sample = "--sample" in sys.argv
    sys.path.insert(0, APP)
    import ce_logic
    key = None if sample else ce_logic.load_api_key((os.path.join(ROOT, ".env"),))
    live = bool(key)
    print("Mode:", "LIVE Oak API" if live else "sample data")
    source = LiveData(key) if live else SampleSource()
    mod, max_seen = load_app(source)
    sim = Sim(mod)

    sim.settle()
    show(sim, "Home")
    assert "Maths" in sim.items() and "About this app" in sim.items()

    # Primary: Maths, KS2, Year 3
    sim.choose("Maths")
    show(sim, "Subject")
    sim.choose("Key Stage 2")
    sim.choose("Year 3")
    show(sim, "Units")
    sim.choose(0)
    browse_lessons(sim, live)
    sim.back()  # unit -> units
    sim.back()  # units -> years
    sim.back()  # years -> key stages

    # KS4 maths: tier
    sim.choose("Key Stage 4")
    show(sim, "KS4 option")
    assert sim.view().spec["items"][0]["act"][0] == ce_logic.A_CHOOSE
    sim.choose("Higher")
    show(sim, "Years")
    sim.choose("Year 10")
    show(sim, "Units")
    sim.choose(0)
    browse_lessons(sim, live)
    for _ in range(5):
        sim.back()
    assert len(sim.app.stack) == 1 and sim.app.detail is None

    # KS4 science: exam board, exam subject, tier
    sim.choose("Science")
    sim.choose("Key Stage 4")
    asked = []
    while sim.view().spec["items"] and sim.view().spec["items"][0]["act"][0] == ce_logic.A_CHOOSE:
        v = sim.view()
        asked.append(v.title.split(": ", 1)[1])
        pick = {"choose an exam board": "AQA", "choose an exam subject": "Combined science",
                "choose a tier": "Foundation"}.get(asked[-1])
        sim.choose(pick if pick and any(t.startswith(pick) for t in sim.items()) else 0)
    print("  science KS4 asked:", "; ".join(asked))
    sim.choose("Year 11")
    show(sim, "Units")
    blocks = blocks_text(sim.view())
    assert not blocks or all("isn't available" not in b for b in blocks), blocks
    sim.choose(0)
    browse_lessons(sim, live)

    # Back to subjects, then KS4 computing (pathway then exam board)
    while len(sim.app.stack) > 1:
        sim.back()
    sim.choose("Computing")
    sim.choose("Key Stage 4")
    show(sim, "Computing KS4")
    assert any(t == "GCSE" for t in sim.items()), sim.items()
    sim.choose("GCSE")
    show(sim, "Computing GCSE")
    sim.choose("OCR")
    sim.choose("Year 10")
    sim.choose(0)
    browse_lessons(sim, live)
    while len(sim.app.stack) > 2:
        sim.back()
    sim.choose("Key Stage 4")
    sim.choose("Core")
    sim.choose("Year 11")
    show(sim, "Computing core units")
    sim.choose(0)
    browse_lessons(sim, live)

    while len(sim.app.stack) > 1:
        sim.back()
    sim.choose("About this app")
    assert any("Open Government Licence" in t for t in blocks_text(sim.view()))
    sim.back()

    if not live:
        # A 404 from the API shows an error panel; A closes it and keeps the page
        sim.choose("Art")
        sim.choose("Key Stage 3")
        assert sim.view().index == 0 and sim.items()[0] == "Year 7"
        sim.frame(BUTTON_B)   # art-secondary has no Year 7 units in the sample data
        for _ in range(20):
            if sim.app.req is None:
                break
            sim.frame()
        assert sim.app.err and "404" in sim.app.err["msg"], sim.app.err
        text = sim.frame()
        assert any("B: try again" in t for t in text), text
        sim.frame(BUTTON_A)
        assert sim.app.err is None and sim.view().title == "Art and design, Key Stage 3"
        print("  404: error panel, A closes it")

    print("Requests: %d, largest response: %d bytes" % (len(source.paths), max_seen[0]))
    print("SIM OK")


if __name__ == "__main__":
    main()
