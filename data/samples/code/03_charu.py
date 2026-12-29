import csv
from statistics import mean

GRADES = [(90, "A"), (75, "B"), (50, "C"), (0, "F")]


class Student:
    def __init__(self, name, marks):
        self.name = name
        self.marks = [int(m) for m in marks]

    @property
    def score(self):
        return mean(self.marks)

    @property
    def grade(self):
        return next(letter for limit, letter in GRADES if self.score >= limit)


def main():
    with open("marks.csv", newline="") as f:
        students = [Student(row[0], row[1:]) for row in csv.reader(f) if len(row) > 1]
    students.sort(key=lambda s: s.score, reverse=True)
    for rank, s in enumerate(students, 1):
        print(rank, s.name, round(s.score, 2), s.grade, sep="\t")


main()
