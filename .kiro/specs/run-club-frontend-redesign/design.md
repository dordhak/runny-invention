# Design Document

## Overview

This design covers the frontend redesign of the Pacemakers Run Club Flask app. The deliverables are one shared stylesheet, `static/style.css`, and four Jinja2 templates in `templates/`. The visual style is athletic: dark navy surfaces, white content areas, an orange primary accent, and a green secondary accent.

Constraints that shape every decision:

- Only `templates/*.html` and `static/style.css` change. `app.py`, `main.py`, `runners_list.json`, and `sessions_list.json` are not touched.
- Plain HTML and CSS only. No JavaScript, CSS framework, or build step.
- Jinja2 variable names stay as `app.py` supplies them: `total_runners`, `error`, `runners`, `today`, `total`, `fast`, `medium`, `slow`.
- `app.py` registers `/pace-groups` and renders `pace-groups.html`. The workspace rules mention `/pace-group` and `pace_group.html`, but those do not match the code. The template keeps the filename `pace-groups.html` and all links use `/pace-groups`.
- `tp_id` never appears in `leaderboard.html` or `pace-groups.html`.

Research was limited to the existing code. `app.py` was read to confirm the route names, template names, context variables, and the fact that the "already checked in" error is rendered with status 200 while validation errors use 400. The template treats both the same. No external sources were needed.

### Design decisions

| Decision | Rationale |
|---|---|
| Repeat the header markup in each template instead of using `{% extends %}` | The workspace rules list four standalone templates. Repeating about 15 lines keeps each file readable on its own. A `base.html` would be a fifth template and the rules limit the set to the four existing files. The `aria-current` marker is also simpler to write by hand per page. |
| One stylesheet with CSS custom properties | A single place defines the Palette, and contrast adjustments need one edit. |
| Mobile-first CSS with `min-width` media queries | Base styles serve 360 px screens. A 900 px breakpoint adds the three-column pace grid. |
| Leaderboard table inside a scroll wrapper | Four narrow columns fit on 360 px. The wrapper (`overflow-x: auto`) is a safety net so the page itself never scrolls horizontally. |
| `<select>` for `pace_choice`, `<input type="number">` for `distance` | Both satisfy the required value sets and give large native touch targets on phones. |
| Rank highlight carries a text label for ranks 1 to 3 | Color is not the only signal (Requirement 6.5). |

## Architecture

The app is a server-rendered Flask site. Each route renders one template, and every template links the same stylesheet.

```mermaid
flowchart LR
    B[Browser] -->|GET /| H[home -> index.html]
    B -->|GET/POST /checkin| C[checkin -> checkin.html]
    B -->|GET /leaderboard| L[show_leader -> leaderboard.html]
    B -->|GET /pace-groups| P[pace_group -> pace-groups.html]
    H --> S[static/style.css]
    C --> S
    L --> S
    P --> S
```

Each template has the same skeleton:

```
<html lang="en">
  <head> meta charset, viewport, <title>, stylesheet link </head>
  <body>
    <a class="skip-link" href="#main">Skip to main content</a>
    <header class="site-header"> brand + <nav aria-label="Main"> 4 links </nav> </header>
    <main id="main"> page content, one <h1> </main>
    <footer> optional </footer>
  </body>
</html>
```

## Components and Interfaces

### Template interface (unchanged backend contract)

| Template | Route | Context variables | Notes |
|---|---|---|---|
| `index.html` | `/` | `total_runners` | Links to `/checkin`, `/leaderboard`, `/pace-groups` |
| `checkin.html` | `/checkin` | `error` (optional) | POST to `/checkin`; fields `tp_id`, `name`, `pace_choice`, `distance` |
| `leaderboard.html` | `/leaderboard` | `runners` (sorted by `total_km`) | Reads `name`, `total_km`, `session` |
| `pace-groups.html` | `/pace-groups` | `today`, `total`, `fast`, `medium`, `slow` | Reads `name`, `pacer` |

### Shared header

```html
<header class="site-header">
  <a class="brand" href="/">Pacemakers</a>
  <nav aria-label="Main">
    <ul class="nav-list">
      <li><a href="/">Home</a></li>
      <li><a href="/checkin">Check In</a></li>
      <li><a href="/leaderboard">Leaderboard</a></li>
      <li><a href="/pace-groups">Pace Groups</a></li>
    </ul>
  </nav>
</header>
```

Each template adds `aria-current="page"` to its own link. The stylesheet styles `[aria-current="page"]` with an orange underline and bold weight. On mobile the nav list uses `flex-wrap: wrap` so links wrap onto a second line instead of overflowing.

