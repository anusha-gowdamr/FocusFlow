import uuid
from datetime import date, timedelta, time as dt_time
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from storage import save_user_data
from scheduler import calculate_daily_streak, generate_exam_study_planner


def _today():
    return date.today()


# ---------------------------------------------------------
# 8. REMINDERS, EXAM COUNTDOWN & AUTO STUDY PLANNER
# ---------------------------------------------------------
def render_reminders_exams(username, user_data):
    st.markdown("### 🔔 Reminders & Exam Countdown")
    tasks = user_data.get("tasks", [])
    exams = user_data.setdefault("exams", [])
    today = _today()

    # --- IN-APP ALERTS FOR UPCOMING / OVERDUE TASKS ---
    st.markdown("#### 🚨 In-App Task & Deadline Alerts")
    active_tasks = [t for t in tasks if t["status"] != "Completed"]
    overdue = [t for t in active_tasks if date.fromisoformat(t["deadline"]) < today]
    due_soon = [
        t
        for t in active_tasks
        if 0 <= (date.fromisoformat(t["deadline"]) - today).days <= 2
    ]

    if overdue:
        for t in overdue:
            days_late = (today - date.fromisoformat(t["deadline"])).days
            st.error(
                f"**Overdue by {days_late}d:** '{t['title']}' ({t['subject']}) — Deadline was {t['deadline']}"
            )
    if due_soon:
        for t in due_soon:
            days_left = (date.fromisoformat(t["deadline"]) - today).days
            label = "Due Today!" if days_left == 0 else f"Due in {days_left} day(s)"
            st.warning(
                f"**{label}** '{t['title']}' ({t['subject']}) — Scheduled {t['date']} at {t['start_time']}"
            )
    if not overdue and not due_soon:
        st.success("✅ No urgent or overdue task deadlines in the next 48 hours!")

    st.divider()

    # --- EXAM COUNTDOWN & SYLLABUS TOPICS ---
    st.markdown("#### 📚 Exam Countdown & Pending Topics")
    with st.expander("➕ Add Upcoming Exam", expanded=not bool(exams)):
        with st.form("add_exam_form", clear_on_submit=True):
            ec1, ec2 = st.columns(2)
            exam_name = ec1.text_input("Exam Name *", placeholder="e.g., Data Structures Mid-Sem")
            exam_subject = ec2.text_input("Subject *", placeholder="e.g., Computer Science")
            exam_date = st.date_input("Exam Date", value=today + timedelta(days=14))
            topics_raw = st.text_area(
                "Syllabus Topics to Revise (one per line)",
                placeholder="Trees & Graphs\nDynamic Programming\nSorting Algorithms",
            )
            if st.form_submit_button("Save Exam", type="primary"):
                if not exam_name.strip():
                    st.error("Please enter an exam name.")
                else:
                    topics = [
                        {"name": line.strip(), "revised": False}
                        for line in topics_raw.splitlines()
                        if line.strip()
                    ]
                    exams.append(
                        {
                            "id": str(uuid.uuid4())[:8],
                            "name": exam_name.strip(),
                            "subject": exam_subject.strip() or "General",
                            "exam_date": str(exam_date),
                            "topics": topics,
                        }
                    )
                    save_user_data(username, user_data)
                    st.success("Exam added to countdown!")
                    st.rerun()

    if not exams:
        st.info("No exams added yet. Add your upcoming tests above to track days left and syllabus topics.")
    else:
        for ex in sorted(exams, key=lambda x: x["exam_date"]):
            ex_dt = date.fromisoformat(ex["exam_date"])
            days_left = (ex_dt - today).days
            pending_topics = [tp for tp in ex.get("topics", []) if not tp["revised"]]

            if days_left < 0:
                badge_text = f"Completed ({abs(days_left)}d ago)"
            elif days_left == 0:
                badge_text = "🔥 EXAM IS TODAY!"
            else:
                badge_text = f"⏳ {days_left} day(s) left"

            with st.container(border=True):
                c_left, c_right = st.columns([0.82, 0.18])
                c_left.markdown(
                    f"**{ex['name']}** <span class='ff-badge'>{ex['subject']}</span> • "
                    f"Date: `{ex['exam_date']}` • **{badge_text}** • Pending Topics: **{len(pending_topics)}**",
                    unsafe_allow_html=True,
                )
                if c_right.button("🗑️ Remove", key=f"del_ex_{ex['id']}", use_container_width=True):
                    user_data["exams"] = [item for item in exams if item["id"] != ex["id"]]
                    save_user_data(username, user_data)
                    st.rerun()

                if ex.get("topics"):
                    for idx, tp in enumerate(ex["topics"]):
                        checked = st.checkbox(
                            tp["name"],
                            value=tp["revised"],
                            key=f"ex_tp_{ex['id']}_{idx}",
                        )
                        if checked != tp["revised"]:
                            ex["topics"][idx]["revised"] = checked
                            save_user_data(username, user_data)
                            st.rerun()

    # --- AUTOMATIC STUDY PLANNER (ALL ADDED TASKS + CLOCK TIME SLOTS) ---
    st.divider()
    st.markdown("#### 🗓️ Auto Study Planner (All Your Added Tasks)")
    st.caption(
        "Tell FocusFlow your daily study start time, break duration, and hours per subject. "
        "It builds a day-by-day timetable with exact time slots for **every pending task you added**."
    )

    upcoming_exams = [
        ex for ex in exams if date.fromisoformat(ex["exam_date"]) >= today
    ]
    pending_tasks = [t for t in tasks if t.get("status") != "Completed"]

    if not pending_tasks:
        st.info("No pending tasks found in Task Management. Add your tasks first to generate a study planner.")
        return

    with st.container(border=True):
        t_col1, t_col2, t_col3 = st.columns([1.4, 1, 1])
        daily_cap = t_col1.slider(
            "Maximum total study hours per day",
            min_value=1.0,
            max_value=12.0,
            value=4.0,
            step=0.5,
        )
        start_time_input = t_col2.time_input(
            "Daily Study Start Time",
            value=dt_time(9, 0),
        )
        break_mins_input = t_col3.number_input(
            "Break Between Sessions (mins)",
            min_value=0,
            max_value=60,
            value=15,
            step=5,
        )

        st.markdown("**How many hours per day can you spend on each subject?**")
        hours_per_subject = {}
        unique_subjects = sorted({t.get("subject", "General").strip() or "General" for t in pending_tasks})
        cols = st.columns(min(3, len(unique_subjects)))
        for idx, subj in enumerate(unique_subjects):
            with cols[idx % len(cols)]:
                hours_per_subject[subj] = st.number_input(
                    f"{subj} (hrs/day)",
                    min_value=0.0,
                    max_value=8.0,
                    value=1.5,
                    step=0.5,
                    key=f"planner_hrs_{subj}",
                )

        if st.button("✨ Generate Study Planner", type="primary", use_container_width=True):
            plan, warnings = generate_exam_study_planner(
                upcoming_exams,
                tasks,
                hours_per_subject,
                start_date=today,
                daily_cap_hours=daily_cap,
                daily_start_time=start_time_input.strftime("%H:%M"),
                break_mins=int(break_mins_input),
            )
            st.session_state["generated_exam_plan"] = plan
            st.session_state["generated_exam_warnings"] = warnings

    if "generated_exam_plan" in st.session_state:
        plan = st.session_state["generated_exam_plan"]
        warnings = st.session_state.get("generated_exam_warnings", [])

        for w in warnings:
            st.warning(w)

        if not plan:
            st.info("No study sessions could be scheduled. Check your daily study hour settings above.")
        else:
            st.success(f"Generated **{len(plan)} study session(s)** from all your pending tasks!")
            grouped = {}
            for item in plan:
                grouped.setdefault(item["date"], []).append(item)

            for d_iso, sessions in grouped.items():
                total_m = sum(s["minutes"] for s in sessions)
                with st.expander(
                    f"📅 {d_iso} — Total: {round(total_m/60, 1)} hrs ({len(sessions)} session(s))",
                    expanded=True,
                ):
                    for s in sessions:
                        st.markdown(
                            f"- 🕒 **`{s['time_slot']}`** — **{s['title']}** <span class='ff-badge'>{s['subject']}</span> "
                            f"• `{s['minutes']} mins` *({s['exam']})*",
                            unsafe_allow_html=True,
                        )

            if st.button("💾 Apply First Scheduled Date to My Tasks"):
                first_slot_map = {}
                for s in plan:
                    if s["task_id"] not in first_slot_map:
                        first_slot_map[s["task_id"]] = (s["date"], s["start_time"])
                for t in user_data.get("tasks", []):
                    if t["id"] in first_slot_map:
                        t["date"], t["start_time"] = first_slot_map[t["id"]]
                save_user_data(username, user_data)
                st.success("Updated your tasks with their first planned dates and time slots! Check your Dashboard and Calendar.")
                st.rerun()


