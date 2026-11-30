import calendar
import time
from datetime import date, datetime, time as dt_time
import streamlit as st
from storage import save_user_data, create_task_dict
from scheduler import (
    sort_tasks_smart,
    find_overlapping_tasks,
    find_all_schedule_warnings,
    generate_free_slots,
    calculate_daily_streak,
    get_greeting_and_quote,
)
from styles import render_progress_ring


def _today_str():
    return date.today().isoformat()


# ---------------------------------------------------------
# 1. DASHBOARD
# ---------------------------------------------------------
def render_dashboard(username, display_name, user_data, dark_mode):
    tasks = user_data.get("tasks", [])
    today = _today_str()
    todays_tasks = [t for t in tasks if t.get("date") == today]

    completed_today = [t for t in todays_tasks if t["status"] == "Completed"]
    pending_today = [t for t in todays_tasks if t["status"] != "Completed"]
    in_progress_today = [t for t in todays_tasks if t["status"] == "In Progress"]
    upcoming_today = [t for t in todays_tasks if t["status"] == "Pending"]

    streak = calculate_daily_streak(tasks)
    today_focus_mins = sum(
        log["minutes"] for log in user_data.get("focus_logs", []) if log["date"] == today
    )
    goal_hours = float(user_data.get("daily_goal_hours", 4.0))
    goal_mins = max(1, int(goal_hours * 60))

    greeting, quote = get_greeting_and_quote()
    st.markdown(
        f"""
        <div class="ff-hero">
            <h2>{greeting}, {display_name}! 👋</h2>
            <p style="margin-top:0.4rem; opacity:0.95;">“{quote}”</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Celebrate when all of today's tasks are completed
    if todays_tasks and len(completed_today) == len(todays_tasks):
        if st.session_state.get("celebrated_date") != today:
            st.balloons()
            st.session_state["celebrated_date"] = today
        st.success("🎉 Amazing work! You have completed all of today's scheduled tasks!")

    # Top Summary Cards
    c1, c2, c3, c4, c5 = st.columns(5)
    cards = [
        (c1, "Today's Tasks", len(todays_tasks)),
        (c2, "Completed", len(completed_today)),
        (c3, "Pending", len(pending_today)),
        (c4, "Daily Streak", f"{streak} 🔥"),
        (c5, "Focus Time", f"{today_focus_mins}m"),
    ]
    for col, label, val in cards:
        with col:
            st.markdown(
                f"""
                <div class="ff-card">
                    <div class="ff-metric-label">{label}</div>
                    <div class="ff-metric-value">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Quick Actions
    st.markdown("#### ⚡ Quick Actions")
    qa1, qa2, qa3, qa4 = st.columns(4)
    if qa1.button("➕ Add Task", use_container_width=True):
        st.session_state["nav_page"] = "Task Management"
        st.rerun()
    if qa2.button("⏱️ Start Timer", use_container_width=True):
        st.session_state["nav_page"] = "Study Timer"
        st.rerun()
    if qa3.button("🔄 Reschedule", use_container_width=True):
        st.session_state["nav_page"] = "Rescheduling"
        st.rerun()
    if qa4.button("📊 View Reports", use_container_width=True):
        st.session_state["nav_page"] = "Reports & Insights"
        st.rerun()

    st.divider()

    # Daily Goal & Progress Rings
    g_col1, g_col2, g_col3 = st.columns([1.2, 1, 1])
    with g_col1:
        st.markdown("#### 🎯 Daily Focus Goal")
        new_goal = st.number_input(
            "Target Focus Hours Today",
            min_value=0.5,
            max_value=16.0,
            value=goal_hours,
            step=0.5,
        )
        if new_goal != goal_hours:
            user_data["daily_goal_hours"] = new_goal
            save_user_data(username, user_data)
            st.rerun()
        st.caption(f"Logged **{today_focus_mins} mins** of **{int(new_goal * 60)} mins** goal today.")

    task_pct = (len(completed_today) / len(todays_tasks) * 100) if todays_tasks else 0
    focus_pct = (today_focus_mins / goal_mins) * 100
    with g_col2:
        render_progress_ring(task_pct, "Tasks Completed", dark_mode)
    with g_col3:
        render_progress_ring(focus_pct, "Focus Goal Ring", dark_mode)

    st.divider()

    # Main Split: Left (Today's Tasks) | Right (Today's Schedule Grouped)
    left_col, right_col = st.columns([1.35, 1])

    with left_col:
        st.markdown("#### 📋 Today's Tasks")
        if not todays_tasks:
            st.info("No tasks scheduled for today. Click **Add Task** to plan your study session!")
        else:
            for t in sort_tasks_smart(todays_tasks):
                done = t["status"] == "Completed"
                with st.container(border=True):
                    top_r1, top_r2 = st.columns([0.8, 0.2])
                    title_fmt = f"~~{t['title']}~~" if done else f"**{t['title']}**"
                    top_r1.markdown(
                        f"{title_fmt}  \n"
                        f"<span class='ff-badge'>{t['subject']}</span> • `{t['priority']}` • 🕒 {t['start_time']} ({t['planned_minutes']}m)",
                        unsafe_allow_html=True,
                    )
                    if not done:
                        if top_r2.button("✓ Done", key=f"dash_done_{t['id']}"):
                            t["status"] = "Completed"
                            t["completed_date"] = today
                            save_user_data(username, user_data)
                            st.rerun()
                    else:
                        top_r2.markdown("✅")

    with right_col:
        st.markdown("#### 🗓️ Today's Schedule")
        groups = [
            ("🟢 Completed", completed_today),
            ("🟡 In Progress", in_progress_today),
            ("🔵 Upcoming", upcoming_today),
        ]
        for group_label, items in groups:
            st.markdown(f"**{group_label} ({len(items)})**")
            if not items:
                st.caption("None")
            else:
                for item in sorted(items, key=lambda x: x["start_time"]):
                    st.markdown(f"- `{item['start_time']}` — **{item['title']}** ({item['planned_minutes']}m)")


# ---------------------------------------------------------
# 2. TASK MANAGEMENT (CRUD + SUBTASKS)
# ---------------------------------------------------------
def render_task_management(username, user_data):
    st.markdown("### 📝 Task Management")
    tasks = user_data.get("tasks", [])

    with st.expander("➕ Add New Study Task", expanded=True):
        with st.form("add_task_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            title = c1.text_input("Task Title *", placeholder="e.g., Solve Calculus Chapter 4 Problems")
            subject = c2.text_input("Subject *", placeholder="e.g., Mathematics")

            c3, c4, c5 = st.columns(3)
            priority = c3.selectbox("Priority", ["High", "Medium", "Low"])
            deadline = c4.date_input("Deadline", value=date.today())
            sched_date = c5.date_input("Scheduled Date", value=date.today())

            c6, c7 = st.columns(2)
            start_t = c6.time_input("Start Time", value=dt_time(16, 0))
            planned_mins = c7.number_input("Planned Duration (minutes)", min_value=10, max_value=480, value=60, step=10)

            subtasks_raw = st.text_area(
                "Subtasks (optional, one per line)",
                placeholder="Read theory notes\nSolve 10 practice questions\nReview mistakes",
            )

            submitted = st.form_submit_button("Save Task", type="primary")
            if submitted:
                if not title.strip():
                    st.error("Task title cannot be empty.")
                elif deadline < sched_date:
                    st.error("Deadline cannot be earlier than the scheduled date.")
                else:
                    start_str = start_t.strftime("%H:%M")
                    clashes = find_overlapping_tasks(tasks, sched_date, start_str, planned_mins)
                    subtasks = [
                        {"title": line.strip(), "done": False}
                        for line in subtasks_raw.splitlines()
                        if line.strip()
                    ]
                    new_task = create_task_dict(
                        title, subject, priority, deadline, sched_date, start_str, planned_mins, subtasks
                    )
                    tasks.append(new_task)
                    user_data["tasks"] = tasks
                    save_user_data(username, user_data)
                    if clashes:
                        st.warning(f"Task saved, but it overlaps with: {', '.join(c['title'] for c in clashes)}")
                    else:
                        st.success("Task added successfully!")
                    st.rerun()

    st.divider()
    filter_status = st.selectbox("Filter Tasks", ["All", "Pending", "In Progress", "Completed"])
    filtered = [t for t in tasks if filter_status == "All" or t["status"] == filter_status]

    if not filtered:
        st.info("No tasks found in this view.")
        return

    for t in sort_tasks_smart(filtered):
        with st.container(border=True):
            col_info, col_actions = st.columns([0.72, 0.28])
            with col_info:
                st.markdown(
                    f"**{t['title']}**  <span class='ff-badge'>{t['subject']}</span> • "
                    f"Priority: **{t['priority']}** • Status: `{t['status']}`",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"📅 Scheduled: {t['date']} at {t['start_time']} | ⏳ Planned: {t['planned_minutes']}m | "
                    f"⏱️ Actual: {t['actual_minutes']}m | 🎯 Deadline: {t['deadline']}"
                )

                # Subtasks checklist
                if t.get("subtasks"):
                    for idx, sub in enumerate(t["subtasks"]):
                        checked = st.checkbox(
                            sub["title"],
                            value=sub["done"],
                            key=f"sub_{t['id']}_{idx}",
                        )
                        if checked != sub["done"]:
                            t["subtasks"][idx]["done"] = checked
                            save_user_data(username, user_data)

            with col_actions:
                if t["status"] != "Completed":
                    if st.button("✅ Complete", key=f"comp_{t['id']}", use_container_width=True):
                        t["status"] = "Completed"
                        t["completed_date"] = _today_str()
                        save_user_data(username, user_data)
                        st.rerun()
                if st.button("🗑️ Delete", key=f"del_{t['id']}", use_container_width=True):
                    user_data["tasks"] = [item for item in tasks if item["id"] != t["id"]]
                    save_user_data(username, user_data)
                    st.rerun()

            with st.expander("✏️ Edit Task"):
                with st.form(f"edit_form_{t['id']}"):
                    e_title = st.text_input("Title", value=t["title"])
                    ec1, ec2, ec3 = st.columns(3)
                    e_sub = ec1.text_input("Subject", value=t["subject"])
                    e_prio = ec2.selectbox(
                        "Priority",
                        ["High", "Medium", "Low"],
                        index=["High", "Medium", "Low"].index(t["priority"]),
                    )
                    e_stat = ec3.selectbox(
                        "Status",
                        ["Pending", "In Progress", "Completed"],
                        index=["Pending", "In Progress", "Completed"].index(t["status"]),
                    )
                    ec4, ec5, ec6 = st.columns(3)
                    e_date = ec4.date_input("Date", value=date.fromisoformat(t["date"]))
                    e_dead = ec5.date_input("Deadline", value=date.fromisoformat(t["deadline"]))
                    hh, mm = map(int, t["start_time"].split(":"))
                    e_time = ec6.time_input("Start Time", value=dt_time(hh, mm))
                    e_dur = st.number_input("Planned Duration (mins)", min_value=10, max_value=480, value=int(t["planned_minutes"]))

                    if st.form_submit_button("Update Task"):
                        if e_title.strip():
                            t["title"] = e_title.strip()
                            t["subject"] = e_sub.strip() or "General"
                            t["priority"] = e_prio
                            t["status"] = e_stat
                            if e_stat == "Completed" and not t.get("completed_date"):
                                t["completed_date"] = _today_str()
                            t["date"] = str(e_date)
                            t["deadline"] = str(e_dead)
                            t["start_time"] = e_time.strftime("%H:%M")
                            t["planned_minutes"] = int(e_dur)
                            save_user_data(username, user_data)
                            st.success("Task updated!")
                            st.rerun()


# ---------------------------------------------------------
# 3. SMART SCHEDULER
# ---------------------------------------------------------
def render_smart_scheduler(user_data):
    st.markdown("### 🧠 Smart Scheduler")
    st.caption("Tasks automatically prioritized by urgency (High → Low) and earliest deadline.")
    tasks = user_data.get("tasks", [])

    warnings = find_all_schedule_warnings(tasks)
    if warnings:
        st.error("⚠️ Overlapping Time Slots Detected:")
        for w in warnings:
            st.markdown(f"- {w}")
    else:
        st.success("✅ No overlapping time slots found in your active schedule.")

    active_tasks = [t for t in tasks if t["status"] != "Completed"]
    if not active_tasks:
        st.info("No pending tasks to order. Add tasks in Task Management.")
        return

    ordered = sort_tasks_smart(active_tasks)
    for rank, t in enumerate(ordered, start=1):
        st.markdown(
            f"""
            <div class="ff-card">
                <strong>#{rank} • {t['title']}</strong> <span class="ff-badge">{t['priority']}</span><br/>
                <small>Subject: {t['subject']} | Scheduled: {t['date']} at {t['start_time']} ({t['planned_minutes']}m) | Deadline: {t['deadline']}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------
# 4. TIME TRACKING
# ---------------------------------------------------------
def render_time_tracking(username, user_data):
    st.markdown("### ⏳ Time Tracking & Duration Control")
    tasks = user_data.get("tasks", [])
    if not tasks:
        st.info("No tasks available yet. Create a task first.")
        return

    task_map = {f"{t['title']} ({t['subject']}) [{t['status']}]": t for t in tasks}
    selected_label = st.selectbox("Select a Task", list(task_map.keys()))
    task = task_map[selected_label]

    planned = int(task["planned_minutes"])
    actual = int(task["actual_minutes"])
    remaining = max(0, planned - actual)
    pct = min(100, int((actual / max(1, planned)) * 100))

    c1, c2, c3 = st.columns(3)
    c1.metric("Planned Time", f"{planned} mins")
    c2.metric("Actual Logged", f"{actual} mins")
    c3.metric("Remaining Time", f"{remaining} mins")

    st.progress(pct / 100.0, text=f"Completion Progress: {pct}%")

    col_log, col_ext = st.columns(2)
    with col_log:
        st.markdown("#### Log Study Minutes")
        add_mins = st.number_input("Minutes Studied", min_value=5, max_value=300, value=25, step=5)
        if st.button("➕ Record Actual Time", type="primary"):
            task["actual_minutes"] += int(add_mins)
            if task["status"] == "Pending":
                task["status"] = "In Progress"
            user_data.setdefault("focus_logs", []).append(
                {"date": _today_str(), "minutes": int(add_mins), "task_id": task["id"]}
            )
            save_user_data(username, user_data)
            st.success(f"Added {add_mins} minutes to '{task['title']}'!")
            st.rerun()

    with col_ext:
        st.markdown("#### Extend Planned Duration")
        extra_mins = st.number_input("Extra Minutes Needed", min_value=10, max_value=240, value=30, step=10)
        if st.button("⏱️ Extend Task Duration"):
            task["planned_minutes"] += int(extra_mins)
            save_user_data(username, user_data)
            st.success(f"Extended planned duration by {extra_mins} minutes!")
            st.rerun()


# ---------------------------------------------------------
# 5. RESCHEDULING
# ---------------------------------------------------------
def render_rescheduling(username, user_data):
    st.markdown("### 🔄 Smart Rescheduling")
    tasks = [t for t in user_data.get("tasks", []) if t["status"] != "Completed"]
    if not tasks:
        st.info("No pending tasks to reschedule.")
        return

    task_map = {f"{t['title']} (Current: {t['date']} {t['start_time']}, {t['planned_minutes']}m | Deadline: {t['deadline']})": t for t in tasks}
    selected_label = st.selectbox("1. Choose task to reschedule", list(task_map.keys()))
    task = task_map[selected_label]

    st.markdown("#### 2. When are you free?")
    fc1, fc2, fc3 = st.columns(3)
    free_date = fc1.date_input("Free Date", value=date.fromisoformat(task["date"]))
    free_start = fc2.time_input("Free From", value=dt_time(14, 0))
    free_end = fc3.time_input("Free Until", value=dt_time(18, 0))

    if free_end <= free_start:
        st.error("End time must be after start time.")
        return

    slots, err = generate_free_slots(
        user_data.get("tasks", []),
        free_date,
        free_start.strftime("%H:%M"),
        free_end.strftime("%H:%M"),
        task["planned_minutes"],
        task["deadline"],
        ignore_task_id=task["id"],
    )

    if err:
        st.warning(err)
        return

    if not slots:
        st.warning("No slots fit inside that window.")
        return

    slot_options = []
    for s in slots:
        tag = f"⚠️ Clash with {', '.join(s['clash_titles'])}" if s["has_clash"] else "✅ Clash-Free"
        slot_options.append(f"{s['date']} | {s['start_time']} - {s['end_time']} ({tag})")

    chosen_idx = st.selectbox("3. Pick a time slot", range(len(slot_options)), format_func=lambda i: slot_options[i])
    chosen_slot = slots[chosen_idx]

    if chosen_slot["has_clash"]:
        st.warning("Note: Your selected slot overlaps with another task.")

    if st.button("✅ Confirm Reschedule", type="primary"):
        task["date"] = chosen_slot["date"]
        task["start_time"] = chosen_slot["start_time"]
        save_user_data(username, user_data)
        st.success(f"Rescheduled '{task['title']}' to {chosen_slot['date']} at {chosen_slot['start_time']}!")
        st.rerun()


# ---------------------------------------------------------
# 6. STUDY TIMER
# ---------------------------------------------------------
def render_study_timer(username, user_data):
    st.markdown("### ⏱️ Focus & Break Study Timer")
    tasks = [t for t in user_data.get("tasks", []) if t["status"] != "Completed"]

    # Initialize timer state
    if "timer_running" not in st.session_state:
        st.session_state.timer_running = False
    if "timer_mode" not in st.session_state:
        st.session_state.timer_mode = "Focus"
    if "timer_remaining" not in st.session_state:
        st.session_state.timer_remaining = 25 * 60
    if "timer_target_mins" not in st.session_state:
        st.session_state.timer_target_mins = 25

    col_cfg1, col_cfg2, col_cfg3 = st.columns(3)
    mode = col_cfg1.selectbox("Session Type", ["Focus", "Short Break", "Long Break"])
    default_mins = 25 if mode == "Focus" else (5 if mode == "Short Break" else 15)
    custom_mins = col_cfg2.number_input("Duration (mins)", min_value=1, max_value=120, value=default_mins)

    task_options = ["None (General Focus)"] + [f"{t['id']} | {t['title']}" for t in tasks]
    chosen_task_str = col_cfg3.selectbox("Link to Task", task_options)

    if not st.session_state.timer_running and st.session_state.timer_mode != mode:
        st.session_state.timer_mode = mode
        st.session_state.timer_target_mins = custom_mins
        st.session_state.timer_remaining = custom_mins * 60

    # Ambient Sound Generator (Web Audio API Rain / White Noise)
    sound_choice = st.radio("🎧 Ambient Focus Audio", ["Off", "White Noise", "Gentle Rain"], horizontal=True)
    if sound_choice != "Off":
        noise_type = "rain" if sound_choice == "Gentle Rain" else "white"
        st.components.v1.html(
            f"""
            <script>
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            const bufferSize = 2 * ctx.sampleRate;
            const noiseBuffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
            const output = noiseBuffer.getChannelData(0);
            for (let i = 0; i < bufferSize; i++) {{
                output[i] = Math.random() * 2 - 1;
            }}
            const whiteNoise = ctx.createBufferSource();
            whiteNoise.buffer = noiseBuffer;
            whiteNoise.loop = true;

            const filter = ctx.createBiquadFilter();
            filter.type = "lowpass";
            filter.frequency.value = "{noise_type}" === "rain" ? 450 : 1800;

            const gainNode = ctx.createGain();
            gainNode.gain.value = 0.06;

            whiteNoise.connect(filter);
            filter.connect(gainNode);
            gainNode.connect(ctx.destination);
            whiteNoise.start(0);
            </script>
            <div style="font-size:13px; color:#635bff;">🔊 Playing {sound_choice} in browser...</div>
            """,
            height=30,
        )

    mins_left = st.session_state.timer_remaining // 60
    secs_left = st.session_state.timer_remaining % 60
    st.markdown(
        f"""
        <div class="ff-hero" style="text-align:center;">
            <p>{st.session_state.timer_mode} Session</p>
            <h1 style="font-size:4rem; letter-spacing:0.05em;">{mins_left:02d}:{secs_left:02d}</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    b1, b2, b3, b4 = st.columns(4)
    if b1.button("▶️ Start", type="primary", use_container_width=True):
        if st.session_state.timer_remaining <= 0:
            st.session_state.timer_remaining = custom_mins * 60
        st.session_state.timer_target_mins = custom_mins
        st.session_state.timer_running = True
        st.rerun()

    if b2.button("⏸️ Pause", use_container_width=True):
        st.session_state.timer_running = False
        st.rerun()

    if b3.button("🔄 Reset", use_container_width=True):
        st.session_state.timer_running = False
        st.session_state.timer_target_mins = custom_mins
        st.session_state.timer_remaining = custom_mins * 60
        st.rerun()

    if b4.button("💾 Log Completed Session", use_container_width=True):
        elapsed_mins = max(1, st.session_state.timer_target_mins - (st.session_state.timer_remaining // 60))
        _credit_focus_session(username, user_data, chosen_task_str, elapsed_mins)
        st.session_state.timer_running = False
        st.session_state.timer_remaining = custom_mins * 60
        st.success(f"Logged {elapsed_mins} focus minutes!")
        st.rerun()

    if st.session_state.timer_running:
        if st.session_state.timer_remaining > 0:
            time.sleep(1)
            st.session_state.timer_remaining -= 1
            st.rerun()
        else:
            st.session_state.timer_running = False
            if st.session_state.timer_mode == "Focus":
                _credit_focus_session(username, user_data, chosen_task_str, st.session_state.timer_target_mins)
            st.balloons()
            st.success("⏰ Session finished!")


def _credit_focus_session(username, user_data, chosen_task_str, minutes):
    """Save focus log and add minutes to the selected task if linked."""
    task_id = None
    if chosen_task_str != "None (General Focus)":
        task_id = chosen_task_str.split(" | ")[0]
        for t in user_data.get("tasks", []):
            if t["id"] == task_id:
                t["actual_minutes"] += int(minutes)
                if t["status"] == "Pending":
                    t["status"] = "In Progress"
                break

    user_data.setdefault("focus_logs", []).append(
        {"date": _today_str(), "minutes": int(minutes), "task_id": task_id}
    )
    save_user_data(username, user_data)


# ---------------------------------------------------------
# 7. DAILY PLANNER & CALENDAR
# ---------------------------------------------------------
def render_planner_calendar(user_data):
    st.markdown("### 📅 Daily Planner & Monthly Calendar")
    tasks = user_data.get("tasks", [])

    c_year, c_month = st.columns(2)
    today = date.today()
    year = c_year.number_input("Year", min_value=2024, max_value=2035, value=today.year)
    month = c_month.selectbox(
        "Month",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: calendar.month_name[m],
    )

    # Color legend
    st.markdown(
        "Color Legend: 🔴 `High Priority` &nbsp;|&nbsp; 🟡 `Medium Priority` &nbsp;|&nbsp; 🟢 `Low Priority` &nbsp;|&nbsp; ✅ `Completed`"
    )

    cal = calendar.monthcalendar(int(year), int(month))
    days_header = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    cols = st.columns(7)
    for i, d_name in enumerate(days_header):
        cols[i].markdown(f"**{d_name}**")

    for week in cal:
        w_cols = st.columns(7)
        for idx, day_num in enumerate(week):
            with w_cols[idx]:
                if day_num == 0:
                    st.markdown("&nbsp;")
                else:
                    iso_d = f"{int(year):04d}-{int(month):02d}-{day_num:02d}"
                    day_tasks = [t for t in tasks if t["date"] == iso_d]
                    badges = ""
                    for dt_item in day_tasks[:3]:
                        if dt_item["status"] == "Completed":
                            dot = "✅"
                        elif dt_item["priority"] == "High":
                            dot = "🔴"
                        elif dt_item["priority"] == "Medium":
                            dot = "🟡"
                        else:
                            dot = "🟢"
                        badges += f"<div style='font-size:0.72rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{dot} {dt_item['title']}</div>"
                    if len(day_tasks) > 3:
                        badges += f"<div style='font-size:0.7rem;'>+{len(day_tasks)-3} more</div>"

                    st.markdown(
                        f"""
                        <div class="ff-card" style="min-height:92px; padding:0.45rem;">
                            <strong>{day_num}</strong>
                            {badges}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    st.divider()
    inspect_date = st.date_input("📌 Inspect Daily Schedule for Date", value=today)
    day_list = sorted([t for t in tasks if t["date"] == str(inspect_date)], key=lambda x: x["start_time"])
    if not day_list:
        st.info(f"No tasks scheduled on {inspect_date}.")
    else:
        for item in day_list:
            st.markdown(
                f"- `{item['start_time']}` — **{item['title']}** ({item['subject']}) • `{item['priority']}` • `{item['status']}`"
            )