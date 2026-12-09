#Journey 1: Buidling a project for my run club without AI generated code

# Task 1: Storing and Printing list of Runners
#The list will hold runners info rec
runners = []

def add_runner(runners): 
    name = input("Enter Your Name: ").strip()
    tp_id = input("Enter Your Student ID: ").strip().lower()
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
        "name": name,
        "tp_id":tp_id,
        "distance":distance,
        "pace_choice":pace_choice,
        "session":session}

#Second Function: Pacers Group
def group_by_pace(runners):
    fast_group = []
    medium_group = []
    slow_group = []
    for runner in runners:
        if runner["pace_choice"] == "Fast":
            fast_group.append(runner)
        elif runner["pace_choice"] == "Medium":
            medium_group.append(runner)
        else:
            slow_group.append(runner)

    print("\n-------Fast Pace Group--------\n")
    if len(fast_group) == 0:
            print("----No runners in the fast pace group----")
    else:
        for r in fast_group:
            print(f"{r['name']} ({r['tp_id']}) - {r['distance']}km")

    print("\n-------Medium Pace Group--------\n")
    if len(medium_group) == 0:
        print("----No runners in the medium pace group----")
    else:
        for r in medium_group:
            print(f"{r['name']} ({r['tp_id']}) - {r['distance']}km")

    print("\n-------Slow Pace Group-----------\n")
    if len(slow_group) == 0:
        print("----No runners in the slow pace group----")
    else:
        for r in slow_group:
            print(f"{r['name']} ({r['tp_id']}) - {r['distance']}km")

#Executes the function and the directory is added to new_runner:
while True:
    choice = input("Do you want to add another member? (y/n): ").strip().lower() 
    if choice == "n":
        break
    new_runner = add_runner(runners)
#It then appends  the directory to the runners list
    runners.append(new_runner)


print(runners)

group_by_pace(runners)