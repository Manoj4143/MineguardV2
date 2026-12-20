# MineGuard AI --- Dashboard UI Design Specification

## 1. Design goal

Redesign the MineGuard AI web dashboard using the supplied
invoice-management dashboard image as the visual reference.

The new interface should feel like a premium, modern monitoring product:
dark charcoal surfaces, clean rounded panels, clear data hierarchy, and
a bright lime-green accent. Adapt the reference's visual language to
mine-vehicle safety monitoring. Do not copy invoice-related text or
features.

**This document defines the UI design only.** It does not authorise
changes to the perception engine, detection models, tracking, risk
rules, telemetry processing, incident recording, fleet backend, API
contracts, or existing application architecture.

------------------------------------------------------------------------

## 2. Visual reference breakdown

The supplied reference has these important design characteristics:

-   Deep navy / charcoal background.
-   A compact top navigation bar.
-   A large page title below the navigation.
-   A row of summary cards near the top.
-   A large main content panel with a bright, high-contrast selected
    state.
-   Rounded corners and restrained borders.
-   White primary surfaces contrasted with dark panels.
-   Lime-green highlights for selected tabs, key values and primary
    actions.
-   Small, muted labels with larger, readable values.
-   Tight but consistent spacing and alignment.

Translate these characteristics into a mine-safety monitoring dashboard.

------------------------------------------------------------------------

## 3. Colour system

Use a consistent palette. Avoid random colours across different
components.

  -----------------------------------------------------------------------
  Purpose                 Suggested colour        Usage
  ----------------------- ----------------------- -----------------------
  Main background         `#101318`               Full application
                                                  background

  Navigation background   `#171B22`               Top navigation

  Main card background    `#1D232C`               Summary and monitoring
                                                  cards

  Raised panel background `#252D38`               Nested panels and
                                                  selected content

  Primary text            `#F4F6F8`               Titles, values and
                                                  important labels

  Secondary text          `#A7B0BC`               Descriptions and
                                                  metadata

  Muted text              `#737E8C`               Timestamps and
                                                  low-priority labels

  Accent lime             `#B7F34A`               Active navigation,
                                                  healthy status and
                                                  primary action

  Border                  `#343D49`               Subtle card and control
                                                  borders

  Critical status         `#F05B5B`               Critical safety alerts

  Warning status          `#F2B84B`               Warning / caution

  Information status      `#62A8F7`               Informational
                                                  indicators
  -----------------------------------------------------------------------

### Colour rules

-   Use lime green for positive / active states, not for every button or
    label.
-   Use red and amber only for real safety states returned by the
    backend.
-   Never communicate risk through colour alone; include text such as
    `LOW`, `MEDIUM`, `HIGH` or `CRITICAL`.
-   Do not use gradients, glossy effects or strong drop shadows.
-   Maintain readable contrast for all text.

------------------------------------------------------------------------

## 4. Typography

Use a modern, readable sans-serif font such as Inter, system UI or an
existing project font.

  Element                Recommended appearance
  ---------------------- ------------------------
  Main page title        28--32 px, semibold
  Section title          16--18 px, semibold
  Summary value          24--30 px, semibold
  Card label             11--13 px, medium
  Body text              13--15 px, regular
  Metadata / timestamp   11--12 px, regular
  Button label           12--14 px, semibold

Use consistent line height and avoid very small text. Do not use
decorative fonts.

------------------------------------------------------------------------

## 5. Overall page layout

### 5.1 Desktop layout

Use a full-width dashboard with a centred content area and consistent
horizontal padding.

