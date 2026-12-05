import csv
import random
import sqlite3
from collections import Counter

K = 5
L = 3
NUM_STUDENTS = 100

FIRST_NAMES = ["Ahmed", "Mohamed", "Omar", "Youssef", "Ali", "Salma", "Nour", "Mariam", "Farida", "Hana"]
LAST_NAMES = ["Hassan", "Ibrahim", "Mostafa", "Khaled", "Amr", "Farouk", "Adel", "Samir"]
CITIES = ["Cairo", "Giza", "Alexandria", "Tanta", "Mansoura", "Aswan", "Luxor"]
REGIONS = {
    "Cairo": "Greater Cairo",
    "Giza": "Greater Cairo",
    "Alexandria": "Delta and Coast",
    "Tanta": "Delta and Coast",
    "Mansoura": "Delta and Coast",
    "Aswan": "Upper Egypt",
    "Luxor": "Upper Egypt",
}
GRADES = ["A", "B", "C", "D", "F"]


def make_fake_students():
    students = []
    for _ in range(NUM_STUDENTS):
        students.append({
            "name": random.choice(FIRST_NAMES) + " " + random.choice(LAST_NAMES),
            "national_id": str(random.randint(10**13, 10**14 - 1)),
            "age": random.randint(18, 26),
            "gender": random.choice(["Male", "Female"]),
            "city": random.choice(CITIES),
            "grade": random.choice(GRADES),
        })
    return students


def age_range(age):
    if age <= 20:
        return "18-20"
    elif age <= 23:
        return "21-23"
    return "24-26"


def generalise(students):
    rows = []
    for s in students:
        rows.append({
            "age_range": age_range(s["age"]),
            "gender": s["gender"],
            "region": REGIONS[s["city"]],
            "grade": s["grade"],
        })
    return rows


def group_of(row):
    return (row["age_range"], row["gender"], row["region"])


def apply_k_anonymity(rows):
    sizes = Counter(group_of(r) for r in rows)
    kept = [r for r in rows if sizes[group_of(r)] >= K]
    return kept, len(rows) - len(kept)


def apply_l_diversity(rows):
    grades = {}
    for r in rows:
        grades.setdefault(group_of(r), set()).add(r["grade"])
    kept = [r for r in rows if len(grades[group_of(r)]) >= L]
    return kept, len(rows) - len(kept)


def save_csv(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def load_into_app(rows):
    conn = sqlite3.connect("instance/results.db")
    conn.execute("DROP TABLE IF EXISTS anonymised_students")
    conn.execute("CREATE TABLE anonymised_students (age_range TEXT, gender TEXT, region TEXT, grade TEXT)")
    for r in rows:
        conn.execute(
            "INSERT INTO anonymised_students VALUES (?, ?, ?, ?)",
            (r["age_range"], r["gender"], r["region"], r["grade"]),
        )
    conn.commit()
    conn.close()


students = make_fake_students()
save_csv("anonymize/raw_students.csv", students)
print("Raw example:", students[0])

rows = generalise(students)
kept, removed = apply_k_anonymity(rows)
smallest = min(Counter(group_of(r) for r in kept).values())
print(f"Kept {len(kept)} rows, removed {removed} rows in groups smaller than {K}")
print(f"Smallest group size = {smallest}, so the data is {K}-anonymous: {smallest >= K}")

kept, removed_l = apply_l_diversity(kept)
grades = {}
for r in kept:
    grades.setdefault(group_of(r), set()).add(r["grade"])
fewest = min(len(g) for g in grades.values())
print(f"Kept {len(kept)} rows, removed {removed_l} more rows in groups with fewer than {L} different grades")
print(f"Fewest different grades in a group = {fewest}, so the data is {L}-diverse: {fewest >= L}")

save_csv("anonymize/anonymised_students.csv", kept)
print("Anonymised example:", kept[0])

load_into_app(kept)
print("Loaded into the app's database (table anonymised_students)")