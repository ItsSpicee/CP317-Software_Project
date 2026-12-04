# NutriSpoke — Internal Application Documentation

For the project introduction, contributors, and evaluator startup instructions,
see the [repository README](../README.md).

## Code structure

Run app and test commands from this directory (the one containing `rxconfig.py`).
The nested `nutrispoke/` folder is the Python package named by that config.

```text
Application/
├── rxconfig.py             # Reflex configuration
├── requirements.txt
├── assets/                 # CSS, scripts, and images
├── User Data/              # Runtime JSON; not application source
├── scripts/                # Launcher, demonstration data, and benchmarks
├── tests/
│   ├── test_sprint_1.py    # Sprint 1 tests
│   ├── test_sprint_2.py    # Sprint 2 tests
│   ├── test_sprint_3.py    # Sprint 3 tests
│   └── Final Submission Tests/  # Tracking, security, performance, and UI tests
└── nutrispoke/
    ├── nutrispoke.py      # App creation and route registration
    ├── paths.py            # Stable data and environment-file locations
    ├── pages/              # Screen layouts, one module per screen
    ├── states/             # Reflex state, validation, and event handlers
    ├── components/         # Shared layout, forms, nutrition charts, tables
    └── backend/            # Calculations, AI planners, storage, and reports
```

For example, `pages/groceries.py` renders the grocery screen and binds controls
to `states/groceries.py`. That state calls `backend/grocery_planner.py` to generate
and save plans. Backend modules do not import Reflex, pages, state, or components,
so other Python code can use them independently. State modules do not import pages
or UI components. Shared form controls, the application shell, and nutrition rings
live in `components/`; components used by just one screen stay with that page.

To add a screen, create its page under `pages/`, add a state under `states/` when
needed, and import/register the page and load handlers in `nutrispoke.py`.
Keep reusable business logic and JSON access in `backend/`. Package `__init__.py`
files intentionally avoid importing all submodules, keeping dependencies explicit.
`paths.py` anchors storage to the project directory, so package depth does not
change the location of existing data or `.env/variables.env`.

## Running tests

Run the Python suite from `Application`. Discovery includes the three sprint
suites and the Python tests in `Final Submission Tests/`.

```powershell
python -m unittest discover -s tests -p 'test_*.py'
```

To run an individual sprint suite or the final submission Python tests:

Sprint 1 covers onboarding, preferences, targets, and routes. Sprint 2 covers
grocery and meal planning, inventory, and reversible meal recording. Sprint 3
covers preferences, meals, the overview, inventory, and groceries.

```powershell
python -m unittest discover -s tests -p 'test_sprint_1.py'
python -m unittest discover -s tests -p 'test_sprint_2.py'
python -m unittest discover -s tests -p 'test_sprint_3.py'
python -m unittest discover -s 'tests/Final Submission Tests' -p 'test_*.py'
```

Run the JavaScript tests with Node.js:

```powershell
node --test 'tests/Final Submission Tests/test_navigation_loading.cjs' 'tests/Final Submission Tests/test_scroll_charts.cjs' 'tests/Final Submission Tests/test_security_stream.cjs' 'tests/Final Submission Tests/test_target_reveal.cjs'
```

## Sample tracking history

Run `python scripts/seed_demo_data.py` from `Application` after stopping the
app to populate an empty installation with demonstration data. The script
creates a completed sample profile, 30 days of meals, five dated weight and
target snapshots, and four grocery purchases. Dates are relative to the day it
runs. It uses the application's storage layer, and the resulting records are
local data excluded from Git.

The script refuses to overwrite existing data. To replace all saved data with
an unencrypted demonstration dataset, run
`python scripts/seed_demo_data.py --reset`. This erases the existing dataset,
including any encrypted vault. Restart the app to view the sample records.

## Performance checks

Run `python scripts/benchmark_performance.py` for repeatable synthetic benchmarks,
or append `--profile` for a cold report's Python profile. The script uses temporary
data only: 730 meal days, 1,460 profile snapshots, and 365 grocery purchases. It
makes no Gemini calls. Run
`node --test "tests/Final Submission Tests/test_scroll_charts.cjs" "tests/Final Submission Tests/test_target_reveal.cjs"` for animation
observer and target count-up tests alongside the Python suite.

Local Windows results from November 29, 2026, using five repetitions per operation:

