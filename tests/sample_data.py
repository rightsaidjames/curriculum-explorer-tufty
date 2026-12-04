"""API-shaped sample responses for the simulator and tests.

Shapes follow live Oak Open API responses (December 2026). The unit summary
filters by exact match on every programme factor, like the real endpoint, so
asking with a factor that doesn't apply gives a 404.
"""

SUBJECTS = ["art", "computing", "maths", "science"]

KS12 = [{"keyStageTitle": "Key Stage 1", "keyStageSlug": "ks1"},
        {"keyStageTitle": "Key Stage 2", "keyStageSlug": "ks2"}]
KS34 = [{"keyStageTitle": "Key Stage 3", "keyStageSlug": "ks3"},
        {"keyStageTitle": "Key Stage 4", "keyStageSlug": "ks4"}]


def _seq(slug, phase):
    if phase == "primary":
        return {"sequenceSlug": slug, "years": [1, 2, 3, 4, 5, 6], "keyStages": KS12,
                "phaseSlug": "primary", "phaseTitle": "primary"}
    return {"sequenceSlug": slug, "years": [7, 8, 9, 10, 11], "keyStages": KS34,
            "phaseSlug": "secondary", "phaseTitle": "secondary"}


DETAILS = {
    "maths": {
        "subjectTitle": "Maths", "subjectSlug": "maths",
        "sequenceSlugs": [_seq("maths-primary", "primary"), _seq("maths-secondary", "secondary")],
        "keyStages": KS12 + KS34,
        "ks4ProgrammeFactors": {"tier": [{"title": "foundation", "slug": "foundation"},
                                         {"title": "higher", "slug": "higher"}]},
    },
    "science": {
        "subjectTitle": "Science", "subjectSlug": "science",
        "sequenceSlugs": [_seq("science-primary", "primary"), _seq("science-secondary-aqa", "secondary"),
                          _seq("science-secondary-edexcel", "secondary"), _seq("science-secondary-ocr", "secondary")],
        "keyStages": KS12 + KS34,
        "ks4ProgrammeFactors": {
            "examBoard": [{"title": "AQA", "slug": "aqa"}, {"title": "Edexcel", "slug": "edexcel"},
                          {"title": "OCR", "slug": "ocr"}],
            "tier": [{"title": "foundation", "slug": "foundation"}, {"title": "higher", "slug": "higher"}],
            "childSubject": [{"title": "Biology", "slug": "biology"}, {"title": "Chemistry", "slug": "chemistry"},
                             {"title": "Combined science", "slug": "combined-science"},
                             {"title": "Physics", "slug": "physics"}]},
    },
    "computing": {
        "subjectTitle": "Computing", "subjectSlug": "computing",
        "sequenceSlugs": [_seq("computing-primary", "primary"), _seq("computing-secondary-aqa", "secondary"),
                          _seq("computing-secondary-core", "secondary"), _seq("computing-secondary-ocr", "secondary")],
        "keyStages": KS12 + KS34,
        "ks4ProgrammeFactors": {"examBoard": [{"title": "AQA", "slug": "aqa"}, {"title": "OCR", "slug": "ocr"}],
                                "pathway": [{"title": "Core", "slug": "core"}, {"title": "GCSE", "slug": "gcse"}]},
    },
    "art": {
        "subjectTitle": "Art and design", "subjectSlug": "art",
        "sequenceSlugs": [_seq("art-secondary", "secondary")],
        "keyStages": KS34[:1],
    },
}


def _unit(title, slug, cats=None, threads=("Number",), options=None):
    u = {"unitTitle": title, "unitOrder": 1,
         "threads": [{"threadTitle": t, "threadSlug": t.lower(), "order": 1} for t in threads]}
    if options:
        u["unitOptions"] = [{"unitTitle": t, "unitSlug": s} for t, s in options]
    else:
        u["unitSlug"] = slug
    if cats:
        u["categories"] = [{"categoryTitle": c, "categorySlug": c.lower()} for c in cats]
    return u


SEQUENCE_UNITS = {
    ("maths-primary", "3"): [{"year": 3, "units": [
        _unit("Adding and subtracting [within 100]", "adding-within-100"),
        _unit("Shape", "shape-y3", threads=("Geometry",)),
    ]}],
    ("maths-secondary", "10"): [{"year": 10, "tiers": [
        {"tierTitle": "Foundation", "tierSlug": "foundation", "units": [_unit("Percentages", "percentages")]},
        {"tierTitle": "Higher", "tierSlug": "higher", "units": [
            _unit("Surds", "surds"), _unit("Circle theorems", "circle-theorems")]},
    ]}],
    ("science-secondary-aqa", "11"): [{"year": 11, "examSubjects": [
        {"examSubjectTitle": "Chemistry", "examSubjectSlug": "chemistry", "tiers": [
            {"tierTitle": "Foundation", "tierSlug": "foundation", "units": [_unit("Electrolysis", "electrolysis")]}]},
        {"examSubjectTitle": "Combined science", "examSubjectSlug": "combined-science", "tiers": [
            {"tierTitle": "Foundation", "tierSlug": "foundation", "units": [
                _unit("Electrolysis", "electrolysis", cats=("Chemistry",)),
                _unit("Nuclear physics", "nuclear-physics", cats=("Physics",))]},
            {"tierTitle": "Higher", "tierSlug": "higher", "units": [
                _unit("Nuclear physics", "nuclear-physics", cats=("Physics",))]}]},
    ]}],
    ("computing-secondary-ocr", "10"): [{"year": 10, "units": [
        _unit("Algorithms", None, options=[("Algorithms in Python", "algorithms-1"),
                                           ("Algorithms in pseudocode", "algorithms-2")]),
        _unit("Networks", "networks-gcse"),
    ]}],
    ("computing-secondary-core", "11"): [{"year": 11, "units": [_unit("Cyber security", "cyber-security")]}],
}