### Home page (`index.html`)

- `<h1>Pacemakers Run Club</h1>`.
- A stat block: `<p class="stat"><span class="stat-number">{{ total_runners }}</span> registered runners</p>`. Zero renders as `0`.
- A `.cta-grid` of three links styled as cards or buttons: Check In (orange), Leaderboard, Pace Groups (green). They are always rendered, including when `total_runners` is 0.

### Check-in page (`checkin.html`)

- `<h1>Check In</h1>`.
- Error banner, placed before the form and only when `error` is set:
  ```html
  {% if error %}<div class="error-banner" role="alert">{{ error }}</div>{% endif %}
  ```
- Form: `<form method="post" action="/checkin">` with these fields, each in a `.form-field` wrapper with a visible `<label for>`:
  - `tp_id`: `type="text"`, `required`, hint "Your TP number, starting with tp".
  - `name`: `type="text"`, not required, hint "Required only if you are new to the club".
  - `pace_choice`: `<select required>` with options `Fast`, `Medium`, `Slow`.
  - `distance`: `type="number" min="1" max="5" step="1" required`.
- Hints are `<p class="hint" id="...-hint">` linked through `aria-describedby`.
- Submit: `<button type="submit" class="btn btn-primary">Check In</button>`.
- Inputs, selects, and the button use `min-height: 44px` and `width: 100%`.

### Leaderboard page (`leaderboard.html`)

- `<h1>Leaderboard</h1>`.
- `{% if runners %}` renders `<div class="table-wrap"><table>` with `<caption>`, `<thead>` with `<th scope="col">` for Rank, Name, Total km, Sessions, and a `<tbody>` looped with `{% for r in runners %}`.
- Rank is `{{ loop.index }}`. Name is `{{ r.name }}`, total is `{{ r.total_km }}`, sessions is `{{ r.session }}`. `tp_id` is not referenced.
- Rows for `loop.index <= 3` get class `rank-1`, `rank-2`, or `rank-3`. The rank cell also includes visually apparent text such as a "1st" label inside the cell and a `<span class="visually-hidden">` reading "Gold, rank 1" style text, so the highlight is not color-only.
- `{% else %}` renders `<p class="empty-state">No runners have checked in yet.</p>`.

`app.py` sorts by `r.get("total_km", r.get("distance", 0))`, so a runner record can lack `total_km`. The template uses `{{ r.total_km | default(r.distance | default(0)) }}` to avoid blank cells. This does not change any variable name.

### Pace groups page (`pace-groups.html`)

- `<h1>Pace Groups</h1>`, then `<p>Date: {{ today }}</p>` and `<p>Runners today: {{ total }}</p>`.
- A `.pace-grid` containing three `<section class="pace-card pace-fast|pace-medium|pace-slow" aria-labelledby="...">`. Each has an `<h2>` ("Fast", "Medium", "Slow"), a count (`{{ fast|length }}`), and a `<ul>` of runners.
- Each runner: `<li>{{ r.name }}{% if r.get('pacer', False) %} <span class="pacer-badge">[PACER]</span>{% endif %}</li>`.
- An empty list renders `<p class="empty-state">No runners in this group today.</p>`.
- Accent colors: Fast = orange, Medium = navy-blue tint, Slow = green. The group name stays in the heading.
- Layout: one column by default, three columns at `min-width: 900px`.

### Stylesheet structure (`static/style.css`)

1. `:root` custom properties (Palette, spacing, radius).
2. Reset and base (box-sizing, body font 16px+, line-height, link styles).
3. Accessibility utilities: `.skip-link` (hidden until focused), `.visually-hidden`, `:focus-visible` outline, `prefers-reduced-motion`.
4. Layout: `.site-header`, `.nav-list`, `main` (max-width 1100px, centered, padding).
5. Components: `.btn`, `.cta-grid`, `.stat`, `.form-field`, `.hint`, `.error-banner`, `.table-wrap`, table and rank rows, `.pace-grid`, `.pace-card`, `.pacer-badge`, `.empty-state`.
6. Media query `@media (min-width: 900px)` for the pace grid and CTA grid columns.

## Data Models

The frontend does not define data. It reads these fields from the runner dictionaries that `app.py` loads from `runners_list.json`:

| Field | Used on | Shown? |
|---|---|---|
| `name` | Leaderboard, Pace groups | Yes |
| `total_km` | Leaderboard | Yes |
| `session` | Leaderboard | Yes |
| `pacer` | Pace groups | As `[PACER]` badge when true |
| `pace_choice` | Not read by templates (app groups runners) | No |
| `tp_id` | Not read by leaderboard or pace groups | Never |

