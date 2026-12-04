# Curriculum Explorer for the Pimoroni Tufty 2350 (Badgeware)
#
# Browse subjects -> key stages -> (KS4 options) -> years -> units -> lessons
# from the Oak National Academy Open API. Each unit shows its description,
# why this why now, prior knowledge, national curriculum content, threads and
# categories, then its lessons. Each lesson shows its outcome, key learning
# points, keywords, misconceptions, teacher tips, equipment and content
# guidance. No lesson assets or quizzes are fetched.
#
# Controls: UP/DOWN move or scroll (hold to repeat), B open (or next lesson),
# A back, C page down, HOME exit.
#
# Contains curriculum content and metadata from Oak National Academy, licensed under the Open Government Licence v3.0.

import gc
import os
import sys

APP_DIR = "/system/apps/curriculum_explorer"
try:
    os.chdir(APP_DIR)
except OSError:
    pass
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import ce_api
import ce_logic as L

badge.mode(HIRES | VSYNC)
badge.default_clear = None

# --- Look and feel (all text/background pairs meet WCAG AA, 4.5:1 or better) ---
BG = color.rgb(16, 24, 40)
PANEL = color.rgb(30, 41, 59)
TEXT = color.rgb(248, 250, 252)      # 15.9:1 on BG, 13.4:1 on PANEL, 6.7:1 on ACCENT
MUTED = color.rgb(203, 213, 225)     # 11:1 on BG, 9.3:1 on PANEL
LABEL = color.rgb(253, 224, 71)      # section labels, 12.8:1 on BG
ACCENT = color.rgb(29, 78, 216)      # selected row
OUTLINE = color.rgb(250, 204, 21)    # focus outline (non-colour cue: the ">" marker)
OVERLAY = color.rgb(254, 243, 199)   # loading / error panel
OVERLAY_TEXT = color.rgb(30, 41, 59)  # 13.4:1 on OVERLAY

W, H = 320, 240
HEADER_H = 26
FOOTER_H = 20
PAD = 8
VIEW_TOP = HEADER_H + 4
VIEW_BOTTOM = H - FOOTER_H - 2
VIEW_H = VIEW_BOTTOM - VIEW_TOP
SCROLL_STEP = 28
REPEAT_DELAY = 350
REPEAT_EVERY = 90

STYLE_PT = {"h": 15, "p": 13, "muted": 12, "bullet": 13, "sub": 12, "label": 12}
ITEM_PT = 13
ITEM_SUB_PT = 11


def _load_font():
    # Lexend plus maths, Greek and accented glyphs (shared with the National
    # Curriculum app), then a system Lexend, then the built-in bitmap font
    for path in (APP_DIR + "/fonts/curriculum-sans.af", "fonts/curriculum-sans.af",
                 "/system/assets/fonts/lexend.af", "/assets/fonts/lexend.af"):
        try:
            return font.load(path), True
        except Exception:
            pass
    return font.absolute, False


FONT, IS_VECTOR = _load_font()
screen.font = FONT
screen.antialias = image.X2 if IS_VECTOR else image.OFF


def fsize(pt):
    return pt if IS_VECTOR else 1


def _drawable(ch):
    try:
        w, _ = screen.measure_text(ch, font_size=fsize(13))
        return w > 0
    except Exception:
        return False


# Characters this font can't draw -> plain fallbacks
GLYPH_MAP = {}
for _ch, _fb in L.FALLBACKS.items():
    if not IS_VECTOR or not _drawable(_ch):
        GLYPH_MAP[_ch] = _fb


def fix(text):
    """Swap undrawable characters for fallbacks, and escape '[' (text() markup)."""
    if not text:
        return ""
    for ch, fb in GLYPH_MAP.items():
        if ch in text:
            text = text.replace(ch, fb)
    if not IS_VECTOR:
        # The bitmap font is ASCII only
        text = "".join(c if ord(c) < 128 else "?" for c in text)
    return text.replace("[", "[[")


