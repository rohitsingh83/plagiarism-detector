names = []
marks = []

while True:
    entry = input("Name (or stop): ")
    if entry == "stop":
        break
    names.append(entry)
    subject_marks = []
    count = int(input("How many subjects? "))
    for i in range(count):
        subject_marks.append(float(input("Marks " + str(i + 1) + ": ")))
    marks.append(sum(subject_marks) / count)

highest = marks.index(max(marks))

for i in range(len(names)):
    result = "F"
    if marks[i] > 89:
        result = "A"
    elif marks[i] > 74:
        result = "B"
    elif marks[i] > 49:
        result = "C"
    print(names[i], "got", marks[i], "grade", result)

print("The best student is", names[highest], "with", marks[highest])
