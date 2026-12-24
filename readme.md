# Pacemakers Run Club: Pace-Group Matcher & Attendance Tracker

A lightweight Python app for managing run club check-ins, numbered sessions, pace groups (`Fast`, `Medium` and `Slow`), attendance and mileage. It has a mobile-friendly Flask web app that stores its data in Postgres, and the original command-line version, which uses JSON files.

## Why I Built This

I wanted to build a practical, real-world tool to support organizing group runs at APU, using core Python fundamentals: lists, dictionaries, functions, conditionals, loops, exception handling and JSON file I/O. It started as a command-line app and has since grown into a web app with a database.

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

You need a Postgres database. [DEPLOY.md](DEPLOY.md) explains how to create a free one on Neon and put the app online with Vercel.

1. Create a virtual environment and install the packages. You only need to do this once.

   Windows (PowerShell):

   ```powershell
   python -m venv venv
   venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   macOS or Linux:

   ```bash
   python3 -m venv venv
   venv/bin/python -m pip install -r requirements.txt
   ```

2. Run `schema.sql` on your database to create the tables.
3. Copy `.env.example` to `.env` and fill in `DATABASE_URL`, `ADMIN_PIN` and `FLASK_SECRET_KEY`.
4. Start the app.

   Windows:

   ```powershell
   venv\Scripts\python.exe app.py
   ```

   macOS or Linux:

   ```bash
   venv/bin/python app.py
   ```

5. Open <http://127.0.0.1:5000> in your browser.
6. Go to **Close Group**, enter your admin PIN and open today's session. Runners can't check in until you do.
7. Runners can now use **Check In**, then **Finish** when their run is done. Allow location access when the browser asks.

Press `Ctrl+C` in the terminal to stop the app.

### Command-line version

This version needs only Python:

```bash
python main.py
```

On macOS or Linux, use `python3` instead of `python`.

It creates its own JSON files and doesn't share data with the web app.

### Using it on phones

Browsers share location only over HTTPS (or on `localhost`), so runners need the online version. Vercel provides HTTPS automatically.

## Project Structure

```text
run_club/
├── app.py               # Flask web app
├── db.py                # Loads and saves the web app's data
├── schema.sql           # Database tables
├── import_to_neon.py    # One-time import from the JSON files
├── make_qr.py           # Makes the check-in QR code
├── main.py              # Command-line app
├── templates/           # Web pages
├── static/              # Stylesheet and location script
├── runners_list.json    # Command-line runner records (ignored by Git)
├── sessions_list.json   # Command-line session records (ignored by Git)
├── DEPLOY.md            # How to put the web app online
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
- [x] Store the web app's data in Postgres
- [ ] Host the web app over HTTPS for use on phones