# ---------------------------------------------------------
# 9. REPORTS AND INSIGHTS
# ---------------------------------------------------------
def render_reports_insights(user_data):
    st.markdown("### 📊 Study Reports & Productivity Insights")
    tasks = user_data.get("tasks", [])
    logs = user_data.get("focus_logs", [])

    if not tasks and not logs:
        st.info("No study logs or tasks recorded yet. Complete a task or run the Study Timer to unlock analytics!")
        return

    streak = calculate_daily_streak(tasks)
    total_focus_hrs = round(sum(l["minutes"] for l in logs) / 60.0, 2)
    completed_tasks = [t for t in tasks if t["status"] == "Completed"]
    completion_rate = int((len(completed_tasks) / len(tasks)) * 100) if tasks else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Focus Hours", f"{total_focus_hrs} hrs")
    m2.metric("Tasks Completed", f"{len(completed_tasks)} / {len(tasks)}")
    m3.metric("Completion Rate", f"{completion_rate}%")
    m4.metric("Current Streak", f"{streak} days 🔥")

    st.divider()

    # --- 1. DAILY STUDY HOURS CHART ---
    st.markdown("#### 📈 Daily Study Hours (Last 14 Days)")
    today = _today()
    last_14 = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
    daily_mins_map = {d: 0 for d in last_14}
    for log in logs:
        if log["date"] in daily_mins_map:
            daily_mins_map[log["date"]] += int(log["minutes"])

    df_daily = pd.DataFrame(
        {
            "Date": list(daily_mins_map.keys()),
            "Study Hours": [round(m / 60.0, 2) for m in daily_mins_map.values()],
        }
    )
    fig_daily = px.bar(
        df_daily,
        x="Date",
        y="Study Hours",
        color_discrete_sequence=["#635bff"],
    )
    fig_daily.update_layout(height=300, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_daily, use_container_width=True)

    # --- 2. GITHUB-STYLE STUDY HEATMAP (LAST 12 WEEKS) ---
    st.markdown("#### 🟩 GitHub-Style Study Consistency Heatmap (Last 12 Weeks)")
    all_day_mins = {}
    for log in logs:
        all_day_mins[log["date"]] = all_day_mins.get(log["date"], 0) + int(log["minutes"])
    for t in completed_tasks:
        cd = t.get("completed_date")
        if cd:
            all_day_mins[cd] = all_day_mins.get(cd, 0) + 15

    start_sunday = today - timedelta(days=(today.weekday() + 1) % 7 + 77)
    z_matrix = [[0 for _ in range(12)] for _ in range(7)]
    hover_matrix = [["" for _ in range(12)] for _ in range(7)]
    day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

    for w in range(12):
        for d in range(7):
            cell_date = start_sunday + timedelta(days=w * 7 + d)
            iso_c = cell_date.isoformat()
            mins = all_day_mins.get(iso_c, 0)
            z_matrix[d][w] = mins
            hover_matrix[d][w] = f"{iso_c}: {mins} active mins"

    fig_heat = go.Figure(
        data=go.Heatmap(
            z=z_matrix,
            x=[f"W{w+1}" for w in range(12)],
            y=day_names,
            text=hover_matrix,
            hoverinfo="text",
            colorscale=[
                [0.0, "#ebedf0"],
                [0.25, "#c7d2fe"],
                [0.5, "#818cf8"],
                [0.75, "#6366f1"],
                [1.0, "#3730a3"],
            ],
            showscale=True,
        )
    )
    fig_heat.update_layout(
        height=240,
        yaxis=dict(autorange="reversed"),
        margin=dict(l=10, r=10, t=10, b=10),
    )
    st.plotly_chart(fig_heat, use_container_width=True)

    # --- 3. PLANNED VS ACTUAL TIME PER SUBJECT ---
    if tasks:
        st.markdown("#### 📚 Planned vs. Actual Study Time per Subject (Minutes)")
        subj_stats = {}
        for t in tasks:
            s = t.get("subject", "General")
            subj_stats.setdefault(s, {"Planned": 0, "Actual": 0})
            subj_stats[s]["Planned"] += int(t["planned_minutes"])
            subj_stats[s]["Actual"] += int(t["actual_minutes"])

        df_subj = pd.DataFrame(
            [
                {"Subject": s, "Type": "Planned Mins", "Minutes": vals["Planned"]}
                for s, vals in subj_stats.items()
            ]
            + [
                {"Subject": s, "Type": "Actual Mins", "Minutes": vals["Actual"]}
                for s, vals in subj_stats.items()
            ]
        )
        fig_subj = px.bar(
            df_subj,
            x="Subject",
            y="Minutes",
            color="Type",
            barmode="group",
            color_discrete_map={"Planned Mins": "#a5b4fc", "Actual Mins": "#635bff"},
        )
        fig_subj.update_layout(height=300, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_subj, use_container_width=True)

    # --- 4. SMART INSIGHTS ---
    st.markdown("#### 💡 Behavioral Insights")
    ic1, ic2, ic3 = st.columns(3)

    weekday_totals = {}
    for d_str, mins in all_day_mins.items():
        wd = date.fromisoformat(d_str).strftime("%A")
        weekday_totals[wd] = weekday_totals.get(wd, 0) + mins
    best_day = max(weekday_totals, key=weekday_totals.get) if weekday_totals else "Not enough data"
    ic1.info(f"**Most Productive Day:**  \n{best_day}")

    slot_buckets = {"Morning (5am-12pm)": 0, "Afternoon (12pm-5pm)": 0, "Evening/Night (5pm-5am)": 0}
    for t in completed_tasks:
        hr = int(t["start_time"].split(":")[0])
        if 5 <= hr < 12:
            slot_buckets["Morning (5am-12pm)"] += 1
        elif 12 <= hr < 17:
            slot_buckets["Afternoon (12pm-5pm)"] += 1
        else:
            slot_buckets["Evening/Night (5pm-5am)"] += 1
    best_slot = max(slot_buckets, key=slot_buckets.get) if completed_tasks else "Not enough data"
    ic2.info(f"**Peak Productivity Window:**  \n{best_slot}")

    delay_counts = {}
    for t in tasks:
        is_overdue = t["status"] != "Completed" and date.fromisoformat(t["deadline"]) < today
        is_overtime = int(t["actual_minutes"]) > int(t["planned_minutes"])
        if is_overdue or is_overtime:
            s = t.get("subject", "General")
            delay_counts[s] = delay_counts.get(s, 0) + 1
    delayed_subj = max(delay_counts, key=delay_counts.get) if delay_counts else "None 🎉"
    ic3.warning(f"**Most Delayed Subject:**  \n{delayed_subj}")

    # --- 5. CSV EXPORT ---
    if tasks:
        st.divider()
        export_df = pd.DataFrame(
            [
                {
                    "Title": t["title"],
                    "Subject": t["subject"],
                    "Priority": t["priority"],
                    "Date": t["date"],
                    "Start_Time": t["start_time"],
                    "Deadline": t["deadline"],
                    "Planned_Minutes": t["planned_minutes"],
                    "Actual_Minutes": t["actual_minutes"],
                    "Status": t["status"],
                }
                for t in tasks
            ]
        )
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Export Study & Task Report (CSV)",
            data=csv_bytes,
            file_name=f"focusflow_report_{today.isoformat()}.csv",
            mime="text/csv",
            type="primary",
        )


