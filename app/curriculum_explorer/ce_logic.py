# Curriculum Explorer - pure logic (no hardware, no networking).
#
# Request paths, KS4 option choices, response parsing and page building.
# Runs unchanged on MicroPython (Tufty 2350) and CPython (desktop tests), so it
# sticks to the common subset: no str.title(), no f-strings with = etc.
#
# A page is a dict:
#   title   header text
#   blocks  [(style, text)] shown first; styles: "h" heading, "p" paragraph,
#           "muted" secondary text, "label" section label, "bullet", "sub"
#   items   [{"text", "sub", "act"}] selectable rows; "act" is (kind, payload)
#           for the UI to carry out, or None for a row that can't be opened
#   next    optional (kind, payload) that B carries out on a page with no items

API_HOST = "open-api.thenational.academy"
API_BASE = "/api/v1"

KS_YEARS = {"ks1": (1, 2), "ks2": (3, 4, 5, 6), "ks3": (7, 8, 9), "ks4": (10, 11)}
KS_TITLES = {"ks1": "Key Stage 1", "ks2": "Key Stage 2", "ks3": "Key Stage 3", "ks4": "Key Stage 4"}
EXAM_BOARDS = ("aqa", "edexcel", "edexcelb", "eduqas", "ocr", "wjec")
FACTOR_TITLES = {"examBoard": "Exam board", "pathway": "Pathway", "tier": "Tier",
                 "childSubject": "Exam subject"}
CHOICE_ORDER = ("pathway", "examBoard", "childSubject", "tier")

# Actions an item (or a page's B button) can ask the UI to carry out
A_SUBJECT = "subject"        # payload: subject slug
A_KEY_STAGE = "key_stage"    # payload: ks slug
A_CHOOSE = "choose"          # payload: (factor, slug, title)
A_YEAR = "year"              # payload: year (int)
A_UNIT = "unit"              # payload: index into the units list
A_OPTION = "option"          # payload: (unit index, option slug)
A_LESSON = "lesson"          # payload: index into the unit's lessons
A_ABOUT = "about"            # payload: None


# --- Config ------------------------------------------------------------------

def parse_env(text):
    """Parse KEY=VALUE lines from a .env file (comments, blanks and quotes allowed)."""
    values = {}
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line[0] == "#" or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def load_api_key(paths):
    """Return OAK_API_KEY from the first readable .env in paths, or None."""
    for path in paths:
        try:
            with open(path, "r") as f:
                key = parse_env(f.read()).get("OAK_API_KEY")
        except OSError:
            continue
        if key and key != "your-key-here":
            return key
    return None


# --- Text --------------------------------------------------------------------

# Characters the font might not draw, with plain fallbacks. The UI checks each
# against the loaded font at start-up and only swaps the ones it can't draw.
FALLBACKS = {
    "\u201a": "'", "\u201e": '"', "\u2032": "'", "\u2033": '"', "\u2010": "-",
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "‑": "-", "−": "-", "…": "...",
    " ": " ", " ": " ", " ": " ", "​": "",
    "•": "*", "×": "x", "÷": "/", "→": "->", "←": "<-",
    "√": "sqrt", "π": "pi", "°": " degrees", "²": "^2", "³": "^3",
    "½": "1/2", "¼": "1/4", "¾": "3/4", "≤": "<=", "≥": ">=",
    "≠": "!=", "±": "+/-", "≈": "~", "£": "GBP ", "€": "EUR ",
    "é": "e", "è": "e", "ê": "e", "ë": "e", "á": "a", "à": "a",
    "â": "a", "ä": "a", "í": "i", "î": "i", "ï": "i", "ó": "o",
    "ô": "o", "ö": "o", "ú": "u", "ù": "u", "û": "u", "ü": "u",
    "ñ": "n", "ç": "c", "ß": "ss", "œ": "oe", "É": "E", "Ç": "C",
    "¿": "?", "¡": "!",
}


def clean(text):
    """Collapse runs of spaces and tabs; keep line breaks. None -> ''."""
    if not text:
        return ""
    if not isinstance(text, str):
        text = str(text)
    lines = []
    for line in text.replace("\r", "").split("\n"):
        line = " ".join(line.split())
        if line:
            lines.append(line)
    return "\n".join(lines)


