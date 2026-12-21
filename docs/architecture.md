# Architecture

One Django project with one app. The server renders the pages, and JavaScript is
only used for the calendar, the searches and the confirmation dialogs.

```mermaid
flowchart LR
    Browser -->|forms and pages| Views
    Calendar[Calendar in the browser] -->|JSON| Views
    Views --> Forms
    Views --> Models
    Forms --> Models
    Models --> DB[(SQLite)]
```

| Part | File | Job |
| --- | --- | --- |
| Models | `clinic/models.py` | Data, the overlap rule and the "not invoiced" query |
| Views | `clinic/views.py` | Pages, invoicing, payments and reports |
| Forms | `clinic/forms.py` | Validation and styles of the inputs |
| Templates | `clinic/templates/` | HTML |
| Demo data | `clinic/management/commands/seed_demo.py` | Fictional patients |

## Data model

```mermaid
erDiagram
    Patient ||--o{ Appointment : books
    Patient ||--o{ Diagnosis : receives
    Patient ||--o{ TreatmentPlan : has
    Patient ||--o{ Invoice : pays
    Patient ||--o| MedicalHistory : has
    MedicalHistory ||--o{ MedicalHistoryEntry : contains
    TreatmentPlan ||--o{ TreatmentPlanItem : contains
    Treatment ||--o{ TreatmentPlanItem : "is used in"
    TreatmentPlan |o--o{ Invoice : "is billed by"
    Invoice ||--o{ InvoiceItem : contains
    TreatmentPlanItem |o--o{ InvoiceItem : "is billed in"
    Invoice ||--o{ Payment : receives
```

`InvoiceItem` copies the description and price of the treatment. If the catalog
changes later, old invoices stay as they were.

## From a treatment to a payment

1. The dentist adds a treatment to a plan and marks it as done.
2. The invoice form shows the items of that plan. Those already in an active
   invoice cannot be selected.
3. The server checks the selection again, adds the tax, and saves the invoice
   and its lines in one transaction.
4. Each payment lowers the balance. The invoice goes from `pending` to `partial`
   and then to `paid`.
5. An invoice without payments can be cancelled. Its items can then be invoiced
   again.
