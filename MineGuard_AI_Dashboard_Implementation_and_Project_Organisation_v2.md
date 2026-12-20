# MineGuard AI --- Dashboard Implementation & Project Organisation Plan

## Purpose

This document is the **implementation and repository-organisation plan**
for the existing MineGuard AI project.

The visual design has already been specified separately in:

**`design.md` --- MineGuard AI Dashboard Design Specification**

The coding agent must read and follow `design.md` for all dashboard
appearance decisions, including layout, colours, typography, cards,
navigation, panels, responsive behaviour and UI states.

This document has a different purpose:

1.  Explain how to implement the dashboard safely.
2.  Protect all existing backend and safety functionality.
3.  Organise the project into a clear, beginner-friendly folder
    structure.
4.  Define a safe, phased workflow and testing requirements.

**Do not duplicate or invent another visual design. `design.md` is the
single source of truth for the dashboard's appearance.**

------------------------------------------------------------------------

# PART A --- PROJECT GOALS AND SAFETY

## 1. Main objectives

Complete the work in two separate tracks.

### Track 1: Dashboard implementation

Implement the UI described in `design.md` using the project's existing
frontend technology and existing backend integration points.

### Track 2: Project organisation

After the dashboard is working and tested, reorganise the repository
incrementally so that folders and files are easy to understand and
maintain.

Do not combine both tracks into one large rewrite.

## 2. Non-negotiable rules

-   Do not rewrite or replace the MineGuard perception pipeline.
-   Do not change YOLO model behaviour, model weights or model
    configuration.
-   Do not change ByteTrack tracking behaviour.
-   Do not change depth estimation or distance calculations.
-   Do not change TTC calculations or the four-tier safety rules.
-   Do not change headlight failsafe behaviour.
-   Do not change incident recording, rolling buffers, snapshots, MP4
    clips or SQLite schemas.
-   Do not change fleet coordination logic or fleet data models.
-   Do not change telemetry keys or existing API response fields.
-   Do not rename existing routes unless a compatibility layer is added
    and tested.
-   Do not remove existing features just because they are not shown in
    the new design.
-   Do not create fake metrics, fake alerts or non-working buttons.
-   Do not move files before checking imports, scripts, model paths,
    configuration paths and tests.
-   Do not delete datasets, labels, model weights, uploaded videos,
    incident files or runtime databases.
-   Do not commit secrets, `.env` files, local virtual environments or
    large runtime data.
-   Do not overwrite the working dashboard without a Git commit or
    backup.
-   Make small changes and test after each phase.

**Reliability and preservation of existing functionality are more
important than visual appearance.**

## 3. Read the design specification first

Before writing dashboard code, open and read `design.md` completely.

Use it as the authority for:

-   Dark charcoal visual theme and lime-green accent.
-   Navigation and page heading.
-   Summary metric cards.
-   Live camera panel.
-   Safety and risk panel.
-   Visibility enhancement panel.
-   Recent incidents.
-   Telemetry and fleet sections.
-   Typography, spacing, borders and corner radius.
-   Responsive layout.
-   Loading, empty, disconnected and error states.
-   Accessibility and interaction states.

Do not make a second design specification. If this implementation
document and `design.md` appear to conflict about appearance, follow
`design.md`.

------------------------------------------------------------------------

# PART B --- UNDERSTAND THE EXISTING PROJECT

## 4. Inspect before modifying

The coding agent must first inspect the actual repository. Do not assume
that filenames or the folder tree provided earlier are still fully
accurate.

Inspect and record:

1.  The current application entry point.
2.  The exact command used to start the application.
3.  The current frontend technology and version.
4.  The current dashboard HTML, CSS, JavaScript or component files.
5.  All backend routes and their methods.
6.  The current live camera/video streaming mechanism.
7.  The upload and video-source selection flow.
8.  How `PerceptionAdapter` connects the dashboard to the perception
    pipeline.
