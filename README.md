# GreenEvents

[![Tests](https://github.com/IShauryaI/Event-Organiser/actions/workflows/test.yml/badge.svg)](https://github.com/IShauryaI/Event-Organiser/actions/workflows/test.yml)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5.2](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Bootstrap 5.3](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)](https://getbootstrap.com/)

A website where volunteers find and join local environmental events, and organizers run them. Built by a team of five for COMP-8347 at the University of Windsor in Fall 2025.

[Live demo](https://greenevents.pythonanywhere.com)

## Screenshots

| | |
| --- | --- |
| ![The welcome page](docs/screenshots/welcome.png)<br>The welcome page | ![Upcoming events](docs/screenshots/events.png)<br>Upcoming events |
| ![What an organizer sees](docs/screenshots/organizer.png)<br>What an organizer sees | ![What a volunteer sees](docs/screenshots/volunteer.png)<br>What a volunteer sees |

## What it does

**Volunteers** can search events, filter by eight categories, join with one click, and see their history, points and rank.

**Organizers** can create and edit events, see who joined, and follow sign-ups with charts.

### How the waitlist works

1. An event has a set number of spots. The spots are counted while the event is locked in the database, so two people cannot take the last one.
2. When it is full, new people join a waitlist.
3. When someone cancels, or the organizer adds spots, the first person waiting gets the spot and an email.

## Run it

You need Python 3.12 or newer.

```bash
git clone https://github.com/IShauryaI/Event-Organiser.git
cd Event-Organiser
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py loaddata fixtures/users.json fixtures/organizer_profiles.json fixtures/volunteer_profiles.json fixtures/events.json fixtures/registrations.json
python manage.py runserver
```

Open `http://127.0.0.1:8000`. The sample data has 135 made-up people, 61 events and 302 registrations. You can log in as `volunteer_1` or `organizer_1` with the password `password123`.

Emails are printed in the terminal until you add an account to `.env`.

## Test it

```bash
DEBUG=True python manage.py test
```

There are 23 tests. They cover the waitlist, emails, who can edit what, search, dashboards, login and password reset. GitHub runs them on every pull request.

## How it is built

- **Django 5.2** with six models: events, registrations, two kinds of profile, view history and users
- **Bootstrap 5** for the pages, with charts on both dashboards
- **django-allauth** for login by username, email or Google
- **SQLite** for local work

| File | What it does |
| --- | --- |
| `events/registration.py` | Rules for joining, leaving and the waitlist |
| `events/views.py` | Pages |
| `events/management/commands` | Sample data and email reminders |
| `events/tests.py` | Tests |

## Limits

- The impact numbers, such as trees planted, are estimates of a fixed amount for each event. They are not measured.
- Reminder emails need a scheduled task that runs `python manage.py send_event_reminders`.

## Team

| Name | Work |
| --- | --- |
| Zin Mar Htwe | Event CRUD, Models, Forms, Fixtures |
| Neela Priya Das | Registration Logic, Email System, Capacity Management |
| Niket Bhavesh Bhatt | Search/Filter, Pagination, Dashboard Optimization |
| Munna Chowhan | User History, Session Management, Activity Tracking |
| Shaurya Parshad | File Uploads, Google OAuth, Bootstrap Styling |
