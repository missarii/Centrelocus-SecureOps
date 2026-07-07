#!/usr/bin/env python3
import datetime
import random
from collections import Counter

total_commits = 86
start_date = datetime.datetime(2026, 7, 7, 8, 0, 0)
end_date = datetime.datetime(2026, 12, 2, 20, 0, 0)
available_hours = list(range(8, 20))
available_minutes = list(range(0, 60, 5))

random.seed(42)

all_dates = []
day = start_date.date()
end_day = end_date.date()

while day <= end_day:
    num_commits_today = random.randint(0, 7) if (day != start_date.date() and day != end_day.date()) else 1
    if num_commits_today == 0:
        day += datetime.timedelta(days=1)
        continue
    for _ in range(num_commits_today):
        hour = random.choice(available_hours)
        minute = random.choice(available_minutes)
        ts = datetime.datetime.combine(day, datetime.time(hour, minute, 0))
        if ts >= start_date and ts <= end_date:
            all_dates.append(ts)
    day += datetime.timedelta(days=1)

all_dates.sort()
while len(all_dates) > total_commits:
    all_dates.pop(random.randint(0, len(all_dates)-1))
while len(all_dates) < total_commits:
    day = start_date.date() + datetime.timedelta(days=random.randint(0, 148))
    hour = random.choice(available_hours)
    minute = random.choice(available_minutes)
    ts = datetime.datetime.combine(day, datetime.time(hour, minute, 0))
    if ts >= start_date and ts <= end_date and ts not in all_dates:
        all_dates.append(ts)

all_dates.sort()

print(f"FIRST: {all_dates[0]}")
print(f"LAST: {all_dates[-1]}")
print(f"TOTAL: {len(all_dates)}")

day_counts = Counter(d.date() for d in all_dates)
max_per_day = max(day_counts.values())
print(f"MAX PER DAY: {max_per_day}")
print("FAIL" if max_per_day > 7 else "PASS")

for d in all_dates:
    print(d.isoformat())