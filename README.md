# NutriSpoke

NutriSpoke is a nutrition planning website that connects personal nutrition
targets, grocery planning, available food inventory, and meal tracking. Users
can set up a profile and dietary preferences, estimate daily calorie and nutrient
targets, manage their inventory, and generate grocery lists and meal suggestions
using Google Gemini. Daily logs and progress charts help users review completed
meals, nutrition intake, weight measurements, and grocery purchases over time.

The software was developed as a group project for **CP317 — Software Engineering**.
The project applies course concepts and scrum process through requirements planning, sprint-based
development, implementation, testing, and integration. NutriSpoke uses Python
and Reflex for the application, with JavaScript and CSS for interface behavior
and styling, and local JSON files for prototype data storage.

## Contributors

- Zulqarnain Ali
- Fatima Afzal
- Dezirae Asante
- Toshani Settivari
- Bassil Obeidi

## Quick start for evaluators (Windows)

Prerequisites: Python 3.10 or newer (enable **Add Python to PATH** or install the
Python launcher), 64-bit Windows (x64 or ARM64), and an internet connection for
package downloads and AI requests. Extract the entire submission ZIP before running.

1. Double-click **Start NutriSpoke.bat** in the repository's top-level folder.
2. Wait for setup and the frontend build to finish. The first launch can take
   several minutes. The launcher creates `Application/.venv` and installs the
   pinned Python requirements automatically; later launches reuse that environment.
   If Node.js is missing from PATH, the launcher downloads an official portable
   Node.js LTS copy (including npm) into `Application/.tools`, verifies its SHA-256
   checksum, and reuses it on later launches. It updates PATH only for the launcher
   and its child processes.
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

If startup fails, read the error retained in the launcher window. Server startup
output is saved to `Application/reflex.log`. After installing Python,
close the launcher and open it again. Local data persists between runs in
`Application/User Data`; this is a single-user prototype.

## Software description

### Purpose

NutriSpoke brings nutrition goals, food availability, and meal planning into one
workflow. A user's profile and preferences establish daily targets, their
inventory records the food they have available, and the planners use that
information to suggest groceries and meals. Recording purchases and completed
meals keeps inventory and tracking connected as the application is used.

### Profile and nutrition targets

The setup flow collects profile information such as age, sex, activity level,
height, and weight, with support for metric and imperial measurements. Users can
also select a calorie goal, an optional manual calorie target, a muscle-gain
preference, a fiber target, and dietary restrictions such as allergies, dietary
patterns, and religious food restrictions.

The application estimates daily maintenance energy using the Mifflin-St Jeor
equation and applies the selected preferences to produce calorie, protein,
carbohydrate, fat, and fiber targets. Optional blank profile fields use defaults.
Profiles and preferences can be edited after setup, and dated target snapshots
preserve the context needed for historical comparisons.

### Inventory and AI planning

- **Inventory management:** Add food, adjust its weight in grams, remove entries,
  and filter stock by meat, dairy, produce, or dry goods.
- **Weekly grocery planning:** Generate a grocery plan using nutrition targets,
  dietary restrictions, and current stock. Revise a plan with written feedback,
  then record a purchase to add the suggested items to inventory.
- **Meal suggestions:** Generate one requested breakfast, lunch, dinner, snack,
  or dessert using available ingredients. Mark a meal as made to deduct its
  ingredients and save it in the meal history. Undoing completion restores the
  quantities consumed.

Grocery and meal suggestions use Google Gemini. The interface displays loading
states, validation errors, and inventory warnings while these requests run.
Changes to profile or preferences invalidate outdated plans while preserving
dated purchase and meal history.

### Daily tracking and progress

The overview summarizes current targets, today's recorded nutrition, inventory,
and completed meals. Daily Tracking provides a date-based meal log and nutrient
comparisons against the targets recorded for that date.

Progress charts cover 7, 30, or 90 days for calories, protein, carbohydrates, fat,
fiber, and weight. Weight observations come from saved profile measurements.
Purchase history shows purchase dates, item counts, and quantities. Unrecorded
nutrition days appear as gaps, and nutrition averages use recorded days only.

Nutrition tracking counts full recipes marked as made, rather than separately
recorded portions eaten. AI-generated nutrient values are estimates and are not
verified against a food database. Purchase records track quantities rather than
prices, so the application does not report monetary spending.

### Course development

NutriSpoke was developed for **CP317 — Software Engineering** using the Scrum
process and sprint-based delivery. The repository brings together requirements
and backlog planning, application implementation, feature testing, integration,
and demonstration materials. Course reports, backlogs, and testing records are
stored in [Deliverables](Deliverables/).

The application separates page layouts, reusable interface components,
state and event handling, and backend calculations and storage. This organization
supports feature development and testing across the group's work. The
[internal application README](Application/README.md) describes these boundaries,
test commands, and performance checks in more detail.

### Technology and local operation

| Area | Technology and role |
| --- | --- |
| Application | Python and Reflex for page construction, state, and events |
| Interface | CSS and JavaScript for styling, charts, and animations |
| AI generation | Google Gemini through the Google Gen AI Python SDK |
| Persistence | Local JSON files for profiles, preferences, inventory, and history |
| Startup | Windows batch and PowerShell scripts for setup and launch |
| Testing | Python unittest suites and JavaScript tests for interface behavior |

NutriSpoke is a single-user local prototype. Browsers using the same installation
share its saved profile, inventory, and history. Local data persists across
restarts, and Settings provides a confirmation step before resetting saved data.
AI generation requires an internet connection and a configured Gemini API key.

## Repository contents

- [Application](Application/): Website source code, assets, configuration, and tests.
- [Deliverables](Deliverables/): Course project reports, backlogs, testing records,
  and demonstration materials.
- [Start NutriSpoke.bat](Start%20NutriSpoke.bat): Windows startup launcher.

For application structure, implementation details, and testing instructions,
see the [internal application README](Application/README.md).

## Repository structure

```text
CP317-Software_Project/
|-- README.md                  # Project overview and evaluator instructions
|-- LICENSE                    # MIT license
|-- Start NutriSpoke.bat        # Windows startup launcher
|-- .gitignore                 # Excludes generated files and local data
|-- Application/
|   |-- README.md              # Internal application documentation
|   |-- requirements.txt       # Pinned Python dependencies
|   |-- rxconfig.py            # Reflex application configuration
|   |-- .env.example           # Template for Gemini configuration
|   |-- assets/                # Stylesheets, JavaScript, and visual assets
|   |-- nutrispoke/
|   |   |-- nutrispoke.py      # Application entry point and routes
|   |   |-- paths.py           # Shared filesystem paths
|   |   |-- backend/           # Nutrition calculations, planners, and storage
|   |   |-- components/        # Reusable interface components
|   |   |-- pages/             # Website page layouts
|   |   `-- states/            # Application state and event handlers
|   |-- scripts/               # PowerShell launcher and performance benchmarks
|   |-- tests/                 # Sprint and feature test suites
|   |-- reflex.lock/           # Frontend dependency manifest and lockfile
|   `-- User Data/             # Local runtime data created during use (ignored)
`-- Deliverables/
    |-- Milestone 1/           # Initial project deliverables
    |-- Milestone 2/           # Second milestone deliverables
    |-- Sprint 1/              # Sprint planning, implementation, and testing
    `-- Sprint 3/              # Integration, testing, and demonstration materials
```

Generated caches, downloaded tools, and local environment folders are omitted.

## License

NutriSpoke is licensed under the [MIT License](LICENSE).
