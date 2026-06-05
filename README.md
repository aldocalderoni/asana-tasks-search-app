# Asana Task Search

A tiny app that runs in your web browser and lets you find tasks in an Asana
project by **any column** — not just the name or ID that Asana itself allows.

## Setup (once per computer)

1. **Install Python** from <https://www.python.org/downloads/>.
   On the first screen of the installer, **tick "Add python.exe to PATH"**,
   then click *Install Now*. (This installer is digitally signed, so Windows
   Smart App Control trusts it.)
2. Put this folder somewhere on your **local disk** (e.g. your Documents) —
   not on a network drive.

## Running it

Just **double-click `run.bat`**.

- The first time, it quietly downloads the few components it needs (takes a
  minute).
- Every time after that it starts right away and **opens your browser**
  automatically at <http://127.0.0.1:5000>.

In the app:

1. **First time only:** paste your Asana token and choose a password.
2. **Every other time:** just type your password to unlock.
3. Paste a Project ID, click **Load columns**, pick a column, type a value,
   **Search**.

To stop the app, just close the black command window.

## Where do I find these?

- **Asana token:** Asana → your profile photo → *My Settings* → *Apps* →
  *Manage Developer Apps* → *Create new token*.
- **Project ID:** open the project in Asana; it's the long number in the URL:
  `app.asana.com/0/`**`1204607063774195`**`/list`.

## Is my token safe?

Yes. It's encrypted with the password you choose (the password is never
stored), and saved only in a `config` folder next to the app on your own
computer. Without the password, the saved file can't be read. Forgot the
password? Click **Forgot password / start over** and enter the token again.

## Searchable columns

Standard: Name, Description, Assignee, Section/Column, Tags, Due date,
Start date, Created, Modified, Completed, Collaborators, Projects, Task ID —
plus **every custom field** in the project (text, number, single/multi-select,
date, people, formula, etc.).

---

### Note on Smart App Control / antivirus

This app deliberately runs from its Python source instead of being packaged as
a single `.exe`. A homemade `.exe` is **unsigned**, and Windows 11's *Smart App
Control* (and many antivirus tools) block unsigned `.exe` files by default. By
running from source through the official, signed Python, nothing gets blocked.

> An optional `build.bat` is included for anyone who *does* want to build a
> standalone `.exe` — but expect Smart App Control to block it unless the file
> is code-signed. Running from source (above) is the recommended path.