9.  How `BackgroundVideoWorker` operates.
10. How fog simulation and enhancement previews are connected.
11. How detection and tracking results reach the UI.
12. How distance, TTC and risk information reach the UI.
13. How telemetry is read and displayed.
14. How incidents are read from SQLite and how evidence files are
    served.
15. How fleet APIs and the fleet simulator are connected.
16. Existing tests and their current results.
17. All imports and path references that could be affected by file
    moves.

Create:

`reports/maintenance/dashboard_baseline.md`

Include the actual startup command, frontend technology, routes, stream
mechanism, data contracts, current tests and known issues.

Do not claim that a feature or test works unless it has been verified.

## 5. Required inspection report

Before implementation, return a short report containing:

  Item                      Required finding
  ------------------------- --------------------------------------------------
  Frontend technology       Actual framework / HTML / CSS / JS used
  Application entry point   Exact file
  Startup command           Exact command
  Dashboard files           Files controlling current UI
  API routes                Actual route list and methods
  Video stream              Actual stream type and endpoint
  Data integration          How dashboard obtains live values
  Existing tests            Test command and baseline results
  Safe-to-change files      UI files and other verified candidates
  Protected files           Core modules and data that must remain unchanged

Do not start moving folders during this inspection.

------------------------------------------------------------------------

# PART C --- DASHBOARD IMPLEMENTATION

## 6. Dashboard implementation approach

Build the new interface described in `design.md` on top of the existing
application.

The frontend should display data and invoke existing backend
functionality. It must not duplicate core processing or safety
calculations.

Recommended implementation order:

1.  Application shell and navigation.
2.  Page heading and source selector.
3.  Summary metric cards.
4.  Live camera panel.
5.  Safety status panel.
6.  Visibility enhancement controls and previews.
7.  Recent incident list.
8.  Telemetry section.
9.  Fleet section, where supported.
10. Loading, error, disconnected and empty states.
11. Responsive layout and accessibility.
12. Browser and regression testing.

## 7. Backend integration requirements

Use the actual existing endpoints discovered during inspection.

For each endpoint, document:

  Contract item   What to record
  --------------- --------------------------------------
  Route           Exact URL path
  Method          GET, POST, PUT, DELETE or stream
  Input           Exact query, path or JSON fields
  Output          Exact response fields and data types
  Errors          Existing error responses
  Consumer        UI component using the endpoint

Preserve the current contracts.

The new dashboard must continue to support the existing features, where
implemented:

-   Live camera or video stream.
-   Video upload and source selection.
-   Fog simulation.
-   Visibility enhancement previews.
-   Original, CLAHE and DCP modes.
-   YOLO vehicle detection.
-   ByteTrack object tracking.
-   Distance estimation.
-   TTC calculation.
-   Risk alerts.
-   Headlight failsafe state.
-   Incident recording and history.
-   Snapshot and MP4 evidence retrieval.
-   Telemetry.
-   Fleet registry and proximity alerts.
-   Dataset and evaluation tools, if currently exposed in the dashboard.

Do not assume every item has a working UI route. Verify the
implementation first. If a feature is backend-only, do not create a fake
frontend control.

## 8. Data display rules

-   Use real values from the backend.
-   Display `N/A` or `Not available` if a value is missing.
-   Display a clear disconnected state if a camera or service is
    offline.
-   Display timestamps where useful.
-   Clearly distinguish stale telemetry from current telemetry.
-   Do not calculate risk in frontend JavaScript.
-   Do not reinterpret the backend risk category.
-   Do not fabricate vehicle positions, counts, incidents or sensor
    readings.

------------------------------------------------------------------------

# PART D --- SIMPLE PROJECT ORGANISATION

## 9. Recommended target structure

The current repository has several responsibilities in different
locations. The following is a proposed target structure to make the
project easier to understand.

**This is a target plan, not permission to move everything
immediately.** First inspect the actual code and identify the smallest
safe reorganisation.

