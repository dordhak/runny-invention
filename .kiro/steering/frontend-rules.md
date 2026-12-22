---
inclusion: always
---
<!------------------------------------------------------------------------------------
   Add rules to this file or a short description and have Kiro refine them for you.
   
   Learn about inclusion modes: https://kiro.dev/docs/steering/#inclusion-modes
-------------------------------------------------------------------------------------> 
# Pacemakers Run Club Frontend Rules

- **Do NOT edit** `main.py`, `app.py`, `runners_list.json`, or `sessions_list.json`.
- **Only edit/create** files in `templates/` and `static/style.css`.
- Keep all Flask routes and Jinja2 template variable names exactly as they are:
  - `templates/index.html` (`/`): uses `total_runners`. Links to `/checkin`, `/leaderboard`, and `/pace-group`.
  - `templates/checkin.html` (`/checkin`): POST form fields `tp_id`, `name`, `pace_choice` (`Fast`, `Medium`, `Slow`), `distance` (`1`–`5`); displays `error` if present.
  - `templates/leaderboard.html` (`/leaderboard`): loops over `runners` (sorted by `total_km`). Show rank, name, total km, session count.
  - `templates/pace_group.html` (`/pace-group`): uses `today`, `total`, `fast`, `medium`, `slow`. Show `[PACER]` badge if `r.get('pacer', False)` is true.
- **Privacy rule:** Never display `tp_id` anywhere in `leaderboard.html` or `pace_group.html`.
- Keep HTML semantic, mobile-friendly, and accessible (proper labels, landmarks, visible focus outlines, good color contrast).
- Use plain HTML + CSS (no React/Tailwind build step) loaded via `{{ url_for('static', filename='style.css') }}`.