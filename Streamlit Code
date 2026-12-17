"""Assignment Tracker - Streamlit interface (single file, works in streamlit.io/playground)."""

import hashlib
import json
import os
import shutil
from datetime import date, datetime

import pandas as pd
import streamlit as st

# =============================================================================
# TRACKER LOGIC (from your group's assignment_tracker.py)
# =============================================================================

DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d")
DISPLAY_DATE_FORMAT = "%d/%m/%Y"
DATABASE_PATH = os.environ.get("TRACKER_DB", "data.json")
MIN_PASSWORD_LENGTH = 8
FIRST_BOUNDARY = 70
UPPER_SECOND_BOUNDARY = 60
LOWER_SECOND_BOUNDARY = 50
THIRD_BOUNDARY = 40


def parse_due_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValueError("Date must be in the format dd/mm/yyyy.")


def format_date(value):
    return parse_due_date(value).strftime(DISPLAY_DATE_FORMAT)


def days_remaining(due_date, today=None):
    today = today or date.today()
    return (parse_due_date(due_date) - today).days


def is_overdue(assignment, today=None):
    if assignment.get("completed", False):
        return False
    return days_remaining(assignment["due_date"], today) < 0


def get_overdue(assignments, today=None):
    overdue = [a for a in assignments if is_overdue(a, today)]
    return sorted(overdue, key=lambda a: parse_due_date(a["due_date"]))


def create_reminder(assignment_id, days_before):
    if isinstance(days_before, bool) or not isinstance(days_before, int):
        raise ValueError("Days before must be a whole number.")
    if not 0 <= days_before <= 365:
        raise ValueError("Days before must be between 0 and 365.")
    return {"assignment_id": assignment_id, "days_before": days_before}


def get_triggered_reminders(assignments, reminders, today=None):
    by_id = {a["id"]: a for a in assignments}
    triggered = []
    for reminder in reminders:
        assignment = by_id.get(reminder["assignment_id"])
        if assignment is None or assignment.get("completed", False):
            continue
        left = days_remaining(assignment["due_date"], today)
        if 0 <= left <= reminder["days_before"]:
            triggered.append((assignment, left))
    return sorted(triggered, key=lambda pair: pair[1])


def format_reminder(assignment, days_left):
    if days_left == 0:
        when = "is due TODAY"
    elif days_left == 1:
        when = "is due tomorrow"
    else:
        when = f"is due in {days_left} days"
    return f"Reminder: '{assignment['title']}' ({assignment.get('module', 'n/a')}) {when}."


def format_overdue(assignment, today=None):
    late = -days_remaining(assignment["due_date"], today)
    unit = "day" if late == 1 else "days"
    return f"OVERDUE: '{assignment['title']}' was due {late} {unit} ago."


def describe_days_left(assignment):
    if assignment.get("completed", False):
        return "done"
    left = days_remaining(assignment["due_date"])
    if left < 0:
        return f"overdue by {-left} day" + ("" if left == -1 else "s")
    if left == 0:
        return "due today"
    return f"{left} day" + ("" if left == 1 else "s") + " left"