def cap_first(s):
    return s[:1].upper() + s[1:] if s else s


# Display titles for subject slugs (/subjects only returns slugs). Labels only:
# the subject menu is built from /subjects, so a new subject still appears,
# titled from its slug, and the subject's own page uses the API's subjectTitle.
SUBJECT_TITLES = {
    "art": "Art and design",
    "citizenship": "Citizenship",
    "computing": "Computing",
    "cooking-nutrition": "Cooking and nutrition",
    "design-technology": "Design and technology",
    "english": "English",
    "french": "French",
    "geography": "Geography",
    "german": "German",
    "history": "History",
    "maths": "Maths",
    "music": "Music",
    "physical-education": "Physical education",
    "religious-education": "Religious education",
    "rshe-pshe": "RSHE (PSHE)",
    "science": "Science",
    "spanish": "Spanish",
}


def pretty_slug(slug):
    """'design-technology' -> 'Design technology'."""
    return cap_first(" ".join(w for w in slug.replace("_", "-").split("-") if w))


def subject_title(slug):
    return SUBJECT_TITLES.get(slug) or pretty_slug(slug)


def _list(v):
    return v if isinstance(v, list) else []


def _dict(v):
    return v if isinstance(v, dict) else {}


# --- Request paths -------------------------------------------------------------

def path_subjects():
    return API_BASE + "/subjects"


def path_subject(subject):
    return API_BASE + "/subjects/" + subject


def path_sequence_units(sequence, year):
    return "%s/sequences/%s/units?year=%s" % (API_BASE, sequence, year)


def path_unit_summary(unit, params=None):
    path = "%s/units/%s/summary" % (API_BASE, unit)
    if params:
        path += "?" + "&".join("%s=%s" % (k, v) for k, v in params)
    return path


def path_lesson_summary(lesson):
    return "%s/lessons/%s/summary" % (API_BASE, lesson)


# --- Subjects, key stages and years ----------------------------------------------

def subject_slugs(data):
    """/subjects returns a list of slugs (older responses: objects with subjectSlug)."""
    out = []
    for s in _list(data):
        if isinstance(s, str):
            out.append(s)
        elif isinstance(s, dict) and s.get("subjectSlug"):
            out.append(s["subjectSlug"])
    return out


def _seq_key_stages(seq):
    return [k.get("keyStageSlug") for k in _list(seq.get("keyStages")) if isinstance(k, dict)]


def sequences_for(detail, ks):
    """Sequences in /subjects/{subject} that cover a key stage."""
    return [s for s in _list(_dict(detail).get("sequenceSlugs"))
            if isinstance(s, dict) and s.get("sequenceSlug") and ks in _seq_key_stages(s)]


def years_for(detail, ks):
    """Year groups for a key stage that the subject's sequences actually include."""
    found = set()
    for s in sequences_for(detail, ks):
        for y in _list(s.get("years")):
            try:
                y = int(y)
            except (TypeError, ValueError):
                continue
            if y in KS_YEARS.get(ks, ()):
                found.add(y)
    return sorted(found)


def key_stages(detail):
    """[(slug, title, [years])] for key stages with at least one year, in order."""
    out = []
    seen = set()
    for k in _list(_dict(detail).get("keyStages")):
        if not isinstance(k, dict):
            continue
        slug = k.get("keyStageSlug")
        if slug not in KS_YEARS or slug in seen:
            continue
        seen.add(slug)
        years = years_for(detail, slug)
        if years:
            out.append((slug, clean(k.get("keyStageTitle")) or KS_TITLES[slug], years))
    out.sort(key=lambda t: t[0])
    return out


def seq_suffix(subject, seq_slug):
    """'computing-secondary-aqa' -> 'aqa'; 'maths-secondary' -> ''."""
    for phase in ("-secondary", "-primary"):
        base = subject + phase
        if seq_slug.startswith(base):
            return seq_slug[len(base):].lstrip("-")
    return seq_slug.rsplit("-", 1)[-1] if seq_slug.count("-") > 1 else ""


def sequence_below_ks4(detail, ks):
    """The sequence to use for KS1-3. KS3 units are the same in every secondary
    sequence, so prefer the one with no KS4 option, then the first listed."""
    seqs = sequences_for(detail, ks)
    if not seqs:
        return None
    subject = _dict(detail).get("subjectSlug") or ""
    for s in seqs:
        if seq_suffix(subject, s["sequenceSlug"]) == "":
            return s["sequenceSlug"]
    return seqs[0]["sequenceSlug"]


