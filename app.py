import os
import sys
import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import requests
from flask import Flask, render_template, request, jsonify


# ------------------------------------------------------------
# Paths (work both when run as a script and as a PyInstaller .exe)
# ------------------------------------------------------------
def resource_path(rel):
    """Path to a bundled, read-only resource (e.g. templates)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def app_dir():
    """Writable folder next to the .exe (or the script during development).
       The user's private, encrypted token lives here."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_DIR = os.path.join(app_dir(), "config")
TOKEN_FILE = os.path.join(CONFIG_DIR, "token.enc")   # encrypted Asana token
SALT_FILE = os.path.join(CONFIG_DIR, "salt.bin")     # random salt for key derivation

app = Flask(__name__, template_folder=resource_path("templates"))

# In-memory state for this run only. The decrypted token never touches disk.
SESSION = {"token": None}
# Cache of fetched tasks per project, to avoid re-hitting the Asana API.
TASK_CACHE = {}


# ------------------------------------------------------------
# Password-based encryption
#   Key is derived from the user's password + a random salt (PBKDF2).
#   The key itself is NEVER stored, so the token file is useless
#   without the password.
# ------------------------------------------------------------
def ensure_config_dir():
    os.makedirs(CONFIG_DIR, exist_ok=True)


def get_salt():
    ensure_config_dir()
    if os.path.exists(SALT_FILE):
        with open(SALT_FILE, "rb") as f:
            return f.read()
    salt = os.urandom(16)
    with open(SALT_FILE, "wb") as f:
        f.write(salt)
    return salt


def cipher_from_password(password: str) -> Fernet:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=get_salt(),
        iterations=480_000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    return Fernet(key)


def has_token() -> bool:
    return os.path.exists(TOKEN_FILE)


def save_token(token: str, password: str):
    ensure_config_dir()
    encrypted = cipher_from_password(password).encrypt(token.encode())
    with open(TOKEN_FILE, "wb") as f:
        f.write(encrypted)


def unlock_token(password: str) -> str:
    """Return the decrypted token, or raise InvalidToken on a wrong password."""
    with open(TOKEN_FILE, "rb") as f:
        encrypted = f.read()
    return cipher_from_password(password).decrypt(encrypted).decode()


def reset_credentials():
    for path in (TOKEN_FILE, SALT_FILE):
        if os.path.exists(path):
            os.remove(path)
    SESSION["token"] = None
    TASK_CACHE.clear()


# ------------------------------------------------------------
# Asana API
# ------------------------------------------------------------
class AsanaError(Exception):
    pass


OPT_FIELDS = (
    "gid,name,notes,completed,due_on,start_on,created_at,modified_at,"
    "permalink_url,"
    "assignee.name,"
    "followers.name,"
    "tags.name,"
    "memberships.project.name,memberships.project.gid,memberships.section.name,"
    "custom_fields.name,custom_fields.display_value,custom_fields.type"
)


def get_all_tasks(project_gid: str, token: str):
    tasks = []
    url = "https://app.asana.com/api/1.0/tasks"
    headers = {"Authorization": f"Bearer {token}"}
    params = {"project": project_gid, "opt_fields": OPT_FIELDS, "limit": 100}
    while True:
        resp = requests.get(url, headers=headers, params=params, timeout=30)
        if resp.status_code == 401:
            raise AsanaError(
                "Asana rejected the token (invalid or expired). "
                "Use 'Change token' to enter a new one."
            )
        if resp.status_code == 403:
            raise AsanaError("This token doesn't have access to that project.")
        if resp.status_code == 404:
            raise AsanaError("Project not found. Double-check the Project ID.")
        if resp.status_code == 429:
            raise AsanaError("Asana rate limit reached. Wait a minute and try again.")
        resp.raise_for_status()
        data = resp.json()
        tasks.extend(data.get("data", []))
        next_page = data.get("next_page")
        if not next_page:
            break
        params["offset"] = next_page["offset"]
    return tasks


def cached_tasks(project_gid: str, token: str, force=False):
    if force or project_gid not in TASK_CACHE:
        TASK_CACHE[project_gid] = get_all_tasks(project_gid, token)
    return TASK_CACHE[project_gid]


# ------------------------------------------------------------
# Turning a task into searchable / displayable columns
# ------------------------------------------------------------
STANDARD_FIELDS = [
    "Name", "Description", "Assignee", "Section / Column", "Tags",
    "Due date", "Start date", "Created", "Modified", "Completed",
    "Collaborators", "Projects", "Task ID",
]