def load_database(path=DATABASE_PATH):
    for candidate in (path, path + ".bak"):
        if os.path.exists(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as file:
                    database = json.load(file)
                database.setdefault("users", {})
                return database
            except (json.JSONDecodeError, OSError, AttributeError):
                continue
    if os.path.exists(path):
        raise RuntimeError(f"Could not read {path} or its backup. Please do not delete them.")
    return {"users": {}}


def save_database(database, path=DATABASE_PATH):
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(database, file, indent=2)
    os.replace(temp_path, path)


def validate_password(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if not any(c.isupper() for c in password):
        raise ValueError("Password needs at least one capital letter.")
    if not any(c.isdigit() for c in password):
        raise ValueError("Password needs at least one number.")


def hash_password(password, salt):
    salt_bytes = bytes.fromhex(salt)
    if hasattr(hashlib, "pbkdf2_hmac"):
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt_bytes, 100_000).hex()
    # Fallback for browser-based Python (the Streamlit playground), where
    # pbkdf2_hmac is not available: salted SHA-256 repeated many times.
    digest = salt_bytes + password.encode()
    for _ in range(20_000):
        digest = hashlib.sha256(digest + salt_bytes).digest()
    return digest.hex()


def sign_up(database, username, password):
    username = username.strip().lower()
    if not username:
        raise ValueError("Username cannot be empty.")
    if username in database["users"]:
        raise ValueError("Username already exists.")
    validate_password(password)
    salt = os.urandom(16).hex()
    database["users"][username] = {
        "salt": salt,
        "password_hash": hash_password(password, salt),
        "assignments": [],
        "reminders": [],
    }
    return username


def login(database, username, password):
    username = username.strip().lower()
    user = database["users"].get(username)
    if user is None or hash_password(password, user["salt"]) != user["password_hash"]:
        raise ValueError("Incorrect username or password.")
    return username


def add_assignment(assignments, title, module, due_date, weight=1.0):
    title = title.strip()
    module = module.strip().upper()
    if not title or not module:
        raise ValueError("Title and module cannot be empty.")
    due = parse_due_date(due_date)
    if weight <= 0:
        raise ValueError("Weight must be above 0.")
    new_id = max((a["id"] for a in assignments), default=0) + 1
    assignment = {
        "id": new_id, "title": title, "module": module,
        "due_date": due.isoformat(), "weight": weight,
        "mark": None, "completed": False,
    }
    assignments.append(assignment)
    return assignment


def find_assignment(assignments, assignment_id):
    for assignment in assignments:
        if assignment["id"] == assignment_id:
            return assignment
    raise ValueError(f"There is no assignment with ID {assignment_id}.")


def edit_assignment(assignments, assignment_id, title="", module="", due_date=""):
    assignment = find_assignment(assignments, assignment_id)
    new_due = parse_due_date(due_date).isoformat() if due_date.strip() else None
    if title.strip():
        assignment["title"] = title.strip()
    if module.strip():
        assignment["module"] = module.strip().upper()
    if new_due:
        assignment["due_date"] = new_due
    return assignment


def delete_assignment(assignments, reminders, assignment_id):
    assignment = find_assignment(assignments, assignment_id)
    assignments.remove(assignment)
    reminders[:] = [r for r in reminders if r["assignment_id"] != assignment_id]


def sort_assignments(assignments):
    return sorted(assignments, key=lambda a: a["due_date"])


def validate_mark(mark):
    try:
        mark = float(mark)
    except ValueError:
        return False
    return 0 <= mark <= 100


def enter_mark(assignments, assignment_id, mark):
    assignment = find_assignment(assignments, assignment_id)
    if assignment["mark"] is not None:
        raise ValueError("That assignment already has a mark. Use Edit mark instead.")
    if not validate_mark(mark):
        raise ValueError("Invalid mark! Enter a number from 0 to 100.")
    assignment["mark"] = float(mark)
    assignment["completed"] = True
    return assignment


def edit_mark(assignments, assignment_id, mark):
    assignment = find_assignment(assignments, assignment_id)
    if assignment["mark"] is None:
        raise ValueError("That assignment has no mark yet. Use Enter mark first.")
    if not validate_mark(mark):
        raise ValueError("Invalid mark! Enter a number from 0 to 100.")
    assignment["mark"] = float(mark)
    return assignment


def get_marked_assignments(assignments):
    return [a for a in assignments if a["mark"] is not None]


def module_average(assignments, module):
    marked = [a for a in assignments if a["module"] == module and a["mark"] is not None]
    total_weight = sum(a["weight"] for a in marked)
    if total_weight == 0:
        return None
    return sum(a["mark"] * a["weight"] for a in marked) / total_weight


def all_module_averages(assignments):
    averages = {}
    for module in sorted({a["module"] for a in assignments}):
        average = module_average(assignments, module)
        if average is not None:
            averages[module] = average
    return averages


def overall_average(assignments):
    averages = all_module_averages(assignments)
    if not averages:
        return None
    return sum(averages.values()) / len(averages)


def classify(average):
    if average is None:
        return "No marks yet"
    if average >= FIRST_BOUNDARY:
        return "First"
    if average >= UPPER_SECOND_BOUNDARY:
        return "Upper Second (2:1)"
    if average >= LOWER_SECOND_BOUNDARY:
        return "Lower Second (2:2)"
    if average >= THIRD_BOUNDARY:
        return "Third"
    return "Fail"


# =============================================================================
# STREAMLIT INTERFACE
# =============================================================================

st.set_page_config(page_title="Assignment Tracker", page_icon="📚")

if "db" not in st.session_state:
    try:
        st.session_state.db = load_database()
    except RuntimeError as error:
        st.error(str(error))
        st.stop()
if "username" not in st.session_state:
    st.session_state.username = None


def save():
    save_database(st.session_state.db)


def pick_assignment(assignments, label, key):
    if not assignments:
        st.info("Nothing available yet.")
        return None
    by_id = {a["id"]: a for a in assignments}
    return st.selectbox(
        label, list(by_id), key=key,
        format_func=lambda i: f"{i}: {by_id[i]['title']} ({by_id[i]['module']})")


def assignments_table(assignments):
    rows = [{
        "ID": a["id"], "Title": a["title"], "Module": a["module"],
        "Due": format_date(a["due_date"]), "Weight": a["weight"],
        "Status": describe_days_left(a),
        "Mark": f"{a['mark']:.1f}%" if a["mark"] is not None else "-",
    } for a in sort_assignments(assignments)]
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def show_alerts(user):
    for a in get_overdue(user["assignments"]):
        st.error(format_overdue(a))
    for a, left in get_triggered_reminders(user["assignments"], user["reminders"]):
        st.warning(format_reminder(a, left))


def auth_screen():
    st.title("📚 Assignment Tracker")
    login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in"):
                try:
                    st.session_state.username = login(st.session_state.db, username, password)
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))

    with signup_tab:
        with st.form("signup_form"):
            username = st.text_input("Create username")
            password = st.text_input("Create password", type="password",
                                     help="8+ characters, one capital, one number")
            if st.form_submit_button("Sign up"):
                try:
                    sign_up(st.session_state.db, username, password)
                    save()
                    st.success("Account created. You can now log in.")
                except ValueError as error:
                    st.error(str(error))