``` text
MineGuard_project_2/
│
├── README.md
├── design.md                       # Dashboard visual design specification
├── requirements.txt                # Root dependencies, if applicable
├── .gitignore
├── .env.example                    # Variable names only; no secrets
│
├── app/                            # Main application
│   ├── main.py                     # Application entry point
│   │
│   ├── dashboard/                  # Website and dashboard
│   │   ├── __init__.py
│   │   ├── server.py               # Dashboard server and routes
│   │   ├── pages/                  # HTML / page templates
│   │   └── static/                 # Frontend assets
│   │       ├── css/
│   │       ├── js/
│   │       └── assets/
│   │
│   ├── core/                       # Main MineGuard processing
│   │   ├── service.py
│   │   └── unified_engine.py
│   │
│   ├── incidents/                  # Incident recording
│   │   └── incident_recorder.py
│   │
│   ├── fleet/                      # Fleet functionality
│   │   ├── fleet_manager.py
│   │   ├── fleet_models.py
│   │   └── fleet_simulator.py
│   │
│   └── data_services/              # Dataset and evaluation services
│       ├── dataset.py
│       └── evaluation.py
│
├── DepthTrack/                     # Existing perception library
│   ├── assets/
│   ├── config/
│   ├── src/
│   ├── data/
│   ├── Dockerfile
│   └── requirements.txt
│
├── data/                           # Project data and runtime data
│   ├── scenarios/
│   ├── ground_truth/
│   ├── incidents/
│   ├── fleet/
│   └── uploads/
│
├── hardware/                       # Hardware integration
│   ├── mineguard_hardware.py
│   └── sample_data/
│
├── tools/                          # Utility and validation scripts
│
├── tests/                          # Automated tests
│
├── reports/                        # Documentation and evidence
│   ├── maintenance/
│   ├── architecture/
│   ├── benchmarks/
│   └── archive/
│
└── backups/                        # Local backups; normally not committed
```

### 9.1 Important compatibility note

The existing package `src/mineguard_depthtrack/` may already be used by
imports, tests and scripts. The `DepthTrack/` library may also have its
own environment and package structure.

Do not force these into the example structure if that breaks working
imports. Keep the current package layout where necessary and document it
clearly.

Do not create duplicate copies of model weights, datasets or source
modules just to make the folder tree look tidy.

## 10. Existing file responsibility map

  -------------------------------------------------------------------------------------------------
  Existing file / folder                            Responsibility          Instruction
  ------------------------------------------------- ----------------------- -----------------------
  `src/mineguard_depthtrack/dashboard.py`           Dashboard server,       Preserve backend
                                                    routes, live camera,    behaviour; separate UI
                                                    preview and reset       assets only after
                                                                            verification

  `src/mineguard_depthtrack/service.py`             Perception adapter,     Keep processing
                                                    background video worker behaviour unchanged
                                                    and preview services    

  `src/mineguard_depthtrack/unified_engine.py`      Detection, depth, risk  Critical protected
                                                    rules, failsafe and BEV module
                                                    integration             

  `src/mineguard_depthtrack/incident_recorder.py`   Rolling buffer,         Preserve database and
                                                    snapshots, MP4 clips    recording behaviour
                                                    and SQLite              

  `src/mineguard_depthtrack/dataset.py`             Dataset cataloguing and Preserve paths and
                                                    ground-truth validation validation

  `src/mineguard_depthtrack/evaluation.py`          Detection and tracking  Preserve evaluation
                                                    evaluation              behaviour

  `src/mineguard_depthtrack/fleet_manager.py`       Fleet registry and      Preserve API contract
                                                    proximity alerts        

  `src/mineguard_depthtrack/fleet_models.py`        Fleet data models and   Preserve model fields
                                                    schemas                 

  `src/mineguard_depthtrack/fleet_simulator.py`     Mining fleet simulator  Preserve simulator
                                                                            behaviour

  `DepthTrack/`                                     Perception library,     Treat as a separate
                                                    models, configuration   subsystem unless proven
                                                    and environment         safe to change

  `data/`                                           Scenarios, labels,      Preserve all user and
                                                    databases, uploads and  runtime data
                                                    recordings              

  `reports/`                                        Phase reports,          Organise documentation
                                                    benchmarks and evidence without deleting
                                                                            history

  `tests/`                                          Regression and          Keep all tests
                                                    integration tests       

  `tools/`                                          Benchmarks, validators  Move only after
                                                    and utility scripts     checking references

  `mineguard_hardware.py`                           Hardware integration    Move only after
                                                                            checking imports and
                                                                            launch commands

  `mineguard_sensor_data.csv`                       Sample sensor data      Preserve; move only
                                                                            with verified path
                                                                            updates

  `presentationPrepation.md`                        Presentation guide and  Keep as documentation
                                                    Q&A                     
  -------------------------------------------------------------------------------------------------

