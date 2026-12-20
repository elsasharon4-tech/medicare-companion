# medicare-companion
medicare app developing
# MediCare Companion

A web app that helps elderly people and their families manage medicine
schedules. Family members can see which doses were taken, pending or missed,
and get an email when a dose is missed.

## Why I built it

Many elderly people miss doses or forget which tablets to take, and family
members living elsewhere can't see what is happening. This app gives both
sides a simple shared view.

## Features

- Register and log in (passwords are hashed, never stored as plain text)
- Add, list and delete medicines with dose and time
- Today's schedule with a "Mark as taken" button
- Share your schedule with family members by username
- Family view showing Taken / Pending / Missed status

- Each user can only see and change their own data

## Tech stack

Python, Flask, SQLite, HTML, CSS, Jinja templates, Git/GitHub

## Run it locally

1. Install Python 3 and Flask: `py -m pip install -r requirements.txt`
2. (Optional, for email) set `MAIL_USER` and `MAIL_PASSWORD` in your terminal
   using a Gmail app password.
3. Run `py flaskapp.py` and open http://127.0.0.1:5001

## What I learned

Routing and templates in Flask, SQL and database design (users, medicines,
logs, shared access), password hashing and sessions, access control,
sending email with SMTP, keeping secrets out of code, and deployment.
## Screenshots

![Home page](screenshots/home.png)

![Today's schedule](screenshots/today.png)

![Add medicine](screenshots/add.png)

![Family view](screenshots/family.png)
## Live demo

- Website: https://sharonelsa.pythonanywhere.com
- Demo video (earlier teal theme, same features):: https://drive.google.com/file/d/191PrG4OpXNKcooM0KWPUkOI1aFr411z5/view?usp=sharing

## Author

[Sharon elsa biju], Integrated MCA student