| Repeated operation | Before, median | After, median | JSON reads before → after |
| --- | ---: | ---: | ---: |
| 90-day report | 338 ms | 24 ms | 456 → 0 |
| Progress page load | 363 ms | 32 ms | 458 → 1 |
| Six nutrient/weight switches | 2,536 ms | 219 ms | 2,747 → 6 |
| Meal suggestion load | 186 ms | 13 ms | 731 → 1 |
| Grocery purchase lookup | 73 ms | 17 ms | 366 → 0 |

These are warm, in-process measurements, excluding imports, fixture creation,
network transport, and browser rendering. "JSON reads" counts text-file reads;
metadata checks still occur. Timings vary with filesystem and machine load. The
script also prints the first call separately: cold reports still parse the selected
records, and the first ID-index lookup must scan existing history. In the final run
with newly created files, those first calls took about 1.2 seconds for a report,
4.8 seconds for meal indexing, and 2.4 seconds for purchase indexing. Subsequent
calls use the warm paths above. History-heavy page loaders run file/index work in
worker threads to avoid blocking the backend event loop during these cold reads.

Reports are cached by saved-file metadata and date, with at most six process-level
reports and three time spans per Progress state. Edits, replacements, deletions,
new purchases, session changes, and midnight invalidate the relevant results.
Cached reports are copied before returning them, preventing accidental mutation.
History ID indexes are bounded and reparse only new or changed files. Daily target
lookups use binary search over sorted snapshots. App-dated purchase filenames let
reports skip older records; legacy filenames still use the date inside the JSON.

Progress switches update the chart in one event without reloading unchanged
reports or resending unchanged purchase rows. Grocery working lists stay on the
server: for 100 synthetic items, state JSON dropped from an equivalent original
59,816 bytes to 30,415 bytes. Daily and overview rings share a state mixin rather
than a parent/child state that loads unrelated daily-detail data with overview.

The ring-animation observer scans the document once, then inspects only changed
subtrees. It shares one visibility observer, releases removed charts, and avoids
synchronous layout reads. Tests cover 100 unrelated DOM updates with no additional
document scans. This does not measure browser FPS: animation frame times, actual
mobile devices, network latency, and frontend bundle loading still need profiling
when adding visual effects. Gemini generation remains dependent on external model
latency and already runs as background work. Very large histories will eventually
benefit from indexed database storage and paginated lists instead of JSON scans.

## Prototype navigation

Opening `/` shows the intro page for a new installation. Get Started begins
`/onboarding` (profile), `/personalize` (preferences), `/setup-targets`, then
`/overview`. Optional inputs can remain blank. Setup completion and a local data
identity are saved in `User Data/local_user.json`. Completed installations reopen
at Overview across browser sessions and app restarts. This remains a single-user
local prototype: browsers using the same installation share the profile, inventory,
meal records, and purchase history. Existing session folders are retained; the first
browser to use the updated app supplies the persistent data identity. Other older
session folders are not automatically merged.

The main menu has Overview, Profile, Preferences, Targets, Daily Tracking,
Progress, Inventory, Grocery, Meals, and Settings. Overview shows current targets
and nutrition from full recipes marked as made today. Daily Tracking extends
those rings with a date picker, nutrient comparisons, and a meal breakdown.
Progress offers 7, 30, and 90-day charts for calories, protein, carbs, fat, fiber,
and weight. Nutrition bars use full recipes made, not portions eaten; values are
AI estimates. Unrecorded days are gaps, and averages use recorded days only.
Grocery history reports purchase dates, items, and weights. Prices are not saved,
so monetary spending cannot be reported.

Every successful profile or preferences save records a timestamped snapshot of
the profile, preferences, and calculated unrounded targets in
`User Data/profile_history.json`. The latest target on or before each chart date
applies until the next change; multiple changes within a day use that day's last
snapshot. Dates before the first snapshot have no historical target. An existing
installation gets its first baseline on opening the updated app, without inventing
past targets or weight measurements. Weight points come only from explicit Profile
saves with a supplied weight, in kg; the last measurement each day is shown.
Preference edits and default calculation weights do not create measurements.
Repeated identical saves on the same day are deduplicated.

`/profile` and `/preferences` reuse setup forms with saved values, Save changes,
and Cancel. Saving recalculates targets and invalidates generated plans while
preserving dated history. Feature URLs redirect to unfinished setup as needed.

Settings provides a confirmed reset that deletes saved records and encryption
settings under `User Data`, including dated history and identity. Reset
returns to the intro page and waits for active generation in that browser session
to finish. Ordinary setup and new browser sessions do not delete saved data.