# ---------------------------------------------------------
# 10. REWARDS (BADGES & VIRTUAL PLANT)
# ---------------------------------------------------------
def render_rewards(user_data):
    st.markdown("### 🏆 Rewards, Streaks & Virtual Focus Plant")
    tasks = user_data.get("tasks", [])
    logs = user_data.get("focus_logs", [])

    streak = calculate_daily_streak(tasks)
    total_focus_mins = sum(int(l["minutes"]) for l in logs)
    total_focus_hours = total_focus_mins / 60.0
    completed_sessions = len(logs)
    completed_tasks = len([t for t in tasks if t["status"] == "Completed"])

    stages = [
        (0, "🌰", "Dormant Seed", "Complete your first focus session to sprout your plant!"),
        (1, "🌱", "Tiny Sprout", "Your study habit has taken root. Keep watering it!"),
        (3, "🌿", "Growing Sapling", "3+ focus sessions completed — strong momentum!"),
        (7, "🪴", "Leafy Potted Plant", "7+ focus sessions — consistent daily discipline!"),
        (15, "🌸", "Blooming Focus Tree", "15+ focus sessions — your focus is in full bloom!"),
        (30, "🌳", "Mastery Oak", "30+ focus sessions — unstoppable scholar status!"),
    ]
    current_stage = stages[0]
    next_threshold = 1
    for idx, stg in enumerate(stages):
        if completed_sessions >= stg[0]:
            current_stage = stg
            next_threshold = stages[idx + 1][0] if idx + 1 < len(stages) else stg[0]

    left_p, right_p = st.columns([1, 1.4])
    with left_p:
        st.markdown(
            f"""
            <div class="ff-card" style="text-align:center; padding:1.6rem;">
                <div style="font-size:4.5rem;">{current_stage[1]}</div>
                <h3 style="margin:0.4rem 0;">{current_stage[2]}</h3>
                <p style="font-size:0.9rem;">{current_stage[3]}</p>
                <span class="ff-badge">Completed Focus Sessions: {completed_sessions}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if completed_sessions < 30:
            prog = min(1.0, completed_sessions / max(1, next_threshold))
            st.progress(prog, text=f"Next growth stage at {next_threshold} sessions")

    with right_p:
        st.markdown("#### 🎖️ Achievement Badges")
        badges = [
            ("🚀 First Step", "Complete 1 task", completed_tasks >= 1),
            ("🔥 3-Day Streak", "Maintain a 3-day study streak", streak >= 3),
            ("⚡ 7-Day Streak", "Maintain a 7-day study streak", streak >= 7),
            ("⏱️ Deep Worker", "Log 2+ total focus hours", total_focus_hours >= 2),
            ("🎓 Study Champion", "Log 10+ total focus hours", total_focus_hours >= 10),
            ("🏅 Task Master", "Complete 15+ tasks", completed_tasks >= 15),
        ]
        b_cols = st.columns(2)
        for idx, (b_title, b_desc, unlocked) in enumerate(badges):
            with b_cols[idx % 2]:
                status_tag = "✅ UNLOCKED" if unlocked else "🔒 Locked"
                opacity = "1.0" if unlocked else "0.55"
                st.markdown(
                    f"""
                    <div class="ff-card" style="opacity:{opacity};">
                        <strong>{b_title}</strong><br/>
                        <small>{b_desc}</small><br/>
                        <span class="ff-badge" style="margin-top:0.35rem;">{status_tag}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )