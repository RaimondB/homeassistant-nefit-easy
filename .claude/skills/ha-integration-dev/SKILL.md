---
name: ha-integration-dev
description: >-
  Build, test, validate and release a Home Assistant *custom integration*
  (HACS/Marketplace-installable, e.g. homeassistant-nefit-easy,
  homeassistant-justnimbus). Use when scaffolding a new integration, fixing
  hassfest/HACS validation, migrating off a deprecated HA API, debugging the
  pytest-homeassistant-custom-component resolver, wiring CI/branch
  protection/release-please, getting a release PR's checks to run, shipping
  brand images, submitting to the Marketplace (hacs/default), or
  reimplementing a device cloud protocol in Python. Sibling of
  node-red-contrib-dev (Node-RED packages).
---

# Home Assistant custom integration playbook

Hard-won learnings from `homeassistant-nefit-easy` (a native Python rewrite
of the Node-RED Nefit/Bosch Easy integration) and `homeassistant-justnimbus`.
This file is the same in both repos: when you learn something, update it in
both.

## The #1 trap: pin pytest-homeassistant-custom-component

`pytest-homeassistant-custom-component` (phacc) transitively pins an **exact**
Home Assistant version (and therefore an exact `cryptography`, `aiohttp`,
`pytest`, …). If it is **unpinned** in `requirements_test.txt`, any constraint
conflict makes pip **backtrack into ancient HA** (e.g. `homeassistant==2023.10.5`,
`pytest==7.3.1`) and CI fails bizarrely far from the real cause.

- Pin it exactly to the floor HA (hacs.json `homeassistant`): e.g.
  `pytest-homeassistant-custom-component==0.13.298` = HA 2025.12.0, Python
  3.13. CI's `test (3.13)` leg installs that file; `test (3.14)` floats to the
  latest phacc (= latest HA phacc supports). Bump the pin deliberately, never
  via a floating range.
- Do **not** also constrain `cryptography`/`aiohttp`/`pytest` in
  `requirements_test.txt` — HA pins them; duplicate/over-tight constraints are
  exactly what triggers the backtrack. Dependabot bumping a transitive
  (`cryptography>=48` when HA caps it at 44) is unsatisfiable → close that PR,
  don't merge it. `requirements_test.txt` should list: phacc (pinned), `ruff`,
  and any non-HA dep your code imports (e.g. `slixmpp`, pinned).
- **phacc lags HA releases by weeks.** A brand-new HA (e.g. 2026.12) can't be
  tested through phacc yet (installing `homeassistant==X` over the latest
  phacc breaks its imports). To verify against it anyway: a separate venv,
  `pip install homeassistant==X`, and a plain `python -I probe.py` that imports
  the platform module and exercises the entity (no pytest fixtures). The
  running HA container is another read-only source:
  `docker exec homeassistant cat /usr/src/homeassistant/homeassistant/components/<x>/entity.py`.

## Local CI harness (mirror GitHub exactly)

Ship `scripts/ci` so failures reproduce locally, not push-and-wait:
- Needs Python >= 3.13 for the floor HA. A stale `.venv` on an older Python
  must be deleted first (`rm -rf .venv; PYTHON=python3.13 bash scripts/ci`).
- Fallback for envs without stdlib venv:
  `python3 -m pip install --user --break-system-packages virtualenv` then
  `python3 -m virtualenv .venv` (PEP-668 systems block plain `pip install`).
- Subcommands `lint` / `format` / `test` / `fix` / `all` running the *exact*
  `ci.yml` steps: `ruff check .`, `ruff format --check .`, `pytest`.
- hassfest/HACS locally run the action's Docker images. Use
  **`docker run --pull always`**: CI uses `hassfest@master`, and a months-old
  cached `ghcr.io/home-assistant/hassfest:latest` rejected manifest keys
  (`categories`, `connectivity`) that current hassfest accepts.
- `.gitignore`: the venvs, `test-results.xml`, and `.claude/*` with
  `!.claude/skills/` (skills are shared and versioned; `settings.json` is
  personal).

## Scaffold / validation gotchas

