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

@app.route("/checkin",methods = ["GET", "POST"] )
def checkin():
    if request.method == "POST":
        tp_id = request.form["tp_id"].strip().lower().replace(" ","")
        name = request.form["name"].strip() 
        pace_choice = request.form["pace_choice"]
        ## If anybody wants to run half a distacne, 1.5 2.5 or such, jus switch to float
        distance = int(request.form["distance"])
        runners = load_runner()
        today = date.today().isoformat()

        found = False
        for runner in runners:
            if runner['tp_id'.strip().lower().replace(" ","")] == tp_id.strip():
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

if __name__ == "__main__":
    app.run(debug=True)
