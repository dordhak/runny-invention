# Journey 1: Buidling a project for my run club without AI generated code

# Task 1: Storing and Printing list of Runners
#The list will hold runners info rec
import json
import os
from datetime import date
# it allows me to use date.today().isoformat()


#Loading the data
def load_runner():
    if os.path.exists("runners_list.json"):
        with open("runners_list.json","r") as file:
            return json.load(file)
    else:
        print("No File found!!")
        return[]

# Function to load sessions
def load_session():
    if os.path.exists("sessions_list.json"):
        with open("sessions_list.json","r") as file:
            return json.load(file)
    else:
        print("No File found!!")
        return[]

runners = load_runner()

sessions = load_session()
# this is the master PIN which is required to access admin only roles like assign_pacer()
# reason for it to be a string is because python reads it as a string, so we wouldn't need extra type cpmversion
ADMIN_PIN = "2468"

#this function will check the pin and verify whether the user is an admin or not
def verify_admin():
    pin = input("Enter Admin PIN: ").strip()
    if pin == ADMIN_PIN:
        return True
    else:
        print("Access Denied!! Admin only")
        return False

def choose_pace():
    while True:
        try:
            pace_choice = int(input("Choose your pace group [Fast(5-5:30) = 1 , Medium (6-6:30) = 2, Slow(7-8) =3] : "))
            if pace_choice == 1:
                return "Fast"
            elif pace_choice == 2:
                return "Medium"
            elif pace_choice == 3:
                return "Slow"
            else:
                print("Please Enter a value between (1-3) !!")
        except ValueError:
            print("Please enter pace 1, 2 or 3.")

def choose_distance(): 
    # Inputting the distance to be run (default 5)
    while True:
        try:
            distance = int(input("Enter the Distance to Run [Press enter for 5 km]: ").strip() or "5")
            if 1<= distance <=5:
                print("Let's Run that distance!!")
                return distance
            else:
                print("Put in a number between (1-5). Try again.")
        except ValueError:
            print("Put in a number between (1-5). Try again.")

#to either get or create session:
def create_or_get_session(sessions_list):
    today = date.today().isoformat()
    for session in sessions_list:
        if session['date'] == today:
            return session
    while True:
        try:
            session_number = int(input("Please Enter the session number: "))
            if session_number > 0:
                break
            else:
                print("Session number must be gretaer than 0!!!")
        except ValueError:
            print ("Please input a valid number!!!")
    while True:
        location = input("Enter Run Location: ").strip()
        if location != "":
            break
        else:
            print("Location cannot be empty!!!")

    new_session = {
        "session_number" : session_number,
        "date" : today,
        "location" : location,
        "attendees" : [],
    }
    sessions_list.append(new_session)
    save_session(sessions_list)
    return new_session

#First Function: Adding runners and checking duplicates now
def add_runner(runners_list):

# Inputing your student id Beginnnng with tp or TP and if you're a alr registered member you will be asked if you wish to change pace or not
    while True:
        tp_id = input("Enter Your Student ID: ").strip().lower()
        if tp_id != "" and tp_id.startswith("tp"):
            break
        else:
            print("Please Enter a TP number.")
    for runner in runners_list:
        if runner['tp_id'] == tp_id:
            dates = runner.setdefault("dates",[])
            today = date.today().isoformat()
            if today not in dates:
                dates.append(today)

#This is to add in every distance counted
            today_distance = choose_distance()
            runner['distance'] = today_distance
            runner['total_km'] = runner.get('total_km',0) + today_distance

            runner['session'] += 1
            print(f"Welcome back! {runner['name']},\n Your Total Session: {runner['session']}")
            repeating_members = input("Do you want to change your pace group ?? (y/n): ").strip().lower()
            if repeating_members == "y":
                runner['pace_choice']= choose_pace()
            return tp_id
       
# Inputing the name
    while True:
        name = input("Enter Your Name: ").strip()
        if name.replace(" ","").isalpha():
            break
        else:
            print("Please enter your name in text! No number or empty space!")

