# CampusDesk — Student Management System

A responsive student directory and management dashboard built with **Python, Flask, SQLite, HTML, CSS and JavaScript**.

![CampusDesk dashboard](screenshots/dashboard.png)

## Features

- Dashboard overview with total student and department statistics
- Add, edit and delete student records
- Search by name, student ID, department, email or phone
- Filter records by department
- Export student records as CSV
- Responsive layout for desktop, tablet and mobile
- SQLite database with parameterized SQL queries
- Form validation and duplicate Student ID handling
- Demo records automatically added to a fresh database
- Pagination (10 students per page)
- Admin login and logout
- CSRF protection on all forms
- CSV formula-injection protection
- Automated tests run by GitHub Actions

## Tech stack

- Backend: Python + Flask
- Database: SQLite
- Frontend: HTML, CSS, vanilla JavaScript
- Deployment: Gunicorn / Render

## Run locally

Requires Python 3.10+.

```bash
git clone https://github.com/MiftahaNowar/campusdesk-student-management.git
cd campusdesk-student-management
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 and log in as `admin`. Set the `ADMIN_PASSWORD` environment variable to choose a password; otherwise a temporary one is printed in the terminal.

## Run tests

```bash
python -m unittest discover -s tests -t .
```

## Deployment

`render.yaml` is included for Render (Blueprint). On the free tier the SQLite file is reset on restart, so use it only as a demo.

## Project structure

```text
StudentManagementSystem_Web/
├── app.py
├── requirements.txt
├── Procfile
├── render.yaml
├── tests/
│   └── test_app.py
├── .github/workflows/tests.yml
├── README.md
├── .gitignore
├── templates/
│   ├── index.html
│   └── login.html
└── static/
    └── style.css
```

## Database design

`students` table:

| Column | Type | Notes |
|---|---|---|
| id | INTEGER | Primary key |
| name | TEXT | Required |
| student_id | TEXT | Required, unique |
| department | TEXT | Required |
| email | TEXT | Optional |
| phone | TEXT | Optional |
| created_at | TEXT | Record creation timestamp |

## Future improvements

- Role-based access
- PostgreSQL for production hosting
- Student profile pages and attendance tracking

## Notes before publishing

- This is a **portfolio/demo project**, not a secure production student information system.
- The demo database is seeded with fictional sample records. Never enter real student personal information into a public demo.
- There is a single admin account. Use a persistent managed database before storing real institutional records.
- The free Render service may sleep when inactive, so the first visit after inactivity can take a little longer.

## Author

**Miftaha Nowar**  
Computer Science & Engineering Student  
East West University