``` text
┌──────────────────────────────────────────────────────────────────────┐
│ BRAND     Overview  Live Monitor  Incidents  Fleet  Telemetry   ●    │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  MineGuard Overview                          Camera: [Select ▾]      │
│  Mine vehicle safety monitoring                                      │
│                                                                      │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌───────────────────┐  │
│  │ SYSTEM     │ │ VEHICLES   │ │ VISIBILITY │ │ ACTIVE SAFETY     │  │
│  │ ONLINE     │ │ DETECTED   │ │ MEDIUM FOG │ │ ALERTS            │  │
│  │            │ │            │ │            │ │                   │  │
│  └────────────┘ └────────────┘ └────────────┘ └───────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────┐ ┌───────────────────────┐ │
│  │ LIVE CAMERA                          │ │ SAFETY STATUS         │ │
│  │                                      │ │                       │ │
│  │                                      │ │ Risk level            │ │
│  │          VIDEO / DETECTIONS          │ │ Distance              │ │
│  │                                      │ │ TTC                   │ │
│  │                                      │ │ Alert reason          │ │
│  │                                      │ │                       │ │
│  └──────────────────────────────────────┘ └───────────────────────┘ │
│                                                                      │
│  ┌──────────────────────────────────────┐ ┌───────────────────────┐ │
│  │ VISIBILITY ENHANCEMENT               │ │ RECENT INCIDENTS      │ │
│  │ Original  CLAHE  DCP V3  DCP V4 ...  │ │                       │ │
│  │ Preview / comparison                 │ │ Time  Risk  Details   │ │
│  └──────────────────────────────────────┘ └───────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │ TELEMETRY / SYSTEM ACTIVITY                                    │  │
│  └────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
```

The diagram is a layout guide, not a requirement to create fake or
duplicate data.

### 5.2 Responsive layout

-   On wide screens, use a two-column layout for the live monitor and
    safety panel.
-   On medium screens, allow cards to wrap into two columns.
-   On small screens, stack all cards and panels vertically.
-   Keep the primary live video visible near the top.
-   Do not hide critical alerts on smaller screens.
-   Prevent horizontal scrolling.

------------------------------------------------------------------------

## 6. Top navigation bar

Create a compact navigation bar inspired by the pill-style navigation in
the reference.

### Required items

-   MineGuard AI brand / logo.
-   Overview.
-   Live Monitor.
-   Incidents.
-   Fleet.
-   Telemetry.
-   Settings, if already supported.
-   System connection indicator.

### Styling

-   Dark navigation surface.
-   Active page shown with a lime-green pill or highlighted rounded tab.
-   Inactive items use muted light text.
-   Small icons may accompany labels.
-   Keep the bar compact and aligned.
-   On smaller screens, use a responsive menu rather than squeezing
    every item.

Do not add navigation links to features that do not exist.

------------------------------------------------------------------------

## 7. Page heading

Use a large heading such as:

**MineGuard Overview**

Subtitle:

`Real-time mine vehicle visibility and safety monitoring`

Place the camera or video source selector on the right side on desktop.
On smaller screens, move it below the heading.

------------------------------------------------------------------------

## 8. Summary cards

Create four compact summary cards inspired by the top metric cards in
the reference.

### Card 1 --- System Status

Display:

-   Current system state.
-   Backend / camera connection state if available.
-   Last update time if available.

Example labels:

-   `ONLINE`
-   `OFFLINE`
-   `DEGRADED`

### Card 2 --- Vehicle Detection

Display:

-   Current number of detected vehicles.
-   Number of active tracked objects if available.

### Card 3 --- Visibility Condition

Display:

-   Current visibility / fog classification if provided.
-   Current enhancement mode if available.

### Card 4 --- Safety Alerts

Display:

-   Active alert count.
-   Highest current risk category.

**Data rule:** Every displayed value must come from the existing
backend. If data is unavailable, show `N/A` or `Not available`; never
invent a value.

------------------------------------------------------------------------

## 9. Main live monitoring panel

This is the most important panel and should receive the greatest visual
emphasis.

### Header

-   Title: `Live Camera`
-   Camera / video source name.
-   Connection status.
-   Full-screen control if supported.

### Video area

-   Display the existing live camera or video stream.
-   Preserve detection bounding boxes and tracking IDs if already
    produced.
-   Preserve the current stream mechanism.
-   Show a clear placeholder when the camera is disconnected.
-   Show a loading state while the stream is connecting.
-   Keep the video aspect ratio correct.
-   Avoid stretching or cropping important vehicle content.