# --- KS4 options --------------------------------------------------------------------
#
# KS4 programmes vary by pathway (core or GCSE), exam board, exam (child) subject and
# tier. The choices are asked one at a time before the year list. Each step is
# pure: next_question(detail, choice) looks at what's been chosen so far.

def _factor_options(detail, factor):
    out = []
    for f in _list(_dict(_dict(detail).get("ks4ProgrammeFactors")).get(factor)):
        if isinstance(f, dict) and f.get("slug"):
            out.append((f["slug"], cap_first(clean(f.get("title")) or pretty_slug(f["slug"]))))
    return out


def _ks4_suffixes(detail):
    subject = _dict(detail).get("subjectSlug") or ""
    return [(seq_suffix(subject, s["sequenceSlug"]), s["sequenceSlug"]) for s in sequences_for(detail, "ks4")]


def _board_title(detail, slug):
    for s, t in _factor_options(detail, "examBoard"):
        if s == slug:
            return t
    return slug.upper() if len(slug) <= 4 else pretty_slug(slug)


def next_question(detail, choice):
    """Return (factor, prompt, [(slug, title)]) for the next KS4 choice, or None.

    Questions with only one possible answer are answered automatically (the
    answer is written into `choice`), so the user only sees real decisions.
    """
    suffixes = _ks4_suffixes(detail)
    has_core = any(s == "core" for s, _ in suffixes)
    boards = [s for s, _ in suffixes if s not in ("", "core")]

    if "pathway" not in choice and has_core and (boards or any(s == "" for s, _ in suffixes)):
        opts = _factor_options(detail, "pathway") or [("core", "Core"), ("gcse", "GCSE")]
        return ("pathway", "Choose a pathway", opts)
    core = choice.get("pathway") == "core"

    if "examBoard" not in choice and not core:
        if len(boards) > 1:
            return ("examBoard", "Choose an exam board", [(b, _board_title(detail, b)) for b in boards])
        if len(boards) == 1 and not any(s == "" for s, _ in suffixes):
            choice["examBoard"] = boards[0]
            choice["examBoard_title"] = _board_title(detail, boards[0])

    if "childSubject" not in choice and not core:
        opts = _factor_options(detail, "childSubject")
        if len(opts) > 1:
            return ("childSubject", "Choose an exam subject", opts)
        if len(opts) == 1:
            choice["childSubject"], choice["childSubject_title"] = opts[0]

    if "tier" not in choice and not core:
        opts = _factor_options(detail, "tier")
        if len(opts) > 1:
            return ("tier", "Choose a tier", opts)
        if len(opts) == 1:
            choice["tier"], choice["tier_title"] = opts[0]
    return None


def ks4_sequence(detail, choice):
    """The sequence slug that matches the KS4 choices."""
    suffixes = _ks4_suffixes(detail)
    if not suffixes:
        return None
    want = "core" if choice.get("pathway") == "core" else choice.get("examBoard")
    if want:
        for s, slug in suffixes:
            if s == want:
                return slug
    for s, slug in suffixes:
        if s == "":
            return slug
    for s, slug in suffixes:
        if s != "core":
            return slug
    return suffixes[0][1]


def choice_text(choice):
    """'GCSE, AQA, Combined science, Higher' - the chosen options in order."""
    parts = []
    for k in CHOICE_ORDER:
        t = choice.get(k + "_title")
        if t:
            parts.append(t)
    return ", ".join(parts)


def unit_param_sets(ks, choice):
    """Query parameter lists to try, most specific first, for /units/{unit}/summary.

    The summary filters each parameter by exact match, so a factor that doesn't
    apply to a unit (e.g. a pathway on an exam board unit) gives a 404. Each
    fallback drops one more factor; the last asks with none at all.
    """
    if ks != "ks4":
        return [[]]
    full = [(k, choice[k]) for k in ("examBoard", "pathway", "tier", "childSubject") if choice.get(k)]
    sets = [full]
    for drop in ("pathway", "childSubject", "tier", "examBoard"):
        nxt = [p for p in sets[-1] if p[0] != drop]
        if nxt != sets[-1]:
            sets.append(nxt)
    if sets[-1]:
        sets.append([])
    return sets


