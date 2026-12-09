#Journey 1: Buidling a project for my run club without AI generated code

# Task 1: Storing and Printing list of Runners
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
    return{
        "name": name,
        "tp_id":tp_id,
        "distance":distance,
        "pace_choice":pace_choice,
        "session":session}

new_runner = add_runner(runners)
runners.append(new_runner)
print(runners)