### Video controls

Only include controls already supported by the backend:

-   Start / stop stream.
-   Select camera or uploaded video.
-   Pause / resume if supported.
-   Full-screen.
-   Refresh / reconnect.

Do not create buttons that look functional but have no implementation.

------------------------------------------------------------------------

## 10. Safety status panel

Place this panel beside the live camera on desktop.

### Information to show

-   Current risk level from the existing four-tier safety rules.
-   Estimated distance, if available.
-   Time-to-collision (TTC), if available.
-   Vehicle tracking identifier, if available.
-   Headlight failsafe status, if available.
-   Alert reason, if supplied by the engine.

### Risk presentation

Use a clear status badge:

-   `LOW`
-   `MEDIUM`
-   `HIGH`
-   `CRITICAL`

Use the backend's actual risk classification. Do not calculate or
reinterpret risk in the frontend.

### Alert behaviour

-   Make critical alerts visually prominent.
-   Show a text label and an icon in addition to colour.
-   Do not flash the whole page.
-   Avoid repeated alert animations.
-   Preserve the backend's alert and failsafe behaviour.

------------------------------------------------------------------------

## 11. Visibility enhancement panel

Create a dedicated panel for the existing fog / visibility enhancement
features.

### Enhancement mode selector

Use compact tabs or pill buttons for the modes that are actually
implemented:

-   Original
-   CLAHE
-   DCP V3
-   DCP V4
-   DCP V5

### Panel content

-   Selected enhancement mode.
-   Preview image or video, using the existing preview mechanism.
-   Processing time, if available.
-   Visibility / image-quality metrics, if already calculated.
-   Preview comparison controls, if supported.

### Styling

-   Selected mode uses lime-green accent.
-   Unselected modes use dark grey.
-   Use a clear label for the original and enhanced preview.
-   Keep controls compact.
-   Do not change enhancement algorithms or their parameters for visual
    redesign.

------------------------------------------------------------------------

## 12. Recent incidents panel

Use a clean list or table inside a dark card.

Suggested columns:

  Field      Display
  ---------- -------------------------------------------------
  Time       Incident timestamp
  Risk       Existing risk category
  Vehicle    Tracking ID or vehicle identifier, if available
  Event      Short incident description
  Evidence   Snapshot / clip action, if available

### Behaviour

-   Read incident data from the existing incident recorder.
-   Preserve existing SQLite database behaviour.
-   Keep snapshot and MP4 retrieval working.
-   Show an empty state when no incidents are recorded.
-   Do not delete or reset incident history during UI development.

------------------------------------------------------------------------

## 13. Telemetry panel

Create a compact telemetry section for the real values already exposed
by the backend.

Possible fields, only if available:

-   Vehicle parameters.
-   Sensor readings.
-   Hardware connection status.
-   Processing FPS.
-   Processing latency.
-   Camera connection.
-   Last telemetry update.

Use small metric cards or a compact table. Clearly indicate stale or
disconnected data.

------------------------------------------------------------------------

## 14. Fleet panel

The existing project includes fleet-related backend modules. Provide a
Fleet page or section only if the corresponding API is currently usable.

Possible content:

-   Registered vehicles.
-   Vehicle connection state.
-   Latest available vehicle status.
-   Proximity alerts.
-   Fleet simulator state, if enabled.

Do not fabricate vehicle locations, telemetry or alerts.

------------------------------------------------------------------------

## 15. UI components

Build reusable UI components where the current frontend technology
supports them.

  Component          Purpose
  ------------------ ----------------------------------------
  `AppHeader`        Brand, navigation and connection state
  `PageHeading`      Page title and source selector
  `MetricCard`       Summary metrics
  `StatusBadge`      Online, offline and risk states
  `LiveVideoPanel`   Camera / video stream
  `RiskPanel`        Risk, distance and TTC information
  `ModeSelector`     Visibility enhancement options
  `IncidentList`     Recent incident records
  `TelemetryPanel`   System and sensor information
  `EmptyState`       No data / unavailable state
  `LoadingState`     Loading and connection states
  `ErrorBanner`      Non-blocking error messages

