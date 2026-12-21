# Decisions

## The overlap rule lives in the model

`Appointment.clean()` compares the new appointment with the others of that day.
Two appointments overlap when each one starts before the other ends.

**Why**: the form and the calendar need the same rule.

**Cost**: Django does not call `clean()` when saving. The form does it by itself,
but the calendar has to call `full_clean()`. Forgetting that call was a real bug:
dragging an appointment could place it on top of another.

## "Not invoiced" is a query, not a field

`TreatmentPlanItem.objects.not_invoiced()` looks for items without an active
invoice. The invoice form, the dashboard and the report use it.

**Why**: a field such as `is_invoiced` could disagree with the invoices, for
example after cancelling one.

**Cost**: one more subquery each time, which does not matter for the data of a
small practice.

## Money uses `Decimal`

**Why**: `float` cannot store amounts such as 0.10 exactly, and the error grows
when adding. The tax is rounded to cents once, when the invoice is created.

## SQLite

**Why**: the practice needs one computer and no database server.

**Cost**: only one process can write at a time, and simultaneous invoices are not
covered by the tests. Several computers would need PostgreSQL, plus a lock on the
items while the invoice is created.

## Libraries are included in the repository

Bootstrap, its icons, FullCalendar and SweetAlert2 are in `static/`.

**Why**: the application works without an internet connection.

**Cost**: updates are manual. The files are exact copies of the published
versions listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Changes need a form

Marking a treatment as done or deleting it uses `POST` with a CSRF token.

**Why**: with a plain link, another site could trigger the change while the
dentist is signed in.
