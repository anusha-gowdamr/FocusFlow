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


def _format_12h(time_str):
    """Convert 'HH:MM' (24h) to readable 'HH:MM AM/PM'."""
    hh, mm = map(int, time_str.split(":"))
    suffix = "AM" if hh < 12 else "PM"
    hh12 = hh % 12 or 12
    return f"{hh12:02d}:{mm:02d} {suffix}"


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
        cursor += 30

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


def generate_exam_study_planner(
    exams,
    tasks,
    hours_per_subject,
    start_date=None,
    daily_cap_hours=4.0,
    daily_start_time="09:00",
    break_mins=15,
):
    """
    Build a day-by-day study plan for ALL pending tasks added in Task Management,
    assigning exact clock time slots (start_time - end_time) to every session.
    """
    if start_date is None:
        start_date = date.today()

    # Map upcoming exam dates by subject (lowercase key)
    exam_map = {}
    for ex in exams:
        ex_dt = date.fromisoformat(ex["exam_date"])
        if ex_dt >= start_date:
            subj_key = ex.get("subject", "General").strip().lower()
            if subj_key not in exam_map or ex_dt < exam_map[subj_key]["date"]:
                exam_map[subj_key] = {
                    "name": ex["name"],
                    "subject": ex["subject"],
                    "date": ex_dt,
                }

    # Gather ALL pending/in-progress tasks the student added
    pending_by_subject = {}
    subject_display_names = {}
    for t in tasks:
        if t.get("status") == "Completed":
            continue
        subj_name = t.get("subject", "General").strip() or "General"
        subj_key = subj_name.lower()
        subject_display_names[subj_key] = subj_name

        remaining_mins = max(15, int(t["planned_minutes"]) - int(t.get("actual_minutes", 0)))
        task_deadline = date.fromisoformat(t["deadline"])

        if subj_key in exam_map:
            target_date = min(exam_map[subj_key]["date"], task_deadline)
            exam_label = exam_map[subj_key]["name"]
        else:
            target_date = task_deadline
            exam_label = "Regular Task"

        pending_by_subject.setdefault(subj_key, []).append(
            {
                "task_id": t["id"],
                "title": t["title"],
                "subject": subj_name,
                "priority": t.get("priority", "Medium"),
                "remaining_mins": remaining_mins,
                "target_date": target_date,
                "exam_label": exam_label,
                "has_exam": subj_key in exam_map,
            }
        )

    if not pending_by_subject:
        return [], ["No pending tasks found in Task Management. Add tasks first to generate a study planner."]

    # Sort tasks inside each subject: priority (High -> Low), then earliest target date
    for subj_key in pending_by_subject:
        pending_by_subject[subj_key].sort(
            key=lambda x: (PRIORITY_RANK.get(x["priority"], 2), x["target_date"])
        )

    # Order subjects: exam subjects first (nearest exam), then non-exam subjects (nearest deadline)
    def _subject_sort_key(subj_key):
        has_exam = 0 if subj_key in exam_map else 1
        earliest_target = min(t["target_date"] for t in pending_by_subject[subj_key])
        return (has_exam, earliest_target)

    sorted_subject_keys = sorted(pending_by_subject.keys(), key=_subject_sort_key)

    plan = []
    warnings = []
    daily_used = {}
    daily_cap_mins = int(daily_cap_hours * 60)

    for subj_key in sorted_subject_keys:
        subj_name = subject_display_names[subj_key]
        subj_tasks = pending_by_subject[subj_key]
        subj_daily_mins = int(hours_per_subject.get(subj_name, 1.0) * 60)

        if subj_daily_mins <= 0:
            warnings.append(f"Skipped **{subj_name}** because study hours were set to 0.")
            continue

        max_target = max(t["target_date"] for t in subj_tasks)
        end_day = max(max_target, start_date + timedelta(days=7))
        days_available = (end_day - start_date).days + 1

        task_idx = 0
        for d_offset in range(days_available):
            if task_idx >= len(subj_tasks):
                break
            curr_day = start_date + timedelta(days=d_offset)
            day_iso = curr_day.isoformat()
            already_used = daily_used.get(day_iso, 0)
            budget_left_today = min(subj_daily_mins, daily_cap_mins - already_used)

            while budget_left_today >= 15 and task_idx < len(subj_tasks):
                curr_task = subj_tasks[task_idx]
                alloc = min(budget_left_today, curr_task["remaining_mins"])

                plan.append(
                    {
                        "date": day_iso,
                        "subject": curr_task["subject"],
                        "task_id": curr_task["task_id"],
                        "title": curr_task["title"],
                        "minutes": alloc,
                        "exam": curr_task["exam_label"],
                    }
                )
                curr_task["remaining_mins"] -= alloc
                budget_left_today -= alloc
                daily_used[day_iso] = daily_used.get(day_iso, 0) + alloc

                if curr_task["remaining_mins"] <= 0:
                    task_idx += 1

        if task_idx < len(subj_tasks):
            leftover = len(subj_tasks) - task_idx
            warnings.append(
                f"Not enough daily hours for **{subj_name}**: {leftover} task(s) could not fit before {end_day}. Increase daily study hours."
            )

    # Sort by date and subject, then assign exact clock time slots for each day
    plan.sort(key=lambda x: (x["date"], x["subject"]))

    base_start_mins = _to_minutes(daily_start_time)
    day_cursors = {}
    for item in plan:
        d_iso = item["date"]
        cur = day_cursors.get(d_iso, base_start_mins)
        end_cur = cur + int(item["minutes"])

        start_24 = _from_minutes(cur)
        end_24 = _from_minutes(end_cur)

        item["start_time"] = start_24
        item["end_time"] = end_24
        item["time_slot"] = f"{_format_12h(start_24)} - {_format_12h(end_24)}"

        # Add break time before the next session on the same day
        day_cursors[d_iso] = end_cur + int(break_mins)

    return plan, warnings