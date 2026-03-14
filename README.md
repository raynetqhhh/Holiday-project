# Holiday Study Planner 📚

A full-stack **Student Study Planner** web application built with Python (Flask) and SQLite.

## Features

| Feature | Description |
|---|---|
| 🔐 **Authentication** | Register, login, logout with hashed passwords |
| 📋 **Assignments** | Add, edit, delete assignments with subject, priority, status, and due date |
| 📅 **Calendar View** | Interactive monthly calendar showing all assignment deadlines |
| 📊 **Progress Tracking** | Overall, per-subject, per-priority, and weekly completion stats |
| 🔔 **Notifications** | Bell icon shows overdue and upcoming (≤3 days) tasks in real time |

## Tech Stack

- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Backend**: Python 3 / Flask
- **Database**: SQLite (via `sqlite3` stdlib)
- **Auth**: Werkzeug password hashing + Flask sessions

## Getting Started

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app (creates the database automatically on first run)
python app.py

# 3. Open http://localhost:5000 in your browser
```

## Project Structure

```
Holiday-project/
├── app.py                  # Flask application & routes
├── requirements.txt        # Python dependencies
├── static/
│   ├── css/style.css       # Global stylesheet
│   └── js/main.js          # Navbar, notifications, helpers
└── templates/
    ├── base.html           # Shared layout (navbar, flash, footer)
    ├── index.html          # Landing / home page
    ├── login.html          # Login form
    ├── register.html       # Registration form
    ├── dashboard.html      # Overview stats + upcoming tasks
    ├── assignments.html    # Assignment list with filters
    ├── assignment_form.html# Add / edit form
    ├── calendar.html       # Monthly calendar
    └── progress.html       # Progress charts & tables
```
