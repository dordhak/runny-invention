# Implementation Plan: Run Club Frontend Redesign

## Overview

The work is plain HTML and CSS. The stylesheet is built first, in two passes, so every template has its classes available. Then the four templates are written. Each template repeats the shared header with its own `aria-current="page"` link. A final pass checks the whole frontend against the constraints.

Constraints for every task:
- Only `static/style.css` and the four files in `templates/` may change. Do not touch `app.py`, `main.py`, `runners_list.json`, or `sessions_list.json`.
- Keep the Jinja2 variable names `total_runners`, `error`, `runners`, `today`, `total`, `fast`, `medium`, `slow`.
- The pace group template stays `templates/pace-groups.html`, and all links use `/pace-groups`.
- Never show `tp_id` in `leaderboard.html` or `pace-groups.html`.
- No JavaScript, CSS framework, or build step. Never use `|safe`.
- The design has no Correctness Properties section. Automated test files would have to live outside `templates/` and `static/`, which the workspace rules forbid, so this plan has no test-file tasks. Verification is by source searches and manual checks.

## Tasks

- [x] 1. Build the shared stylesheet in `static/style.css`
  - [x] 1.1 Write tokens, base styles, accessibility utilities, and layout
    - Define the Palette as `:root` custom properties (navy, white, orange, green, error colors, focus color). Use `#c2410c` for orange buttons with white text, and check that text colors reach 4.5:1.
    - Add the reset, a body font size of at least 16px, and link styles.
    - Add `.skip-link` (hidden until focused), `.visually-hidden`, a `:focus-visible` outline of at least 2px with 3:1 contrast on both navy and white surfaces, and a `prefers-reduced-motion: reduce` rule that disables transitions and animations.
    - Add `.site-header`, `.brand`, `.nav-list` (with `flex-wrap: wrap`), the `[aria-current="page"]` style (orange underline, bold), and `main` (max-width 1100px, centered, padded).
    - _Requirements: 1.1, 1.2, 1.5, 2.4, 2.5, 8.3, 8.5, 9.2, 9.3, 9.4_

  - [x] 1.2 Write component styles and the responsive rules
    - Add `.btn`, `.btn-primary`, `.cta-grid`, `.stat` and `.stat-number`.
    - Add `.form-field`, `.hint`, and full-width inputs, selects, and buttons with `min-height: 44px`.
    - Add `.error-banner` (background `#fdecea`, text `#8a1c13`).
    - Add `.table-wrap` (`overflow-x: auto`), table styles, and `.rank-1`, `.rank-2`, `.rank-3` row highlights.
    - Add `.pace-grid`, `.pace-card` with `.pace-fast`, `.pace-medium`, `.pace-slow` accents, `.pacer-badge`, and `.empty-state`.
    - Make `.pace-grid` one column by default. Add `@media (min-width: 900px)` for three columns and the CTA grid columns.
    - _Requirements: 1.5, 3.3, 4.8, 5.4, 6.4, 6.6, 7.4, 7.7, 7.8, 9.2_