Run `python -m unittest discover -s 'tests/Final Submission Tests' -p test_tracking.py` for isolated reports,
history, and persistence tests. Run `reflex compile --dry` from this directory to
check all pages compile.

## Manual inventory

The Inventory sidebar page (`/inventory`) manages stock independently of grocery
and meal generation. All sessions share one logical `User Data/inventory.json`
record, with lists keyed by the persistent local data identity. It is a physical
JSON file in legacy plaintext mode and a vault record after encryption is enabled:

```json
{"sessions": {"browser-token": [{"name": "Rice", "quantity_g": 500, "grocery_type": "dry_goods"}]}}
```

The Reflex-independent backend is `nutrispoke/backend/inventory.py`:

```python
from nutrispoke.backend.inventory import add, remove, modify, get_inventory
from nutrispoke.backend.user_history import data_session

token = data_session()

add("Rice", 500, "dry_goods", session_id=token)
modify("Rice", -100, session_id=token)
remove("Rice", 50, session_id=token)
items = get_inventory(session_id=token)
```

All amounts are grams. Categories are `meat`, `dairy`, `produce`, and `dry_goods`.
Adding requires at least 1 g; repeated names merge case-insensitively, provided
the category matches. `modify` accepts a signed change and rejects results below
1 g. `remove` accepts a positive amount, deleting an item when its full weight is
removed. Over-removal and partial removals leaving less than 1 g are rejected.
Every successful operation returns the updated session item list and saves it
atomically. Invalid input and unreadable saved data leave the file unchanged.
A process lock prevents overlapping updates within this single-process prototype;
this is not a multi-worker storage system.

Profile/preference edits and grocery or meal generation do not change manual
inventory. Recording a grocery purchase adds stock; marking a meal as made
deducts its ingredients. The explicit developer reset clears inventory with the
rest of the prototype data. Grocery and meal tests exercise these integrations.

NutriSpoke estimates a daily calorie target and displays protein, carbohydrate, fat, and fiber targets. The estimates use the profile and personalization choices saved in `User Data/user_data.json` and `User Data/user_personalization_data.json`.

The reusable backend is `nutrispoke/backend/get_targets.py`, independent of Reflex:

```python
from nutrispoke.backend.get_targets import get_targets

targets = get_targets()  # Load the two saved user-data files.
# Or calculate from dictionaries already loaded by another backend:
targets = get_targets(user_data=profile, personalization=preferences)
```

The result contains unrounded daily `calories`, `protein`, `carbs`, `fat`, and `fiber`, plus `has_manual_target` and `goal_description`. Calories are in kcal; macros and fiber are in grams. The targets page handles display formatting. The preferences page restores saved allergy and diet selections when revisited.

The groceries page at `/groceries` calls `generate_weekly_plan`, `revise_weekly_plan`, and `record_purchase`. It loads any saved `weekly_suggestion.json` on open, shows weekly totals and items, accepts revision feedback, and can save the current suggestion as inventory.

## Basic grocery planner

`nutrispoke/backend/grocery_planner.py` uses Google's `google-genai` SDK (`from google import genai`). Install the dependencies from `requirements.txt`, then add your API key and model name to `.env/variables.env`:

```dotenv
GEMINI_API_KEY=your-api-key
GEMINI_MODEL=gemini-3.6-flash
```

The `.env/` folder is ignored by Git. `.env.example` documents the settings for other checkouts. The planner loads `.env/variables.env` automatically on each AI request using `python-dotenv`. Existing process environment variables take precedence. Both settings must be nonempty.

```python
from nutrispoke.backend.grocery_planner import (
    generate_weekly_plan,
    revise_weekly_plan,
    record_purchase,
)
from nutrispoke.backend.user_history import data_session

token = data_session()
suggestion = generate_weekly_plan(session_id=token)
suggestion = revise_weekly_plan("I don't like bananas. Replace them.", session_id=token)
inventory = record_purchase(suggestion, session_id=token)
```

Generation reads the profile, preferences, and current inventory, then sends weekly
nutrition targets and dietary restrictions to Gemini. A plan accounts for inventory
already available and lists what still needs to be bought. Suggestions are saved
under `User Data/sessions/<data-id>/weekly_suggestion.json`. Revision replaces that
suggestion on success. `record_purchase` adds its items to inventory, saves a dated
record in that data folder's `purchases/` directory, and returns the updated stock.
A saved plan can be purchased only once.

