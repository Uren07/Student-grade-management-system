"""Assignment Tracker - Assessment 2 group software development project.

Lets a university student:
  * sign up and log in
  * add, edit, delete and view assignments (with due dates)
  * see days remaining, overdue work and reminders
  * enter, edit and view marks
  * see module averages, an overall average and a degree classification
  * keep all of this saved between runs (data.json)

HOW TO RUN:  python assignment_tracker.py        (or python3 on Mac/Linux)

COMMENT KEY - every edit to the group's original code is marked:
  # CHANGE:  original code that was edited (the comment says what and why)
  # ADDED:   new code that the original did not have
  # REMOVED: original code that was deleted (the comment says what and why)
Code with no comment tag is unchanged from the original.
"""

# ADDED: imports for saving data (json, os, shutil) and password hashing (hashlib).
# CHANGE: the original only imported date and datetime; imports now sit together at the top.
import hashlib
import json
import os
import shutil
from datetime import date, datetime

# ---------------------------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------------------------

# CHANGE (Tawanda): the original DATE_FORMAT was "%d-%m-%y" (two-digit year with
# dashes), which did not match its own docstring ("DD-MM-YYYY") or the agreed
# dd/mm/yyyy format. Now dates are typed as dd/mm/yyyy. The ISO format is also
# accepted so dates saved internally as yyyy-mm-dd can be read back.
DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d")

# ADDED: format used when showing a date to the user.
DISPLAY_DATE_FORMAT = "%d/%m/%Y"

# ADDED: where the data is saved (can be changed with the TRACKER_DB variable).
DATABASE_PATH = os.environ.get("TRACKER_DB", "data.json")

# ADDED: password rule and degree classification boundaries are named constants
# rather than "magic numbers" buried in the code.
MIN_PASSWORD_LENGTH = 8
FIRST_BOUNDARY = 70
UPPER_SECOND_BOUNDARY = 60
LOWER_SECOND_BOUNDARY = 50
THIRD_BOUNDARY = 40


# ---------------------------------------------------------------------------
# SECTION 1: REMINDERS (Tawanda)
# ---------------------------------------------------------------------------

