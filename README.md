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

## Setup

Extract the project folder. You need Python 3.10 or newer and an internet
connection for the initial setup. The launcher installs the dependencies on
first launch, which can take several minutes.

To use Gemini for grocery and meal suggestions, paste your API key after
`GEMINI_API_KEY=` in `Application/.env.example` before first launch. Enter the
key without quotes. The launcher uses this template to create
`Application/.env/variables.env`. If that file already exists, update the key
there. The rest of the app works without a Gemini key.

### Windows

Use a 64-bit Windows PC. When installing Python, enable **Add Python to PATH**
or install the Python launcher.

1. Double-click **Start NutriSpoke.bat** in the top folder of the project.
2. Leave the window open while it installs packages and builds the site.
   If Node.js is missing, the launcher downloads a portable Node.js copy into
   `Application/.tools` and verifies its checksum.
3. Open **http://localhost:3000**. If the launcher shows a different port,
   use that port with `localhost`.
4. Press **Ctrl+C** in that window when you are finished.

### Mac

1. Open Terminal.
2. Move into the extracted project folder. Example:

   ```bash
   cd ~/Downloads/CP317-Software_Project
   ```

3. Run:

   ```bash
   bash "Start NutriSpoke.sh"
   ```

4. The launcher opens the app in your browser. You can also open
   **http://localhost:3000**, using the port shown after **Working link:**
   if it differs.
5. Leave Terminal open while using the app. Press **Ctrl+C** to stop.

The Mac script creates `Application/.venv`, installs the pinned requirements,
and downloads portable Node.js only when Node.js is not already installed.

### If it does not start

Read the message left in the launcher window. A copy of the server log is
saved at `Application/reflex.log`. After installing Python, close the launcher
and start it again. Saved data stays in `Application/User Data` between runs.

**Intermittent startup responsiveness:** During some launches, the interface
becomes unresponsive. Restarting the application server has consistently restored
normal operation in our observations. The issue has not been reliably reproduced,
and its cause remains unconfirmed.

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

Nutrition totals use the full recipes marked as made and the estimated nutrient
values from Gemini.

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
| Startup | Windows batch launcher and Mac Terminal script for setup and launch |
| Testing | Python unittest suites and JavaScript tests for interface behavior |

Each installation has one profile, inventory, and history.

## Data Security

NutriSpoke stores your profile, preferences, inventory, and history locally.
Settings lets you reset your data or enable optional password-based encryption.
The app uses Argon2id to derive a key and AES-256-GCM to encrypt saved records.

Use **Lock app** to return to the unlock screen while the server is running.
After a restart, enter your password to reopen the encrypted records. If you
forget the password, **Erase data and start over** resets the saved records.

When you request grocery or meal suggestions, NutriSpoke sends relevant planning
details such as nutrition targets, dietary restrictions, and inventory to Google
Gemini.

See the [internal encryption documentation](Application/README.md#data-encryption-implementation)
for implementation and verification details.

## Sample Data Generation

The sample data generator creates a completed demonstration profile, 30 days of
meals, five dated weight and target snapshots, and four grocery purchases. Dates
are relative to the day the script runs. Local data is excluded from Git, so on a
fresh checkout run the generator after the launcher has installed dependencies.
Stop the application first, then run the appropriate command from the project
folder:

```powershell
Application/.venv/Scripts/python.exe Application/scripts/seed_demo_data.py
```

```bash
Application/.venv/bin/python Application/scripts/seed_demo_data.py
```

Run the generator on a fresh installation, or use `--reset` to replace all
saved NutriSpoke data with a fresh, unencrypted demo dataset. Restart the app
to view the sample records.

## Repository Contents and Structure

- [Application](Application/): Website source code, assets, configuration, and tests.
- [Deliverables](Deliverables/): Course project reports, backlogs, testing records,
  and demonstration materials.
- [Start NutriSpoke.bat](Start%20NutriSpoke.bat): Windows startup launcher. Double-click this file.
- [Start NutriSpoke.sh](Start%20NutriSpoke.sh): Mac startup script. Run it from Terminal.

For application structure, implementation details, and testing instructions,
see the [internal application README](Application/README.md).

### Directory tree

```text
CP317-Software_Project/
|-- README.md                  # Project overview and evaluator instructions
|-- LICENSE                    # MIT license
|-- Start NutriSpoke.bat        # Windows startup launcher (double-click)
|-- Start NutriSpoke.sh         # Mac startup script (run from Terminal)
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
|   |-- scripts/               # Launcher, sample data, and performance benchmarks
|   |-- tests/
|   |   |-- test_sprint_1.py   # Sprint 1 tests
|   |   |-- test_sprint_2.py   # Sprint 2 tests
|   |   |-- test_sprint_3.py   # Sprint 3 tests
|   |   `-- Final Submission Tests/  # Tracking, security, performance, and UI tests
|   |-- reflex.lock/           # Frontend dependency manifest and lockfile
|   `-- User Data/             # Local runtime data created during use (ignored)
`-- Deliverables/
    |-- Milestone 1/           # Initial project deliverables
    |-- Milestone 2/           # Second milestone deliverables
    |-- Sprint 1/              # Sprint planning, implementation, and testing
    |-- Sprint 3/              # Integration, testing, and demonstration materials
    `-- Final Submission/      # Final design document and diagrams
```

Generated caches, downloaded tools, and local environment folders are omitted.

## Boring Disclaimer

These are simple estimates based on fixed equations, average defaults, and user-selected settings. They do not account for individual medical conditions, pregnancy, body composition, or other factors that can affect nutrition needs. The project does not currently calculate micronutrient recommendations.

## License

NutriSpoke is licensed under the [MIT License](LICENSE).