## 11. Beginner-friendly folder naming

Use names that clearly explain what belongs inside each folder.

  Folder          Simple explanation
  --------------- ---------------------------------------
  `app/`          Main application code
  `dashboard/`    Website screen and its design files
  `core/`         Main AI and safety processing
  `incidents/`    Saved accident / alert records
  `fleet/`        Multiple vehicle management
  `data/`         Videos, images, labels and databases
  `DepthTrack/`   Detection, tracking and depth library
  `hardware/`     ESP32 and sensor-related code
  `tools/`        Scripts used by developers
  `tests/`        Checks that the application works
  `reports/`      Project reports and benchmark results
  `backups/`      Recovery copies

Keep names descriptive. Avoid creating many nested folders without a
real need.

------------------------------------------------------------------------

# PART E --- SAFE IMPLEMENTATION PHASES

## 12. Phase 0: Backup and baseline

1.  Check Git status.
2.  Create a branch such as `feature/dashboard-redesign`.
3.  Commit or back up the current working version.
4.  Record the exact startup command.
5.  Run the existing test suite.
6.  Save the test output.
7.  Record existing failures separately.
8.  Record current dashboard routes and stream behaviour.

**Completion condition:** The original project can be restored and
launched.

## 13. Phase 1: Separate UI from backend

1.  Identify the current HTML, CSS and JavaScript or frontend component
    files.
2.  Keep backend routes and processing logic unchanged.
3.  Separate presentation assets only where the current framework
    supports it.
4.  Preserve all route names and response formats.
5.  Keep frontend data access separate from display components.
6.  Avoid duplicating backend logic in the browser.

**Completion condition:** The existing dashboard still works and its
presentation can be changed independently.

## 14. Phase 2: Implement `design.md`

1.  Read `design.md`.
2.  Match its layout and styling.
3.  Implement the application shell.
4.  Add the overview cards.
5.  Add the live monitoring panel.
6.  Add the safety panel.
7.  Add visibility enhancement controls.
8.  Add recent incidents.
9.  Add telemetry and fleet sections where supported.
10. Add responsive and accessibility states.

**Completion condition:** The new dashboard displays real backend data
without breaking existing services.

## 15. Phase 3: Regression testing

Test at minimum:

-   Application startup and shutdown.
-   Live camera stream.
-   Uploaded video.
-   Fog simulation.
-   Visibility enhancement previews.
-   Original / CLAHE / DCP options.
-   Vehicle detection.
-   Object tracking and tracking IDs.
-   Distance estimation.
-   TTC calculation.
-   Risk levels and alerts.
-   Headlight failsafe state.
-   Incident recording.
-   Snapshot and MP4 retrieval.
-   Dashboard reset.
-   Telemetry display.
-   Fleet APIs and simulator.
-   Browser refresh and reconnection.
-   Multiple clients, if supported.

Run all existing test files:

``` text
test_dataset_evaluation.py
test_dashboard_concurrency_upload.py
test_dashboard_integration.py
test_unified_integration.py
test_incident_recorder.py
test_fleet_coordination.py
test_regression_audit.py
```

Use the actual project test command discovered during inspection. Do not
assume the command or claim tests passed without running them.

## 16. Phase 4: Reorganise folders