# --- Units in a year ------------------------------------------------------------------

def _titles(items, key):
    return [clean(i.get(key)) for i in _list(items) if isinstance(i, dict) and i.get(key)]


def compact_unit(u):
    """Keep only what the app shows from a sequence unit (frees the rest)."""
    options = []
    for o in _list(u.get("unitOptions")):
        if isinstance(o, dict) and o.get("unitSlug"):
            options.append((o["unitSlug"], clean(o.get("unitTitle")) or pretty_slug(o["unitSlug"])))
    return {
        "title": clean(u.get("unitTitle")) or pretty_slug(u.get("unitSlug") or "unit"),
        "slug": u.get("unitSlug"),
        "options": options,
        "categories": _titles(u.get("categories"), "categoryTitle"),
        "threads": _titles(u.get("threads"), "threadTitle"),
    }


def _pick(nodes, key, want):
    for n in nodes:
        if isinstance(n, dict) and want and n.get(key) == want:
            return n, True
    return (nodes[0] if nodes else None), False


def units_for_year(data, year, choice):
    """Units for one year from /sequences/{sequence}/units?year=N, filtered by
    the KS4 choices. Returns (units, notes), notes explaining any fallback."""
    notes = []
    entries = [e for e in _list(data) if isinstance(e, dict)]
    entry = None
    for e in entries:
        if str(e.get("year")) == str(year):
            entry = e
            break
    if entry is None:
        return [], notes
    node = entry
    if "examSubjects" in node:
        subs = _list(node.get("examSubjects"))
        node, ok = _pick(subs, "examSubjectSlug", choice.get("childSubject"))
        if node is not None and not ok and choice.get("childSubject"):
            notes.append("%s isn't available for Year %s, so this shows %s." % (
                choice.get("childSubject_title") or choice["childSubject"], year,
                clean(node.get("examSubjectTitle")) or "the first exam subject"))
    if node is not None and "tiers" in node:
        tiers = _list(node.get("tiers"))
        node, ok = _pick(tiers, "tierSlug", choice.get("tier"))
        if node is not None and not ok and choice.get("tier"):
            notes.append("No %s tier for Year %s, so this shows %s." % (
                (choice.get("tier_title") or choice["tier"]).lower(), year,
                clean(node.get("tierTitle")) or "the first tier"))
    if node is None:
        return [], notes
    units = [compact_unit(u) for u in _list(node.get("units")) if isinstance(u, dict)]
    return units, notes


# --- Pages ---------------------------------------------------------------------------

def page(title, blocks=None, items=None, next_act=None):
    return {"title": title, "blocks": blocks or [], "items": items or [], "next": next_act}


def item(text, act=None, sub=None):
    return {"text": text, "sub": sub, "act": act}


def _section(blocks, label, style, values):
    values = [v for v in values if v]
    if not values:
        return
    blocks.append(("label", label))
    for v in values:
        for n, line in enumerate(v.split("\n")):
            blocks.append((style if n == 0 else ("sub" if style == "bullet" else style), line))


def subjects_page(slugs):
    items = [item(subject_title(s), (A_SUBJECT, s)) for s in slugs]
    items.append(item("About this app", (A_ABOUT, None)))
    return page("Choose a subject", items=items)


def about_page():
    return page("About", [
        ("h", "Curriculum Explorer"),
        ("p", "Browse units and lessons by subject, key stage and year, with unit and lesson "
              "information from the Oak National Academy Open API."),
        ("label", "Licence"),
        ("p", "Contains curriculum content and metadata from Oak National Academy, licensed under the Open Government Licence v3.0."),
    ])


def key_stages_page(title, stages):
    items = []
    for slug, kst, years in stages:
        sub = "Year %d" % years[0] if len(years) == 1 else "Years %d to %d" % (years[0], years[-1])
        if slug == "ks4":
            sub += ". Choose options first"
        items.append(item(kst, (A_KEY_STAGE, slug), sub=sub))
    return page("%s: key stages" % title, items=items)


