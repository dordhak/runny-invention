#Journey 1: Buidling a project for my run club without AI generated code

# Task 1: Storing and Printing list of Runners
#The list will hold runners info rec
import json
import os

#Loading the data
def load_runner():
    if os.path.exists("runners_list.json"):
        with open("runners_list.json","r") as file:
            return json.load(file)
    else:
        print("No File found!!")
        return[]

runners = load_runner()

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

#First Function: Adding runners and checking duplicates now
def add_runner(runner_list):

# Inputing your student id Beginnnng with tp or TP and if you're a alr registered member you will be asked if you wish to change pace or not
    while True:
        tp_id = input("Enter Your Student ID: ").strip().lower()
        if tp_id != "" and tp_id.startswith("tp"):
            break
        else:
            print("Please Enter a TP number.")
    for runner in runner_list:
        if runner['tp_id'] == tp_id:
            runner['session'] += 1
            print(f"Welcome back! ({runner['name']}),\n Your Total Session: ({runner['session']})")
            repeating_members = input("Do you want to change your pace group ?? (y/n): ").strip().lower()
            if repeating_members == "y":
                runner['pace_choice']= choose_pace()
            else:
                return None
       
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
        "session":session
        }

#Second Function: Pacers Group
def group_by_pace(runners_list):
    #Empty slots where runners are put into pace groups
    fast_group = []
    medium_group = []
    slow_group = []

#   It goes through all the inputted runners and sorts the runners based off their pace_choice
    for runner in runners_list:
        if runner["pace_choice"] == "Fast":
            fast_group.append(runner)
        elif runner["pace_choice"] == "Medium":
            medium_group.append(runner)
        else:
            slow_group.append(runner)

#   Header for the fast pace group
    print("\n----------------Fast Pace Group-------------------\n")
    if len(fast_group) == 0:
        print("----No runners in the fast pace group----")
    else:
#   This for loop will go through the sort and then selectively print
        for r in fast_group:
            print(f"Name: {r['name']}\tID: ({r['tp_id']})\t-\t{r['distance']}km\tSession: ({r['session']})")

    print("\n----------------Medium Pace Group------------------\n")
    if len(medium_group) == 0:
        print("----No runners in the medium pace group----")
    else:
        for r in medium_group:
           print(f"Name: {r['name']}\tID: ({r['tp_id']})\t-\t{r['distance']}km\tSession: ({r['session']})")

    print("\n----------------Slow Pace Group---------------------\n")
    if len(slow_group) == 0:
        print("----No runners in the slow pace group----")
    else:
        for r in slow_group:
            print(f"Name: {r['name']}\tID: ({r['tp_id']})\t-\t{r['distance']}km\tSession: ({r['session']})")

#Third function: Attendance leaderboard
def show_leader(runners_list):
    if len(runners_list) == 0:
        print("Nobody has shown up yet!!")
        return
    by_session = sorted(runners_list,key=lambda r: r["session"],reverse=True) 
    for rank, r in enumerate(by_session,start=1):
        print(
            f"{rank}. {r['name']} {r['tp_id']} - {r['session']} session.\n"
        )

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
    print("\n3. Attendance Leaderboard")
    print("\n4. Exit")


    mainmenu = input("Choose your option (1-4): ").strip()

    if mainmenu == "1":
#   Executes the function and the directory is added to new_runner:
        new_runner = add_runner(runners)
        if new_runner is not None:
#       It then appends  the directory to the runners list
            runners.append(new_runner)
        save_runner(runners)
    elif mainmenu == "2":
        group_by_pace(runners)
    elif mainmenu == "3":
        show_leader(runners)
    elif mainmenu == "4":
        print("See you at the next run!")
        save_runner(runners)
        break
    else:
        print("Invalid Option: Please select from options (1,2,3,4)")    
# # It prints all the runners
# print(runners)

# this prints all the runners sorted in their pace groups
# group_by_pace(runners)