Only after the dashboard works:

1.  Move one logical group at a time.
2.  Update imports and configuration paths.
3.  Update scripts and documentation.
4.  Update test paths where needed.
5.  Run targeted tests after each move.
6.  Run the full test suite after all moves.
7.  Review Git diff for accidental deletion or changes to data.

Never move the entire repository in one operation.

## 17. Phase 5: Documentation

Update `README.md` with:

-   Project purpose.
-   Beginner-friendly folder structure.
-   Installation instructions.
-   Environment activation.
-   Application startup command.
-   Test command.
-   Model and dataset locations.
-   Dashboard feature overview.
-   Troubleshooting.

Create:

`reports/maintenance/file_map.md`

Explain important files and folders in simple language.

Create:

`reports/maintenance/dashboard_api_map.md`

Document the actual dashboard routes and data contracts.

------------------------------------------------------------------------

# PART F --- FINAL ACCEPTANCE CHECKLIST

## 18. Dashboard

-   [ ] The dashboard follows `design.md`.
-   [ ] The design is responsive.
-   [ ] The live camera works.
-   [ ] Detection boxes and tracking IDs remain available.
-   [ ] Enhancement controls work.
-   [ ] Risk information comes from the existing engine.
-   [ ] Alerts work.
-   [ ] Incident history and evidence work.
-   [ ] Telemetry uses real backend values.
-   [ ] Fleet features remain available where implemented.
-   [ ] Loading, empty, disconnected and error states are handled.
-   [ ] No fake values or non-working controls are present.

## 19. Project organisation

-   [ ] The folder structure is easier to understand.
-   [ ] Existing imports work.
-   [ ] Existing startup command works or any change is documented.
-   [ ] Model and configuration paths work.
-   [ ] Dataset and video paths work.
-   [ ] Runtime databases and recordings remain intact.
-   [ ] Tests and utility scripts still work.
-   [ ] README is accurate.
-   [ ] `file_map.md` explains the structure.

## 20. Protected functionality

-   [ ] YOLO detection unchanged.
-   [ ] ByteTrack unchanged.
-   [ ] Depth estimation unchanged.
-   [ ] Distance estimation unchanged.
-   [ ] TTC calculation unchanged.
-   [ ] Four-tier risk rules unchanged.
-   [ ] Headlight failsafe unchanged.
-   [ ] Incident recorder unchanged.
-   [ ] Fleet backend unchanged.
-   [ ] Telemetry contracts unchanged.

------------------------------------------------------------------------

# PART G --- FINAL CODING-AGENT PROMPT

You are working on an existing MineGuard AI project. Your job is to
implement the dashboard design in `design.md` and then safely organise
the repository.

Treat `design.md` as the single source of truth for the dashboard's
visual appearance. Do not create another design or change its visual
direction.

Treat this document as the source of truth for implementation safety,
project organisation, testing and workflow.

**Start with inspection only. Do not immediately rewrite code or move
files.**

First report:

1.  Current frontend technology.
2.  Exact application entry point and startup command.
3.  Current dashboard files.
4.  Actual backend routes and stream mechanism.
5.  How the dashboard receives detection, tracking, risk, telemetry and
    incident data.
6.  Existing test results.
7.  Files safe to change for the UI.
8.  Files that must remain protected.
9.  A safe implementation plan based on the actual repository.

After inspection, implement the dashboard in small steps. Verify each
feature before proceeding.

Then reorganise the project incrementally, updating imports, paths,
scripts, tests and documentation. Preserve all existing data.

Do not delete features, invent metrics, fake API responses, rewrite the
AI engine or perform a large untested refactor.

### Priority order

1.  Preserve the working system.
2.  Follow `design.md` for the visual design.
3.  Keep all existing AI and safety functionality.
4.  Make the folder structure simple and understandable.
5.  Test and document every meaningful change.

**Final goal:** A modern MineGuard AI dashboard that follows
`design.md`, with the existing application functionality preserved and a
clean, understandable project structure.