def option_page(title, question, choice):
    factor, prompt, opts = question
    blocks = []
    so_far = choice_text(choice)
    if so_far:
        blocks.append(("muted", "Chosen so far: " + so_far))
    items = [item(t, (A_CHOOSE, (factor, s, t))) for s, t in opts]
    return page("%s, KS4: %s" % (title, prompt[0].lower() + prompt[1:]), blocks, items)


def years_page(title, ks, years, choice):
    blocks = []
    if ks == "ks4" and choice_text(choice):
        blocks.append(("muted", choice_text(choice)))
    items = [item("Year %d" % y, (A_YEAR, y)) for y in years]
    return page("%s, %s" % (title, KS_TITLES.get(ks, ks.upper())), blocks, items)


def context_text(ctx):
    """'Maths, Year 10, Higher' for headers and summaries."""
    parts = [ctx["subject_title"], "Year %s" % ctx["year"]]
    c = choice_text(ctx.get("choice") or {})
    if c:
        parts.append(c)
    return ", ".join(parts)


def units_page(ctx, units, notes):
    blocks = [("muted", n) for n in notes]
    items = []
    for i, u in enumerate(units):
        sub = []
        if u["options"]:
            sub.append("%d options" % len(u["options"]))
        if u["categories"]:
            sub.append(", ".join(u["categories"]))
        act = (A_UNIT, i) if (u["slug"] or u["options"]) else None
        items.append(item("%d. %s" % (i + 1, u["title"]), act, sub="; ".join(sub) or None))
    if not items:
        blocks.append(("p", "No units were found for this year."))
    return page("%s: units" % context_text(ctx), blocks, items)


def unit_options_page(ctx, index, unit):
    blocks = [("p", "This unit has options. Choose one to see its information and lessons.")]
    items = [item(t, (A_OPTION, (index, s))) for s, t in unit["options"]]
    return page(unit["title"], blocks, items)


def lesson_list(summary):
    """[(slug, title, published)] from a unit summary, in lesson order."""
    lessons = []
    for n, l in enumerate(_list(_dict(summary).get("unitLessons"))):
        if not isinstance(l, dict) or not l.get("lessonSlug"):
            continue
        order = l.get("lessonOrder")
        if not isinstance(order, (int, float)):
            order = 1000 + n
        lessons.append((order, n, l["lessonSlug"], clean(l.get("lessonTitle")) or pretty_slug(l["lessonSlug"]),
                        l.get("state", "published") == "published"))
    lessons.sort()
    return [(s, t, p) for _, _, s, t, p in lessons]


def _factors_text(summary):
    parts = []
    pf = _dict(_dict(summary).get("programmeFactors"))
    for k in ("pathway", "examBoard", "childSubject", "tier"):
        v = pf.get(k)
        if isinstance(v, dict) and (v.get("title") or v.get("slug")):
            parts.append("%s: %s" % (FACTOR_TITLES[k], cap_first(clean(v.get("title")) or v["slug"])))
        elif isinstance(v, str) and v:
            parts.append("%s: %s" % (FACTOR_TITLES[k], cap_first(v)))
    return ", ".join(parts)


def unit_page(ctx, summary, listing_unit, lessons, notes=()):
    s = _dict(summary)
    title = clean(s.get("unitTitle")) or listing_unit["title"]
    blocks = [("h", title), ("muted", context_text(ctx))]
    for n in notes:
        blocks.append(("muted", n))
    _section(blocks, "Unit description", "p", [clean(s.get("description"))])
    _section(blocks, "Why this, why now", "p", [clean(s.get("whyThisWhyNow"))])
    _section(blocks, "Prior knowledge requirements", "bullet",
             [clean(p) for p in _list(s.get("priorKnowledgeRequirements")) if isinstance(p, str)])
    _section(blocks, "National curriculum content", "bullet",
             [clean(p) for p in _list(s.get("nationalCurriculumContent")) if isinstance(p, str)])
    threads = _titles(s.get("threads"), "title") or _titles(s.get("threads"), "threadTitle") or listing_unit["threads"]
    _section(blocks, "Threads", "bullet", threads)
    cats = _titles(s.get("categories"), "categoryTitle") or listing_unit["categories"]
    _section(blocks, "Categories", "bullet", cats)
    _section(blocks, "Programme", "p", [_factors_text(s)])
    _section(blocks, "Notes", "p", [clean(s.get("notes"))])
    published = sum(1 for l in lessons if l[2])
    if lessons:
        label = "Lessons (%d)" % len(lessons)
        if published < len(lessons):
            label = "Lessons (%d, %d not yet available)" % (len(lessons), len(lessons) - published)
        blocks.append(("label", label))
    else:
        blocks.append(("label", "Lessons"))
        blocks.append(("p", "This unit has no lessons listed yet."))
    items = []
    for i, (slug, lt, pub) in enumerate(lessons):
        items.append(item("%d. %s" % (i + 1, lt), (A_LESSON, i) if pub else None,
                          sub=None if pub else "Not yet available"))
    return page(title, blocks, items)