- [x] 2. Write the four templates
  - [x] 2.1 Write `templates/index.html`
    - Use the shared skeleton: `lang="en"`, viewport meta, unique `<title>`, stylesheet link through `url_for('static', filename='style.css')`, skip link, `<header>` with `<nav aria-label="Main">` linking `/`, `/checkin`, `/leaderboard`, `/pace-groups`, and `<main id="main">`.
    - Set `aria-current="page"` on the Home link.
    - Add `<h1>Pacemakers Run Club</h1>` and the stat block `{{ total_runners }}` with the label "registered runners".
    - Add the `.cta-grid` with links to `/checkin`, `/leaderboard`, and `/pace-groups`. Always render them, including when `total_runners` is 0.
    - _Requirements: 1.3, 2.1, 2.2, 2.3, 2.4, 2.6, 3.1, 3.2, 3.3, 3.4, 8.1, 8.2, 8.4, 9.1, 10.2, 10.5_

  - [x] 2.2 Write `templates/checkin.html`
    - Use the same skeleton and header, with `aria-current="page"` on the Check In link and one `<h1>Check In</h1>`.
    - Above the form, add `{% if error %}<div class="error-banner" role="alert">{{ error }}</div>{% endif %}`.
    - Add `<form method="post" action="/checkin">` with a visible `<label for>` for each field:
      - `tp_id`: text input, `required`, hint that the TP number starts with "tp".
      - `name`: text input, not required, hint that new runners must enter a name.
      - `pace_choice`: `<select required>` with exactly `Fast`, `Medium`, `Slow`.
      - `distance`: number input with `min="1" max="5" step="1" required`.
    - Link hints through `aria-describedby`. Add `<button type="submit" class="btn btn-primary">Check In</button>`.
    - _Requirements: 1.3, 2.1, 2.4, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 5.1, 5.2, 5.3, 5.5, 8.1, 8.2, 8.4, 9.1, 10.2, 10.3_

  - [x] 2.3 Write `templates/leaderboard.html`
    - Use the same skeleton and header, with `aria-current="page"` on the Leaderboard link and one `<h1>Leaderboard</h1>`.
    - If `runners` is set, render `<div class="table-wrap">` with a `<table>`, a `<caption>`, and `<th scope="col">` cells for Rank, Name, Total km, and Sessions.
    - Loop `{% for r in runners %}`. Show `{{ loop.index }}`, `{{ r.name }}`, `{{ r.total_km | default(r.distance | default(0)) }}`, and `{{ r.session | default(0) }}`.
    - Give rows with `loop.index <= 3` the class `rank-1`, `rank-2`, or `rank-3`. In the rank cell add a visible text label and a `.visually-hidden` description so the highlight is not color-only.
    - In the `{% else %}` branch, render `<p class="empty-state">No runners have checked in yet.</p>`.
    - Do not reference `tp_id`.
    - _Requirements: 1.3, 2.1, 2.4, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8, 8.1, 8.2, 8.4, 9.1, 10.2, 10.4_

  - [x] 2.4 Write `templates/pace-groups.html`
    - Use the same skeleton and header, with `aria-current="page"` on the Pace Groups link and one `<h1>Pace Groups</h1>`.
    - Show "Date: {{ today }}" and "Runners today: {{ total }}".
    - Add a `.pace-grid` with three `<section class="pace-card pace-fast|pace-medium|pace-slow" aria-labelledby="...">` elements. Each has an `<h2>` ("Fast", "Medium", "Slow") bound to its `aria-labelledby`, a count using `{{ fast|length }}`, `{{ medium|length }}`, or `{{ slow|length }}`, and a `<ul>` of runners.
    - For each runner, output `{{ r.name }}` and, when `r.get('pacer', False)` is true, `<span class="pacer-badge">[PACER]</span>`.
    - For an empty list, show `<p class="empty-state">No runners in this group today.</p>`.
    - Do not reference `tp_id`.
    - _Requirements: 1.3, 2.1, 2.4, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9, 7.10, 8.1, 8.2, 8.4, 9.1, 10.2, 10.4, 10.5_

- [x] 3. Checkpoint - Ensure all templates and the stylesheet are complete
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Verify the frontend against the constraints
  - [x] 4.1 Run source checks on the templates and the git diff
    - Search `templates/` for `|safe`, `<script`, `/pace-group"`, and `pace_group.html`. None may be found.
    - Search `leaderboard.html` and `pace-groups.html` for `tp_id`. None may be found.
    - Confirm each template has one `<h1>`, `lang="en"`, the viewport meta tag, the stylesheet link, the skip link as the first focusable element, and links to all four routes with only its own link marked `aria-current="page"`.
    - Run `git status` and confirm changes are limited to `static/style.css` and `templates/`.
    - _Requirements: 2.3, 2.4, 6.8, 7.9, 8.1, 8.2, 8.4, 9.1, 10.1, 10.4, 10.5_

  - [x] 4.2 Fix any issues found and recheck contrast values
    - Correct any template or stylesheet problem found in 4.1.
    - Recompute contrast for body text, button text, the error banner, the pace card accents, and the focus outline against their backgrounds. Darken any color that falls below 4.5:1 for text or 3:1 for outlines and large text.
    - _Requirements: 1.5, 5.4, 8.3_

- [x] 5. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- This plan has no optional `*` tasks because the design defines no Correctness Properties and the workspace rules block test files outside `templates/` and `static/style.css`.
- Manual checks from the design still apply after implementation: viewports at 360px, 600px, and 900px or wider; keyboard tabbing from the skip link; reduced-motion behavior; and a screen reader pass on the error banner and the table.
- Each task lists the requirement clauses it covers.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["2.1", "2.2", "2.3", "2.4"] },
    { "id": 3, "tasks": ["3"] },
    { "id": 4, "tasks": ["4.1"] },
    { "id": 5, "tasks": ["4.2"] },
    { "id": 6, "tasks": ["5"] }
  ]
}
```