- **hassfest manifest order**: keys must be `domain`, `name`, then strictly
  alphabetical (so `version` goes last). Out-of-order → hassfest fails.
- **HACS action: no `ignore:`.** The Marketplace catalog requires every check
  to pass unignored. Brands pass via the integration's own `brand/` folder
  (see Marketplace below); the old `ignore: brands` is gone. Also set GitHub
  repo **topics** (`gh repo edit --add-topic …`), a description, and enable
  issues, or the HACS repository checks fail.
- **hassfest translation/enum keys must match `[a-z0-9_-]+`** — no spaces.
  An `SensorDeviceClass.ENUM` sensor's `options` double as translation
  `state:` keys, so use snake_case values (`central_heating`, not
  `central heating`); friendly labels live in the `state:` translations.
  Not caught by ruff/pytest — only hassfest.
- CI runner Python has no setuptools for sdist builds: first step
  `python -m pip install --upgrade pip setuptools wheel`.
- ruff for HA code: `ignore = ["RUF012"]` (HA `_attr_*` are conventional
  plain lists); `# noqa: S105` on `CONF_PASSWORD = "password"` (key name, not
  a secret); `# noqa: ASYNC109` on intentional `timeout=` params; tests get
  `per-file-ignores` for `S`/`ANN` (don't leave unused `# noqa: ANN001` →
  RUF100). Pin `asyncio_default_fixture_loop_scope = "function"`.

## Deprecated HA APIs: migrate without raising the floor

HA deprecates entity members with a ~1-year window and logs at startup
`<module>::<Class> provides the deprecated X, this will stop working in Home
Assistant Y, use Z instead`. Raising the floor HA is a breaking (major)
release, so keep the floor and provide **both** APIs:

- Example (HA 2026.12 climate): define `_attr_native_temperature_unit`,
  `native_current_temperature`, `native_target_temperature`, and alias the old
  names in the same class (`current_temperature = native_current_temperature`,
  `_attr_temperature_unit = _attr_native_temperature_unit`) for the floor HA,
  whose `ClimateEntity` has no `native_*`.
- HA's `migrate_deprecated_entity_members` picks the most-derived class that
  provides either name; when that class provides **both**, it is treated as
  migrated and logs nothing. Drop the aliases once the floor reaches the
  version that introduced the native API.
- Read the actual base class of the new HA (container or pip, see phacc
  above) to see exactly which members moved — e.g. 2026.12 did NOT rename
  `min_temp`/`max_temp`/`target_temperature_step`.
- Don't read the deprecated names in tests run against the new HA: reads log
  "Detected code that reads the deprecated …".

## New entities: area-prefixed entity_ids, startup state

- **HA 2026.12 prefixes the device's area to new entity_ids**: a new sensor
  `pump_runtime_measured` on a device in area "Hal" registered as
  `sensor.hal_justnimbus_pump_runtime_measured`. Existing entities keep
  their ids. When a release adds an entity, tell the deploy side the id may
  carry the area prefix (rename it, or update dashboards to match).
- **Derived entities need a defined startup state.** JustNimbus publishes
  `sensor/waterflow/out` only while water flows, so after a restart with the
  pump idle no message arrives: a binary sensor derived from it stays
  `unknown` unless it starts at off (as the flow sensor starts at 0). Ask
  for every derived entity: what is its state if the source topic is silent?
- `entity_registry_enabled_default=False` only affects new installs;
  existing registry entries stay enabled. Say so in the release notes.

## Config/options flow: schema must be frontend-serializable