def parse_due_date(value):
    """Convert text such as '17/12/2026' (or a date) into a date object.

    Raises ValueError if the text is not a valid date.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    # CHANGE: the original used a single DATE_FORMAT; this tries each accepted
    # format in turn and gives one clear error message if none match.
    text = str(value).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValueError("Date must be in the format dd/mm/yyyy.")


# ADDED: turns a stored date into dd/mm/yyyy text for display.
def format_date(value):
    """Return a date as dd/mm/yyyy text."""
    return parse_due_date(value).strftime(DISPLAY_DATE_FORMAT)


def days_remaining(due_date, today=None):
    """Return the number of days until due_date.

    0 means due today, negative numbers mean overdue.
    `today` can be passed in to make testing predictable.
    """
    today = today or date.today()
    return (parse_due_date(due_date) - today).days


def is_overdue(assignment, today=None):
    """True if the assignment is past its due date and not completed."""
    if assignment.get("completed", False):
        return False
    return days_remaining(assignment["due_date"], today) < 0


def get_overdue(assignments, today=None):
    """Return all overdue assignments, most overdue first."""
    overdue = [a for a in assignments if is_overdue(a, today)]
    return sorted(overdue, key=lambda a: parse_due_date(a["due_date"]))


def create_reminder(assignment_id, days_before):
    """Create a reminder that triggers `days_before` days before the due date.

    Raises ValueError if days_before is not a whole number from 0 to 365.
    """
    if isinstance(days_before, bool) or not isinstance(days_before, int):
        raise ValueError("Days before must be a whole number.")
    if not 0 <= days_before <= 365:
        raise ValueError("Days before must be between 0 and 365.")
    return {"assignment_id": assignment_id, "days_before": days_before}


def get_triggered_reminders(assignments, reminders, today=None):
    """Return (assignment, days_left) pairs whose reminder is now active.

    A reminder is active when the assignment is not completed, not overdue,
    and the days remaining are within the reminder window.
    """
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
    """Build the message shown to the student."""
    if days_left == 0:
        when = "is due TODAY"
    elif days_left == 1:
        when = "is due tomorrow"
    else:
        when = f"is due in {days_left} days"
    return f"Reminder: '{assignment['title']}' ({assignment.get('module', 'n/a')}) {when}."


def format_overdue(assignment, today=None):
    """Build the message shown for an overdue assignment."""
    late = -days_remaining(assignment["due_date"], today)
    unit = "day" if late == 1 else "days"
    return f"OVERDUE: '{assignment['title']}' was due {late} {unit} ago."


# ADDED: short text for the assignment list ("Days remaining" feature in the brief).
def describe_days_left(assignment):
    """Return e.g. '5 days left', 'due today', 'overdue by 2 days' or 'done'."""
    if assignment.get("completed", False):
        return "done"
    left = days_remaining(assignment["due_date"])
    if left < 0:
        return f"overdue by {-left} day" + ("" if left == -1 else "s")
    if left == 0:
        return "due today"
    return f"{left} day" + ("" if left == 1 else "s") + " left"


# ---------------------------------------------------------------------------
# SECTION 2: DATA STORAGE (Tawanda)
# ---------------------------------------------------------------------------
# CHANGE: the original code kept everything in variables (users = {}, marks = {}),
# so all data was lost when the program closed. This whole section is ADDED so
# users, assignments, marks and reminders are saved to data.json and loaded again.

def load_database(path=DATABASE_PATH):
    """Load all saved data. Returns an empty database on the first run.

    Falls back to the backup copy (.bak) if the main file is damaged.
    """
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
    """Save all data safely (temporary file first, then swap, so a crash can't corrupt it)."""
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(database, file, indent=2)
    os.replace(temp_path, path)


# ---------------------------------------------------------------------------
# SECTION 3: USER AUTHENTICATION (Urennaya)
# ---------------------------------------------------------------------------
# CHANGE: the original sign-up/login ran as loose code at the top level with
# input() and print() mixed into the logic. It is now split into functions that
# return a result or raise ValueError, and the menu code (Section 7) does the
# printing. Passwords are now validated and hashed.

# ADDED: password validation (the brief lists "Password validation").
def validate_password(password):
    """Raise ValueError unless the password is strong enough."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if not any(character.isupper() for character in password):
        raise ValueError("Password needs at least one capital letter.")
    if not any(character.isdigit() for character in password):
        raise ValueError("Password needs at least one number.")


# ADDED: the original stored passwords as plain text (users[username] = password).
def hash_password(password, salt):
    """Return a salted hash of the password (hex text)."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100_000).hex()


def sign_up(database, username, password):
    """Create an account. Raises ValueError if the details are not allowed."""
    username = username.strip().lower()   # CHANGE: usernames are not case-sensitive, so "Sam" and "sam" cannot both exist.
    if not username:
        raise ValueError("Username cannot be empty.")   # ADDED: the original accepted blank usernames.
    if username in database["users"]:
        raise ValueError("Username already exists.")    # CHANGE: now raised as an error instead of printed.
    validate_password(password)
    salt = os.urandom(16).hex()
    database["users"][username] = {
        "salt": salt,
        "password_hash": hash_password(password, salt),
        "assignments": [],   # ADDED: each user now owns their own assignments...
        "reminders": [],     # ADDED: ...and their own reminders.
    }
    return username


def login(database, username, password):
    """Return the username if the details are correct, otherwise raise ValueError."""
    username = username.strip().lower()
    user = database["users"].get(username)
    # CHANGE: the original compared plain-text passwords; now the hashes are compared.
    # ADDED: the same message is used for both failures so it doesn't reveal which usernames exist.
    if user is None or hash_password(password, user["salt"]) != user["password_hash"]:
        raise ValueError("Incorrect username or password.")
    return username


# ---------------------------------------------------------------------------
# SECTION 4: ASSIGNMENT MANAGEMENT (Ben)
# ---------------------------------------------------------------------------
# CHANGE: the original held a single text value (Assignment = input(...)), so it
# could only ever remember ONE assignment, with no due date, and "View" crashed
# with a NameError if nothing had been added yet. Assignments are now a list of
# records (id, title, module, due date, weight, mark, completed) so the reminders,
# marks and averages sections have the data they need.

def add_assignment(assignments, title, module, due_date, weight=1.0):
    """Add an assignment to the list and return it."""
    title = title.strip()
    module = module.strip().upper()
    if not title or not module:
        raise ValueError("Title and module cannot be empty.")
    due = parse_due_date(due_date)   # raises ValueError if the date is invalid
    if weight <= 0:
        raise ValueError("Weight must be above 0.")
    new_id = max((a["id"] for a in assignments), default=0) + 1
    assignment = {
        "id": new_id,
        "title": title,
        "module": module,
        "due_date": due.isoformat(),   # stored as yyyy-mm-dd so dates sort correctly; shown as dd/mm/yyyy
        "weight": weight,
        "mark": None,
        "completed": False,
    }
    assignments.append(assignment)
    return assignment


def find_assignment(assignments, assignment_id):
    """Return the assignment with this ID or raise ValueError."""
    for assignment in assignments:
        if assignment["id"] == assignment_id:
            return assignment
    raise ValueError(f"There is no assignment with ID {assignment_id}.")


def edit_assignment(assignments, assignment_id, title="", module="", due_date=""):
    """Change the title, module and/or due date. Blank values are left as they are."""
    assignment = find_assignment(assignments, assignment_id)
    new_due = parse_due_date(due_date).isoformat() if due_date else None   # validate before changing anything
    if title.strip():
        assignment["title"] = title.strip()
    if module.strip():
        assignment["module"] = module.strip().upper()
    if new_due:
        assignment["due_date"] = new_due
    return assignment


def delete_assignment(assignments, reminders, assignment_id):
    """Delete an assignment and any reminders attached to it."""
    assignment = find_assignment(assignments, assignment_id)
    assignments.remove(assignment)
    # ADDED: also remove its reminders so none are left pointing at nothing.
    reminders[:] = [r for r in reminders if r["assignment_id"] != assignment_id]


def sort_assignments(assignments):
    """Return the assignments ordered by due date (soonest first)."""
    return sorted(assignments, key=lambda a: a["due_date"])


# ---------------------------------------------------------------------------
# SECTION 5: GRADE MANAGEMENT (Jomal)
# ---------------------------------------------------------------------------
# CHANGE: the original stored marks in a separate global dictionary (marks = {})
# keyed by a typed-in name, which was not linked to any assignment. Marks are now
# stored on the assignment they belong to, and the functions take the data as
# arguments instead of using a global and input().

def validate_mark(mark):
    """Return True if the mark is a number from 0 to 100."""
    try:
        mark = float(mark)
    except ValueError:
        return False
    # CHANGE: the original returned True/False inside the try block; the check
    # now sits after it with the same behaviour, written as one condition.
    return 0 <= mark <= 100


def enter_mark(assignments, assignment_id, mark):
    """Record a mark for an assignment that has no mark yet."""
    assignment = find_assignment(assignments, assignment_id)
    if assignment["mark"] is not None:
        # CHANGE: original printed "assessment already exists."; now raised as an error.
        raise ValueError("That assignment already has a mark. Use Edit mark instead.")
    if not validate_mark(mark):
        raise ValueError("Invalid mark! Enter a number from 0 to 100.")
    assignment["mark"] = float(mark)
    assignment["completed"] = True   # ADDED: marked work counts as handed in, so it stops showing as overdue.
    return assignment


def edit_mark(assignments, assignment_id, mark):
    """Change an existing mark."""
    assignment = find_assignment(assignments, assignment_id)
    if assignment["mark"] is None:
        # CHANGE: original printed "This assessment does not exist..."; now raised as an error.
        raise ValueError("That assignment has no mark yet. Use Enter mark first.")
    if not validate_mark(mark):
        raise ValueError("Invalid mark! Enter a number from 0 to 100.")
    assignment["mark"] = float(mark)
    return assignment


def get_marked_assignments(assignments):
    """Return the assignments that have a mark."""
    return [a for a in assignments if a["mark"] is not None]


# ---------------------------------------------------------------------------
# SECTION 6: AVERAGES AND CLASSIFICATION (Marcus)
# ---------------------------------------------------------------------------
# ADDED: Marcus's code was not in the combined file. This whole section is new.
# It replaces the loose script at the bottom of the original file, which asked
# "How many grades are you entering?", crashed on non-numbers (int(input(...)))
# and worked out one average with no modules and no classification.

def module_average(assignments, module):
    """Return the weighted average of the marked assignments in one module, or None."""
    marked = [a for a in assignments if a["module"] == module and a["mark"] is not None]
    total_weight = sum(a["weight"] for a in marked)
    if total_weight == 0:
        return None
    return sum(a["mark"] * a["weight"] for a in marked) / total_weight


def all_module_averages(assignments):
    """Return {module: average} for every module that has at least one mark."""
    averages = {}
    for module in sorted({a["module"] for a in assignments}):
        average = module_average(assignments, module)
        if average is not None:
            averages[module] = average
    return averages


def overall_average(assignments):
    """Return the mean of the module averages, or None if nothing is marked."""
    averages = all_module_averages(assignments)
    if not averages:
        return None
    return sum(averages.values()) / len(averages)


def classify(average):
    """Turn an average percentage into a UK degree classification."""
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


# ---------------------------------------------------------------------------
# SECTION 7: USER INTERFACE (Urennaya)
# ---------------------------------------------------------------------------
# CHANGE: the original menus were separate loose loops (sign-up, assignments,
# grades) that ran one after another, so "Quit" still carried on into the
# assignment menu and "Grade Management" could never go back. There is now ONE
# main() with a start menu and ONE user menu. All input() and print() calls live
# in this section only.

def ask_int(prompt):
    """Ask for a whole number. Raises ValueError with a friendly message."""
    try:
        return int(input(prompt).strip())
    except ValueError:
        raise ValueError("Please enter a whole number.")


def ask_float(prompt, default):
    """Ask for a number, using `default` if the user just presses Enter."""
    text = input(prompt).strip()
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        raise ValueError("Please enter a number.")


def show_assignments(assignments):
    """Print every assignment, soonest due first, with days remaining."""
    if not assignments:
        # CHANGE: the original crashed here if nothing had been added; now a message is shown.
        print("There is no assignment data available.")
        return
    print(f"{'ID':<4}{'Title':<24}{'Module':<10}{'Due':<12}{'Status':<18}Mark")
    for a in sort_assignments(assignments):
        mark = f"{a['mark']:.1f}%" if a["mark"] is not None else "-"
        print(f"{a['id']:<4}{a['title']:<24}{a['module']:<10}"
              f"{format_date(a['due_date']):<12}{describe_days_left(a):<18}{mark}")


def show_marks(assignments):
    """Print every mark that has been entered."""
    marked = get_marked_assignments(assignments)
    if not marked:
        print("There are no available marks.")   # CHANGE: dropped the ", Please try again." (nothing to retry).
        return
    for a in marked:
        print(f"{a['title']} ({a['module']}): {a['mark']:.1f}%")   # CHANGE: shows the module too.


def show_results(assignments):
    """Print module averages, the overall average and the degree classification."""
    averages = all_module_averages(assignments)
    if not averages:
        print("No marks entered yet.")
        return
    for module, average in averages.items():
        print(f"{module}: {average:.1f}%")
    overall = overall_average(assignments)
    print(f"Overall average: {overall:.1f}%")
    print(f"Current degree classification: {classify(overall)}")


def show_alerts(user, say_if_empty=False):
    """Print overdue work and active reminders."""
    overdue = get_overdue(user["assignments"])
    triggered = get_triggered_reminders(user["assignments"], user["reminders"])
    if not overdue and not triggered:
        if say_if_empty:
            print("No reminders or overdue work.")
        return
    print("\n*** ALERTS ***")
    for assignment in overdue:
        print(format_overdue(assignment))
    for assignment, days_left in triggered:
        print(format_reminder(assignment, days_left))


def user_menu(database, username):
    """Main menu for a logged-in user. Saves after every change."""
    user = database["users"][username]
    assignments = user["assignments"]
    reminders = user["reminders"]
    show_alerts(user)   # ADDED: reminders and overdue work appear automatically after login.

    while True:
        print(f"\n--- Logged in as {username} ---")
        print("1. View assignments")
        print("2. Add assignment")
        print("3. Edit assignment")
        print("4. Delete assignment")
        print("5. Enter mark")
        print("6. Edit mark")
        print("7. View marks")
        print("8. Averages and degree classification")
        print("9. Create reminder")
        print("10. Check reminders and overdue work")
        print("11. Log out")
        # CHANGE: the original asked for typed commands like "Add Assignment" and
        # matched five spellings of each with long or-chains. Numbered options
        # (as in the login menu) are shorter and cannot be mistyped.
        choice = input("Pick a number: ").strip()
        changed = False

        try:
            if choice == "1":
                show_assignments(assignments)
            elif choice == "2":
                title = input("Assignment title: ")
                module = input("Module code: ")
                due_date = input("Due date (dd/mm/yyyy): ")
                weight = ask_float("Weight (press Enter for 1): ", 1.0)
                add_assignment(assignments, title, module, due_date, weight)
                print("Assignment added.")
                changed = True
            elif choice == "3":
                show_assignments(assignments)
                assignment_id = ask_int("ID of the assignment to edit: ")
                edit_assignment(assignments, assignment_id,
                                input("New title (Enter to keep): "),
                                input("New module (Enter to keep): "),
                                input("New due date dd/mm/yyyy (Enter to keep): "))
                print("Assignment updated.")
                changed = True
            elif choice == "4":
                show_assignments(assignments)
                assignment_id = ask_int("ID of the assignment to delete: ")
                find_assignment(assignments, assignment_id)   # make sure it exists before asking
                # ADDED: confirmation, because deleting cannot be undone.
                if input("Are you sure? (y/n): ").strip().lower() == "y":
                    delete_assignment(assignments, reminders, assignment_id)
                    print("Assignment has been deleted.")
                    changed = True
            elif choice == "5":
                show_assignments(assignments)
                assignment_id = ask_int("ID of the assignment to mark: ")
                enter_mark(assignments, assignment_id, input("Please enter your mark: "))
                print("Mark saved.")
                changed = True
            elif choice == "6":
                show_marks(assignments)
                assignment_id = ask_int("ID of the assignment to change: ")
                edit_mark(assignments, assignment_id, input("Please enter your new mark: "))
                print("Mark has been updated successfully!")
                changed = True
            elif choice == "7":
                show_marks(assignments)
            elif choice == "8":
                show_results(assignments)
            elif choice == "9":
                show_assignments(assignments)
                assignment_id = ask_int("ID of the assignment to be reminded about: ")
                find_assignment(assignments, assignment_id)
                days_before = ask_int("Remind me how many days before it is due? ")
                reminders.append(create_reminder(assignment_id, days_before))
                print("Reminder set.")
                changed = True
            elif choice == "10":
                show_alerts(user, say_if_empty=True)
            elif choice == "11":
                return
            else:
                # CHANGE: the original's "else: reminder = input("")" silently waited
                # for Enter on an invalid choice; now the user is told what to do.
                print("Please choose a number from 1 to 11.")
        except ValueError as error:
            print(f"Error: {error}")   # ADDED: every bad input is reported instead of crashing the program.
            continue

        if changed:
            save_database(database)   # ADDED: saving after every change (the original saved nothing).


def main():
    """Start menu: sign up, log in or quit."""
    try:
        database = load_database()   # ADDED: load saved data at start-up.
    except RuntimeError as error:
        print(error)
        return

    while True:
        print("\n=== ASSIGNMENT TRACKER ===")
        print("1. Sign Up")
        print("2. Login")
        print("3. Quit")
        choice = input("Pick a number: ").strip()

        try:
            if choice == "1":
                username = sign_up(database, input("Create username: "), input("Create password: "))
                save_database(database)
                print("Account created")
            elif choice == "2":
                username = login(database, input("Username: "), input("Password: "))
                print("Access granted")
                user_menu(database, username)
            elif choice == "3":
                print("Goodbye.")
                return   # CHANGE: the original loop ended but the program carried on into the assignment menu; now it stops.
            else:
                print("Please choose 1, 2 or 3.")
        except ValueError as error:
            print(f"Error: {error}")   # CHANGE: original printed "Access denied"; now says why.


# ADDED: lets the file be imported (for testing) without starting the menu.
if __name__ == "__main__":
    main()
