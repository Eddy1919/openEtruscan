# Changelog

All notable changes to OpenEtruscan are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Version namespaces.** Two version streams appear below and they are not
> the same thing: plain `x.y.z` entries are **package/software releases**
> (PyPI `openetruscan`, `pyproject.toml`), while `v2.0.x` entries are
> **evaluation-protocol versions** of the `research/v2/` annotation and
> benchmark work. Earlier revisions of this file used bare `[2.0.3]` for a
> protocol version, which read as a package release; those headings now
> carry the `evaluation protocol` label.

## [Unreleased]

## [1.5.1] - 2026-12-16

A patch release. The package code is unchanged from 1.5.0. This release puts
the corrected citation metadata on PyPI and in the Zenodo archive, and makes
the test suite safe to run on a machine whose `.env` points at a hosted
database. No migrations.

### Fixed
- **The test suite no longer takes its database from a developer's `.env`.**
  `Settings` reads `.env` and `../.env` from the working directory, so with
  `DATABASE_URL` unset, a local `.env` decided where `Corpus.load()`
  connected during `pytest`, and `TestFamilyGraph` deletes and inserts
  inscriptions. `tests/conftest.py` now pins `DATABASE_URL` before the
  package is imported and points it at the session's test database once one
  is chosen (#120).

### Changed
- **The software cites its own DOI.** Zenodo archived v1.5.0 as the first
  release of a new software record: concept DOI 10.5281/zenodo.24538451,
  v1.5.0 version DOI 10.5281/zenodo.24538452. `CITATION.cff` `doi`,
  `codemeta.json`, the manifest's `concept_doi`, the README badge and
  BibTeX, and both model cards' BibTeX now name it. Before, the software
  entries named dataset DOIs. The dataset keeps its concept DOI
  (10.5281/zenodo.20075835, now `dataset_concept_doi` in the manifest) and
  stays the preferred citation for the data; the README adds a `@dataset`
  entry for it.
- Lockfile and `services/byt5-restorer` dependency bumps (#117, #118, #119).
  The package's declared dependencies are unchanged.

## [1.5.0] - 2026-11-25

Records can now be looked up by the references scholars cite (CIE, ET, TLE,
TM and others), and the Name Index is rebuilt word by word. Both come with
new database tables, so this is a minor release: an installed package that
talks to a database needs `alembic upgrade head` (see Upgrading). The
package-level API is unchanged. This is also the first release that Zenodo
archives as software, with its own DOI.

### Upgrading
- Run `alembic upgrade head`. Three migrations apply in order:
  `j5f6a7b8c9d0` (edition layer: alias, edition, reading, image,
  indexed-document and lexicon tables; `inscriptions` keeps its shape),
  `k6a7b8c9d0e1` (`name_attestations`) and `l7b8c9d0e1f2` (drops the
  duplicate `idx_provenance` index if it exists).
- The migrations create empty tables. The data comes from two scripts in the
  repository, which are not part of the wheel:
  `scripts/data_pipeline/build_edition_layer.py` and
  `scripts/data_pipeline/build_name_index.py`.
- Code that runs before the migrations degrades instead of failing: the
  reference lookups below log a warning and answer as if no aliases exist.

### Added
- **Standard references** (#102). Records resolve by CIE, ET (ET1 and ET2),
  TLE, TM, CII, CIL and Bakkum reference; the published record IDs stay. A
  bare ID is a CIEP number, and inside the published CIE ranges CIEP n is
  read as CIE n and marked `probable`. REE numbers are not covered: Burman's
  concordance has no REE column. Parts of the named texts carry the text's
  ET siglum (LL, TC, CP, Co 8.3, Pa 4.2, Cr 4.4 and 4.5).
  - `GET /resolve?ref=…` returns the matching records, each with the alias
    `basis` and `confidence`.
  - `GET /inscription/{id}/references` returns a record's references and
    edition metadata.
  - `GET /inscription/{id}` with an ID that is not a record but is a
    reference now answers 308 to the record, or 300 with the candidates when
    the reference matches more than one. Record IDs always win; an alias
    never shadows one.
  - The LOD export takes the Trismegistos ID from the record's
    `trismegistos_id` column first (now backfilled, see below) and the YAML
    mapping second.
- **Edition layer data** (#102, #106). `reference/` vendors Burman's
  concordance v1.0.3 (CC0) with a place table (Pleiades IDs and points),
  the ET region codes and a findspot gazetteer that splits each CIE findspot
  string into find place, precision and current location.
  `build_edition_layer.py` backfills reference aliases, the ET text class,
  the findspot place, TM IDs (into `inscriptions.trismegistos_id`, only
  where it is empty) and an index of 11,124 known inscriptions the
  corpus does not hold. Place attributions stay on `inscription_edition`
  and never overwrite a record's coordinates: a Pleiades point stands for a
  whole city or territory. With `--clear-custody-findspots` it moves 620
  findspot strings that only named where an object is kept, or described
  the object, into `inscription_edition.findspot_source_text`, with an
  audit row for each. Counts and curation findings are in
  `research/results/edition_layer/` and `CURATION_FINDINGS.md` section 10.
- **Word-by-word name index** (#107). `openetruscan.core.onomastics` reads
  personal names one word at a time: praenomina from
  `reference/praenomina.csv` (32 names, 131 spellings and case forms),
  abbreviated praenomina only inside a naming formula, and the word after a
  praenomen as a probable family name unless it is a praenomen, a glossed
  word or a kinship term. `build_name_index.py` writes the result to
  `name_attestations` with a basis and a confidence per row. On the
  2026-11-24 snapshot: 2,247 names in 1,067 records, 162 headwords attested
  twice or more. The old index, built from whole-text parses in `entities`,
  had 26. Its default data paths point at
  `reference/` in a repository checkout; with an installed package, pass
  the paths. The API's `/names/network` and the `entities` table are
  unchanged.

### Changed
- **Documented provenance on the live database is 1,583 of 5,932 records**,
  down from 2,203, after the custody-note move above (#109). The archival
  and published counts are unchanged.
- The edition-layer and name-index backfills batch their writes on
  psycopg2 (`executemany_mode="values_plus_batch"`), so the edition-layer
  apply over the network to Neon takes about 6 minutes instead of about 78
  (#110). Bare `postgresql://` URLs are pinned to psycopg2, which
  SQLAlchemy 2.1 would otherwise map to psycopg 3, which is not a
  dependency.
- `scripts/data_pipeline/integrate_burman.py` moves to `scripts/attic/`;
  `build_edition_layer.py` replaces it.
- ByT5 restorer service dependencies: FastAPI 0.165, uvicorn 0.54, torch
  2.15.0, transformers 5.24 (#98).
- Security support: 1.5.x is supported, 1.4.x gets security fixes only,
  anything older is unsupported.

### Fixed
- The `provenance_status` index existed twice on databases built from
  `_PG_SCHEMA`; `_PG_SCHEMA` now uses the Alembic name and migration
  `l7b8c9d0e1f2` drops the duplicate (#108).
- **Zenodo software metadata** (#111). `.zenodo.json` declared the software
  `isVersionOf` the dataset's v1.0.0 deposit (10.5281/zenodo.20075836),
  which the first archived release would have published to DataCite. It
  now says the software `isSupplementedBy` the dataset's concept DOI
  (10.5281/zenodo.20075835). The file's `_comment` key is gone (JSON has no
  comments; the note lives in `release.yml`), and the licence id is `mit`.
- **`CITATION.cff`** validates against CFF 1.2.0
  (`preferred-citation.type: data`; `dataset` was never a CFF type). Its
  comments no longer present the dataset's concept DOI as the software's.

### Removed
- `services/minilm-reranker`. Nothing called it: `/search/hybrid` loads its
  cross-encoder in-process (the `rerank` extra). Its Dependabot entry goes
  with it.
- Comments and docstrings that described the retired Google Cloud setup
  (Cloud SQL, an API VM, Cloud Build jobs, Cloud Trace, a production ByT5
  service on Cloud Run). The lacuna model's missing-file error no longer
  says to sync from the retired bucket. The Vertex training scripts and the
  ByT5 service stay as the record of how the published models were made.

## [1.4.0] - 2026-11-24

The package-level API (`openetruscan`, `openetruscan.core`, the
`openetruscan.api.server:app` entry point) is unchanged. What changes for an
installed package: the API server's internals move into per-domain routers,
the `server` extra now needs FastAPI 0.142 or newer, and the locked
dependency set moves forward (FastAPI 0.162, Pydantic 2.14, Alembic 1.20,
uvicorn 0.54). The research and
data work listed under Added lives in the repository, not in the wheel.

### Changed
- **`api/server.py` is split into per-domain routers.** It held 2,718 lines:
  the app, auth, rate limiting, models and all 44 routes. It is now the
  composition root (app, lifespan, middleware, error handlers) and mounts
  one router per domain from `api/routes/` (health, search, inscriptions,
  provenance, neural, stats, prosopography, anchors, linked_data), with
  shared pieces in `api/deps.py`, `api/schemas.py` and `api/state.py`. The
  code was moved by slicing, not retyped, and every route keeps its path and
  schema; the committed OpenAPI spec differs from 1.3.1 only in docstring
  wording and the version. `api.server` no longer re-exports what moved:
  `from openetruscan.api.server import verify_admin` (or a response model,
  a bound such as `MAX_LIMIT`, or a route handler) now raises ImportError;
  import from `api.deps`, `api.schemas` or `api.routes.*` instead. Only
  `app` and `limiter` still resolve there. Two response models that nothing
  referenced (`HealthResponse`, `ErrorResponse`) are gone; neither was in
  the spec.
- **`core/corpus.py` is split.** The `Corpus` class stays whole. Record
  types and controlled vocabularies move to `core/inscription.py`, the
  Postgres schema and SQL builders to `core/corpus_sql.py`, and the
  ingest-time checks to `core/quality.py`. `corpus.py` re-exports the public
  names, so `from openetruscan.core.corpus import Inscription` keeps working.
- **The `server` extra requires `fastapi>=0.142`.** From 0.142 FastAPI
  traces requests natively once a tracer provider is installed, and the
  lifespan installs one when the `telemetry` extra is present. The health
  probes (`/health`, `/ready`, `/live`) are now excluded through
  `FastAPI(telemetry=...)`: the contrib instrumentor's exclusion never
  applied, and under the 0.162.5 lock each probe produced three request
  spans. `tests/test_telemetry.py` checks that the probes emit none.
- Dependencies: the 25-package Dependabot group (FastAPI 0.139.2 to
  0.162.5, Pydantic 2.13.4 to 2.14.4, Alembic 1.18.5 to 1.20.1, uvicorn
  0.51.0 to 0.54.0, asyncpg 0.31.0 to 0.32.0 among them), test fixes for
  SQLAlchemy 2.1 and Starlette 1.7 (#91), and the `sota` extra's
  `accelerate` floor raised to 0.27. The MiniLM reranker service
  (`services/minilm-reranker/requirements.txt`) moves sentence-transformers
  from 2.2.2 to 6.2.0; its FastAPI and Pydantic pins did not move.
- Toolchain: ruff 0.17.6 and mypy 2.4.1, pinned to the same versions in
  `pyproject.toml`, the CI lint job and pre-commit. Ruff's isort rule is on
  (the import-sort commit is listed in `.git-blame-ignore-revs`).
  Dependabot updates the root package through the uv ecosystem, so
  `pyproject.toml` and `uv.lock` move together.
- **Zenodo dataset deposit v1.1.0 published: version DOI
  10.5281/zenodo.21854263.** Adds `openetruscan_clean_grouped.csv` (the
  6,567 rows plus `dup_group_id` / `dup_group_size`, generated by
  `add_dup_group_id.py`) alongside a byte-identical
  `openetruscan_clean.csv`, and replaces the record description (which now
  documents the duplicate-text leak surface and tells consumers to split on
  groups). Publishing surfaced a latent metadata bug inherited from v1.0.0:
  a `related_identifiers` entry carried the full Larth bibliographic
  citation as its "identifier", which fails scheme validation and broke
  every metadata round-trip; it is now the paper's ACL Anthology URL.
  Manifest, CITATION.cff, codemeta.json, README, the data READMEs, and
  `fetch_data.py` (which gains the grouped file, pinned to the new record;
  the original stays pinned to the v1.0.0 record its reproduction chain
  cites) all updated.
- **Docs rewritten for scholars and developers.** README and
  `docs/{ARCHITECTURE,DEVELOPMENT,HUGGINGFACE,INTELLIGENCE_V2,PELAGIOS,REPRODUCE}.md`
  read as reference material instead of incident narratives. HUGGINGFACE.md
  no longer describes the live models as a future plan. Em dashes are
  recast in prose, comments and docstrings, outside string literals and
  frozen or shipped artifacts.
- Security support: 1.4.x is supported, 1.3.x gets security fixes only,
  anything older is unsupported.

### Added
- **`research/experiments/hybrid_embed`**: an inscription representation
  built with no pretrained components (own BPE tokenizer, denoising
  encoder-decoder, graph and hyperbolic blocks, BM25, late interaction,
  contrastive alignment on the 1,773 translation pairs), gated by work
  package WP0 to WP11. Fusing BM25, dense and late-interaction scores reaches
  lexical NDCG@10 0.427 against BM25's 0.297 on the frozen 74-query set.
  Retraining the contrastive towers on the gold-gloss queue is the first
  ingredient with no trade-off. The WP11 power analysis shows that
  certifying that effect at 80% power needs about 800 clean eval items; the
  whole queue holds 319.
- **`research/experiments/conformal_restoration`**: split-conformal letter shortlists
  for restoration, calibrated without labels. At a 90% target LAC returns
  8.7 of 55 letters where top-k needs 10.5 for the same coverage; a, e and i
  are covered at 97% and the other letters at 78%.
- Gold-gloss adjudication queue, web-checked loci and a human verification
  worksheet (`research/anchors/gold_glosses`).
- **Dataset v1.2 deposit package**, prepared and not yet published:
  `scripts/data_pipeline/export_v12_metadata.py` joins the metadata columns the export has never
  carried (findspot, coordinates, object type, language, classification,
  Pleiades and Trismegistos ids and more) onto the frozen v1.1 grouped CSV,
  with `bilingual_annotations.csv` and the `DEPOSIT_v1.2.md` checklist.
- `research/v2/eval/spotcheck_power.py` simulates the 30-row alpha >= 0.80
  spot-check gate: a true alpha of 0.85 fails it 25% of the time.
  The v2.0.4 handoff's `compute_alpha.py` prints a 95% bootstrap interval beside the point
  estimate. The pre-registered gate is unchanged.

### Fixed
- The v2.0.4 philologist handoff bundle was a byte-identical copy of the
  v2.0 bundle. It now describes the v2.0.4 run (427 rows, three-model jury,
  167/201/59, spot-check of 9 queue and 21 candidate-gold rows).
- Research scripts import the installed package and `research.v2` modules
  instead of editing `sys.path` where a clean replacement exists, and the
  research README no longer links gitignored data paths.

## [1.3.1] - 2026-08-08

Documentation-truth patch release. No change to the installed package's API
or behaviour; `src/openetruscan/` is untouched. The release exists to put
the v2.0.4 findings and the rewritten README on PyPI (whose long description
still shows the pre-rewrite text snapshotted at the 1.3.0 publish) and to
ship the split-integrity tooling that the v2.0.4 protocol work produced.

### Added
- **`scripts/data_pipeline/add_dup_group_id.py`**: appends `dup_group_id`
  (content-addressed hash of the Leiden-normalized text) and
  `dup_group_size` to a corpus CSV, so any downstream consumer can split on
  text groups instead of rows. On the published corpus: 5,941 groups, 378
  multi-row, 626 excess rows of leak surface. Intended for the next Zenodo
  deposit revision; the deposit itself stays un-deduplicated because the
  repeats are real artifacts.
- **`research/v2/pipelines/classify_kfold.py`**: stratified, group-atomic
  k-fold assignment over all 712 silver labels, the v2.1 split-shape
  candidate that stops starving `commercial`/`boundary`/`legal` of training
  data. Assignment only; adopting it for the citable metric awaits a
  pre-registration amendment.
- **`scripts/ops/zenodo_new_version.py`**: one-command next version of the
  Zenodo dataset deposit (keeps `openetruscan_clean.csv` byte-identical,
  adds the grouped CSV, replaces the description). Dry-run by default;
  requires `ZENODO_TOKEN`.
- **`research/v2/eval/split_contamination.py`** measures text-level
  train/test overlap in any frozen split, per class, and cross-references the
  adjudication queue to show whether the leak concentrates in the scored
  subset. Exits non-zero on any leak so it can gate a release; `--expect N`
  accepts a known documented leak. Covered by `tests/test_v2_harness.py`.

### Changed
- **The citation-grade prose surfaces now carry zero em dashes**: README,
  both model cards, CITATION.cff, codemeta.json, .zenodo.json, the PyPI
  description, this changelog, the pre-registration, the research-data
  READMEs, and the docs the public surfaces link into (HUGGINGFACE,
  INTELLIGENCE_V2, REPRODUCE). Not swept: docs/PELAGIOS.md,
  docs/DEVELOPMENT.md, docs/ARCHITECTURE.md, and older research notes.
  Each instance was recast individually. The pass
  surfaced two content bugs: the README overview still asserted the
  overturned v2.0.2 claim that no architecture separates from the field
  (it now states the v2.0.4 result), and PRE_REGISTRATION.md's header
  still declared v2.0.3 current with Stream A "final and unchanged".
- The project title reads "OpenEtruscan: open-source digital corpus
  platform for Etruscan epigraphy" consistently across CITATION.cff,
  codemeta.json, and .zenodo.json.
- **The 635-row gap between the published and deployed corpus is explained:
  the live corpus is deduplicated.** It was recorded as unattributed. Diffing
  the live LOD feed against the Zenodo deposit settles it. The live corpus is
  a strict subset by id (635 published ids absent, zero live ids absent), and
  it holds 5,932 rows over 5,932 distinct texts, no repeats at all, where the
  deposit holds 6,567 rows over 6,097 distinct texts. Of the 635 missing: 57%
  are exact-text duplicates of a live row, 40% are duplicates once editorial
  brackets are stripped, and the 13 remaining are Leiden-convention variants
  (`laut(n)i` / `la(u)tni` / `lautn(i)`). They are spread evenly across the id
  range (10.8–16.1% per decile), which rules out the partial-or-older-seed
  hypothesis that an uneven distribution would have supported. **The deposit
  ships the corpus before deduplication and the website serves it after**;
  README now says so instead of calling the gap unexplained.

  Not claimed as certain: prod and the deposit normalise text differently, so
  an exact row-for-row reconciliation is impossible from outside the database.
  What is certain is the subset relation and prod's zero-duplicate property.
  Which pipeline step performs the dedup remains undocumented and is tracked
  in the manifest under `corpus_counts.deployed.still_open`.
- `docs/openapi.json` joins the surfaces `check_release_truth.py` enforces.
  `api/server.py` passes `__version__` to FastAPI, so a version bump
  invalidates the committed spec. CI already caught that by regenerating and
  diffing, but only inside a job that installs the full server extra, so it
  failed late, in a job nobody associates with a version bump, reporting
  "spec is stale" with no pointer to the cause. The manifest check now
  compares `info.version` in the fast lane and locally, where the fix is one
  command.

### Fixed
- **Both Hugging Face model cards carried `model-index` blocks with no
  metrics, which the Hub validator now rejects.** The blocks were
  deliberate (no metrics are claimed for the exact deposited weights), so
  they became frontmatter comments preserving the rationale. Both cards
  pushed and verified byte-identical on the Hub with the v2.0.4 numbers.

## [v2.0.4, evaluation protocol] - 2026-08-08

The Stream A (classification) contamination finding and its same-day
clean re-run. Full narrative: PRE_REGISTRATION.md Deviation §D.

### Changed
- **The v2 classifier split was contaminated at the text level; every
  macro-F1 figure in the v2.0.2 tables became an upper bound.** The
  pre-registered guard required train/test disjointness by `id`. That is not
  the property the metric needs: 470 corpus rows repeat a
  `canonical_transliterated` value under a *different* id, because short
  formulaic inscriptions (`mi`, `suθina`, `aplu`, `alpan`, `turce`) recur
  across genuinely distinct artifacts. 25 of the 400 frozen test rows (6.2%)
  have a bracket-stripped twin in the 312-row train pool, 23 of them carrying
  the same silver label. The leak does not average out over the pool: the
  headline is scored on the unanimous n=143 candidate-gold subset, leaked rows
  are 92% single-token against 16.5% in the non-unanimous adjudication queue,
  and **none of the 25 reached that queue** against 4.9 expected under an even
  spread, so it is enriched exactly where the metric is computed. Macro
  averaging amplifies it in the thin classes (votive 2/8 = 25%, dedicatory
  8/63 = 12.7%, each class carrying 1/7 of the score). Nothing is retracted:
  the direction of the bias is known, the magnitude is not, and the published
  95% CIs are bootstraps over sampling noise that do not model contamination.
  `0.313` and its three companions were relabelled upper bounds on every
  surface pending a clean re-run, which landed the same day; see the next
  entry. Recorded as
  [Deviation §D](research/v2/PRE_REGISTRATION.md). Deviation §B's claim that
  "Stream A is unaffected" is corrected: it was unaffected by the
  empty-completion bug, not by the duplicate inflation recorded in the same
  entry, which Stream A then carried unguarded for three more months.

- **The citable classifier number is now macro F1 0.293 (0.255 – 0.329),
  TF-IDF + NB on v2.0.4 candidate-gold (n=167).** It supersedes 0.313
  (v2.0.2), which was measured on the text-contaminated split against gold
  labels that are lost: the v2.0.2 jury raw and candidate-gold files lived
  only in the retired GCP project's cloudbuild bucket (verified: not in the
  salvage bucket, not on the Hub, not local), so re-scoring it is
  permanently impossible. The re-run is not a controlled before/after: gold
  set, jury panel, and train pool all changed. Full head-to-head, per-class
  tables, and paired tests: `research/v2/results/classify/README.md`.
- **Finding A (architecture invariance) did not replicate.** On the clean
  split, CharCNN reaches **0.399 (0.353 – 0.435)** and beats TF-IDF+NB
  (paired bootstrap Δ +0.106, p = 0.0025) and MicroTransformer (Δ +0.147,
  p = 0.0023). The v2.0.2 claim that parameters don't move macro F1 is
  withdrawn; the pre-registration's mandatory paired-bootstrap test (which
  v2.0.2 never actually computed for model comparisons) is what settles it.
  Finding B (frozen multilingual embeddings underperform) replicates:
  EmbeddingMLP 0.210, significantly below TF-IDF+NB (p < 0.0001), gap
  narrowed. README, `docs/INTELLIGENCE_V2.md`, the model card,
  `docs/HUGGINGFACE.md`, and `release-manifest.json` all restate v2.0.4.

### Added
- **Fresh 3-rater jury over the full 427-row text-disjoint pool**: Claude
  Opus 4.8 + Gemini 3.1 Pro + Gemini 3.5 Flash on Vertex AI, 1,281 ratings,
  zero API errors, Krippendorff α = 0.8557 (lineage caveat: 2×Gemini, same
  as the v2.0.3 lacuna panel; Llama-family MaaS raters are not enabled on
  the available billing project). Candidate-gold 167 / queue 59 /
  all-unsure 201. **All evidence is committed and SHA256-pinned under
  `research/v2/results/classify/`**; the layout exists because the v2.0.2
  evidence was cloud-only and died with its project.
- **`classify_handoff.py` + `make classify-handoff`**: the philologist
  bundle (`research/v2/handoff/v2.0.4-etr/`, 59-row queue + two blind
  30-row spot-checks) now regenerates deterministically from committed
  adjudication outputs. The v2.0-etr bundle is marked superseded and kept
  as the historical record.

### Fixed
- **`classify_split.py` samples text groups instead of rows.** A row entering
  the test pool now takes every silver-labelled row sharing its normalized
  text with it, and the generator exits non-zero rather than emit a split
  whose pools share a normalized text. `text_key()` strips Leiden markup so
  `la(u)tni` / `lautn(i)` / `laut(n)i` group together, while keeping genuinely
  distinct words (`mi` vs `mini`) apart; rows that are entirely markup stay
  ungrouped instead of fusing into one blob. Regenerating with the
  pre-registered invocation now yields a text-disjoint 427 test / 285 train
  split: 27 rows move out of an already-starved training pool, which sharpens
  rather than solves the allocation problem noted below. The frozen v2 split
  **was regenerated the same day** (initially it was left untouched to protect
  the jury run keyed to it; the maintainer overrode that). The override is
  safe: same seed, same sampling path, so the new 427-row test pool is a
  strict superset of the old 400 and every jury-scored, queue, and handoff id
  stays valid. It was also moot: the v2.0.2 classify jury raw and
  candidate-gold files lived only in the retired GCP project's cloudbuild
  bucket and are unrecoverable (verified 2026-08-08: not in the salvage
  bucket, not on the Hub, not local), so there was no stored gold to protect.
  Old hashes are recorded in `research/v2/data/README.md`.
- The `[Unreleased]` heading appeared twice.
- `train_neural.py` wrote the inscription *text* into the predictions
  files' `gold_label` field (tuple destructured `(gold, _, id)` instead of
  `(_, gold, id)`). In-memory metrics were computed from a separate,
  correct list and are unaffected; the committed prediction files were
  regenerated after the fix. Caught same-day by a paired-bootstrap sanity
  check returning degenerate deltas.

### Known
- Candidate-gold has zero rows for `votive` and `commercial`, so macro F1
  (averaged over all 7 codebook classes, unchanged convention) is bounded
  at ~0.714 on this set. The philologist ratification step is still
  pending; until it lands these labels remain LLM-consensus silver.

- **The v2 split allocates 427 of 712 labels (60%) to test.** `commercial`
  gets 0 train / 2 test, `boundary` 1/9, `legal` 3/7: three of the seven
  classes in the macro denominator cannot be learned at all, and `commercial`
  contributes a structural zero to every macro F1 in the v2 tables. Stratified
  k-fold CV over text groups would use the scarce labels better and give
  tighter intervals than a single holdout. `classify_kfold.py` implements the
  assignment; adopting it for the citable metric awaits a pre-registration
  amendment.

## [1.3.0] - 2026-08-08

Public-truth release. Every version, count, licence, DOI, and model status
the project asserts now derives from one machine-readable manifest that CI
enforces, and the retracted classification result is gone from the last
surface still carrying it.

### Security
- **aiohttp 3.14.1 → 3.14.3**, closing three Dependabot alerts: an
  out-of-bounds heap read in the C HTTP response parser on a malformed
  chunked response (high), HTTP request smuggling via WebSocket upgrade
  (moderate), and a WebSocket client accepting compressed frames without a
  negotiated `permessage-deflate` (moderate). Transitive, via the `http`
  extra of a Google client library; nothing in this project calls aiohttp
  directly, which is exactly why it sat unnoticed at a vulnerable pin.
- **torch 2.12.1 → 2.13.0** in `services/minilm-reranker/requirements.txt`
  (memory corruption via `torch.jit.script`, low). Supersedes Dependabot
  PR #86.
- **ruff 0.15.22 → 0.16.0 across all three pins**, and `actions/setup-python`
  v6 → v7 plus `astral-sh/setup-uv` v6 → v7 in every workflow. Dependabot
  PR #84 bumped ruff only in `pyproject.toml`, leaving `.pre-commit-config.yaml`
  and `ci.yml` behind, the exact desync the comment above that pin warns
  about, where CI lints with one version and contributors install another.
  0.16.0 also formats Python inside Markdown fences, so it reformats
  `README.md`; merging the bump without applying that would have turned
  `ruff format --check` red on main the moment CI reached 0.16.0. Both are
  landed here in lockstep with the reformat applied.
- **Four high-severity CodeQL alerts closed by deleting dead code, not by
  fixing a vulnerability; all four were false positives.**
  `scripts/attic/migrate_to_tembo.py` was the only source of
  `py/clear-text-logging-sensitive-data` in the repository. The flagged
  lines print a secret's *name* (`FRONTEND_ADMIN_TOKEN`) rather than its
  value, or are the `redact_url()` call that performs the redaction; line 88
  is a generic `err()` helper writing to stderr. CodeQL matched on
  identifiers containing "secret"/"url" flowing into `print` without
  modelling the sanitiser. Nothing was exploitable. The script went because
  it is obsolete twice over (the project left GCP, then left Tembo for Neon),
  so it documented a path no longer taken to a provider no longer used.
  Its allowlist entry in `.gitleaks.toml` went with it, and
  `scripts/attic/README.md` records the removal rather than dropping the row
  silently; git history retains the file.

### Added
- **`release-manifest.json` is now the single source of truth** for every
  version, corpus count, licence, DOI, and model status the project asserts
  publicly, and `scripts/ops/check_release_truth.py` fails CI when a surface
  drifts from it. An external audit found four different version numbers
  across four public surfaces (repo 1.2.0, PyPI 0.3.0, website footer 2.0.0,
  citation page 0.5.0) and three corpus totals with no machine-readable
  reconciliation. Each drift was individually harmless; together they meant
  a citing scholar had no way to determine what OpenEtruscan actually
  claims. The gate runs in the CI fast lane, and at release time under
  `--strict-manual`, which additionally refuses to tag while an out-of-repo
  surface (PyPI, a Hugging Face card) is recorded as stale.
- Licences are declared **per artifact** rather than per repository:
  code MIT, outbound data CC BY 4.0, inbound data contributions CC0,
  model weights Apache-2.0, documentation CC BY 4.0. The CC0-in /
  CC-BY-out asymmetry for data was always deliberate but never written
  down, so it read as a contradiction between `CONTRIBUTING.md` and the
  Zenodo deposit.

### Fixed
- **`pytest` no longer requires Docker.** `tests/conftest.py` treated an
  importable `testcontainers` as proof that Postgres was obtainable, but
  `pip install -e ".[dev]"` always installs the package, so on any machine
  without a running daemon the container constructor raised out of the
  session fixture and **56 tests errored** instead of skipping, while
  `CONTRIBUTING.md` promised no database was needed. Both the fixture and
  the collection hook now probe the daemon, and both container construction
  and `start()` fall back to SQLite with a warning. CI is unaffected: it
  sets `DATABASE_URL` and returns before this path.
- **`TestFamilyGraph` and `TestNeuralClassifier` are marked
  `requires_postgres`.** They drive psycopg2 directly, so on the SQLite
  fallback they raised `ProgrammingError: invalid dsn`: 12 failures that
  the 56 errors above were masking. Offline, the suite is now green:
  478 passed, 32 skipped, 0 errors.
- **`CITATION.cff` and `codemeta.json` cited `https://www.openetruscan.com/data`,
  which has never existed.** Both now point at `/downloads`, and the checker
  validates every citation URL against `canonical_urls` in the manifest.
- `SECURITY.md` declared support for the `0.3.x` series, two majors behind
  the shipped release; it now mirrors the manifest (`1.2.x` supported,
  `1.1.x` security-only).
- `CONTRIBUTING.md`'s PR checklist pointed at a non-existent
  `scripts/data_pipeline/export_openapi.py`; the script is
  `scripts/ops/generate_openapi.py`.
- The `etr-lora-v4` model card's BibTeX was pinned at version `1.1.0`.

- **A corrected `openetruscan-classifier` model card**, version-controlled at
  `models/openetruscan-classifier/README.md` and gated by the truth checker,
  which now fails when a card restates a claim the project has retracted
  (outside a retraction notice, which necessarily quotes it). The live Hub
  card was verified on 2026-08-08 and states "Achieves **99% Macro F1**". It
  is also wrong in three ways the audit did not catch: language code `xue`
  where Etruscan is `ett`, a `v0.5.0` title, and a Cloud Run deployment
  description the project migrated away from. `scripts/ops/push_model_card.py`
  pushes the checked-in card (one file, dry-run by default) instead of
  `hf_sync.py --upload`, which blunt-uploads whatever is in the git-ignored
  `data/models/`. **The corrected card is now live on the Hub**, verified by
  re-fetching it: the retraction notice is present, `language` is `ett`, and
  the only occurrences of "99%" are inside the notice that retracts it. The
  retracted claim no longer appears on any OpenEtruscan surface.

### Changed
- **The 635-row corpus gap is now located, and the earlier explanation was
  wrong.** It was recorded as an undocumented Linked Open Data feed filter.
  There is no filter: `getPelagiosFeedRows()` is a bare
  `SELECT ... FROM inscriptions` and `getVoidStats()` is `COUNT(*)`, so the
  feed's `total` is the live table count. Verified against
  `GET /api/stats/summary`, which returns `{"total": 5932}`. The real finding
  is larger: **the deployed database holds 701 fewer inscriptions than the
  archival corpus and 635 fewer than the Zenodo deposit, so the website serves
  a smaller corpus than its DOI cites.** The manifest's third count is
  accordingly renamed `served_lod` → `deployed`. Cause unknown from
  application code; needs database and pipeline access, and is routed to
  Pod A. README now says so explicitly instead of implying the feed is a
  subset.
- README's provenance table is labelled as describing the **archival** corpus
  (2,317 / 4,316). The live database reports 2,203 / 3,729 at a similar ratio;
  `/stats/provenance` is authoritative for anything the website shows.

### Known, not fixed here
- **Two machine-readable files on the Hub still carry retracted-era numbers**
  and are retained for provenance rather than deleted; see below. The card
  itself is corrected and live.
- **Two machine-readable files on the Hub still carry retracted-era numbers**
  and are retained for provenance rather than deleted: `metrics.json`
  (`val_f1_macro: 0.7427` over a 1,497/375 split whose class balance
  contradicts the v2.0.2 finding that `commercial` is data-starved) and
  `v2/metadata.json` (`baseline_milestone: "8,091_verified"`, a corpus number
  matching no OpenEtruscan artifact). The corrected card explains both; the
  files themselves are unchanged.
- **PyPI still serves 0.3.0**, but publishing is no longer a manual step.
  `release.yml` gained a `publish` job using PyPI OIDC trusted publishing, so
  no token is stored on a laptop or in GitHub secrets; the drift happened
  because publishing depended on somebody remembering. It runs after the
  strict manifest check, rebuilds from the tag, re-verifies that the artifact
  filename matches the tag, and re-runs `twine check` before upload. Two
  one-time maintainer steps remain: add the trusted publisher on pypi.org and
  create a GitHub environment named `pypi`. Until then the job fails with an
  OIDC error while the GitHub Release still succeeds; the release is not held
  hostage to the setup.
- **Why the deployed corpus is 701 rows short of the archival one** is
  unresolved. Now precisely located rather than misattributed to a feed
  filter; needs database access. Pod A.

## [1.2.0] - 2026-07-18

Integrity, security, and surface-honesty release: everything below was
adversarially reviewed before merge (cross-model where available,
independent same-model auditors flagged as such otherwise).

### Fixed: integrity repairs (S2)
- **CIE pipeline emits four-tier provenance values.** The regeneration
  chain hardcoded pre-migration `verified`/`rejected`, which the
  `provenance_status` CHECK constraint prohibits; the findspot-based
  mapping from migration `a1f2c3d4e5f6` now lives in one shared helper
  used by every pipeline script, upserts refresh the value, and
  `Corpus.review_quarantine` (no callers, prohibited values only) is
  deprecated and raises with guidance. `export_rejected.py` moved to the
  attic; its query matches nothing by construction post-migration.
- **`docs/openapi.json` regenerated (0.5.0 → 1.1.0)** and drift-gated in
  CI via the new `scripts/ops/generate_openapi.py`; the duplicate
  `export_openapi.py` is deleted.
- **byt5-restorer refuses to start without an explicit `MODEL_URI`**;
  it previously defaulted to plain `google/byt5-small` while advertising
  `byt5-lacunae-v1`. `/health` now reports the resolved model;
  `deploy-byt5.sh` requires and passes `MODEL_URI`; the env-contract
  tests run in CI.
- **Lacuna-restoration reproducer restored** against the surviving
  `CharMLM` API (its module died in the July history rewrite), with
  special tokens masked out of top-k and the experiment README stating
  exactly what is and is not reproducible today.
- **`/health` no longer probes the retired Fuseki host**, whose
  hostname only the deleted self-hosting compose ever defined.

### Removed: self-hosting compose surface
- Root `docker-compose.yml` retired (depended on absent `nginx.conf`
  and retired infrastructure); `docker-compose.dev.yml` is the only
  compose surface, and the docs no longer claim a self-hosted
  production stack or SPARQL endpoint.

### Removed: archaeogenetics runtime & backend Linked-Data duplicates (S3)
- **Deprecated archaeogenetics HTTP surface deleted.** `GET /genetics/samples`
  and `GET /inscriptions/{id}/genetics` (both already `deprecated=True`, both
  reading an empty `genetic_samples` table) are gone, along with the repository
  methods they alone used (`get_genetic_samples`, `get_genetic_matches`), the
  `Corpus.add_genetic_sample` writer (inserted into `geom` regardless of the
  column's existence; its only caller was an ingest script that could not
  import), and the orphaned `Corpus.find_genetic_matches` (zero callers).
  The ingest script `scripts/data_pipeline/ingest_genetics.py` is deleted.
  The `GeneticSample` ORM model, its table, and
  every migration are retained deliberately; deleting the model would make
  `alembic revision --autogenerate` propose a `DROP TABLE genetic_samples`,
  and the table is still read by the deprecation-fenced
  `core.spatial`/`core.lineage` modules and by `core.kinship` (not fenced,
  test-covered). `docs/openapi.json` regenerated: the two contracts are the
  only diff.
- **Backend Linked-Data generators deleted as duplicates of the live frontend.**
  `api/void_gen.py`, `api/snap_exporter.py`, and the stale root `void.ttl` are
  removed; nothing imported them and no route served them. The live discovery
  artifacts are the frontend's `void.ttl` and `pelagios.jsonld` routes;
  `docs/PELAGIOS_REGISTRATION.md` is rewritten as a submission runbook against
  the verified live URLs (`/void.ttl`, `/pelagios.jsonld`; 5,932 entities), and
  `docs/PELAGIOS.md` no longer claims a SNAP people-feed that is not served.

### Fixed: corpus import without PostGIS
- **`openetruscan import` no longer fails on a PostGIS-less database.**
  `Corpus.add()`/`add_batch()` referenced the `geom` column unconditionally
  (even the no-coordinates branch wrote NULL into it), but `_ensure_db()`
  only creates that column where the PostGIS extension installs; on the
  `docker-compose.dev.yml` stack (pgvector image, no PostGIS) every insert
  died with `UndefinedColumn` and imports failed 100%. The corpus now probes
  once per connection whether `inscriptions.geom` exists and omits the
  column from its INSERTs when absent: rows import with plain
  `findspot_lat`/`findspot_lon` and no spatial geometry; statements on
  PostGIS-enabled databases are byte-for-byte unchanged (pinned by
  `tests/test_corpus_geom.py`). The dev-compose header now states the actual
  limitation instead of claiming everything but the spatial endpoints works.

### Fixed
- **CLI no longer lists duplicate commands.** `normalize` and `convert` were
  each registered twice (once as `normalize-cmd`/`convert-cmd` from the bare
  decorator, once under the documented name via `add_command`), so `--help`
  showed 16 commands instead of the documented 14. Each is now registered
  once; a test pins the exact 14-name command set.

### Removed: dead-code prune (S2 audit)
Every item was verified before removal (no importers/callers repo-wide,
or an import that no longer resolves).
- 11 dead files deleted: 6 scripts with broken imports or superseded
  behaviour (`classify_all`, `build_web_languages`, `populate_zotero`,
  `align_pleiades`, `migrate_db`, `add_docs`), the stale
  `scripts/docs/openapi.json` snapshot (API 0.4.0), `.vercelignore`
  (this repo does not deploy to Vercel), and 3 duplicate/empty texture
  images in `research/parked/cv_pipeline`.
- 3 declared-but-never-imported dependencies dropped: `lxml` (EpiDoc uses
  stdlib ElementTree + defusedxml) and `networkx` (prosopography is pure
  Python) from the extras (the `epidoc`/`prosopography` extras remain as
  no-ops so existing installs keep resolving), and `google-cloud-storage`
  from the byt5-restorer service.
- 13 spent one-off scripts moved from `scripts/{ml,data_pipeline,ops}` to
  `scripts/attic/` (enrichment backfills, superseded trainers, the
  Cloud SQL→Tembo migration and its Secret Manager sidecar); indexed in
  `scripts/attic/README.md`.

### Deprecated
- `core/lineage`, `core/spatial`, `ml/lacuna`, `ml/entity_linker_v2`, and
  `ml/embedding_classifier` now emit a `DeprecationWarning` on import and
  will be removed in 2.0. Nothing inside the repo imports them, but they
  ship in the wheel, so external imports cannot be ruled out; hence a
  deprecation cycle instead of deletion.

### Fixed: rosetta-eval-v1 baseline integrity
- **Random baseline no longer fabricates its vocab size.** A failed
  `/neural/rosetta/vocab` fetch made `run_rosetta_eval.py --baseline random`
  silently compute the "analytic" column from a hard-coded V=100,000,
  indistinguishable from a real result in the JSON (a test asserted the
  fabricated value). It now aborts with an error; both baseline columns
  record the `vocab_size` they actually ran against.
- **Committed benchmark numbers independently verified.** The random column
  of `eval/rosetta-eval-v1-20260511T080032Z.json` replicates exactly from
  the closed-form math (V=50,000); the Levenshtein column is consistent
  with its own per-pair records; the FINDINGS.md table matches the JSON.
  Anchor count corrected to 61 pairs / 39-22 split (prose said 62 / 40-22);
  the benchmark definition is re-anchored in content hashes after the July
  history squash killed the pinned commit ids. Details in
  `research/notes/reproduce-rosetta-eval-v1.md`.

## [1.1.0] - 2026-07-17

Integrity and reproducibility release, closing the gaps found by the
2026-07-17 audit.

### Fixed: evidence chain
- **Frozen classification split repaired.** The committed
  `research/v2/data/classify_test_v2.jsonl` (99 rows) and train pool (613
  rows) had empty text on every row and contradicted the pre-registered
  n=400. Regenerated deterministically from the Zenodo corpus deposit
  (seed=42, n-test=400); verified that all 79 jury adjudication-queue IDs are
  contained in the regenerated pool with byte-identical text, and that the
  corrupt file's 99 IDs are a strict subset. `classify_split.py` now
  hard-fails on empty-text rows (`--allow-empty-text` for smoke runs). See
  `research/v2/data/README.md`, incl. one open delta (312 regenerated
  train-pool rows vs the historically reported 282).
- **Lacuna evidence promoted.** v2.0.2/v2.0.3 raw jury JSONL + metrics moved
  from untracked `research/private/` to `research/v2/results/lacuna/` with a
  SHA256 manifest; recomputation reproduces the published tables exactly.
- **Pre-registration re-anchored** (Deviation §C): the July 2026 history
  squash destroyed freeze commit `c281ed9`; integrity is now anchored in
  content hashes, not commit ids.
- **`initial_schema` migration was an empty stamp**: `alembic upgrade head`
  could not bootstrap an empty database (failed at the second migration).
  Reconstructed the 2026-04-04 base DDL; the full 17-migration chain now
  applies cleanly from empty and is exercised by `tests/test_migrations.py`.
- **Jury harness**: API failures are recorded as `label="api_error"` (missing
  data) instead of `"unsure"` (abstention), and any api_error blocks
  candidate-gold promotion, the same bug class as the retracted lacuna
  Finding C, closed in the classification stream before it produced one.
- **Label provenance rename**: `gold:claude_hand_label` →
  `silver:claude_hand_label` (184 rows); those labels are LLM-derived, not
  philologist-validated. Split regenerated; membership unchanged.

### Added
- **Leiden-convention parsing** (`core/leiden.py`): `[abc]` restorations,
  `(abc)` expansions, `[..]`/`---` gaps, underdot-unclear, and half brackets
  are parsed into a structured `apparatus` on `normalize()` results instead
  of leaking literal brackets into canonical text, phonetics, Old Italic,
  tokens, and the FTS index. EpiDoc export now emits real
  `<supplied>/<ex>/<gap>/<unclear>` markup.
- **Science-harness invariant tests** (`tests/test_v2_harness.py`): no_parse
  ≠ hallucination, api_error dispositions, split-generator empty-text
  refusal, bootstrap seed stability, Krippendorff α implementation agreement,
  and pins on the committed evidence files.
- **Reproducibility kit**: `scripts/ops/fetch_data.py` (Zenodo fetch +
  SHA256 verify), `docker-compose.dev.yml` (Postgres+pgvector dev stack),
  `uv.lock`, digest-pinned Docker base image, `docs/REPRODUCE.md`.
- **CI**: mypy gate, coverage floor (45%), pgvector-capable Postgres service
  with a hard extension assertion (previously the vector-search tests
  self-skipped silently and CI stayed green).

### Changed
- One-off corpus-surgery scripts moved to `scripts/attic/` with an
  audit-trail README; `scripts/` and `scripts/data_pipeline/` gained
  live-script indexes; machine-specific hardcoded paths removed.
- CV/YOLO pipeline, neurosymbolic WBS, and Oscan/Faliscan/Rhaetic protocol
  stubs parked under `research/parked/` until the Etruscan gold chain closes.
- Dead DVC remote configuration removed (data flows through the Zenodo DOI);
  `dashboard.json` (retired Cloud Run monitoring) and `.semgrepignore`
  (semgrep no longer runs anywhere) deleted.
- Concept vs version DOI corrected in the citation docs: concept is
  `10.5281/zenodo.20075835`, the v1.0.0 deposit is `…20075836` (previously
  stated backwards).

## [v2.0.3, evaluation protocol] - 2026-07-04

### Retracted: v2.0.2 lacuna "Finding C" (harness artifact)

The v2.0.2 lacuna jury scored **empty API responses as hallucinations**. 114
of 125 Claude Sonnet 4.6 rows were empty completions (`max_tokens=1024`
exhausted while echoing `restored_full`), and `lacuna_jury.py` counted every
empty response as `hallucinated=True`. The reported **0.949** Sonnet
hallucination rate and the "frontier model loses at p<0.001" narrative
measured a Vertex integration failure, not model behaviour; on the 11 rows
Sonnet actually answered it led the field. The 118-row set was additionally
inflated by exact duplicates (125 rows → 70 unique tasks).

### Fixed: lacuna harness

- `research/v2/pipelines/lacuna_jury.py`: empty/unparseable responses now
  carry `no_parse=True` and are **never** scored as hallucinations.
- `research/v2/pipelines/classify_jury.py`: Anthropic-Vertex `max_tokens`
  1024 → 4096, non-empty retry that raises on persistent empty, and
  removed the hardcoded default pointing at a since-deleted GCP project.
- `research/v2/eval/{lacuna_metrics,compute_lacuna_v2}.py`: `no_parse` rows
  excluded from accuracy/hallucination denominators; coverage reported.

### Added: corrected lacuna re-run (v2.0.3)

3-rater jury of **Claude Opus 4.8** (direct agentic rater; Opus is not on the
available Vertex projects, only Haiku 4.5) + **Gemini 3.1 Pro** + **Gemini
3.5 Flash**, on the deduplicated **66 clean-gold tasks** (width-1-dominated),
10 000-resample bootstrap, seed=42:

| Model            | Span exact (95 % CI)      | Char acc top-1            | Hallucination             | Cover |
|------------------|---------------------------|---------------------------|---------------------------|-------|
| Claude Opus 4.8  | **0.288** (0.182 – 0.394) | **0.341** (0.235 – 0.449) | 0.000 (by construction)   | 66/66 |
| Gemini 3.1 Pro   | 0.258 (0.161 – 0.371)     | 0.315 (0.210 – 0.426)     | **0.161** (0.081 – 0.258) | 62/66 |
| Gemini 3.5 Flash | 0.258 (0.152 – 0.364)     | 0.278 (0.178 – 0.389)     | 0.545 (0.424 – 0.667)     | 66/66 |

- **No model wins on accuracy**: all span-exact deltas non-significant
  (paired bootstrap p = 0.24 / 0.37 / 0.66). The task is difficulty/data-bound,
  echoing the classifier's "data, not architecture" result.
- **Real differentiator is hallucination**: Gemini 3.5 Flash alters context
  outside the span on 54.5 % of rows vs Gemini 3.1 Pro's 16.1 %.
- **Independence caveat**: the two Gemini raters agree with each other (0.339)
  far more than with Opus (0.18–0.24); a Krippendorff α over this 2×Google
  panel is inflated by shared lineage. Opus's 0.000 hallucination is by
  construction (`restored_full` assembled mechanically) and not comparable.
- Data: `research/v2/results/lacuna/lacuna_jury_raw_v2_0_3_rerun.jsonl`
  (promoted from local-only staging to the tracked tree on 2026-07-17),
  `lacuna_v2_0_3.json`. The classifier stream (short outputs) is unaffected by
  the empty-completion bug; α = 0.7649 stands (GCS raw spot-check pending).

## [1.0.0] - 2026-05-24

First stable release. Closes the v1 audit gaps, ships the v2.0.2 evaluation
suite (3-rater LLM jury for classification and lacuna restoration), and
publishes a polished frontend + backend pair to production.

### Added: Research-grade evaluation infrastructure

- **v2.0.2 classifier jury**: 3-rater (Claude Sonnet 4.6 + Gemini 2.5 Pro +
  Llama 4 Maverick on Vertex AI) over a frozen 400-row stratified test
  split. **143 candidate-gold rows** at Krippendorff α = 0.7649; remaining
  99-row queue awaiting philologist α ≥ 0.80 spot-check.
- **v2.0.2 lacuna jury**: ⚠️ **RETRACTED at v2.0.3** (see the [2.0.3] entry
  above). The Sonnet lacuna row and "Finding C" were a harness artifact:
  empty Vertex completions scored as hallucinations. Superseded by the
  v2.0.3 re-run (Opus 4.8 + Gemini 3.1 Pro + Gemini 3.5 Flash).
- **Head-to-head classifier comparison** on the v2.0.2 split: TF-IDF + NB
  **0.313** (0.273 – 0.348), CharCNN 0.369, MicroTransformer 0.317,
  EmbeddingMLP (MiniLM, frozen) 0.124. Architecture-invariance among
  local-feature models confirmed; OOD dense embeddings fail.
- **Pre-registration protocol**: `research/v2/PRE_REGISTRATION.md` is the
  authoritative spec. Deviation §A documents the Sonnet-for-Opus
  substitution that closed at v2.0.2.

### Added: Frontend polish (web app)

- **WCAG 2.1 AA compliance**: Lighthouse a11y 92 → **100**. axe-core
  Serious violations reduced 88 % across all 16 public routes
  (color-contrast, list semantics, landmark dedup, canvas alt text,
  scrollable-region keyboard access).
- **Mobile performance refactor**: Lighthouse perf desktop **75 → 99**,
  mobile **75 → 92**. Mobile path now ships as Server Components
  (`MobileHome` + `MobileNav` + `MobileFooter`), with three
  `useSyncExternalStore`-gated dynamic-import islands for the rich
  NextUI/framer-motion/InteractiveStele experience on `lg+` viewports
  only. Mobile page weight 929 KB → 424 KB; mobile LCP 7.9 s → 3.2 s;
  CLS 0.

### Changed

- Backend `README.md`, `docs/INTELLIGENCE_V2.md`, `docs/HUGGINGFACE.md`,
  `research/v2/README.md`, and `models/etr-lora-v4/README.md` all updated
  to the v2.0.2 numbers and Finding C narrative.
- Frontend `lib/constants.ts` and `/classifier` disclaimer carry the
  v2.0.2 figures (macro F1 0.313 ± 0.038 on n=143).

### Security

- Bumped `torch` from `2.1.2` → `2.8.0` in `services/minilm-reranker/requirements.txt`,
  closing five Dependabot advisories (one critical RCE via `torch.load`,
  two high, one medium, one low).
- `.gitleaks.toml` allowlist now covers the public GCP project IDs and
  Zenodo DOI prefix that were generating false positives.

### Fixed

- `dt.UTC` → `dt.timezone.utc` in `scripts/research/llm_extract_anchors.py`
  and `review_anchors.py` for Python 3.10 compatibility (ci-matrix regression
  caught and resolved).
- Cloud Build `v2-lacuna-jury.yaml` timeout extended to 4 h with a Python
  partial-sync side-cart so OOM/timeout incidents preserve partial jury
  output to GCS instead of losing the run.

### Retracted

- The earlier "**99 % macro F1**" headline on the classifier; that number
  was an in-training-set fit on a self-labelled subset, not held-out
  performance. The current honest number is `0.313 ± 0.038`.
- The earlier "**Phil. Safety: High (Sentinels)**" qualitative label on
  lacuna restoration, replaced by the explicit hallucination-rate metric
  and Finding C above.

## [0.5.0] - 2026-05-10

Pre-1.0 development milestones (Larth dataset ingestion, CIE Vol. I
unification, FastAPI server, Vercel frontend, multilingual encoder, v1
rosetta-eval benchmark, byt5-restorer Cloud Run service). See git history
for commits prior to this changelog's introduction.