### Palette

| Token | Value | Use | Contrast check |
|---|---|---|---|
| `--navy` | `#0b1f3a` | Header, primary surface, body text on white | White on navy about 16:1 |
| `--white` | `#ffffff` | Content background | |
| `--orange` | `#e8590c` | Accent, buttons, current-page marker | White text on this orange is about 4.0:1, so buttons use navy text on orange (about 4.3:1) at bold 18px+ or use `#c2410c` (white text about 5.2:1) |
| `--green` | `#1b7f3b` | Secondary accent | White on green about 5.3:1 |
| `--error-bg` / `--error-text` | `#fdecea` / `#8a1c13` | Error banner | About 8:1 |
| `--focus` | `#ffb703` on navy, navy on white | Focus outline | At least 3:1 against both surfaces |

Final hex values are verified with a contrast calculator when the stylesheet is written. Where a value fails 4.5:1 for text, the darker variant is used (for example `#c2410c` for orange buttons with white text).

## Error Handling

| Situation | Behavior |
|---|---|
| `error` set (400 validation, or 200 "already checked in") | Error banner with `role="alert"` above the form |
| `error` unset | No banner element in the HTML |
| `runners` empty | Leaderboard shows the empty message instead of the table |
| A pace group is empty | Card shows "No runners in this group today." |
| `total_runners` is 0 | Home shows `0`; CTA links remain |
| Runner record missing `total_km` or `session` | `default` filter falls back so cells are not blank |
| Runner-supplied values containing HTML | Jinja2 autoescaping escapes them. `|safe` is never used. |
| Link to `/pace-group` | Not used. The route would return 404. All links use `/pace-groups`. |

On a failed POST, `app.py` re-renders the form without the previously typed values. The template cannot restore them because `app.py` does not pass them. This is a known limitation and is left as is.

## Testing Strategy

Property-based testing does not apply. The work is HTML templates and CSS, which are declarative rendering with no pure logic having a meaningful "for all inputs" property. Because of that, this design has no Correctness Properties section, and the prework step is skipped. Testing uses example-based checks and manual checks.

### Automated example-based tests (Flask test client, no changes to app code)

Run with `pytest` against `app.test_client()` using a temporary working directory with a fixture runners file, so the real JSON is not modified.

- Each of `/`, `/checkin`, `/leaderboard`, `/pace-groups` returns 200 and contains: `lang="en"`, the viewport meta tag, the stylesheet link, the skip link, one `<header>`, one `<nav aria-label=...>`, one `<main>`, exactly one `<h1>`, and a link to each of the four routes.
- Each page marks only its own nav link with `aria-current="page"`.
- Home: shows "Pacemakers Run Club" and the `total_runners` value, including 0 with the three CTA links.
- Check-in: form has `method="post"`, four named fields, labels tied by `for`/`id`, exactly three `pace_choice` options, `min=1 max=5 step=1` on distance, `required` on `tp_id`, `pace_choice`, `distance`, and a "Check In" submit button.
- Check-in error: POST with an invalid TP number returns the banner with `role="alert"` before the `<form>`. GET has no `error-banner` element.
- Leaderboard: with fixture runners, rows appear in the given order with ranks 1..n, names, km, and sessions. Ranks 1 to 3 have rank classes and text labels. With none, the empty message appears and no `<table>` is rendered. The fixture `tp_id` strings do not appear in the response body.
- Pace groups: three cards with the headings Fast, Medium, Slow and counts. `[PACER]` appears only for a runner with `pacer: true`. Empty groups show the empty message. Fixture `tp_id` strings do not appear in the body.
- Escaping: a runner named `<script>alert(1)</script>` appears escaped on leaderboard and pace groups.
- Static: `/static/style.css` returns 200.

### Static checks on source

- Search templates for `|safe`, `<script`, and `/pace-group"` (must find none).
- Confirm `git status` shows changes only under `templates/` and `static/style.css`.

### Manual checks

- Viewports at 360 px, 600 px, and 900+ px: no horizontal page scroll, pace cards stack to one column on mobile and three columns on desktop, touch targets at least 44 px, main width capped at 1100 px.
- Keyboard: Tab starts at the skip link, focus outlines are visible on every link, input, select, and button.
- Contrast: check text and focus colors against the thresholds (4.5:1 text, 3:1 large text and outlines) with a contrast tool or browser dev tools.
- Reduced motion: with the OS setting on, no transitions or animations run.
- Screen reader spot check: the error banner is announced, and table headers are read with cells.
