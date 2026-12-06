# Customer Relationship Management (CRM) System

A command-line CRM prototype written in Python. It manages the full customer lifecycle: enquiry, lead, follow-up, sales deal and after-sales support.

Developed for the **Software Engineering Laboratory** (II B.Tech CSE / CSE(AI), 2026-27) at **VVIT University, Namburu**.

## Problem it solves
Organizations often keep customer details in notebooks, spreadsheets and emails. That makes it hard to find information, remember follow-ups, track sales and answer complaints on time. This CRM keeps everything in one central database with role-based access.

## Features
- **Secure login** with salted PBKDF2 password hashing
- **Role-based access** for Admin, Sales Manager, Sales Rep and Support Executive
- **Customer management** with email and phone validation and duplicate detection
- **Lead management**: register, assign to sales staff, track status
- **Follow-ups** with due-today reminders
- **Interaction history** of calls, emails and meetings
- **Deal tracking** through New, In Progress, Won and Lost
- **Support tickets** with priority and status, plus customer feedback
- **Sales and support report** for managers
- **Audit trail** of every change

## Requirements
Python 3.8 or newer. No external packages are needed (standard library only).

## Getting started
```bash
git clone https://github.com/<your-username>/crm-system.git
cd crm-system
python crm_system.py
```
On the first run the program creates `crm.db` and fills it with demo data.

## Demo logins
| Username | Password | Role |
|---|---|---|
| admin | admin123 | Admin |
| manager | manager123 | Sales Manager |
| ravi | ravi123 | Sales Rep |
| anu | anu123 | Sales Rep |
| kiran | kiran123 | Sales Rep |
| sita | sita123 | Support Executive |

These credentials are for the prototype only. Do not use them in a real deployment.

## What each role can do
| Role | Main permissions |
|---|---|
| Admin | Manage employees, customers, view reports and audit trail |
| Sales Manager | Customers, leads, assignments, follow-ups, deals, reports |
| Sales Rep | Customers, leads, follow-ups, interactions, deals |
| Support Executive | View customers, record interactions, manage tickets |

## Sample output
Logging in as `manager` and choosing **Sales & support report**:

```
== Sales and Support Report ==
CUSTOMER         | ASSIGNED_TO | DEAL_STAGE  | TICKET  | TICKET_STATUS
-------------------------------------------------------------------------
ABC Technologies | Ravi        | In Progress | TKT-101 | Open
Bright Solutions | Kiran       | New         | -       | -
Green Stores     | Anu         | Won         | TKT-102 | Resolved
```

## Database
SQLite with 9 tables plus an audit log:

`customer`, `employee`, `lead`, `interaction`, `follow_up`, `product`, `deal`, `support_ticket`, `feedback`, `audit_log`

## Running the tests
```bash
python crm_system.py test
```
The tests cover the 12 test cases from the project report:

| ID | Test case |
|---|---|
| TC01-02 | Valid login succeeds, invalid password is rejected |
| TC03 | Add a customer (with duplicate and email checks) |
| TC04-05 | Register a lead and assign it to an employee |
| TC06 | Schedule a follow-up |
| TC07 | Record a customer interaction |
| TC08 | Update a deal stage |
| TC09-10 | Create and resolve a support ticket |
| TC11 | Generate the sales and support report |
| TC12 | Unauthorized users are denied access |

## Project structure
```
crm-system/
├── crm_system.py            # application, database layer, CLI and tests
├── README.md
├── .gitignore
└── .github/workflows/
    └── tests.yml            # runs the tests on every push
```

## Software Engineering phases
Communication, Planning, Modeling, Construction, Testing and Deployment. See the project report and presentation for the full details.

## Future enhancements
- Web interface (Flask or Django) and MySQL database
- Email and mobile notifications
- Customer self-service portal
- Sales analytics and AI-assisted lead scoring

## Team
P Mojesh, P Naga Spandana, P Nithin Kumar, P Sai Shirisha, P Jahnavi

**Course Instructor:** Dr. Mahammad Firose Shaik, Associate Professor, Dept. of CSE & AI, VVIT University, Namburu
