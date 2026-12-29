"""Report card with a dictionary of grade limits."""
import sys


def parse(line):
    name, *numbers = line.split(",")
    return name.strip(), list(map(int, numbers))


def letter(value, limits={"A": 90, "B": 75, "C": 50}):
    for symbol, limit in limits.items():
        if value >= limit:
            return symbol
    return "F"


def topper(register):
    best_name, best_score = None, -1
    for name, marks in register.items():
        score = sum(marks) / len(marks)
        if score > best_score:
            best_name, best_score = name, score
    return best_name, best_score


def main(path):
    lines = open(path).read().splitlines()
    register = dict(parse(line) for line in lines if "," in line)
    width = max(map(len, register))
    for name, marks in register.items():
        value = sum(marks) / len(marks)
        print(name.ljust(width), "%.1f" % value, letter(value))
    print("Topper is %s (%.1f)" % topper(register))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "marks.csv")