def _strings(v, keys):
    """Text from a list of strings or of dicts holding one of `keys`."""
    out = []
    for x in _list(v):
        if isinstance(x, str):
            out.append(clean(x))
        elif isinstance(x, dict):
            for k in keys:
                if isinstance(x.get(k), str) and x.get(k).strip():
                    out.append(clean(x[k]))
                    break
    return [o for o in out if o]


def _equipment(lesson):
    for k in ("equipmentAndResources", "equipment", "equipmentRequired"):
        v = lesson.get(k)
        if isinstance(v, str) and v.strip():
            return [clean(v)]
        found = _strings(v, ("equipment", "title", "name", "description"))
        if found:
            return found
    return []


def lesson_page(ctx, unit_title, lesson, index, lessons):
    """Lesson metadata only: no assets, transcripts or quizzes."""
    l = _dict(lesson)
    title = clean(l.get("lessonTitle")) or lessons[index][1]
    blocks = [("h", title), ("muted", "Lesson %d of %d in %s" % (index + 1, len(lessons), unit_title))]
    _section(blocks, "Pupil lesson outcome", "p", [clean(l.get("pupilLessonOutcome"))])
    _section(blocks, "Key learning points", "bullet", _strings(l.get("keyLearningPoints"), ("keyLearningPoint",)))
    keywords = []
    for k in _list(l.get("lessonKeywords")):
        if isinstance(k, dict) and k.get("keyword"):
            d = clean(k.get("description"))
            keywords.append(clean(k["keyword"]) + (": " + d if d else ""))
    _section(blocks, "Keywords", "bullet", keywords)
    mis = []
    for m in _list(l.get("misconceptionsAndCommonMistakes")):
        if isinstance(m, dict) and m.get("misconception"):
            r = clean(m.get("response"))
            mis.append(clean(m["misconception"]) + ("\nResponse: " + r.replace("\n", " ") if r else ""))
    _section(blocks, "Misconceptions and common mistakes", "bullet", mis)
    _section(blocks, "Teacher tips", "bullet", _strings(l.get("teacherTips"), ("teacherTip",)))
    _section(blocks, "Equipment and resources", "bullet", _equipment(l))
    guidance = []
    for g in _list(l.get("contentGuidance")):
        if isinstance(g, dict):
            label = clean(g.get("contentGuidanceLabel") or g.get("contentGuidanceArea"))
            desc = clean(g.get("contentGuidanceDescription"))
            if label or desc:
                guidance.append(label + ("\n" + desc.replace("\n", " ") if label and desc else desc))
        elif isinstance(g, str):
            guidance.append(clean(g))
    _section(blocks, "Content guidance", "bullet", guidance)
    _section(blocks, "Supervision level", "p", [clean(l.get("supervisionLevel"))])

    nxt = None
    for j in range(index + 1, len(lessons)):
        if lessons[j][2]:
            nxt = (A_LESSON, j)
            break
    if nxt is None:
        blocks.append(("muted", "This is the last lesson in the unit."))
    return page("%s: lesson %d" % (unit_title, index + 1), blocks, next_act=nxt)


# --- Errors ---------------------------------------------------------------------

def http_message(code):
    if code == 401:
        return "The API key was rejected (401). Check OAK_API_KEY in .env."
    if code == 403:
        return "Access denied (403). This content isn't available through the API."
    if code == 404:
        return "Not found (404). This content isn't available through the API."
    if code == 429:
        return "Rate limit reached (429). Try again later."
    if code and code >= 500:
        return "The Oak API is having problems (%d). Try again later." % code
    return "Request failed (HTTP %s)." % code
