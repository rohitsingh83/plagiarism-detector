# Student result program
# Made by Bharat


def load_students(filename):
    # read the csv file into a dictionary
    students = {}
    with open(filename) as handle:
        for row in handle:
            columns = row.strip().split(",")
            if len(columns) < 2:
                continue
            students[columns[0]] = [int(c) for c in columns[1:]]
    return students


def find_mean(numbers):
    # add everything and divide
    s = 0
    for n in numbers:
        s += n
    return s / len(numbers) if numbers else 0


def get_letter(avg):
    if avg >= 85:
        return "A+"
    if avg >= 70:
        return "A"
    if avg >= 40:
        return "Pass"
    return "Fail"


def first_rank(students):
    who, top = None, -1
    for student, numbers in students.items():
        avg = find_mean(numbers)
        if avg > top:
            who, top = student, avg
    return who, top


def show(students):
    for student in sorted(students):
        avg = find_mean(students[student])
        print(f"{student:25} {avg:8.1f} {get_letter(avg)}")
    student, avg = first_rank(students)
    print("First rank:", student, round(avg, 1))


if __name__ == "__main__":
    show(load_students("students.csv"))
