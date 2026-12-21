# Dental practice management

[![Tests](https://github.com/ssammuzz/dental-practice-management/actions/workflows/tests.yml/badge.svg)](https://github.com/ssammuzz/dental-practice-management/actions/workflows/tests.yml)

A web application for a small dental practice: patients, appointments, clinical
history, treatment plans, invoices and payments. Built with Django 6, SQLite and
server-rendered pages. The interface is in Spanish.

![Dashboard with the income of the month, pending invoices and today's appointments](docs/dashboard.png)

All the people and amounts in the screenshots are fictional.

> **This is a portfolio project.** Do not use it with real patient data as it
> is: see [Limits](#limits).

## What it does

- **Patients**: contact details, diagnoses, attachments and clinical history.
- **Appointments**: weekly calendar with drag and drop. Overlapping
  appointments are rejected.
- **Treatment plans**: treatments with quantity, price, discount and status.
- **Invoices**: created from the treatments of a plan, with tax. A
  treatment can only be in one active invoice.
- **Payments**: partial payments, with a record of who received each one.
- **Reports**: income of the month, debt, and finished work not invoiced yet.

| Calendar | Treatment plan | New invoice |
| --- | --- | --- |
| ![Weekly calendar with appointments](docs/calendar.png) | ![Treatment plan with two finished treatments](docs/treatment-plan.png) | ![Form where an invoiced treatment can no longer be selected](docs/new-invoice.png) |

## Run it

Requires Python 3.12 or newer.

```bash
git clone https://github.com/ssammuzz/dental-practice-management.git
cd dental-practice-management
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cd dental_clinic
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in with the user you created. `seed_demo`
adds six fictional patients, and refuses to run if there are patients already.

Run the tests with `python manage.py test clinic`.

### Settings

Without any variable, the project runs in development mode.

| Variable | Use |
| --- | --- |
| `DJANGO_DEBUG` | `0` turns development mode off. The secret key is then required |
| `DJANGO_SECRET_KEY` | Secret key |
| `DJANGO_ALLOWED_HOSTS` | Host names, separated by spaces |

## How it is built

- [Architecture](docs/architecture.md): parts, data model and the path of an
  invoice.
- [Decisions](docs/decisions.md): what was chosen, why, and what it costs.

## Limits

- **No roles**: every user who signs in can see and change everything.
- **Attachments**: they are only served in development mode, and without asking
  for a login.
- **Clinical history**: if the form has an error, the text typed is lost.
- **Currency**: some pages always show `$`, whatever the clinic settings say.
- **Tests**: they cover login, the calendar, treatment plans, invoices, payments
  and local dates. They do not cover the clinical history or most forms.

## Who wrote what

I built the application in March 2026 with help from AI assistants. In December
2026, Claude reviewed it, fixed the bugs it found, and wrote the tests, the demo
data and this documentation. The first commit is my version, and the rest of the
history says who wrote each change.

This repository is a separate copy made for my portfolio. The libraries included
in `dental_clinic/static` keep their own licenses: see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
