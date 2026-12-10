# Run Club Pace-Group Matcher & Attendance Tracker

A lightweight Python command-line tool built from scratch—with **zero AI-generated code**—to register run club members and automatically sort them into pace pods (`Fast`, `Medium`, and `Slow`).

## Why I Built This
Instead of relying on AI tools to generate full applications, I wanted to build a practical tool completely by hand using core Python fundamentals (lists, dictionaries, functions, conditionals, and loops) to support organizing group runs at APU.

## Current Features
- **Member Registration (`add_runner`):** Collects each runner's name, Student ID (`tp_id`), target distance (km), and preferred pace group (`Fast: 5:00–5:30/km`, `Medium: 6:00–6:30/km`, `Slow: 7:00–8:00/km`), initializing their session count to `1`.
- **Automatic Pace Grouping (`group_by_pace`):** Sorts registered runners into three separate pace pods and prints a clean roster for each group.
- **Interactive CLI Loop:** Allows adding multiple runners in a single session until the user chooses to stop (`n`).

## Project Structure
```text
run_club/
├── main.py       # Core registration and pace-grouping logic
└── README.md     # Project documentation


## How to Run 🏃
** Make sure Python 3 is installed on your machine.
** Clone or navigate to the project folder:

Bash
cd run_club
Run the script:

Bash
python main.py

## Roadmap
[✅] Milestone 1: Store runner records using dictionaries inside a master list.

[✅] Milestone 2: Group and display runners by pace pod (Fast, Medium, Slow).

[✅] Milestone 3: Detect returning runners by Student ID (tp_id) and increment their session count automatically.

[✅] Milestone 4: Add an interactive main menu, attendance leaderboard, and persistent storage using json.

[x] Milestone 5: Making the check in smoother on run nights (guardrails, try /except)

[x] Milestone 6: Adding Club Organizers and Pacers group leaders

[x] Milestone 7: Moving from laptop term to a phone friendly access

[✅] Milestone 8: "No AI generated code" Learning from base up on how all the code/program works