def assignments_tab(user):
    assignments, reminders = user["assignments"], user["reminders"]

    if assignments:
        assignments_table(assignments)
    else:
        st.info("There is no assignment data available.")

    with st.expander("➕ Add assignment"):
        with st.form("add_form", clear_on_submit=True):
            title = st.text_input("Title")
            module = st.text_input("Module code")
            due = st.date_input("Due date", format="DD/MM/YYYY")
            weight = st.number_input("Weight", min_value=0.1, value=1.0, step=0.1)
            if st.form_submit_button("Add"):
                try:
                    add_assignment(assignments, title, module, due, weight)
                    save()
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))

    with st.expander("✏️ Edit assignment"):
        aid = pick_assignment(assignments, "Assignment", "edit_pick")
        if aid is not None:
            with st.form("edit_form"):
                title = st.text_input("New title (blank to keep)")
                module = st.text_input("New module (blank to keep)")
                due = st.text_input("New due date dd/mm/yyyy (blank to keep)")
                if st.form_submit_button("Save changes"):
                    try:
                        edit_assignment(assignments, aid, title, module, due)
                        save()
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))

    with st.expander("🗑️ Delete assignment"):
        aid = pick_assignment(assignments, "Assignment", "delete_pick")
        if aid is not None:
            sure = st.checkbox("I'm sure", key="delete_sure")
            if st.button("Delete") and sure:
                delete_assignment(assignments, reminders, aid)
                save()
                st.rerun()


def marks_tab(user):
    assignments = user["assignments"]
    unmarked = [a for a in assignments if a["mark"] is None]
    marked = get_marked_assignments(assignments)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Enter mark")
        aid = pick_assignment(unmarked, "Assignment", "enter_pick")
        if aid is not None:
            mark = st.number_input("Mark (%)", 0.0, 100.0, step=0.5, key="enter_mark")
            if st.button("Save mark"):
                try:
                    enter_mark(assignments, aid, mark)
                    save()
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
    with col2:
        st.subheader("Edit mark")
        aid = pick_assignment(marked, "Assignment", "edit_mark_pick")
        if aid is not None:
            mark = st.number_input("New mark (%)", 0.0, 100.0, step=0.5, key="edit_mark")
            if st.button("Update mark"):
                try:
                    edit_mark(assignments, aid, mark)
                    save()
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))

    st.subheader("All marks")
    if marked:
        st.dataframe(pd.DataFrame(
            [{"Title": a["title"], "Module": a["module"], "Mark": f"{a['mark']:.1f}%"}
             for a in marked]), hide_index=True)
    else:
        st.info("There are no available marks.")


def results_tab(user):
    averages = all_module_averages(user["assignments"])
    if not averages:
        st.info("No marks entered yet.")
        return
    overall = overall_average(user["assignments"])
    c1, c2 = st.columns(2)
    c1.metric("Overall average", f"{overall:.1f}%")
    c2.metric("Classification", classify(overall))
    st.bar_chart(pd.Series(averages, name="Average %"))
    st.dataframe(pd.DataFrame(
        {"Module": list(averages), "Average": [f"{v:.1f}%" for v in averages.values()]}),
        hide_index=True)


def reminders_tab(user):
    assignments, reminders = user["assignments"], user["reminders"]
    aid = pick_assignment(assignments, "Remind me about", "rem_pick")
    if aid is not None:
        days = st.number_input("Days before due date", 0, 365, 3, key="rem_days")
        if st.button("Create reminder"):
            try:
                reminders.append(create_reminder(aid, int(days)))
                save()
                st.success("Reminder set.")
            except ValueError as error:
                st.error(str(error))

    st.subheader("Active reminders")
    triggered = get_triggered_reminders(assignments, reminders)
    if not triggered:
        st.info("No reminders or overdue work.")
    for a, left in triggered:
        st.warning(format_reminder(a, left))


def app_screen():
    username = st.session_state.username
    user = st.session_state.db["users"][username]

    st.sidebar.write(f"Logged in as **{username}**")
    if st.sidebar.button("Log out"):
        st.session_state.username = None
        st.rerun()

    st.title("📚 Assignment Tracker")
    show_alerts(user)
    tabs = st.tabs(["Assignments", "Marks", "Results", "Reminders"])
    with tabs[0]:
        assignments_tab(user)
    with tabs[1]:
        marks_tab(user)
    with tabs[2]:
        results_tab(user)
    with tabs[3]:
        reminders_tab(user)


if st.session_state.username is None:
    auth_screen()
else:
    app_screen()
