# Pacemakers Run Club — Pace-Group Matcher & Attendance Tracker

A lightweight Python command-line application built from scratch—with **zero AI-generated code**—to manage run club check-ins, track numbered sessions, sort runners into pace pods (`Fast`, `Medium`, and `Slow`), and maintain persistent attendance and mileage records.

## Why I Built This
Instead of relying on AI tools to generate full applications, I wanted to build a practical, real-world tool completely by hand using core Python fundamentals (lists, dictionaries, functions, conditionals, loops, exception handling, and JSON file I/O) to support organizing group runs at APU.

## Features (v1.0)
- **Session Tracking (`create_or_get_session`):** Automatically checks if today's date already has an active session in `sessions_list.json`. If not, it prompts once for the session number and run location, then links every checked-in runner's `tp_id` to that session's attendee list.
- **Check-In & Registration (`add_runner`):** Validates `tp`-prefixed Student IDs, detects returning runners to increment their session count and cumulative mileage (`total_km`), allows pace-group switching, and registers new members.
- **Today's Pace Pods (`group_by_pace`):** Filters the roster to runners checked in for today's date, displays total and per-pod headcounts, and sorts members into `Fast` (5:00–5:30/km), `Medium` (6:00–6:30/km), and `Slow` (7:00–8:00/km) with `[PACER]` tags.
- **All-Time Leaderboard (`show_leader`):** Ranks all members by total kilometers run alongside their total session count.
- **Session History Viewer (`view_sessions`):** Lists all recorded sessions with date, location, and attendee count, plus an optional drill-down by session number to view attendee names.
- **Privacy Protection:** Public displays (`group_by_pace`, `show_leader`, and `view_sessions`) hide Student IDs (`tp_id`) so sensitive information stays off shared screens.
- **Admin Controls (`verify_admin`):** Locks organizer tools behind a PIN gate:
  - **Assign Pacer (`assign_pacer`):** Toggles `[PACER]` status for any registered runner.
  - **Runner Lookup (`search_runner`):** Searches full runner profiles (TP ID, name, pace group, sessions, total km, and attendance dates) by TP ID or partial name.

## Menu Overview
```text
1. Check in / Register New Runner
2. View Pace Groups
3. View Leaderboard
4. View Session
5. [Admin] Assign Pacer
6. [Admin] Search Runner
7. Exit

Project Structure
Plaintext
run_club/
├── main.py              # Core CLI menu, session tracking, and runner management
├── runners_list.json    # Auto-generated local runner records (ignored in Git)
├── sessions_list.json   # Auto-generated local session records (ignored in Git)
└── README.md            # Project documentation
How to Run
Make sure Python 3 is installed on your machine.

Navigate to the project folder:

Bash
cd run_club
Run the application:

Bash
python3 main.py
(Note: On first run, runners_list.json and sessions_list.json will be created automatically when you check in the first runner.)

Roadmap
[✅] Milestone 1: Store runner records using dictionaries inside a master list.

[✅] Milestone 2: Group and display runners by pace pod (Fast, Medium, Slow).

[✅] Milestone 3: Detect returning runners by Student ID (tp_id) and increment their session count automatically.

[✅] Milestone 4: Add an interactive main menu, attendance leaderboard, and persistent storage using JSON.

[✅] Milestone 5: Smooth check-in guardrails (while True validation, try / except ValueError, duplicate handling).

[✅] Milestone 6: Session tracking, club organizer PIN gate (verify_admin), pacer toggles, and privacy-safe public views.

[ ] Milestone 7: Move from laptop terminal to phone-friendly access (e.g., Flask web app or QR check-in).

[✅] Milestone 8: Build with zero AI-generated code to learn every line from the ground up.