# Unit rows: slug -> list of (programme factors, summary extras). The summary
# returns the first row whose factors match every query parameter given.
UNIT_ROWS = {
    "adding-within-100": [({}, {})],
    "shape-y3": [({}, {})],
    "percentages": [({"tier": "foundation"}, {})],
    "surds": [({"tier": "higher"}, {})],
    "circle-theorems": [({"tier": "higher"}, {})],
    "electrolysis": [({"examBoard": "aqa", "tier": "foundation", "childSubject": "combined-science"}, {}),
                     ({"examBoard": "aqa", "tier": "foundation", "childSubject": "chemistry"}, {})],
    "nuclear-physics": [({"examBoard": "aqa", "tier": "foundation", "childSubject": "combined-science"}, {})],
    # GCSE computing units carry an exam board but no pathway, so pathway=gcse 404s
    "algorithms-1": [({"examBoard": "ocr"}, {})],
    "algorithms-2": [({"examBoard": "ocr"}, {})],
    "networks-gcse": [({"examBoard": "ocr"}, {})],
    "cyber-security": [({"pathway": "core"}, {})],
}

TITLES = {"examBoard": {"aqa": "AQA", "ocr": "OCR"}, "tier": {"foundation": "Foundation", "higher": "Higher"},
          "pathway": {"core": "Core"}, "childSubject": {"combined-science": "Combined science",
                                                         "chemistry": "Chemistry"}}


def _unit_summary(slug, factors):
    lessons = [{"lessonSlug": "%s-lesson-%d" % (slug, n), "lessonTitle": "%s lesson %d" % (slug, n),
                "lessonOrder": n, "state": "published"} for n in (3, 1, 2)]
    lessons.append({"lessonSlug": "%s-lesson-4" % slug, "lessonTitle": "Coming later", "lessonOrder": 4,
                    "state": "new"})
    return {
        "unitSlug": slug, "unitTitle": slug.replace("-", " ").capitalize(),
        "description": "In this unit pupils learn about %s.\nIt has two paragraphs." % slug,
        "whyThisWhyNow": "It builds on earlier units – and prepares for later ones.",
        "priorKnowledgeRequirements": ["Understand square √ notation", "Know that 2 ≠ 3"],
        "nationalCurriculumContent": ["Simplify surd expressions [for example √12 = 2√3]"],
        "threads": [{"slug": "number", "title": "Number", "order": 1}],
        "notes": "",
        "programmeFactors": {k: {"slug": v, "title": TITLES[k][v]} for k, v in factors.items()},
        "unitLessons": lessons,
    }


def _lesson(slug):
    return {
        "lessonTitle": slug.replace("-", " ").capitalize(),
        "canonicalUrl": "https://example.invalid/" + slug,
        "lessonKeywords": [{"keyword": "Surd", "description": "a root that can't be simplified to an integer"}],
        "keyLearningPoints": [{"keyLearningPoint": "The radicand should be as small as possible."},
                              {"keyLearningPoint": "Square factors mean a surd can be simplified."}],
        "misconceptionsAndCommonMistakes": [{"misconception": "Pupils forget the coefficient.",
                                             "response": "Show the whole expression."}],
        "pupilLessonOutcome": "I can simplify surds.",
        "teacherTips": [{"teacherTip": "Don't rush the basics."}],
        "equipmentAndResources": [{"equipment": "Calculator"}],
        "contentGuidance": [{"contentGuidanceArea": "Physical activity", "supervisionlevel_id": 2,
                             "contentGuidanceLabel": "Equipment safety",
                             "contentGuidanceDescription": "Check the equipment before use."}],
        "supervisionLevel": "Adult supervision recommended",
        "downloadsAvailable": True,
        "starterQuiz": [{"question": "SHOULD NOT BE SHOWN"}],
    }


def respond(path):
    """(status, data) for an API path, like the live API."""
    base, _, query = path.partition("?")
    params = dict(p.split("=", 1) for p in query.split("&") if p)
    parts = base.split("/")[3:]   # after /api/v1
    if parts == ["subjects"]:
        return 200, SUBJECTS
    if len(parts) == 2 and parts[0] == "subjects":
        d = DETAILS.get(parts[1])
        return (200, d) if d else (404, None)
    if len(parts) == 3 and parts[0] == "sequences" and parts[2] == "units":
        d = SEQUENCE_UNITS.get((parts[1], params.get("year")))
        return (200, d) if d else (404, None)
    if len(parts) == 3 and parts[0] == "units" and parts[2] == "summary":
        for factors, extra in UNIT_ROWS.get(parts[1], ()):
            if all(factors.get(k) == v for k, v in params.items()):
                s = _unit_summary(parts[1], factors)
                s.update(extra)
                return 200, s
        return 404, None
    if len(parts) == 3 and parts[0] == "lessons" and parts[2] == "summary":
        return 200, _lesson(parts[1])
    return 404, None
