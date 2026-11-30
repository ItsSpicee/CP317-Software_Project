# NutriSpoke

## Quick start for evaluators (Windows)

Prerequisites: Python 3.10 or newer (enable **Add Python to PATH** or install the
Python launcher), Node.js LTS available on PATH, and an internet connection for
package downloads and AI requests. Extract the entire submission ZIP before running.

1. Double-click **Start NutriSpoke.bat** in the repository's top-level folder.
2. Wait for setup and the frontend build to finish. The first launch can take
   several minutes. The launcher creates `Application/.venv` and installs the
   pinned Python requirements automatically; later launches reuse that environment.
3. Open the localhost URL printed in the window. Keep the window open while using
   NutriSpoke. Press **Ctrl+C** to stop the server when finished.

No manual venv activation or separate package-install commands are needed.
The launcher uses a process-local PowerShell execution-policy override; it does
not change the machine's execution-policy settings. Administrator access is not required.

AI grocery and meal generation also require configuration: before the first
launch, open `Application/.env.example` in a text editor and paste the supplied
API key after `GEMINI_API_KEY=`. The Gemini model is already selected. The launcher
automatically copies this template to `Application/.env/variables.env` when that
file is missing. Existing `variables.env` settings are preserved; after the first
launch, make any key changes directly in that file. The interface and manual
features can be explored without these settings, but AI generation cannot work.
Do not include a real API key in the source submission.

If startup fails, read the error retained in the launcher window. Server startup
output is saved to `Application/reflex.log`. After installing Python or Node,
close the launcher and open it again. Local data persists between runs in
`Application/User Data`; this is a single-user prototype.

## Code structure

Run app and test commands from this directory (the one containing `rxconfig.py`).
The nested `nutrispoke/` folder is the Python package named by that config.

```text
Application/
├── rxconfig.py             # Reflex configuration
├── requirements.txt
├── assets/                 # CSS, scripts, and images
├── User Data/              # Runtime JSON; not application source
├── tests/                  # Sprint suites, tracking, and structure tests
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

Run the complete isolated suite with
`python -m unittest discover -s tests -p "test_*.py"`.
Run `reflex compile --dry` to check every registered page compiles.
The tests use temporary storage and mocked Gemini clients; no API key is needed.

## Performance checks

Run `python scripts/benchmark_performance.py` for repeatable synthetic benchmarks,
or append `--profile` for a cold report's Python profile. The script uses temporary
data only: 730 meal days, 1,460 profile snapshots, and 365 grocery purchases. It
makes no Gemini calls. Run
`node --test tests/test_scroll_charts.cjs tests/test_target_reveal.cjs` for animation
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

Settings provides a confirmed developer reset that deletes all JSON under
`User Data`, including dated history, identity, and all session folders. Reset
returns to the intro page and waits for active generation in that browser session
to finish. Ordinary setup and new browser sessions do not delete saved data.

Run `python -m unittest discover -s tests -p test_tracking.py` for isolated reports,
history, and persistence tests. Run `reflex compile --dry` from this directory to
check all pages compile.

## Manual inventory

The Inventory sidebar page (`/inventory`) manages stock independently of grocery
and meal generation. All sessions share one central `User Data/inventory.json`
file, with lists keyed by the persistent local data identity:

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

Run `python -m unittest discover -s tests -p test_sprint_1.py` for Sprint 1
onboarding, preferences, targets, and route tests. Run
`python -m unittest discover -s tests -p test_sprint_2.py` for the combined Sprint 2
grocery and meal planner tests, including inventory and reversible meal recording.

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

## Important context

These are simple estimates based on fixed equations, average defaults, and user-selected settings. They do not account for individual medical conditions, pregnancy, body composition, or other factors that can affect nutrition needs. The project does not currently calculate micronutrient recommendations.