# Selecting Pace Options
    pace_choice = choose_pace()

# choosing distance 
    distance = choose_distance()

    session = 1

    #The return builds the runner's directorya
    return{
        "tp_id":tp_id,
        "name": name,
        "distance":distance,
        "pace_choice":pace_choice,
        "pacer" :False,
        "session":session,
        "total_km" : distance,
        "dates" : [date.today().isoformat()]
        }

# Function to view sessions 
def view_sessions(sessions_list, runners_list):
    if len(sessions_list) == 0:
        print("No session has been recorded yet !!!")
        return
    for s in sessions_list:
        print(f"Session number: {s['session_number']}\n Date: {s['date']}\nLocation: {s['location']}\nTotal Attendees: {len(s['attendees'])}")
    choice = input("Enter a session Number to view attendees (or press enter to go back):  ").strip()
    if choice.isdigit():
        target_session = int(choice)
        found = False
        for s in sessions_list:
            if s['session_number'] == target_session:
                found = True
                for att_id in s['attendees']:
                    for r in runners_list: 
                        if r ['tp_id'] == att_id:
                            print(f"{r['name']}")
        if not found:
            print(f"Session Number {target_session} not found !!")

# Function to search for runners 
def search_runner(runners_list):
    if not verify_admin():
        return
    search_runners = input("Search Runner by ID (Tp) or Name: ").strip().lower()
    if search_runners == "":
        return
    found = False
    for runner in runners_list:
        if search_runners in runner['tp_id'] or search_runners in runner['name'].lower():
            print('\n=======================Runner Deatils =======================\n')
            found = True
            print(f" TP ID: {runner['tp_id']}\n Name: {runner['name']}\n Pace Group: {runner['pace_choice']}\n Session Number: {runner['session']} \n Total Kms ran: {runner['total_km']}\n Date: {runner['dates']}")
    if not found:
        print("Please Enter a valid Name or a number!!!!")

#Function to assign pacer to pace groups
def assign_pacer(runners_list):
    if not verify_admin():
        return
    pacer_tp_id = input("Enter Your Student ID: ").strip().lower()
    if pacer_tp_id != "" and pacer_tp_id.startswith("tp"):
        for runner in runners_list:
            if runner["tp_id"] == pacer_tp_id:
                runner["pacer"] = not runner.get("pacer",False)
                if runner['pacer']: 
                    print("=========Congrats! You are a pacer now============")
                    print(f"Name: {runner['name']},{runner['pace_choice']},{runner['pacer']} ")
                    return
                else: 
                    print(f"{runner['name']} has been removed as a pacer.")
                    return
    print("Runner ID not found!!! Register First!")

#Second Function: Pacers Group
def group_by_pace(runners_list):
    today = date.today().isoformat()
    tonight_runners = []
    #Empty slots where runners are put into pace groups
    fast_group = []
    medium_group = []
    slow_group = []

    for runner in runners_list:
        if today in runner.get("dates",[]):
            tonight_runners.append(runner)

#   It goes through all the inputted runners and sorts the runners based off their pace_choice
    for runner in tonight_runners:
        if runner["pace_choice"] == "Fast":
            fast_group.append(runner)
        elif runner["pace_choice"] == "Medium":
            medium_group.append(runner)
        else:
            slow_group.append(runner)

# This is to show the head count summary in each pace group
    total_headcount = len(tonight_runners) 
    fast_group_headcount = len(fast_group) 
    medium_group_headcount = len(medium_group)
    slow_group_headcount = len(slow_group)
    print(f"============ Total HeadCount for the {today} ============")
    print(f"Total {total_headcount} | Fast : {fast_group_headcount} | Medium: {medium_group_headcount} | Slow: {slow_group_headcount} ")

