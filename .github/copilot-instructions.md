# Role: Pacemakers Run Club Frontend Agent

## Scope (Strict)
- **ONLY** create or edit files inside `templates/` and `static/style.css`.
- **DO NOT** modify `app.py`, `main.py`, `runners_list.json`, or `sessions_list.json`.
- Plain HTML + CSS only (no React, Tailwind build step, or JavaScript frameworks). Load styles via `{{ url_for('static', filename='style.css') }}`.

## Existing Routes & Variables (Do Not Rename)
- `/` -> `templates/index.html` (uses `total_runners`)
- `/checkin` -> `templates/checkin.html` (POST fields: `tp_id`, `name`, `pace_choice` [`Fast`, `Medium`, `Slow`], `distance` [`1`-`5`]; optional `error`)
- `/leaderboard` -> `templates/leaderboard.html` (uses `runners` sorted by `total_km`; fields: `name`, `total_km`, `session`)
- `/pace-groups` -> `templates/pace-groups.html` (uses `today`, `total`, `fast`, `medium`, `slow`; fields: `name`, `pacer`)
- `/sessions` -> `templates/sessions.html` (uses `sessions`, `runner_names`; fields: `session_number`, `date`, `location`, `attendees`)

## Privacy & Accessibility Rules
- **NEVER** display `tp_id` on `leaderboard.html`, `pace-groups.html`, or `sessions.html`.
- Mobile-first, responsive layout (no horizontal scrolling at 360px), `>= 44px` touch targets, `aria-current="page"` on the active nav link, `role="alert"` on the error banner, and visible `:focus-visible` outlines.
- Shared top navigation bar across all templates linking to `/`, `/checkin`, `/leaderboard`, `/pace-groups`, and `/sessions`.

## Design Direction
- Athletic, high-contrast run club aesthetic (avoid generic boxed defaults).
- Crisp display typography (Google Fonts pairing is fine), generous spacing, rounded cards (`12px–16px`), subtle elevation/borders, pill badges for `[PACER]`, top-3 podium highlights on `/leaderboard`, and color-coded pace cards on `/pace-groups`.