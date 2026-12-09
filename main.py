#Journey 1: Buidling a project for my run club without AI generated code

# Task 1: Storing and Printing list of Runners
#The list will hold runners info rec
runners = []

#First Function: Adding runners and checking duplicates now
def add_runner(runners): 
    tp_id = input("Enter Your Student ID: ").strip().lower()
    for runner in runners:
        if runner['tp_id'] == tp_id:
            runner['session'] += 1
            print(f"Welcome back! ({runner['name']}),\n Your Total Session: ({runner['session']})")
            return None
    name = input("Enter Your Name: ").strip()
    distance = int(input("Enter the Distance to Run (KM): "))
    pace_choice = int(input("Choose your pace group [Fast(5-5:30) = 1 ,Medium (6-6:30) = 2,Slow(7-8) =3] : "))
    if pace_choice == 1:
        pace_choice = "Fast"
    elif pace_choice == 2:
        pace_choice = "Medium"
    else:
        pace_choice = "Slow"
    session = 1

    #The return builds the runner's directory
    return{
        "tp_id":tp_id,
        "name": name,
        "distance":distance,
        "pace_choice":pace_choice,
        "session":session
        }

#Second Function: Pacers Group
def group_by_pace(runners):
    #Empty slots where runners are put into pace groups
    fast_group = []
    medium_group = []
    slow_group = []

#   It goes through all the inputted runners and sorts the runners based off their pace_choice
    for runner in runners:
        if runner["pace_choice"] == "Fast":
            fast_group.append(runner)
        elif runner["pace_choice"] == "Medium":
            medium_group.append(runner)
        else:
            slow_group.append(runner)

#   Header for the fast pace group 
    print("\n-------Fast Pace Group--------\n")
    if len(fast_group) == 0:
            print("----No runners in the fast pace group----")
    else:
#   This for loop will go through the sort and then selectively print
        for r in fast_group:
            print(f"{r['name']}\t({r['tp_id']})\t-\t{r['distance']}km\t({r['session']})")

    print("\n-------Medium Pace Group--------\n")
    if len(medium_group) == 0:
        print("----No runners in the medium pace group----")
    else:
        for r in medium_group:
            print(f"{r['name']}\t({r['tp_id']})\t-\t{r['distance']}km\t({r['session']})")

    print("\n-------Slow Pace Group-----------\n")
    if len(slow_group) == 0:
        print("----No runners in the slow pace group----")
    else:
        for r in slow_group:
            print(f"Name: {r['name']}\tID: ({r['tp_id']})\t-\t{r['distance']}km\tSession: ({r['session']})")


#   The bottom while loop allows the user to add in multiple new members
while True:
    choice = input("Do you want to add another member? (y/n): ").strip().lower() 
    if choice == "n":
        break
#   Executes the function and the directory is added to new_runner:
    new_runner = add_runner(runners)
    if new_runner is not None:
#It then appends  the directory to the runners list
        runners.append(new_runner)

# # It prints all the runners 
# print(runners)

# this prints all the runners sorted in their pace groups
group_by_pace(runners)

