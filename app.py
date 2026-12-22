import json
import os
## reqest (to read from data), redirect(to send the user back to a / or sucess page after submitting )
from flask import Flask, render_template, request, redirect
from datetime import date

## Creates a flask application object, It creates a flask application which holds data(settings) and actions (functions/methods)
# it passes the name __name__ look for templates
app = Flask(__name__)

# A decorator that maps the URL to a function right below it.
## The "/" means the homepage
## when someone vists that URL, FLask will automatically run home()
@app.route("/")
def home():
    runners = load_runner()
    return render_template("index.html", total_runners = len(runners))

def load_runner():
    if os.path.exists("runners_list.json"):
        with open("runners_list.json","r") as file:
            return json.load(file)
    else:
        return[]

def save_runner(runners_list):
    with open("runners_list.json","w") as file:
        json.dump(runners_list, file, indent= 4)

def load_sessions():
    if os.path.exists("sessions_list.json"):
        with open("sessions_list.json","r") as file:
            return json.load(file)
    else:
        return[]
    

# The code block below is for the checkin page, and it's logic in the main.py file 
@app.route("/checkin",methods = ["GET", "POST"] )
def checkin():
    if request.method == "POST":
        today = date.today().isoformat()
        tp_id = request.form["tp_id"].strip().lower().replace(" ","")
        if not tp_id or not tp_id.startswith("tp"):
            return render_template("checkin.html", error="Please Enter a vlid Tp number!!"),400
        name = request.form["name"].strip() 
        pace_choice = request.form["pace_choice"]
        ## If anybody wants to run half a distacne, 1.5 2.5 or such, jus switch to float
        try:
            distance = int(request.form["distance"])
            if distance < 1 or distance >5:
                return render_template("checkin.html",error=f"Please Enter a distance between 1-5!!"),400
        except ValueError:
            return render_template("checkin.html",error=f"Please a valid number for the distance"),400
        runners = load_runner()

        found = False
        for runner in runners:
            if runner['tp_id'].strip().lower().replace(" ","") == tp_id:
                if today in runner.get("dates",[]):
                    return render_template("checkin.html", error=f"You've already checked in today, {runner['name']}")
                runner['pace_choice'] = pace_choice
                runner['distance'] = distance
                runner['total_km'] = runner.get('total_km',0) + distance
                runner['session'] = runner.get('session',0) + 1
                if "dates" not in runner:
                    runner['dates'] = []
                if today not in runner["dates"]:
                    runner["dates"].append(today)
                found = True
                break
        if not found:
            if not name: 
                return render_template("checkin.html", error = "Name is required for new runners!"),400

            new_runner = {
                "tp_id":tp_id,
                "name":name,
                "pace_choice":pace_choice,
                "distance":distance,
                "total_km":distance,
                "session":1,
                "pacer":False,
                "dates":[today]
            }
            runners.append(new_runner)
        save_runner(runners)
        return redirect("/")

    return render_template("checkin.html")

# Adding in the leaderboard route to app.py 
# @app.route("/leadeboard", methods=["GET"])
# def show_leader(): //the method GET is alwys set by deafult 
@app.route("/leaderboard",methods=["GET"])
def show_leader():
    runners = load_runner()
    if len(runners) == 0:
        print("Nobody has shown up yet!!")
        return render_template("leaderboard.html", runners = [])
    sorted_runners = sorted(runners,key=lambda r: r.get("total_km", r.get("distance",0)),reverse=True)
    return render_template("leaderboard.html", runners = sorted_runners)

# 
@app.route("/pace-groups",methods=["GET"])
def pace_group():
    runners = load_runner()
    today = date.today().isoformat()
    fast_group = []
    medium_group = []
    slow_group = []

    for r in runners:
        if today in r.get("dates",[]):
            if r["pace_choice"] == "Fast":
                fast_group.append(r)
            elif r["pace_choice"] == "Medium":
                medium_group.append(r)
            else:
                slow_group.append(r)

    total = len(fast_group) + len(medium_group) + len(slow_group)
    return render_template("pace-groups.html",total=total, today=today, fast=fast_group, medium=medium_group,slow=slow_group)


@app.route("/sessions", methods=["GET"])
def show_sessions():   # <-- rename this from load_sessions to show_sessions
    sessions = load_sessions()
    runners = load_runner()
    runner_names = {
        r["tp_id"].strip().lower().replace(" ", ""): r["name"]
        for r in runners
    }
    return render_template(
        "sessions.html",
        sessions=sessions,
        runner_names=runner_names,
    )
if __name__ == "__main__":
    app.run(debug=True)