def task_to_fields(task, project_gid):
    """Flatten one task into {column name: text value} for every column."""
    fields = {}
    fields["Name"] = task.get("name") or ""
    fields["Description"] = task.get("notes") or ""
    assignee = task.get("assignee")
    fields["Assignee"] = (assignee or {}).get("name", "") if assignee else ""
    fields["Due date"] = task.get("due_on") or ""
    fields["Start date"] = task.get("start_on") or ""
    fields["Created"] = (task.get("created_at") or "")[:10]
    fields["Modified"] = (task.get("modified_at") or "")[:10]
    fields["Completed"] = "Yes" if task.get("completed") else "No"
    fields["Tags"] = ", ".join(t.get("name", "") for t in (task.get("tags") or []))
    fields["Collaborators"] = ", ".join(
        f.get("name", "") for f in (task.get("followers") or [])
    )

    section = ""
    projects = []
    for m in task.get("memberships") or []:
        proj = m.get("project") or {}
        if proj.get("name"):
            projects.append(proj["name"])
        if proj.get("gid") == project_gid:
            section = (m.get("section") or {}).get("name", "") or ""
    fields["Section / Column"] = section
    fields["Projects"] = ", ".join(projects)
    fields["Task ID"] = task.get("gid", "")

    # Custom fields of every type (Asana's display_value renders them all:
    # text, number, single/multi enum, date, people, formula, etc.)
    for cf in task.get("custom_fields") or []:
        name = cf.get("name")
        if name:
            fields[name] = cf.get("display_value") or ""

    return fields


def available_fields(tasks):
    """All column names: standard ones plus every custom field seen in ANY task."""
    custom, seen = [], set()
    for t in tasks:
        for cf in t.get("custom_fields") or []:
            name = cf.get("name")
            if name and name not in seen:
                seen.add(name)
                custom.append(name)
    return STANDARD_FIELDS + sorted(custom)


def search_tasks(tasks, project_gid, field_name, search_value, mode):
    needle = search_value.lower()
    results = []
    for task in tasks:
        fields = task_to_fields(task, project_gid)
        cell = (fields.get(field_name) or "")
        cell_l = cell.lower()
        hit = cell_l == needle if mode == "exact" else needle in cell_l
        if hit:
            results.append({
                "fields": fields,
                "matched_value": cell,
                "url": task.get("permalink_url", ""),
            })
    return results


# ------------------------------------------------------------
# Routes
# ------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    return jsonify({"has_token": has_token(), "unlocked": SESSION["token"] is not None})


@app.route("/api/setup", methods=["POST"])
def api_setup():
    data = request.get_json(force=True)
    token = (data.get("token") or "").strip()
    password = data.get("password") or ""
    if not token:
        return jsonify({"error": "Please paste your Asana token."}), 400
    if len(password) < 4:
        return jsonify({"error": "Please choose a password of at least 4 characters."}), 400
    if has_token():
        return jsonify({"error": "A token is already saved. Use 'Change token' first."}), 400
    save_token(token, password)
    SESSION["token"] = token
    return jsonify({"success": True})


@app.route("/api/unlock", methods=["POST"])
def api_unlock():
    data = request.get_json(force=True)
    password = data.get("password") or ""
    if not has_token():
        return jsonify({"error": "No saved token yet."}), 400
    try:
        SESSION["token"] = unlock_token(password)
    except InvalidToken:
        return jsonify({"error": "Wrong password. Try again."}), 401
    return jsonify({"success": True})


@app.route("/api/reset", methods=["POST"])
def api_reset():
    reset_credentials()
    return jsonify({"success": True})


def require_token():
    if SESSION["token"] is None:
        return None, (jsonify({"error": "Locked. Enter your password first."}), 401)
    return SESSION["token"], None


@app.route("/api/fetch_fields", methods=["POST"])
def api_fetch_fields():
    token, err = require_token()
    if err:
        return err
    project_gid = (request.get_json(force=True).get("project_gid") or "").strip()
    if not project_gid:
        return jsonify({"error": "Project ID required."}), 400
    try:
        tasks = cached_tasks(project_gid, token, force=True)  # always refresh on load
        return jsonify({"fields": available_fields(tasks), "task_count": len(tasks)})
    except AsanaError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {e}"}), 500


@app.route("/api/search", methods=["POST"])
def api_search():
    token, err = require_token()
    if err:
        return err
    data = request.get_json(force=True)
    project_gid = (data.get("project_gid") or "").strip()
    field_name = data.get("field_name")
    search_value = (data.get("search_value") or "").strip()
    mode = data.get("mode", "contains")
    if not all([project_gid, field_name, search_value]):
        return jsonify({"error": "Please fill in all search fields."}), 400
    try:
        tasks = cached_tasks(project_gid, token)  # reuse cache from 'Load fields'
        results = search_tasks(tasks, project_gid, field_name, search_value, mode)
        return jsonify({"results": results, "total_tasks": len(tasks)})
    except AsanaError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {e}"}), 500


if __name__ == "__main__":
    import webbrowser
    webbrowser.open("http://127.0.0.1:5000")
    app.run(debug=False, port=5000)