Do not introduce a new frontend framework solely for styling. Use the
project's existing frontend technology unless inspection proves a
migration is necessary and the user approves it.

------------------------------------------------------------------------

## 16. Interaction states

Every interactive component should have the correct states.

### Buttons

-   Default.
-   Hover.
-   Focus.
-   Active.
-   Disabled.
-   Loading.

### Data panels

-   Loading.
-   Live data.
-   No data.
-   Disconnected.
-   Error.
-   Stale data.

### Navigation

-   Active.
-   Inactive.
-   Hover.
-   Keyboard focus.

Use consistent transitions of approximately 150--200 ms. Avoid
unnecessary motion.

------------------------------------------------------------------------

## 17. Spacing, borders and corner radius

Use a consistent spacing scale:

  Token          Size
  ----------- -------
  `space-1`      4 px
  `space-2`      8 px
  `space-3`     12 px
  `space-4`     16 px
  `space-5`     20 px
  `space-6`     24 px
  `space-8`     32 px

Suggested corner radius:

-   Summary cards: 14--18 px.
-   Main panels: 16--20 px.
-   Buttons and navigation pills: 10--14 px.
-   Small badges: 999 px / pill.

Use subtle 1 px borders. Avoid strong shadows and gradients.

------------------------------------------------------------------------

## 18. Accessibility and usability

-   Use semantic headings and buttons.
-   Provide visible keyboard focus.
-   Add accessible labels to icon-only controls.
-   Maintain sufficient text contrast.
-   Do not use colour as the only risk indicator.
-   Ensure the dashboard can be used with keyboard navigation.
-   Keep alert messages readable.
-   Use meaningful loading and error text.
-   Avoid tiny labels and dense data layouts.

------------------------------------------------------------------------

## 19. Implementation constraints

The redesign must not:

-   Rewrite `unified_engine.py`.
-   Change YOLO model behaviour or model weights.
-   Change ByteTrack behaviour.
-   Change depth or distance estimation.
-   Change TTC or risk calculations.
-   Change the four-tier safety rules.
-   Change headlight failsafe logic.
-   Change incident recording or SQLite schemas.
-   Change fleet coordination logic.
-   Break camera, upload, MJPEG or other existing stream endpoints.
-   Change telemetry keys or API response fields without compatibility.
-   Remove existing dashboard controls or features.

The frontend should display and control existing functionality through
the current backend contracts.

------------------------------------------------------------------------

## 20. Final visual acceptance checklist

-   [ ] The dashboard uses a premium dark charcoal theme.
-   [ ] Lime green is used as a restrained accent.
-   [ ] The top navigation is compact and clear.
-   [ ] The page title and source selector are easy to find.
-   [ ] Four summary cards are aligned consistently.
-   [ ] The live camera is the main visual focus.
-   [ ] Safety status is visible without scrolling on desktop.
-   [ ] Visibility enhancement modes are easy to select.
-   [ ] Recent incidents are readable.
-   [ ] Telemetry uses real backend values.
-   [ ] Fleet features remain available where implemented.
-   [ ] Loading, empty, disconnected and error states are designed.
-   [ ] The layout works on laptop, tablet and mobile widths.
-   [ ] No fake metrics or non-working controls are present.
-   [ ] Existing backend functionality remains unchanged.

------------------------------------------------------------------------

## 21. Coding-agent instruction

Use this document and the supplied reference image as the design brief.

Before changing files:

1.  Inspect the current dashboard implementation and identify the
    frontend technology.
2.  Identify the actual routes, data sources and stream mechanism.
3.  Identify the current dashboard components and styles.
4.  Propose a mapping from the existing UI to this new layout.
5.  List the exact files that need to change.

Then implement the design incrementally. Preserve the backend and all
existing functionality. Run the relevant tests and verify the live
camera, detection overlays, alerts, incidents and telemetry after
implementation.

**The target is a MineGuard AI safety dashboard with the visual quality
of the reference image---not an invoice application.**