Saved suggestions include a plan ID, purchase items, inventory used, combined
weekly nutrition totals, separate purchase and inventory totals, an inventory
snapshot, and notes. Each purchase item has a name, grocery category, quantity in
grams, preparation, and estimated nutrition for that whole quantity. Categories
are `meat`, `dairy`, `produce`, and `dry_goods`; totals are summed in Python. API
keys and model names are read from configuration rather than function arguments.

This basic version checks JSON structure and numeric values; nutrition accuracy and dietary suitability depend on the AI response. It does not independently verify allergens, diet compatibility, or target adherence. Invalid responses and API failures leave the previous suggestion in place. Missing or malformed saved input raises an error rather than silently discarding restrictions.

## Assumptions used for targets

### Calorie estimate

- The app estimates basal metabolic rate with the Mifflin–St Jeor equation:
  - Male adjustment: `+5`
  - Female adjustment: `-161`
  - Other, missing, or unrecognized sex: `-78`
- Estimated maintenance calories equal basal metabolic rate multiplied by an activity factor:

  | Activity level | Factor |
  | --- | ---: |
  | None | 1.20 |
  | Low | 1.375 |
  | Medium | 1.55 |
  | High | 1.725 |
  | Extreme | 1.90 |

- The activity selector defaults to **Low**. If an activity value is missing or unrecognized in saved data, the calculation also uses Low.
- Missing or out-of-range weight and height use hard-coded average adult values. Male defaults are 199 lb and 68.9 in; female defaults are 171.8 lb and 63.5 in. If sex is missing or unrecognized, the app uses the mean of those values: about 84.1 kg and 168.1 cm.
- Missing or invalid age defaults to 40 years.
- Profile measurements are stored in metric units. Height is accepted from 90 to 250 cm, weight from 30 to 300 kg, and age from 13 to 120 years. Values outside those bounds are ignored by the calculation and replaced with defaults.
- If the profile cannot be read as a JSON object, the app uses the defaults above.

### Manual calorie target

- A user-entered calorie target from 0 through 10,000 is accepted, inclusive.
- A valid manual target replaces the estimated calorie target. It also takes precedence over the Weight Gain and Weight Loss calorie adjustments.
- A blank, invalid, or out-of-range manual target is ignored and the app uses the estimated target instead.
- When a manual target is used with Main Gain, the calories stay as entered while the modest protein-share adjustment still applies.

### Macro targets

Baseline macro grams are calculated from the calorie target:

- Protein aims for 1.0 g per kg of body weight, capped so protein supplies no more than 25% of target calories.
- Fat supplies 30% of target calories.
- Carbohydrates use the calories remaining after protein and fat.
- Calories per gram are treated as 4 for protein, 4 for carbohydrates, and 9 for fat. The targets are rounded to whole grams for display.

If a priority macro is selected, the app shifts up to 10% of total calories toward that macro, taking the energy proportionally from the other two macros. Maximum energy shares are 40% for protein, 60% for carbohydrates, and 35% for fat. The shift may be smaller if a cap is reached or there is not enough energy in the other macros. A blank or unrecognized priority leaves the baseline distribution unchanged.

### Current goals

- **Weight Gain:** adds 200 calories to estimated maintenance. Macro gram amounts are scaled proportionally from the maintenance distribution, preserving its macro proportions.
- **Weight Loss:** subtracts 200 calories from estimated maintenance, with a floor of zero. Macro gram amounts are scaled proportionally from the maintenance distribution, preserving its macro proportions.
- **Main Gain:** keeps calories at maintenance and shifts up to 5% of total calories toward protein, taken proportionally from carbohydrates and fat. Protein is capped at 40% of calories. The increase can be smaller if that cap is reached.
- A selected priority macro is applied to the maintenance distribution before Weight Gain or Weight Loss scales it. For Main Gain, the additional protein shift is applied after the priority adjustment.
- If a manual calorie target is present, Weight Gain and Weight Loss do not add or subtract 200 calories. Main Gain can still adjust the protein share.
- Micronutrient targets and the previous unsupported goal options are not calculated.

### Fiber target

- Fiber is a user-selected target, not calculated from calories or body measurements.
- The slider accepts 0 to 100 g, defaults to 30 g when no saved value exists, and displays the saved value on the targets page.

## Input limits

The browser fields provide numeric limits, and the server checks submitted values as well:

| Input | Accepted calculation range |
| --- | ---: |
| Height | 90–250 cm after unit conversion |
| Weight | 30–300 kg after unit conversion |
| Age | 13–120 years |
| Manual calories | 0–10,000 kcal/day |
| Fiber | 0–100 g/day |