def measure_h(text, w, pt):
    _, h = screen.measure_text(text, rect(0, 0, w, 2000), font_size=fsize(pt))
    return int(h + 0.999)


def draw_text(text, x, y, w, h, pt):
    screen.text(text, rect(x, y, w, h), font_size=fsize(pt))


def text_w(text, pt):
    w, _ = screen.measure_text(text, font_size=fsize(pt))
    return int(w)


def box(x, y, w, h, c):
    screen.pen = c
    screen.rectangle(x, y, w, h)


def outline(x, y, w, h, c, t=2):
    screen.pen = c
    screen.rectangle(x, y, w, t)
    screen.rectangle(x, y + h - t, w, t)
    screen.rectangle(x, y, t, h)
    screen.rectangle(x + w - t, y, t, h)


# --- Page view -----------------------------------------------------------------

class PageView:
    """Lays out one page (blocks, then optional selectable items) and scrolls it.

    On a page whose intro is taller than the screen (a unit's information above
    its lessons), nothing is selected at first (index -1): DOWN scrolls the text
    until the first item is in view, then selects it. UP from the first item
    goes back to reading the text.
    """

    def __init__(self, spec, data=None):
        self.spec = spec
        self.data = data or {}
        self.title = fix(spec["title"])
        self.scroll = 0
        self.rows = []    # (kind, y, h, payload) in page coordinates
        self._layout()
        self.index = -1
        if self.is_list:
            _, y, h, _ = self._item_row(0)
            if y + h <= VIEW_H:
                self.index = 0

    def _layout(self):
        y = 0
        tw = W - 2 * PAD - 4   # leave room for the scrollbar
        for style, text in self.spec["blocks"]:
            pt = STYLE_PT.get(style, 13)
            t = fix(text)
            indent = 12 if style == "bullet" else (26 if style == "sub" else 0)
            if style in ("label", "h") and y > 0:
                y += 8
            h = measure_h(t, tw - indent, pt)
            self.rows.append(("block", y, h, (style, t, indent, pt)))
            y += h + 4
        if self.spec["blocks"] and self.spec["items"]:
            y += 4
        self.first_item_row = len(self.rows)
        for it in self.spec["items"]:
            t = fix(it["text"])
            th = measure_h(t, tw - 20, ITEM_PT)
            sub = fix(it["sub"]) if it.get("sub") else None
            sh = measure_h(sub, tw - 20, ITEM_SUB_PT) if sub else 0
            h = 8 + th + (sh + 2 if sub else 0) + 6
            self.rows.append(("item", y, h, (t, th, sub, sh)))
            y += h + 4
        self.height = y

    @property
    def is_list(self):
        return bool(self.spec["items"])

    def selected(self):
        if not self.is_list or self.index < 0:
            return None
        return self.spec["items"][self.index]

    def _item_row(self, i):
        return self.rows[self.first_item_row + i]

    def _clamp(self):
        self.scroll = max(0, min(self.scroll, max(0, self.height - VIEW_H)))

    def _reveal(self):
        _, y, h, _ = self._item_row(self.index)
        if self.index == 0 and y + h <= VIEW_H:
            self.scroll = 0   # keep the intro visible
        if y < self.scroll:
            self.scroll = y
        elif y + h > self.scroll + VIEW_H:
            self.scroll = y + h - VIEW_H if h <= VIEW_H else y
        self._clamp()

    def select(self, i):
        if self.is_list and 0 <= i < len(self.spec["items"]):
            self.index = i
            self._reveal()

    def down(self, page=False):
        if not self.is_list:
            self.scroll += (VIEW_H - 24) if page else SCROLL_STEP
            self._clamp()
            return
        n = len(self.spec["items"])
        if self.index < 0:
            _, y, h, _ = self._item_row(0)
            if page:
                self.scroll += VIEW_H - 24
                self._clamp()
            elif y + min(h, VIEW_H) <= self.scroll + VIEW_H:
                self.index = 0
                self._reveal()
            else:
                self.scroll += SCROLL_STEP
                self._clamp()
            # Select the first item once it's fully in view after scrolling
            if self.index < 0 and y + min(h, VIEW_H) <= self.scroll + VIEW_H and page:
                self.index = 0
            return
        _, y, h, _ = self._item_row(self.index)
        if y + h > self.scroll + VIEW_H and not page:
            self.scroll += SCROLL_STEP   # finish reading a tall row first
            self._clamp()
            return
        if page:
            target = self.index
            while target < n - 1 and self._item_row(target)[1] < self.scroll + VIEW_H:
                target += 1
            self.index = target
        elif self.index < n - 1:
            self.index += 1
        self._reveal()

    def up(self):
        if not self.is_list or self.index < 0:
            self.scroll -= SCROLL_STEP
            self._clamp()
            return
        _, y, h, _ = self._item_row(self.index)
        if y < self.scroll:
            self.scroll = max(y, self.scroll - SCROLL_STEP)
            return
        if self.index > 0:
            self.index -= 1
            _, y, h, _ = self._item_row(self.index)
            if h > VIEW_H:
                self.scroll = y + h - VIEW_H   # enter a tall row from its end
                self._clamp()
                return
            self._reveal()
        elif self.first_item_row > 0 and self.height > VIEW_H:
            self.index = -1                    # back to reading the intro
            self.scroll -= SCROLL_STEP
            self._clamp()
        else:
            self.scroll = 0

    def draw(self):
        for n, (kind, y, h, data) in enumerate(self.rows):
            top = VIEW_TOP + y - self.scroll
            if top + h < VIEW_TOP - 2 or top > VIEW_BOTTOM:
                continue
            if kind == "block":
                style, t, indent, pt = data
                screen.pen = LABEL if style == "label" else (MUTED if style in ("muted", "sub") else TEXT)
                if style == "bullet":
                    box(PAD + indent - 9, top + pt // 2, 4, 4, TEXT)
                draw_text(t, PAD + indent, top, W - 2 * PAD - 4 - indent, h + 4, pt)
            else:
                i = n - self.first_item_row
                sel = i == self.index
                t, th, sub, sh = data
                openable = self.spec["items"][i].get("act") is not None
                box(PAD, top, W - 2 * PAD - 4, h, ACCENT if sel else PANEL)
                if sel:
                    outline(PAD, top, W - 2 * PAD - 4, h, OUTLINE)
                    screen.pen = TEXT
                    screen.text(">" if openable else "-", vec2(PAD + 5, top + 6), font_size=fsize(ITEM_PT))
                screen.pen = TEXT
                yy = top + 6
                draw_text(t, PAD + 16, yy, W - 2 * PAD - 24, th + 4, ITEM_PT)
                yy += th + 2
                if sub:
                    screen.pen = TEXT if sel else MUTED
                    draw_text(sub, PAD + 16, yy, W - 2 * PAD - 24, sh + 4, ITEM_SUB_PT)
        self._scrollbar()

    def _scrollbar(self):
        if self.height <= VIEW_H:
            return
        track = VIEW_H
        bar = max(16, track * VIEW_H // self.height)
        pos = (track - bar) * self.scroll // max(1, self.height - VIEW_H)
        box(W - 4, VIEW_TOP, 3, track, PANEL)
        box(W - 4, VIEW_TOP + pos, 3, bar, MUTED)

    def position(self):
        if self.is_list and self.index >= 0:
            return "%d of %d" % (self.index + 1, len(self.spec["items"]))
        if self.height <= VIEW_H:
            return ""
        return "%d%%" % (100 * self.scroll // max(1, self.height - VIEW_H))


# --- App -------------------------------------------------------------------------

class App:
    def __init__(self):
        self.api_key = L.load_api_key((APP_DIR + "/.env", "/system/.env", "/.env"))
        self.client = ce_api.OakClient(self.api_key) if self.api_key else None
        self.stack = []
        self.req = None        # {"path", "label", "done", "fail"} while a request is in flight
        self.err = None        # {"msg", "retry"} while an error is shown
        self.detail = None     # /subjects/{subject} for the open subject
        self.held_since = None
        self.last_repeat = 0
        if self.client is not None:
            self.load_subjects()

    # --- Requests ------------------------------------------------------------
    def request(self, path, label, done, fail=None):
        """Start a request; done(data) runs when it succeeds. fail(status) may
        return True to say it has handled an error (e.g. by retrying)."""
        self.err = None
        self.req = {"path": path, "label": label, "done": done, "fail": fail}
        self.client.get(path)

    def _poll(self):
        state = self.client.poll()
        if state == ce_api.DONE:
            req, self.req = self.req, None
            data = self.client.data
            self.client.data = None
            try:
                req["done"](data)
            except Exception as e:
                self.err = {"msg": "That page couldn't be shown: %s" % e, "retry": None}
            data = None
            gc.collect()
        elif state == ce_api.ERROR:
            req, self.req = self.req, None
            if req["fail"] is not None and req["fail"](self.client.status):
                return
            self.err = {"msg": self.client.error,
                        "retry": lambda: self.request(req["path"], req["label"], req["done"], req["fail"])}

    def push(self, spec, data=None):
        self.stack.append(PageView(spec, data))
        gc.collect()

    def top(self):
        return self.stack[-1] if self.stack else None

    def load_subjects(self):
        def done(data):
            slugs = L.subject_slugs(data)
            if not slugs:
                raise ValueError("the API returned no subjects")
            self.push(L.subjects_page(slugs))
        self.request(L.path_subjects(), "Loading subjects", done)

    # --- Actions ---------------------------------------------------------------
    def act(self, action):
        kind, payload = action
        view = self.top()
        if kind == L.A_ABOUT:
            self.push(L.about_page())
        elif kind == L.A_SUBJECT:
            self.open_subject(payload)
        elif kind == L.A_KEY_STAGE:
            self.next_step(payload, {})
        elif kind == L.A_CHOOSE:
            factor, slug, title = payload
            choice = dict(view.data["choice"])
            choice[factor] = slug
            choice[factor + "_title"] = title
            self.next_step("ks4", choice)
        elif kind == L.A_YEAR:
            self.open_year(view, payload)
        elif kind == L.A_UNIT:
            unit = view.data["units"][payload]
            if unit["options"]:
                self.push(L.unit_options_page(view.data["ctx"], payload, unit), view.data)
            else:
                self.open_unit(view.data, unit, unit["slug"])
        elif kind == L.A_OPTION:
            index, slug = payload
            self.open_unit(view.data, view.data["units"][index], slug)
        elif kind == L.A_LESSON:
            self.open_lesson(payload)

    def open_subject(self, slug):
        def done(data):
            if not isinstance(data, dict):
                raise ValueError("unexpected subject data")
            stages = L.key_stages(data)
            title = L.clean(data.get("subjectTitle")) or L.subject_title(slug)
            if not stages:
                self.err = {"msg": "No key stages with units were found for %s." % title, "retry": None}
                return
            data["subjectSlug"] = data.get("subjectSlug") or slug
            self.detail = data
            self.push(L.key_stages_page(title, stages), {"title": title})
        self.request(L.path_subject(slug), "Loading %s" % L.subject_title(slug), done)

    def _subject_title(self):
        return L.clean(self.detail.get("subjectTitle")) or L.subject_title(self.detail["subjectSlug"])

    def next_step(self, ks, choice):
        """After a key stage or a KS4 option: ask the next KS4 option, or list years."""
        title = self._subject_title()
        if ks == "ks4":
            q = L.next_question(self.detail, choice)   # may fill in single-answer choices
            if q is not None:
                self.push(L.option_page(title, q, choice), {"choice": choice})
                return
            seq = L.ks4_sequence(self.detail, choice)
        else:
            seq = L.sequence_below_ks4(self.detail, ks)
        years = L.years_for(self.detail, ks)
        if not seq or not years:
            self.err = {"msg": "No programme was found for these choices.", "retry": None}
            return
        self.push(L.years_page(title, ks, years, choice), {"ks": ks, "choice": choice, "seq": seq})

    def open_year(self, view, year):
        d = view.data
        ctx = {"subject_title": self._subject_title(), "year": year, "ks": d["ks"], "choice": d["choice"]}

        def done(data):
            units, notes = L.units_for_year(data, year, d["choice"])
            data = None
            self.push(L.units_page(ctx, units, notes), {"ctx": ctx, "units": units})
        self.request(L.path_sequence_units(d["seq"], year), "Loading Year %d units" % year, done)

    def open_unit(self, data, unit, slug):
        ctx = data["ctx"]
        sets = L.unit_param_sets(ctx["ks"], ctx["choice"])
        state = {"attempt": 0}

        def done(summary):
            lessons = L.lesson_list(summary)
            notes = []
            used = dict(sets[state["attempt"]])
            missed = [L.FACTOR_TITLES[k].lower() for k in ("tier", "childSubject")
                      if ctx["choice"].get(k) and k not in used]
            if missed:
                notes.append("This unit has no version for your %s, so this shows its default version."
                             % " and ".join(missed))
            spec = L.unit_page(ctx, summary, unit, lessons, notes)
            self.push(spec, {"ctx": ctx, "lessons": lessons, "unit_title": spec["title"], "lesson_page": False})

        def fail(status):
            # A 404 can mean a KS4 option doesn't apply to this unit: try with fewer
            if status == 404 and state["attempt"] + 1 < len(sets):
                state["attempt"] += 1
                self.request(L.path_unit_summary(slug, sets[state["attempt"]]), "Loading unit", done, fail)
                return True
            return False

        self.request(L.path_unit_summary(slug, sets[0]), "Loading unit", done, fail)

    def open_lesson(self, index):
        view = self.top()
        d = view.data
        lessons = d["lessons"]
        slug = lessons[index][0]

        def done(lesson):
            spec = L.lesson_page(d["ctx"], d["unit_title"], lesson, index, lessons)
            data = {"ctx": d["ctx"], "lessons": lessons, "unit_title": d["unit_title"], "lesson_page": True}
            if self.top().data.get("lesson_page"):
                self.stack.pop()     # "next lesson" replaces the lesson page
            # Keep the unit page's selection on this lesson, for when you go back
            self.top().select(index)
            self.push(spec, data)
        self.request(L.path_lesson_summary(slug), "Loading lesson %d" % (index + 1), done)

    def back(self):
        if len(self.stack) > 1:
            self.stack.pop()
            if len(self.stack) == 1:
                self.detail = None   # back at the subject list: free the subject
            gc.collect()

    # --- Input -------------------------------------------------------------------
    def _repeat(self, button):
        """True on press, then repeatedly while held."""
        now = badge.ticks
        if badge.pressed(button):
            self.held_since = now
            self.last_repeat = now
            return True
        if badge.held(button) and self.held_since is not None:
            if now - self.held_since > REPEAT_DELAY and now - self.last_repeat > REPEAT_EVERY:
                self.last_repeat = now
                return True
        return False

    def _b_action(self, view):
        it = view.selected()
        if it is not None:
            return it.get("act"), "open"
        if not view.is_list and view.spec.get("next"):
            return view.spec["next"], "next lesson"
        return None, None

    # --- Main loop ---------------------------------------------------------------
    def update(self):
        screen.pen = BG
        screen.clear()

        if self.client is None:
            self.draw_no_key()
            return None

        if self.req is not None:
            self._poll()

        view = self.top()

        if self.req is not None:
            if badge.pressed(BUTTON_A) and view is not None:
                self.client.cancel()
                self.req = None
            self._draw_page(view)
            self._panel([self.req["label"] + "." * ((badge.ticks // 400) % 4)],
                        self.client.wifi_status if self.client.state == ce_api.CONNECTING else None)
            self._footer("A: cancel" if view is not None else "HOME: exit")
            return None

        if self.err is not None:
            if badge.pressed(BUTTON_B) and self.err["retry"] is not None:
                retry = self.err["retry"]
                self.err = None
                retry()
                return None
            if badge.pressed(BUTTON_A) and view is not None:
                self.err = None
                return None
            self._draw_page(view)
            self._panel([self.err["msg"]], None, heading="Something went wrong")
            hints = []
            if self.err["retry"] is not None:
                hints.append("B: try again")
            hints.append("A: close" if view is not None else "HOME: exit")
            self._footer("   ".join(hints))
            return None

        if view is None:
            return None

        if self._repeat(BUTTON_DOWN):
            view.down()
        elif self._repeat(BUTTON_UP):
            view.up()
        if badge.pressed(BUTTON_C):
            view.down(page=True)
        action, verb = self._b_action(view)
        if badge.pressed(BUTTON_B) and action is not None:
            self.act(action)
        elif badge.pressed(BUTTON_A):
            self.back()
        if self.req is not None or self.err is not None or self.top() is not view:
            self._draw_page(self.top())
            return None

        self._draw_page(view)
        hints = []
        if view.is_list and view.index < 0:
            hints.append("DOWN: scroll")
        else:
            hints.append("UP/DOWN: %s" % ("move" if view.is_list else "scroll"))
        if action is not None:
            hints.append("B: " + verb)
        if len(self.stack) > 1:
            hints.append("A: back")
        hints.append("C: page")
        self._footer("   ".join(hints))
        return None

    # --- Drawing -----------------------------------------------------------------
    def _draw_page(self, view):
        if view is None:
            self._header("Curriculum Explorer")
            return
        view.draw()
        # Header last, so scrolled content never draws over it
        self._header(view.title, view.position())

    def _header(self, title, right=""):
        box(0, 0, W, HEADER_H, PANEL)
        rw = text_w(right, 11) if right else 0
        screen.pen = TEXT
        screen.text(title, rect(PAD, 5, W - 3 * PAD - rw, 18), font_size=fsize(12), overflow=ELLIPSES)
        if right:
            screen.pen = MUTED
            screen.text(right, vec2(W - PAD - rw, 6), font_size=fsize(11))

    def _footer(self, hint):
        box(0, H - FOOTER_H, W, FOOTER_H, BG)
        screen.pen = MUTED
        draw_text(fix(hint), PAD, H - FOOTER_H + 3, W - 2 * PAD, 16, 11)

    def _panel(self, lines, detail, heading=None):
        """A centred panel over the page, for loading and error messages."""
        pw = W - 4 * PAD
        texts = []
        if heading:
            texts.append((fix(heading), 14))
        for line in lines:
            texts.append((fix(line), 13))
        if detail:
            texts.append((fix(detail), 11))
        hs = [measure_h(t, pw - 2 * PAD, pt) for t, pt in texts]
        ph = sum(hs) + 6 * (len(hs) - 1) + 2 * PAD
        y = max(VIEW_TOP, (H - ph) // 2)
        box(2 * PAD, y, pw, ph, OVERLAY)
        outline(2 * PAD, y, pw, ph, OUTLINE)
        screen.pen = OVERLAY_TEXT
        yy = y + PAD
        for (t, pt), h in zip(texts, hs):
            draw_text(t, 3 * PAD, yy, pw - 2 * PAD, h + 4, pt)
            yy += h + 6

    def draw_no_key(self):
        self._header("Curriculum Explorer")
        screen.pen = TEXT
        draw_text("No API key found.", PAD, 40, W - 2 * PAD, 24, 16)
        screen.pen = MUTED
        draw_text("Put the badge in disk mode (tap RESET twice) and copy your .env file "
                  "into apps/curriculum_explorer/. It needs one line:", PAD, 70, W - 2 * PAD, 80, 12)
        screen.pen = TEXT
        draw_text("OAK_API_KEY=your-key", PAD, 150, W - 2 * PAD, 20, 13)
        self._footer("HOME: exit")


app = App()
run(app.update)
