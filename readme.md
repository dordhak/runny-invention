# Pacemakers Run Club: Pace-Group Matcher & Attendance Tracker

A lightweight Python app for managing run club check-ins, numbered sessions, pace groups (`Fast`, `Medium` and `Slow`), attendance and mileage. It has a mobile-friendly Flask web app and the original command-line version. Both use the same JSON files.

## Why I Built This

I wanted to build a practical, real-world tool to support organizing group runs at APU, using core Python fundamentals: lists, dictionaries, functions, conditionals, loops, exception handling and JSON file I/O. It started as a command-line app and has since grown into a web app.

## Features

### Web app (`app.py`)

- **Check-in:** Runners check in with their TP number, pace group and distance (1–5 km) once an organizer has opened today's session.
- **"I'm Finished" button:** The server checks the runner's location and run time. Kilometres count only once a run is verified.
- **Pacer review:** Runs with no GPS, outside the venue area or finished too quickly wait for an organizer to approve or reject them.
- **Batch close:** Organizers can verify all pending runners in a pace group with one tap.
- **Pace groups:** Shows today's runners by group, with their run status and `[PACER]` tags.
- **Leaderboard:** Ranks runners by total verified kilometres.
- **Session history:** Lists each session's date, location and attendees, newest first.
- **Admin tools:** Opening sessions, closing groups, assigning pacers and searching runners all require a PIN.

### Command line (`main.py`)

- **Check-in and registration:** Adds new runners, recognizes returning ones, and links them to today's session.
- **Club views:** Shows today's pace groups, the all-time leaderboard and session history.
- **Admin tools:** Assigning pacers and looking up runners require a PIN.

The command-line version adds kilometres at check-in, without run verification.

### Privacy

- Student IDs (`tp_id`) are hidden from the leaderboard, pace groups and session history.
- The web app saves only how far a runner was from the venue, never their coordinates.

## Pace Groups

| Group | Pace per km |
|---|---|
| Fast | 5:00–5:30 |
| Medium | 6:00–6:30 |
| Slow | 7:00–8:00 |

## How to Run

You need Python 3. Run every command from the project folder (`run_club`).

### Web app

1. Create a virtual environment and install Flask. You only need to do this once.

   Windows (PowerShell):

   ```powershell
   python -m venv venv
   venv\Scripts\python.exe -m pip install flask
   ```

   macOS or Linux:

   ```bash
   python3 -m venv venv
   venv/bin/python -m pip install flask
   ```

2. Start the app.

   Windows:

   ```powershell
   venv\Scripts\python.exe app.py
   ```

   macOS or Linux:

   ```bash
   venv/bin/python app.py
   ```

3. Open <http://127.0.0.1:5000> in your browser.
4. Go to **Close Group**, enter the admin PIN (`ADMIN_PIN` in `app.py`) and open today's session. Runners can't check in until you do.
5. Runners can now use **Check In**, then **Finish** when their run is done. Allow location access when the browser asks.

Press `Ctrl+C` in the terminal to stop the app.

### Command-line version

This version doesn't need Flask:

```bash
python main.py
```

On macOS or Linux, use `python3` instead of `python`.

Both versions create the JSON data files automatically. Don't run them at the same time, because the command-line version can overwrite web check-ins.

### Using it on phones

Browsers share location only over HTTPS (or on `localhost`). Without HTTPS, runners can still check in, but every run needs approval. Before hosting the app, change `ADMIN_PIN`, set the `SECRET_KEY` environment variable and turn off debug mode.

## Project Structure

```text
run_club/
├── app.py               # Flask web app
├── main.py              # Command-line app
├── templates/           # Web pages
├── static/              # Stylesheet and location script
├── runners_list.json    # Runner records (created automatically, ignored by Git)
├── sessions_list.json   # Session records (created automatically, ignored by Git)
└── readme.md
```

## Roadmap

- [x] Store runner records using dictionaries inside a master list
- [x] Group and display runners by pace group
- [x] Detect returning runners by student ID
- [x] Add a main menu, leaderboard and JSON storage
- [x] Validate check-in input and handle duplicates
- [x] Track sessions, add the organizer PIN and pacer toggles, and keep public views private
- [x] Build a phone-friendly Flask web app
- [x] Verify runs with GPS, server time and pacer approval
- [ ] Host the web app over HTTPS for use on phones
