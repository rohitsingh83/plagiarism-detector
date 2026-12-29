"""Marks register: read marks, grade them and print a report."""


def average(marks):
    total = 0
    for m in marks:
        total += m
    return total / len(marks) if marks else 0


def grade(score):
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 50:
        return "C"
    return "F"


def topper(register):
    best_name, best_score = None, -1
    for name, marks in register.items():
        score = average(marks)
        if score > best_score:
            best_name, best_score = name, score
    return best_name, best_score


def read_register(path):
    register = {}
    with open(path) as f:
        for line in f:
            parts = line.strip().split(",")
            if len(parts) < 2:
                continue
            register[parts[0]] = [int(x) for x in parts[1:]]
    return register


def report(register):
    for name in sorted(register):
        score = average(register[name])
        print(f"{name:20} {score:6.2f} {grade(score)}")
    name, score = topper(register)
    print("Topper:", name, round(score, 2))


if __name__ == "__main__":
    report(read_register("marks.csv"))
