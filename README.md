# Curriculum Explorer for Tufty 2350

A [Badgeware](https://badgewa.re) app for the Pimoroni Tufty 2350, built using the [Oak National Academy MCP](https://www.thenational.academy/ai-plugin) and Claude Opus 5.5. Browse curriculum units and lessons from the [Oak Curriculum API](https://open-api.thenational.academy/): choose a subject, key stage and year, then read teacher-facing information for each unit and its lessons.

```
Subjects
└── Key stages (KS1 to KS4)
    └── KS4 only: pathway → exam board → exam subject → tier (only the choices that apply)
        └── Years
            └── Units (a unit with options lists them first)
                └── Unit: description, why this why now, prior knowledge, national curriculum
                    content, threads, categories, programme, then its lessons
                    └── Lesson: pupil outcome, key learning points, keywords, misconceptions,
                        teacher tips, equipment, content guidance, supervision level
```

The app shows lesson metadata only. It doesn't fetch lesson assets, transcripts or quiz questions.

## Controls

| Button | Action |
| :--- | :--- |
| `UP` / `DOWN` | Move through a list or scroll a page. Hold to repeat. |
| `B` | Open. On a lesson, go to the next lesson. |
| `A` | Back. While loading, cancel. On an error, close it. |
| `C` | Page down |
| `HOME` | Exit |

A unit page starts with the unit information. `DOWN` scrolls through it until the lessons come into view, then moves through the lessons. `UP` from the first lesson goes back to the text. A lesson that isn't published yet is listed as "Not yet available" and can't be opened.

## Setup

1. **API key:** copy `.env.example` to `.env` and set `OAK_API_KEY`. `.env` is git-ignored.
2. **WiFi:** tap RESET twice to put the Tufty in disk mode, then set `WIFI_SSID` and `WIFI_PASSWORD` in `secrets.py` on the `TUFTY` drive.
3. **Install:** with the Tufty still in disk mode, run:

   ```bash
   tools/install.sh
   ```

   This copies `app/curriculum_explorer/` and your `.env` to `apps/curriculum_explorer/` on the drive. If your drive isn't at `/Volumes/TUFTY`, pass its path, for example `tools/install.sh /Volumes/Tufty2350`, or update the path in the install script.
4. Eject the drive. **Curriculum Explorer** appears in the Tufty's app menu.

The app looks for `.env` in `apps/curriculum_explorer/`, then at the root of the drive.

The app brings its own font, `fonts/curriculum-sans.af` (Lexend plus maths, Greek and accented characters, under the SIL Open Font Licence in `fonts/OFL.txt`). Without it, the app uses `assets/fonts/lexend.af`, generated using [badgeware-fonts](https://github.com/pimoroni/badgeware-fonts) and copied over to the drive, then a built-in bitmap font. At start-up it checks which characters the font can draw and swaps any it can't for plain text (`√` becomes `sqrt`, `≤` becomes `<=`). With the bundled font, curly quotes, dashes, `×` and accents are shown as written. The bitmap font uses exclusively plain text.

## How it uses the API

| Screen | Request |
| :--- | :--- |
| Subjects | `GET /subjects` (slugs only; titles come from `SUBJECT_TITLES` in `ce_logic.py`) |
| Key stages, KS4 options, years | `GET /subjects/{subject}`: its `keyStages`, `sequenceSlugs` and `ks4ProgrammeFactors` |
| Units | `GET /sequences/{sequence}/units?year={year}` |
| Unit | `GET /units/{unit}/summary`, with KS4 options as query parameters |
| Lesson | `GET /lessons/{lesson}/summary` |

Nothing is saved on the badge. Each page keeps only the data it shows, and going back frees it.

### Key stage 4

KS4 programmes differ by pathway, exam board, exam subject and tier. After you choose Key Stage 4, the app asks for each option that applies to the subject, based on `ks4ProgrammeFactors` and the subject's sequences, and skips any with only one answer:

- **Pathway** (for example computing and PE): *Core* uses the `-core` sequence. *GCSE* then asks for an exam board.
- **Exam board** picks the sequence, for example `science-secondary-ocr`.
- **Exam subject** and **tier** pick the matching `examSubjects` and `tiers` from the year's units.


The unit summary is requested with `examBoard`, `pathway`, `tier` and `childSubject`, so its lesson list matches your chosen programme. The API matches each parameter exactly, so if one doesn't apply to a unit (a 404), the app asks again without it: first pathway, then exam subject, tier and exam board. Lessons have no variants, so lesson summaries are requested by slug alone.

KS1 to KS3 units don't vary by any of the above factors. KS3 units are the same in every secondary sequence, so the app uses the sequence slug without a KS4 option where possible.

## Development

The app runs only on the badge, but the logic and a headless simulator run on your local machine:

```bash
python3 -m unittest discover -s tests
```

```bash
python3 tests/sim.py
```

`tests/sim.py` stubs Badgeware's globals and its `wifi` and `fetch` modules, then drives the real app code with button presses: maths KS2 and KS4 (tier), science KS4 (exam board, exam subject, tier), computing KS4 (GCSE with an exam board, and Core), unit options, lesson-to-lesson navigation and error handling. With an `.env` present it uses the live API; add `--sample` to use the sample responses in `tests/sample_data.py`.

| File | Purpose |
| :--- | :--- |
| `app/curriculum_explorer/__init__.py` | Page view, navigation, input and drawing |
| `app/curriculum_explorer/ce_api.py` | Non-blocking API client built on the firmware's `fetch.AsyncFetch` |
| `app/curriculum_explorer/ce_logic.py` | Pure logic: .env parsing, KS4 options, response parsing, page building |
| `tests/` | Unit tests, sample data and the headless simulator |
| `tools/` | Install script and icon generator |

## Licence

The app code is licensed under the [MIT License](LICENSE). The bundled font, `fonts/curriculum-sans.af`, is licensed under the SIL Open Font License (see `fonts/OFL.txt`).

The app fetches and displays curriculum content and metadata from Oak National Academy, licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sample data in this repo, used by automated tests, is kept in this repository under the same license. 
