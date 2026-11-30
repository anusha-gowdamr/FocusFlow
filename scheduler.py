from datetime import datetime, date, timedelta

PRIORITY_RANK = {"High": 1, "Medium": 2, "Low": 3}


def _to_minutes(time_str):
    """Convert 'HH:MM' string into total minutes from midnight."""
    hh, mm = map(int, time_str.split(":"))
    return hh * 60 + mm


def _from_minutes(total_mins):
    """Convert minutes from midnight back to 'HH:MM'."""
    hh = (total_mins // 60) % 24
    mm = total_mins % 60
    return f"{hh:02d}:{mm:02d}"


def sort_tasks_smart(tasks):
    """Order tasks by priority (High -> Low), then earliest deadline, then start time."""
    return sorted(
        tasks,
        key=lambda t: (
            PRIORITY_RANK.get(t.get("priority", "Medium"), 2),
            t.get("deadline", "9999-12-31"),
            t.get("date", "9999-12-31"),
            t.get("start_time", "23:59"),
        ),
    )


def find_overlapping_tasks(tasks, target_date, start_time, duration_mins, ignore_task_id=None):
    """Return list of existing tasks on target_date that overlap the given time slot."""
    new_start = _to_minutes(start_time)
    new_end = new_start + int(duration_mins)
    clashes = []

    for task in tasks:
        if task.get("id") == ignore_task_id:
            continue
        if task.get("status") == "Completed":
            continue
        if task.get("date") != str(target_date):
            continue

        t_start = _to_minutes(task["start_time"])
        t_end = t_start + int(task["planned_minutes"])

        # Overlap condition: startA < endB and startB < endA
        if new_start < t_end and t_start < new_end:
            clashes.append(task)

    return clashes


def find_all_schedule_warnings(tasks):
    """Scan all active tasks and return human-readable clash warnings."""
    warnings = []
    active = [t for t in tasks if t.get("status") != "Completed"]
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i], active[j]
            if a["date"] == b["date"]:
                a_start = _to_minutes(a["start_time"])
                a_end = a_start + int(a["planned_minutes"])
                b_start = _to_minutes(b["start_time"])
                b_end = b_start + int(b["planned_minutes"])
                if a_start < b_end and b_start < a_end:
                    warnings.append(
                        f"**{a['date']}**: '{a['title']}' ({a['start_time']}) overlaps with '{b['title']}' ({b['start_time']})."
                    )
    return warnings


def generate_free_slots(tasks, free_date, free_start, free_end, task_duration, deadline_str, ignore_task_id=None):
    """
    Generate valid candidate slots inside the student's free window,
    checking for clashes and deadline fit.
    """
    start_m = _to_minutes(free_start)
    end_m = _to_minutes(free_end)
    dur = int(task_duration)

    if end_m - start_m < dur:
        return [], "Your selected free window is shorter than the task's planned duration."

    if str(free_date) > str(deadline_str):
        return [], f"Selected date ({free_date}) is after the task deadline ({deadline_str})."

    slots = []
    cursor = start_m
    while cursor + dur <= end_m:
        slot_start = _from_minutes(cursor)
        slot_end = _from_minutes(cursor + dur)
        clashes = find_overlapping_tasks(tasks, free_date, slot_start, dur, ignore_task_id=ignore_task_id)
        slots.append(
            {
                "date": str(free_date),
                "start_time": slot_start,
                "end_time": slot_end,
                "has_clash": len(clashes) > 0,
                "clash_titles": [c["title"] for c in clashes],
            }
        )
        cursor += 30  # Step in 30-minute increments

    return slots, ""


def calculate_daily_streak(tasks):
    """Count consecutive days (ending today or yesterday) with >= 1 completed task."""
    completed_days = {
        t["completed_date"]
        for t in tasks
        if t.get("status") == "Completed" and t.get("completed_date")
    }
    if not completed_days:
        return 0

    today = date.today()
    check_day = today if today.isoformat() in completed_days else today - timedelta(days=1)

    streak = 0
    while check_day.isoformat() in completed_days:
        streak += 1
        check_day -= timedelta(days=1)
    return streak


def get_greeting_and_quote():
    """Return time-of-day greeting and a student motivational quote."""
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good Morning"
    elif hour < 17:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"

    quotes = [
        "Small focused blocks every day beat last-minute cramming.",
        "Discipline is choosing what you want most over what you want right now.",
        "One completed task builds momentum for the next.",
        "Focus on progress, not perfection.",
        "Your future self will thank you for the focus session you start today.",
    ]
    quote = quotes[date.today().toordinal() % len(quotes)]
    return greeting, quote