#   Header for the fast pace group
    print(f"\n-------------------Fast Pace Group {fast_group_headcount} -------------------\n")
    if len(fast_group) == 0:
        print("---------------No runners in the face pace group ---------------")
    else:
#   This for loop will go through the sort and then selectively print
        for r in fast_group:
            pacer_tag = ""
            if r.get("pacer",False):
                pacer_tag = "[PACER]"
            print(f"Name: {r['name']}\t{pacer_tag}\t-\t{r['distance']}km\tSession: ({r['session']})")


    print(f"\n-------------------Medium Pace Group {medium_group_headcount} -------------------\n")
    if len(medium_group) == 0:
        print("----No runners in the medium pace group----")
    else:
        for r in medium_group:
            pacer_tag = ""
            if r.get("pacer",False):
                pacer_tag = "[PACER]"
            print(f"Name: {r['name']}\t{pacer_tag}\t-\t{r['distance']}km\tSession: ({r['session']})")

    print(f"\n-------------------Slow Pace Group {slow_group_headcount} -------------------\n")
    if len(slow_group) == 0:
        print("----No runners in the slow pace group----")
    else:
        for r in slow_group:
            pacer_tag = ""
            if r.get("pacer",False):
                pacer_tag = "[PACER]"
            print(f"Name: {r['name']}\t{pacer_tag}\t-\t{r['distance']}km\tSession: ({r['session']})")

#Third function: Attendance leaderboard
def show_leader(runners_list):
    if len(runners_list) == 0:
        print("Nobody has shown up yet!!")
        return
    by_session = sorted(runners_list,key=lambda r: r.get("total_km", r.get("distance",0)),reverse=True) 
    for rank, r in enumerate(by_session,start=1):
        print(
            f"{rank}. {r['name']} -  Total KM ran: {r.get('total_km', r.get('distance',0))} km | Total Session: {r['session']}\n"
        )

# Saving the session:
def save_session(sessions_list):
    with open ("sessions_list.json","w") as file:
        json.dump(sessions_list, file, indent=4)

#Saving the runner function
def save_runner(runners_list):
    with open("runners_list.json", "w") as file:
        json.dump(runners_list, file, indent=4)


while True:
##   The bottom while loop allows the user to add in multiple new members
    # choice = input("Do you want to add another member? (y/n): ").strip().lower()
    # if choice == "n":
    #     break

#   MENU SELECTION
    #Printng the screen
    print("============PACEMAKERS RUN CLUB MENU============")
    print("\n1. Check in / Register New Runner")
    print("\n2. View Pace Groups")
    print("\n3. View Leaderboard")
    print("\n4. View Session")
    print("\n5. Assign Pacer")
    print("\n6. Search Runner")
    print("\n7. Exit")


    mainmenu = input("Choose your option (1-7): ").strip()

    if mainmenu == "1":
        current_session = create_or_get_session(sessions)
        result = add_runner(runners)
#   Executes the function and the directory is added to new_runner:
        # new_runner = add_runner(runners)
        if isinstance (result, dict):
            runners.append(result)
            checked_in_id = result['tp_id']
        else:
            checked_in_id = result
        if checked_in_id not in current_session["attendees"]:
            current_session['attendees'].append(checked_in_id)
#       It then appends  the directory to the runners list
            # runners.append(new_runner)
        else:
            checked_in_id = result
        save_runner(runners)
        save_session(sessions)
    elif mainmenu == "2":
        group_by_pace(runners)
    elif mainmenu == "3":
        show_leader(runners)
    elif mainmenu == "4":
        view_sessions(sessions,runners)
    elif mainmenu == "5":
        assign_pacer(runners)
        save_runner(runners)
    elif mainmenu =="6":
        search_runner(runners)
    elif mainmenu == "7":
        print("See you at the next run!")
        save_runner(runners)
        save_session(sessions)
        break
    else:
        print("Invalid Option: Please select from options (1-7)")
# # It prints all the runners
# print(runners)

# this prints all the runners sorted in their pace groups
# group_by_pace(runners)