The height and weight fields accept either metric or imperial units and are converted before the metric limits are applied.

## Data encryption implementation

Optional password-based encryption is implemented in `backend/storage.py`.
`states/security.py` coordinates the UI and enforces access through Reflex
middleware, and `components/security.py` supplies shared forms and the unlock
screen. No password or key is a Reflex state variable.

### User workflow

| Action | Behavior |
| --- | --- |
| Enable in Settings | Enter and confirm a passphrase of at least 5 characters and acknowledge that it cannot be recovered. Existing records are migrated before enablement completes. |
| Use the unlocked app | Existing features use dictionaries normally; every persisted change is encrypted. |
| Lock app | The shared header button waits for active work, clears the live key, and clears personal state across connected and retained browser sessions. |
| Restart the server | Encrypted storage starts locked. The password must be entered before profile restoration or feature events can access data. |
| Disable in Settings | Enter the current password and acknowledge plaintext storage; the complete dataset is atomically saved in plaintext. |
| Reset encryption in Settings | Confirm a password-free destructive reset that erases encrypted data and turns encryption off. |
| Erase from unlock screen | Confirm destructive erasure without the password, then begin onboarding with encryption disabled. |

Closing a browser does not stop the server or clear its key. Lock or stop the
server before leaving an unlocked installation unattended. Locking, unlocking,
and resetting affect the entire local installation, not an individual account.

### Storage boundary and vault layout

The persistence layer exposes `read_json`, `write_json`, `exists`, `delete`,
`glob`, and `signature` for logical record paths. Backend calculations, inventory,
planners, profile loaders, history reports, and history indexes all use this
boundary. Missing records preserve their existing defaults, but a locked or
damaged vault raises `StorageError`/`LockedError` and cannot be mistaken for a
missing profile or an empty installation.

Before first enablement, existing JSON files work unchanged. Enabling collects
all legacy records, including older session folders, into one authenticated
dataset at `User Data/.nutrispoke-vault`. Its encrypted payload contains the
mapping from logical JSON paths to their original values. Logical paths such as
`inventory.json` still identify records to the backend but are no longer physical
plaintext files. This single-vault design gives migration one atomic commit point
instead of switching encryption mode across many separate files.

After disabling encryption, the same vault holds a plaintext record mapping;
the original per-record files are not recreated. It remains readable JSON, works
through the same persistence layer, and can be encrypted again. Reset removes
managed storage and returns to the original per-file plaintext mode.

`User Data/.nutrispoke-storage` is a nonsecret marker that detects a missing active
vault and records an incomplete reset. Both files and managed temporary files
are ignored by Git. An existing damaged vault, unsupported format, missing vault
with a marker, or incomplete reset blocks normal access rather than silently
falling back to plaintext. Reset remains available for recovery.

### Password derivation and authenticated encryption

