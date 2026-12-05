# Course Map

A Course Map is one imported course inside one content Space: its lectures,
the slide deck of each lecture, the required and optional readings, and the
learner's own progress through them. It reads like a syllabus that knows where
you stopped.

The page is `/ext/course-map`, the concept graph `/ext/course-map/concepts` and
each lecture `/ext/course-map/lectures/<n>`; `/course*` redirects there. The
frontend is the [`course-map` page plugin](PAGE_EXTENSIONS.md), and its sidebar
entry appears only in a Space that has a course map, so an ordinary Space keeps
the sidebar it had.

## Storage

Both files live in the active Space's own data directory, so switching Spaces
switches courses:

```
<space>/workspace/courses/course_map.json       # imported, read-only afterwards
<space>/workspace/courses/course_progress.json  # the learner's state; the only file the API writes
<space>/workspace/courses/slides/L01.pdf        # copies of the source decks
```

Slide PDFs are copied rather than referenced: the deployment serves them from
the Space's data directory (bind-mounted at `/app/data`), so the
``原始 PDF #page=N`` link works inside the container. `slides.path` and
`source_roots` in `course_map.json` are written in that container form, and the
`/pdf` route resolves a path only when it stays inside `source_roots`.

## API

Registered by `deeptutor/modules/manifests/server.json` at `/api/course-map`
with the `learning` auth surface.

| Route | Purpose |
| --- | --- |
| `GET /api/course-map` | Course, modules, lecture rows, counts and progress; `{"configured": false}` for a Space without one |
| `GET /api/course-map/lectures/{n}` | One lecture's hub: videos, slides and outline, readings with rating and status, concepts, checks, native ids, prev/next |
| `PATCH /api/course-map/lectures/{n}/progress` | Merge `status`, `watched`, `slides`, `notes` |
| `PATCH /api/course-map/papers/{paper_id}/progress` | Merge `status` and a 0-5 `rating` |
| `GET /api/course-map/lectures/{n}/pdf` | The slide PDF, path-confined to `source_roots` |

Progress writes merge into the stored document rather than replacing it, so two
clicks a second apart cannot drop each other's change.

## Importing

`scripts/import_study_space_course_map.py` writes `course_map.json` and, on the
first import, seeds `course_progress.json` from the browser-side study-space
sync snapshot. It is idempotent and reads its inputs read-only; the only files it
writes are the ones above.

```bash
python3 scripts/import_study_space_course_map.py \
  --source-dir <study-space>/viewer/data \
  --data-root <deeptutor data root> \
  --sync-file <study-space>/.data/<user>.json \
  --dry-run            # default: print the reconciliation table, write nothing
# then, once the table reads correctly
python3 scripts/import_study_space_course_map.py ... --apply
```

`--dry-run` reports, per course, the Space it matched, lecture and slide-page
counts, how many decks are already in Immersive Reading, and how many
MasteryTopics, Reading collections, readings and Practice categories were
matched in that Space. `--apply` additionally copies the slide PDFs;
`--no-slides` skips the copies, `--overwrite-progress` replaces learner progress
instead of keeping it, and `--only`, `--space slug=ws_id` narrow or pin the run.

Matching rules worth knowing before changing them:

* a course pairs with a Space whose display name contains its course name
  (the migration appends a description, so `CMU 11-768 · LLM Agents` matches
  `CMU 11-768`, and the shared prefix must reach a course number);
* MasteryTopics, Reading collections and Practice categories are matched on the
  `L01` prefix of their title — that is the label the study-space migration
  writes;
* a reading's `reading_material_id` comes from its file name (falling back to
  the content-hash prefix) in the Space's Reading catalog, so the hub can open
  the paper in Immersive Reading instead of linking to arXiv.

## Frontend

`web/extensions/course-map/` holds the plugin: `pages/` the three routes,
`components/` the views, `api.ts` the client and `availability.ts` the
per-Space answer behind its `workspace-has-course` gate. Their copy is bilingual
and lives in the feature (`components/copy.ts`) rather than in the shared
catalogs: it is one learner's imported course, and the labels exist nowhere
else.

A lecture's slide row opens
`/learning/reading/<collection>?material=<id>&page=<n>`; the reading workspace
switches to that material and jumps to the page. When a deck is not in Reading,
the row falls back to the source PDF at `#page=<n>`.
