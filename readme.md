# Pacemakers Run Club: Pace-Group Matcher & Attendance Tracker

A lightweight Python app for managing run club check-ins, numbered sessions, pace groups (`Fast`, `Medium` and `Slow`), attendance and mileage. It has a mobile-friendly Flask web app that stores its data in Postgres, and the original command-line version, which uses JSON files.

## Why I Built This

I wanted to build a practical, real-world tool to support organizing group runs at APU, using core Python fundamentals: lists, dictionaries, functions, conditionals, loops, exception handling and JSON file I/O. It started as a command-line app and has since grown into a web app with a database.

## Features

### Web app (`app.py`)

- **Landing page:** Visitors scroll through full-screen club photos, see the next run and sign in with Google. It also shows how many runs the club has held (the starting totals are in `schedule.py`), common questions and the club's Instagram. Signed-in members go straight to the home page.
- **Google sign-in:** Each runner signs in with their own Google account and sets up a profile once: name, TP number, pace group and, if they like, a photo, weekly goal and emergency contact.
- **Planned runs:** Organizers plan runs ahead, once or weekly, and can cancel one. The home page shows the next runs with directions and a calendar file.
- **Check-in:** Signed-in runners choose a pace group and distance (1–5 km). It opens by itself 1 hour before a planned run, or straight away when an organizer opens a session on the spot.
- **"I'm Finished" button:** The server checks the runner's location and run time. Kilometres count only once a run is verified.
- **Run review:** Runs with no GPS, outside the venue area or finished too quickly wait for an organizer to approve or reject them.
- **Batch close:** Organizers can verify all pending runners in a pace group with one tap.
- **Home page:** On a run day the photo is behind ribbed glass, and one rib opens for each runner who checks in.
- **Pace groups:** Shows today's runners by group, with their run status and `[PACER]` tags.
- **Leaderboard:** Ranks runners by verified kilometres, this month or all time.
- **My runs:** Shows each runner their own history and streak, which nobody else can open.
- **Strava (test version):** Compares a runner's Strava runs with their check-ins. It uses made-up runs until `STRAVA_MODE` is set to `live` with real keys.
- **Session history:** Lists each session's date, location and attendees, newest first.
- **Admin tools:** Only the Google accounts listed in `ADMIN_EMAILS` can plan and open sessions, close groups, assign pacers and search runners.

### Command line (`main.py`)

- **Check-in and registration:** Adds new runners, recognizes returning ones, and links them to today's session.
- **Club views:** Shows today's pace groups, the all-time leaderboard and session history.
- **Admin tools:** Assigning pacers and looking up runners require a PIN.

The command-line version adds kilometres at check-in, without run verification.

### Privacy

- Other runners see only a name, photo, pace group, km, session count and pacer badge.
- Email addresses, TP numbers, phone numbers and emergency contacts are shown only to the runner and to admins.
- Uploaded photos are resized, which also removes any location saved inside them.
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

2. Copy `.env.example` to `.env` and fill it in. The file explains each setting. For sign-in you need a Google OAuth client, which [DEPLOY.md](DEPLOY.md) explains.
3. Run `schema.sql` on your database, then add the newer tables. Without `--apply`, the second command only does a trial run.

   ```powershell
   venv\Scripts\python.exe migrate.py --apply
   ```

4. Start the app.

   Windows:

   ```powershell
   venv\Scripts\python.exe app.py
   ```

   macOS or Linux:

   ```bash
   venv/bin/python app.py
   ```

5. Open <http://127.0.0.1:5000> in your browser. Use that address and not `localhost`, because Google checks it.
6. Sign in with an account from `ADMIN_EMAILS`. Use **Plan runs** to add the next runs, or **Close group** to open one right now. Runners can't check in without one.
7. Runners can now sign in and use **Check in**, then **Finish** when their run is done. Allow location access when the browser asks.

Press `Ctrl+C` in the terminal to stop the app.

### Tests

The tests delete everything in their database, so they only run on an empty Postgres database on your own computer, with `test` in its name:

```powershell
$env:TEST_DATABASE_URL = "postgresql://postgres@127.0.0.1:5432/runclub_test"
venv\Scripts\python.exe -m unittest
```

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
├── app.py               # Flask web app: check-in, finish, public and admin pages
├── auth.py              # Google sign-in, and who can open which page
├── member_profile.py    # Onboarding, profile, run history and photos
├── strava_routes.py     # Connecting, syncing and disconnecting Strava
├── services/            # Strava and photo storage, both replaceable
├── schedule.py          # Planned runs, and when check-in opens
├── club.py              # Small helpers the files above share
├── db.py                # Loads and saves the web app's data
├── schema.sql           # First database tables
├── migrations/          # Later database changes
├── migrate.py           # Applies them
├── tests/               # Automated tests
├── import_to_neon.py    # One-time import from the JSON files
├── make_qr.py           # Makes the check-in QR code
├── make_photos.py       # Makes the club photos and their ribbed glass versions
├── main.py              # Command-line app
├── templates/           # Web pages, which all build on base.html
├── static/              # Fonts, photos, small scripts, and the stylesheets: style.css, glass.css (the look every page shares), landing.css
├── runners_list.json    # Command-line runner records (ignored by Git)
├── sessions_list.json   # Command-line session records (ignored by Git)
├── .env.example         # Settings to copy into .env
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
- [x] Host the web app over HTTPS for use on phones
- [x] Replace the shared PIN with Google sign-in and member profiles
- [x] Plan runs ahead, and add a monthly leaderboard and streaks
- [ ] Connect the real Strava