Argon2id derives a 32-byte key from the password and a randomly generated 16-byte
salt. The fixed parameters are 64 MiB of memory, three iterations, and four lanes.
The public salt and versioned derivation settings are saved in the vault header;
no password, password hash, or encryption key is written to disk. Identical
passwords on different installations produce different keys. The parameters
follow the memory-constrained option in
[RFC 9106](https://www.rfc-editor.org/rfc/rfc9106.html#section-4).

AES-256-GCM, provided by `cryptography`, encrypts the complete record mapping.
Each save generates a fresh random 12-byte nonce and stores the resulting
ciphertext and authentication tag. Format, encryption mode, salt, and derivation
settings are authenticated as associated data. Since logical paths and values
are encrypted together, moving individual records within the payload invalidates
authentication. Authentication failure does not overwrite the previous data.
See the library's
[authenticated encryption reference](https://cryptography.io/en/stable/hazmat/primitives/aead/).

Unlock derives a candidate key and authenticates the complete dataset. Successful
decryption is the password check; an additional password hash is unnecessary.
Repeated failed unlocks incur delays up to 30 seconds. Derivation parameters are
validated before expensive work. Someone who copies the files can still make
offline password guesses, so a strong passphrase matters.

The key and decrypted record map live only in the server-side storage service.
The runtime user-data directory is excluded from development hot reload so vault
and temporary-file writes do not restart the backend and discard the live key.
Password inputs are unbound form fields, are cleared on submit, and are not
placed in application state, browser storage, URLs, or application log messages.
The key is derived once per unlock and reused for file operations. Python cannot
guarantee that discarding references securely zeroes every copy in memory.

### Atomic writes and migration recovery

Saves serialize and encrypt in memory, flush a sibling temporary file, then
atomically replace the vault. A failed replacement preserves the prior committed
dataset. Encryption never creates a plaintext working directory or relies on a
shutdown handler. Existing inventory/purchase and meal/history rollback behavior
is retained; it is not a new multi-file transaction guarantee.

Enablement encrypts and verifies the collected records before committing the
vault. Only after that commit are superseded plaintext JSON and interrupted-save
temporary files removed. If interrupted before commit, legacy data remains
authoritative. If interrupted afterward, the vault is authoritative and the next
successful unlock retries cleanup. Cleanup failure leaves access locked and
reports an error rather than announcing successful protection. Disabling
encryption uses one atomic replacement with a plaintext payload, leaving the
encrypted source intact if that replacement fails.

Reset first writes an incomplete-reset marker, then removes legacy data,
managed temporary files, the vault, and finally the marker. A partial failure
stays blocked after restart; retrying reset can finish it without a password.
Reset does not remove API configuration, downloaded tools, or the application.
Atomic replacement and flushing address process interruptions; backups are still
needed for disk failure, filesystem corruption, or lost files.

### Event gating, background work, and cache clearing

Reflex is configured to use its memory state manager, and security middleware
rejects other state-manager modes. Obsolete files in the known `.states` folders
are removed as part of encryption cleanup. This application is designed for one
local backend process; multiple workers or independent simultaneous server
processes sharing a data folder are not supported.

Middleware runs before hydration and feature events. Locked clients can submit
unlock and explicit reset controls but cannot invoke ordinary feature handlers,
including forged form submissions or automatic setters. Page wrappers also hide
the application until authoritative security status has loaded.

A server-wide coordinator registers full asynchronous event lifetimes and
inventory/planner mutations. Security changes stop new work and wait for active
operations, including AI requests and their state updates, to finish. The worker
helper carries operation context into threads so already-running work can drain.
History/report caches are cleared after security operations, and vault
signatures include a security epoch to invalidate old cached results.

Lock/reset clears public fields and backend working lists in connected client
states as well as state retained for disconnected browsers. Lock reveals the
unlock view without navigation. Other successful changes send the cleared state
and an in-app redirect together, without reloading the browser or remounting its
startup screen. Same-route navigation explicitly refreshes the page's data.
Security operations show one loading screen for at least two seconds, then fade
it out over 300 ms. Middleware replaces stale background deltas instead of
allowing them to repopulate a locked client.

### Protection limits and verification

Encryption protects the saved personal dataset while the app is locked or stopped.
It does not protect an unlocked browser, malware, privileged process-memory access,
browser screenshots, historical plaintext backups, or restoration of an older
valid vault. Deletion does not guarantee forensic erasure of disk blocks or synced
copies. Gemini API credentials remain outside this personal-record encryption
scope, and requested AI planning still sends relevant information to Gemini.

`tests/Final Submission Tests/test_security.py` covers migration and cleanup, encrypted persistence,
restart locking, wrong passwords, tampering, bounded derivation metadata, failed
saves, disable/re-enable, passwordless confirmed reset, partial-reset recovery,
logical history indexing, inventory rollback, operation coordination, client-state
clearing, and the Reflex event boundary. Run from `Application`:

```powershell
python -m unittest discover -s 'tests/Final Submission Tests' -p 'test_security.py'
```

Whole-vault saves serialize and encrypt the complete history. Reads reuse an
in-memory dataset while unlocked, but write cost grows with saved history size.
Measure representative datasets before making latency guarantees or scaling the
prototype to large histories.

A synthetic local benchmark with 1,097 records (730 meal days, 365 purchases,
and 1,460 profile snapshots within a history record) produced a 733 KB JSON
dataset and a 978 KB encrypted vault. Median full-operation times were 367 ms
for unlock, 541 ms for a whole-vault save, and 2.97 ms for a cached profile read.
These measurements include serialization and filesystem work, rather than only
cryptography, and are specific to the development machine. They do not measure
browser responsiveness or guarantee performance on an evaluator's computer.

## Boring Disclaimer

These are simple estimates based on fixed equations, average defaults, and user-selected settings. They do not account for individual medical conditions, pregnancy, body composition, or other factors that can affect nutrition needs. The project does not currently calculate micronutrient recommendations.