A `vol.Schema` value that is a **bare callable** (e.g. a `_positive_int`
validator function) validates `user_input` fine in pytest but the HA
frontend renders the form via `voluptuous_serialize.convert(schema,
custom_serializer=cv.custom_serializer)`, which raises
`TypeError: issubclass() arg 1 must be a class` on an arbitrary callable →
the UI shows **"config flow could not be loaded: 500"** while *every*
pytest stays green (the flow-test path validates input, it never
serializes the schema — even a multi-HA-version matrix won't catch it).

- Use serializable types only: builtins (`str`, `int`), `vol.Coerce`,
  `vol.All`/`vol.Range`, or HA **selectors** (`NumberSelector`,
  `SelectSelector`, …). Prefer selectors. `NumberSelector` yields floats —
  `int()` on store if you need ints.
- Always add a test that serializes the live schema exactly like the
  frontend: `voluptuous_serialize.convert(result["data_schema"],
  custom_serializer=cv.custom_serializer)` and assert it doesn't raise.
  This is the only thing that catches it.
- OptionsFlow `config_entry`: capture it via `async_get_options_flow` and
  store under your *own* attr (`self._entry`); the framework-provided
  `self.config_entry` availability at form-build time varies by HA version
  (another silent 500). Reservoir/options config is reached via the
  **Configure** button (options flow), never the add-device dialog —
  put it in `async_step_user` too if it must be set at add time.

## CI / branch protection / release

- `validate.yml`: `home-assistant/actions/hassfest` + `hacs/action` (no
  ignores), on push/PR/weekly schedule + `workflow_dispatch`.
- `ci.yml`: `pull_request: [main]` (+ `workflow_dispatch`), `fail-fast:
  false`, matrix Py 3.13 (floor HA) / 3.14 (latest), ruff+pytest,
  `dorny/test-reporter@v3` with `checks: write`. `floor-semver` fails a PR that
  raises the floor HA without a breaking marker; it uses
  `${{ github.base_ref || 'main' }}` so it also works outside a PR.
- **Branch protection required checks = `hassfest`, `hacs`, `test (3.13)`,
  `test (3.14)`, `floor-semver` — NEVER the `Test Report-*` dorny checks.** A
  Dependabot PR's restricted token can't create the dorny check, so requiring
  it deadlocks every Dependabot PR. `strict: true` (branch must be up to date).
- **Releases: release-please, NOT npm semantic-release** (npm-specific).
  `googleapis/release-please-action@v5`, `release-type: simple`, and
  `extra-files` to bump `custom_components/<domain>/manifest.json` `$.version`
  and `pyproject.toml`. Conventional commits drive it; **squash** PRs
  (merge commits are switched off since 2026-12-25): a merge commit counts as
  a second commit of the PR, so every changelog line came out twice.
- **release-please needs the repo to allow Actions to create PRs.** The
  workflow `permissions: {contents: write, pull-requests: write}` is necessary
  but NOT sufficient: the repo-level setting "Allow GitHub Actions to create
  and approve pull requests" must also be on, or release-please silently never
  opens its release PR. Fix per repo:
  `gh api -X PUT repos/O/R/actions/permissions/workflow
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true`.
- Dependabot: `pip` (daily) + `github-actions` (weekly), plus the auto-merge
  workflow — official `actions/*` any-semver + pip patch/minor; third-party
  actions and pip majors stay manual.

### Release notes are for users

Users read the changelog / GitHub release text in the HACS / Marketplace
update dialog. Every releasing PR gets a `BEGIN_COMMIT_OVERRIDE` block in its
description (PR template): one line per entry, starting with `fix:` / `feat:`
/ `feat!:`, saying what changes for users, ending with "No action needed." or
"Action needed: ...". The block does not prevent duplicate entries: it is
applied to every commit of the PR, merge commit included (nefit 1.2.5). Squash
merging does; check the release text after publishing. Fixing a published release:
`gh release edit <tag> --notes-file f` plus the CHANGELOG.md section, keeping
the `## [x.y.z](compare) (date)` heading. All releases since 2026-12-01 were
rewritten this way (2026-12-22).

### The release PR's checks (no empty commit, no manual approval)

release-please pushes the release PR as `github-actions[bot]`. GitHub does
create that push's `pull_request` runs, but **parks them as
`action_required`** (the bot counts as a first-time contributor;
`actions/permissions/fork-pr-contributor-approval` = `first_time_contributors`).
They never run, so `gh pr checks` says "no checks reported" and the PR stays
BLOCKED.

What does NOT work:
- Dispatching `ci.yml`/`validate.yml` (`gh workflow run --ref <release
  branch>`) from `release.yml`. The check runs land on the right SHA with the
  right names and app (GitHub Actions), yet the PR stays BLOCKED: branch
  protection only counts the PR's own `pull_request` check suites.
- The old workaround — pushing an empty commit to the release branch by hand —
  works, but is manual every release.

What works (in both repos' `release.yml`): `permissions: actions: write`, and
a last step that finds the open release PR's head SHA
(`gh pr list --head release-please--branches--main--components--<repo>`) and
calls `gh api -X POST repos/O/R/actions/runs/<id>/approve` for every
`pull_request` run on it with `conclusion == "action_required"`, polling
~2 min (12 × 10 s) because the runs appear late. `GITHUB_TOKEN` is allowed to
approve. Manual fallback: the same `approve` call.

- **Release PR BEHIND main**: when only non-release commits (`ci:`, `docs:`)
  land, release-please does not rebase its branch, and with `strict: true` the
  PR is BEHIND and unmergeable. Update it with
  `gh api -X PUT repos/O/R/pulls/<n>/update-branch` — `gh pr update-branch`
  does not exist in the installed gh (it prints help and looks like success).
  That push is by the user, so its runs are not parked. Never `--admin`.
- Merging a release PR (only after the user approved the release): update it
  if BEHIND, then `gh pr merge <n> --auto --squash --delete-branch` — GitHub
  merges it the moment it is green. Afterwards only confirm
  `gh release view <repo>-v<version>`.

### Waiting on CI: don't block

1. **Default: no wait.** Let GitHub do it: every PR gets
   `gh pr merge --auto --squash --delete-branch`, and so does an approved
   release PR (see above).
2. **When the result is needed** for the next step (e.g. links to passing
   runs for a hacs/default PR): wait in the background
   (`run_in_background`) and keep talking; use commands that end exactly when
   done: `gh run watch <id> --exit-status`, `gh pr checks <n> --watch`.
3. **To follow progress**, stream state changes (Monitor) instead of one silent
   result at the end.

No foreground sleep loops. After every mutating call, read back its effect
(new head SHA, PR state, run status) before relying on it — gh printing help
text means the subcommand doesn't exist (`gh pr update-branch` looked like
success and a wait loop then hung forever).

### Release ZIP asset (install counts)

Marketplace/HACS downloads of the tagged source aren't counted by GitHub;
release asset downloads are (`gh api repos/O/R/releases -q
'.[0].assets[]|{name,download_count}'`). HA analytics doesn't list custom
integrations. So both repos ship `<domain>.zip`:

- `hacs.json`: `"zip_release": true, "filename": "<domain>.zip"`. HA 2026.12
  Marketplace (`components/marketplace/repositories/base.py`) then downloads
  that asset and extracts it **straight into** `custom_components/<domain>/`:
  files at the zip root, no `custom_components/<domain>/` prefix. It reads
  `hacs.json` **at the tag being installed**, so older releases without
  `zip_release` still install from source: no backfill needed.
- `scripts/build_release_zip.py <tag> <out.zip>` builds it (no caches) and
  refuses a manifest version that doesn't match the tag. Runs locally too
  (no `zip` binary needed).
- Race: the Marketplace must never see a release without its zip.
  `release-please-config.json` has `"draft": true` + `"force-tag-creation":
  true` (drafts get no tag otherwise, which breaks release-please). In
  `release.yml`, when `steps.release.outputs.release_created`: checkout the
  tag, build, `gh release upload`, then `gh release edit --draft=false
  --latest`. The Marketplace ignores drafts.

### Bootstrapping a new integration repo

Order matters (homeassistant-color-orchestrator, 2026-12-06):
1. Build and run `scripts/ci` locally; `git init -b main`, one commit.
2. `gh repo create O/R --public` **empty** (no `--push`), then before the
   first push: `allow_auto_merge`, Actions workflow permissions
   (`can_approve_pull_request_reviews=true`, or release-please can't open its
   PR), topics, Dependabot alerts/fixes, secret scanning + push protection.
3. Push `main`, then branch protection: same required checks (`hassfest`,
   `hacs`, `test (3.13)`, `test (3.14)`, `floor-semver`), `strict: true`.
4. release-please opens the release PR; `release.yml` approves its parked
   checks; `gh pr merge --auto`.
- **The first release is 1.0.0**, whatever `.release-please-manifest.json`
  says (0.0.0 was ignored: with no release tag release-please uses its
  default initial version). For a 0.x start set `"initial-version": "0.1.0"`
  in `release-please-config.json` before the first push.
- The HACS check can't run locally before the repo exists on GitHub.
- Reference vectors from the old implementation make good parity tests
  (color-orchestrator: npm color-temperature RGB and SunCalc Kelvin).

## Marketplace (HACS) listing

Since HA 2026.11 HACS ships inside HA as the **Marketplace** (Settings →
Marketplace); same catalog, same `hacs.json`, and getting listed still goes
through a PR to `hacs/default`. HA Core accepts no new integrations since
2026-12-01, so the Marketplace is the route for new ones. Docs:
contributors.home-assistant.io/marketplace/ (catalog + integrations guides).

- **Brand images** live in the integration:
  `custom_components/<domain>/brand/` — `icon.png` 256×256, `icon@2x.png`
  512×512 (square), optional `logo.png`/`logo@2x.png` (shortest side
  128/256), `dark_icon*`/`dark_logo*` for dark themes. PNG, transparent,
  trimmed. Served locally by HA 2026.3+ (beats the brands CDN) and picked up by
  the Marketplace from the **latest release** — so release after adding them.
  No Home Assistant branding. A manufacturer mark is OK when the user decides
  so; say in the README that the integration is unofficial and the mark is
  theirs and not under the code license. nefit-easy builds its PNGs from SVG
  with `assets/build_brands.py` (rsvg-convert + Pillow).
- **Manifest `categories`** (1–3, dot-notation subcategories, e.g.
  `climate.thermostats_heating`, `water`) and **`connectivity`** (protocol,
  e.g. `cloud`, `mqtt`; never Wi-Fi/Thread) feed the Marketplace filters.
  Unknown values fail the HACS action. Copy the closest core integration
  (`grep -h -A2 '"categories"' /usr/src/homeassistant/homeassistant/components/*/manifest.json`
  in the HA container).
- **Submitting**: fork `hacs/default` (personal account, not an org), one
  branch from `master` and **one PR per repo**, adding `"Owner/repo"` to the
  `integration` JSON list sorted **case-insensitively** (keep the 2-space
  format; the diff must be one line). Title `Adds new integration
  [Owner/repo]`. Fill the PR template completely: checklist + links to the
  current release and to passing `hacs` and `hassfest` jobs **on main**
  (without `ignore`). hacs-bot then labels it "New default repository" and
  comments; the label gates the remaining checks.
- After submitting: don't comment, don't open a new PR, don't merge master in
  unless asked. Review takes months, oldest first. If hacs-bot never labels a
  PR (it skipped the second of two PRs opened seconds apart), wait first; a
  single close + reopen is the gentle retry.

## Protocol reimplementation (when porting a device cloud client)

- Put the protocol in `custom_components/<domain>/api/` behind a thin client
  class; keep crypto in its own module.
- **Pin crypto correctness with known-answer tests** computed independently
  from the reference algorithm BEFORE any live attempt (e.g. Nefit AES-256-ECB
  key = `MD5(accessKey‖MAGIC)‖MD5(MAGIC‖password)`; KAT in `tests/test_crypto.py`).
- HA integration shape: `DataUpdateCoordinator` (respect device rate limits;
  hard floor on scan interval), config + options + reauth flow, base
  `CoordinatorEntity`, platform files. Map auth failure →
  `ConfigEntryAuthFailed`, transient → `UpdateFailed`.

## Conventions (shared with node-red-contrib-dev)

- Branch from `origin/main`; check the previous PR isn't merged before pushing
  more to its branch. PRs via `gh pr create --base main`, then
  `gh pr merge --auto --squash --delete-branch`.
- Consumer-facing metadata changes are `fix:`/`feat:` (release), not `chore:`.
- Co-Authored-By trailer on commits; Claude Code attribution on PRs.
- Pushes, PRs, releases and hacs/default submissions are public: they need
  the user's go-ahead.
