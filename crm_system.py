"""CRM System prototype - VVIT Software Engineering Lab (II B.Tech CSE/CSE(AI), 2026-27)
App: python crm_system_300.py     Tests (TC01-TC12): python crm_system_300.py test
Logins: admin/admin123 manager/manager123 ravi/ravi123 anu/anu123 kiran/kiran123 sita/sita123
Standard library only. SQLite for easy running; the schema ports to MySQL."""
import getpass, hashlib, hmac, os, re, sqlite3, sys, unittest
from datetime import date

ADMIN, MANAGER, REP, SUPPORT = "Admin", "Sales Manager", "Sales Rep", "Support Executive"
ALL = {ADMIN, MANAGER, REP, SUPPORT}
ACCESS = {"manage_employees": {ADMIN}, "manage_customers": {ADMIN, MANAGER, REP}, "register_lead": {ADMIN, MANAGER, REP},
          "assign_lead": {ADMIN, MANAGER}, "schedule_followup": {MANAGER, REP}, "record_interaction": {MANAGER, REP, SUPPORT},
          "manage_deals": {MANAGER, REP}, "create_ticket": ALL, "view_customers": ALL,
          "update_ticket": {ADMIN, MANAGER, SUPPORT}, "view_reports": {ADMIN, MANAGER}}

SCHEMA = """  -- the 9 tables of report section 3.3, plus an audit log (section 12)
CREATE TABLE IF NOT EXISTS customer(customer_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, phone TEXT, address TEXT, company TEXT, created_date TEXT DEFAULT CURRENT_DATE);
CREATE TABLE IF NOT EXISTS employee(employee_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT,
  phone TEXT, department TEXT, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('Admin','Sales Manager','Sales Rep','Support Executive')));
CREATE TABLE IF NOT EXISTS lead(lead_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL REFERENCES customer,
  assigned_to INTEGER REFERENCES employee, source TEXT, status TEXT DEFAULT 'New', created_date TEXT DEFAULT CURRENT_DATE);
CREATE TABLE IF NOT EXISTS interaction(interaction_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL
  REFERENCES customer, employee_id INTEGER NOT NULL REFERENCES employee, notes TEXT, interaction_date TEXT DEFAULT CURRENT_DATE,
  interaction_type TEXT CHECK(interaction_type IN ('Call','Email','Meeting')));
CREATE TABLE IF NOT EXISTS follow_up(followup_id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id INTEGER NOT NULL REFERENCES lead,
  employee_id INTEGER NOT NULL REFERENCES employee, followup_date TEXT NOT NULL, status TEXT DEFAULT 'Pending', remarks TEXT);
CREATE TABLE IF NOT EXISTS product(product_id INTEGER PRIMARY KEY AUTOINCREMENT, product_name TEXT NOT NULL,
  description TEXT, price REAL CHECK(price >= 0));
CREATE TABLE IF NOT EXISTS deal(deal_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL REFERENCES customer,
  employee_id INTEGER NOT NULL REFERENCES employee, product_id INTEGER REFERENCES product, deal_amount REAL, close_date TEXT,
  stage TEXT DEFAULT 'New' CHECK(stage IN ('New','In Progress','Won','Lost')));
CREATE TABLE IF NOT EXISTS support_ticket(ticket_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL
  REFERENCES customer, assigned_to INTEGER REFERENCES employee, subject TEXT NOT NULL, created_date TEXT DEFAULT CURRENT_DATE,
  priority TEXT DEFAULT 'Medium' CHECK(priority IN ('Low','Medium','High')),
  status TEXT DEFAULT 'Open' CHECK(status IN ('Open','In Progress','Escalated','Resolved')));
CREATE TABLE IF NOT EXISTS feedback(feedback_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL REFERENCES customer,
  ticket_id INTEGER REFERENCES support_ticket, rating INTEGER CHECK(rating BETWEEN 1 AND 5), comments TEXT,
  feedback_date TEXT DEFAULT CURRENT_DATE);
CREATE TABLE IF NOT EXISTS audit_log(log_id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, action TEXT, entity TEXT,
  entity_id INTEGER, detail TEXT, logged_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""

class CRMError(Exception): pass
class AccessDenied(CRMError): pass

def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16)
    return salt.hex() + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 100_000).hex()

def check_pw(pw, stored): return hmac.compare_digest(hash_pw(pw, bytes.fromhex(stored.split("$")[0])), stored)

class CRM:
    def __init__(self, path="crm.db"):
        self.path, self.user = path, None
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
    # ---- helpers ----
    def _need(self, action):
        if self.user is None: raise AccessDenied("Please login first.")
        if self.user["role"] not in ACCESS[action]: raise AccessDenied(f"Access denied: {self.user['role']} cannot {action}.")
    def _check(self, ok, msg):
        if not ok: raise CRMError(msg)
    def _q(self, sql, params=()): return self.db.execute(sql, params).fetchall()
    def _has(self, table, col, val): return bool(self._q(f"SELECT 1 FROM {table} WHERE {col}=?", (val,)))
    def _run(self, sql, params, audit):  # write + audit trail + commit
        cur = self.db.execute(sql, params)
        self.db.execute("INSERT INTO audit_log(user,action,entity,entity_id,detail) VALUES(?,?,?,?,?)",
                        (self.user["username"], audit[0], audit[1], cur.lastrowid, audit[2]))
        self.db.commit()
        return cur.lastrowid
    # ---- authentication and employees (TC01, TC02) ----
    def login(self, username, password):
        row = self.db.execute("SELECT * FROM employee WHERE username=?", (username,)).fetchone()
        self._check(row and check_pw(password, row["password_hash"]), "Invalid username or password.")
        self.user = row
        return row["role"]
    def logout(self): self.user = None
    def add_employee(self, name, role, username, password):
        self._need("manage_employees")
        self._check(role in ALL and len(password) >= 6, "Valid role and 6+ character password required.")
        return self._run("INSERT INTO employee(name,role,username,password_hash) VALUES(?,?,?,?)",
                         (name, role, username, hash_pw(password)), ("CREATE", "employee", role))
    # ---- customers (TC03) ----
    def add_customer(self, name, email, phone="", address="", company=""):
        self._need("manage_customers")
        self._check(name.strip(), "Customer name is required.")
        self._check(re.match(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$", email), "Invalid email format.")
        self._check(not phone or re.match(r"^\+?\d{10,13}$", phone), "Phone must be 10-13 digits.")
        self._check(not self._has("customer", "email", email), "Duplicate customer: email already exists.")
        return self._run("INSERT INTO customer(name,email,phone,address,company) VALUES(?,?,?,?,?)",
                         (name, email, phone, address, company), ("CREATE", "customer", name))
    def search_customers(self, term):
        self._need("view_customers")
        return self._q("SELECT * FROM customer WHERE name LIKE ? OR email LIKE ? OR company LIKE ? ORDER BY name", (f"%{term}%",) * 3)
    # ---- leads and follow-ups (TC04 - TC06) ----
    def register_lead(self, customer_id, source="Website Enquiry"):
        self._need("register_lead")
        self._check(self._has("customer", "customer_id", customer_id), "Customer not found.")
        return self._run("INSERT INTO lead(customer_id,source) VALUES(?,?)", (customer_id, source), ("CREATE", "lead", source))
    def assign_lead(self, lead_id, employee_id):
        self._need("assign_lead")
        emp = self._q("SELECT role FROM employee WHERE employee_id=?", (employee_id,))
        self._check(emp and emp[0]["role"] in (REP, MANAGER), "Leads can only be assigned to sales staff.")
        self._check(self._has("lead", "lead_id", lead_id), "Lead not found.")
        self._run("UPDATE lead SET assigned_to=? WHERE lead_id=?", (employee_id, lead_id), ("ASSIGN", "lead", f"to {employee_id}"))
    def update_lead_status(self, lead_id, status):
        self._need("register_lead")
        self._check(status in ("New", "Contacted", "Qualified", "Unqualified"), "Invalid lead status.")
        self._run("UPDATE lead SET status=? WHERE lead_id=?", (status, lead_id), ("STATUS", "lead", status))
    def schedule_followup(self, lead_id, when, remarks=""):
        self._need("schedule_followup")
        try: ok = date.fromisoformat(when) >= date.today()
        except ValueError: raise CRMError("Date must be YYYY-MM-DD.")
        self._check(ok, "Follow-up date cannot be in the past.")
        self._check(self._has("lead", "lead_id", lead_id), "Lead not found.")
        return self._run("INSERT INTO follow_up(lead_id,employee_id,followup_date,remarks) VALUES(?,?,?,?)",
                         (lead_id, self.user["employee_id"], when, remarks), ("CREATE", "follow_up", when))
    def due_followups(self):  # reminders for the logged-in employee
        self._need("schedule_followup")
        return self._q("SELECT f.followup_id, f.followup_date, c.name AS customer, f.remarks FROM follow_up f "
                       "JOIN lead l USING(lead_id) JOIN customer c ON c.customer_id=l.customer_id "
                       "WHERE f.status='Pending' AND f.followup_date<=? AND f.employee_id=? ORDER BY f.followup_date",
                       (date.today().isoformat(), self.user["employee_id"]))
    # ---- interactions (TC07) ----
    def record_interaction(self, customer_id, kind, notes):
        self._need("record_interaction")
        self._check(kind in ("Call", "Email", "Meeting") and self._has("customer", "customer_id", customer_id),
                    "Valid customer and type (Call/Email/Meeting) required.")
        return self._run("INSERT INTO interaction(customer_id,employee_id,interaction_type,notes) VALUES(?,?,?,?)",
                         (customer_id, self.user["employee_id"], kind, notes), ("CREATE", "interaction", kind))
    def interaction_history(self, customer_id):
        self._need("view_customers")
        return self._q("SELECT i.interaction_date, i.interaction_type, i.notes, e.name AS by_employee FROM interaction i "
                       "JOIN employee e USING(employee_id) WHERE i.customer_id=? ORDER BY i.interaction_id", (customer_id,))
    # ---- products and deals (TC08) ----
    def add_product(self, name, price, description=""):
        self._need("manage_deals")
        return self._run("INSERT INTO product(product_name,description,price) VALUES(?,?,?)", (name, description, price),
                         ("CREATE", "product", name))
    def create_deal(self, customer_id, product_id, amount):
        self._need("manage_deals")
        self._check(amount > 0, "Deal amount must be positive.")
        return self._run("INSERT INTO deal(customer_id,employee_id,product_id,deal_amount) VALUES(?,?,?,?)",
                         (customer_id, self.user["employee_id"], product_id, amount), ("CREATE", "deal", f"amount {amount}"))
    def update_deal_stage(self, deal_id, stage):
        self._need("manage_deals")
        self._check(stage in ("New", "In Progress", "Won", "Lost"), "Stage must be New, In Progress, Won or Lost.")
        closed = date.today().isoformat() if stage in ("Won", "Lost") else None
        self._run("UPDATE deal SET stage=?, close_date=? WHERE deal_id=?", (stage, closed, deal_id), ("STAGE", "deal", stage))
    # ---- support tickets and feedback (TC09, TC10) ----
    def create_ticket(self, customer_id, subject, priority="Medium", assigned_to=None):
        self._need("create_ticket")
        self._check(subject.strip() and self._has("customer", "customer_id", customer_id), "Valid customer and subject required.")
        return self._run("INSERT INTO support_ticket(customer_id,assigned_to,subject,priority) VALUES(?,?,?,?)",
                         (customer_id, assigned_to, subject, priority), ("CREATE", "support_ticket", subject))
    def update_ticket(self, ticket_id, status=None, priority=None):
        self._need("update_ticket")
        self._check(self._has("support_ticket", "ticket_id", ticket_id), "Ticket not found.")
        self._run("UPDATE support_ticket SET status=COALESCE(?,status), priority=COALESCE(?,priority) WHERE ticket_id=?",
                  (status, priority, ticket_id), ("UPDATE", "support_ticket", f"{status} {priority}"))
    def add_feedback(self, customer_id, rating, comments="", ticket_id=None):
        self._need("create_ticket")
        self._check(1 <= rating <= 5, "Rating must be 1-5.")
        return self._run("INSERT INTO feedback(customer_id,ticket_id,rating,comments) VALUES(?,?,?,?)",
                         (customer_id, ticket_id, rating, comments), ("CREATE", "feedback", str(rating)))
    # ---- reports (TC11) and audit trail ----
    def sales_support_report(self):  # report section 4.5
        self._need("view_reports")
        return self._q("SELECT c.name AS customer, COALESCE(e.name,'-') AS assigned_to, COALESCE(d.stage,'-') AS deal_stage, "
                       "COALESCE('TKT-'||(100+t.ticket_id),'-') AS ticket, COALESCE(t.status,'-') AS ticket_status "
                       "FROM customer c LEFT JOIN deal d ON d.customer_id=c.customer_id "
                       "LEFT JOIN employee e ON e.employee_id=d.employee_id "
                       "LEFT JOIN support_ticket t ON t.customer_id=c.customer_id ORDER BY c.name")
    def audit_trail(self, limit=20):
        self._need("manage_employees")
        return self._q("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,))

def seed_demo(crm):  # demo data from report sections 4.4 and 4.5
    if crm._q("SELECT 1 FROM employee"): return
    for name, role, user in [("System Admin", ADMIN, "admin"), ("Meera", MANAGER, "manager"), ("Ravi", REP, "ravi"),
                             ("Anu", REP, "anu"), ("Kiran", REP, "kiran"), ("Sita", SUPPORT, "sita")]:
        crm.db.execute("INSERT INTO employee(name,role,username,password_hash) VALUES(?,?,?,?)", (name, role, user, hash_pw(user + "123")))
    crm.db.commit()
    crm.login("manager", "manager123")
    abc, green, bright = (crm.add_customer(n, f"{k}@example.com", company=n) for n, k in
                          [("ABC Technologies", "abc"), ("Green Stores", "green"), ("Bright Solutions", "bright")])
    lead = crm.register_lead(abc)
    crm.assign_lead(lead, 3); crm.update_lead_status(lead, "Contacted")
    crm.login("ravi", "ravi123")
    crm.schedule_followup(lead, date.today().isoformat(), "CRM software enquiry")
    crm.record_interaction(abc, "Call", "Customer needs a CRM for 20 users.")
    prod = crm.add_product("CRM Software", 50000, "Licence for 20 users")
    crm.update_deal_stage(crm.create_deal(abc, prod, 50000), "In Progress")
    crm.login("anu", "anu123"); crm.update_deal_stage(crm.create_deal(green, prod, 45000), "Won")
    crm.login("kiran", "kiran123"); crm.create_deal(bright, prod, 60000)
    crm.login("sita", "sita123")
    crm.create_ticket(abc, "Unable to download invoice", "High", 6)
    crm.update_ticket(crm.create_ticket(green, "Report layout issue", "Low", 6), status="Resolved")
    crm.logout()

# ---------------- command-line interface ----------------
def table(rows, title=""):
    print(f"\n== {title} ==" if title else "")
    if not rows: return print("(no records)")
    w = [max(len(c), *(len(str(r[c])) for r in rows)) for c in rows[0].keys()]
    print(" | ".join(c.upper().ljust(n) for c, n in zip(rows[0].keys(), w)) + "\n" + "-" * (sum(w) + 3 * len(w)))
    for r in rows: print(" | ".join(str(v).ljust(n) for v, n in zip(tuple(r), w)))

def ask(prompt, cast=str):
    while True:
        try: return cast(input(prompt + ": ").strip())
        except ValueError: print("  Invalid input.")

def run_cli():
    crm = CRM()
    seed_demo(crm)
    print("=== Customer Relationship Management System ===")
    while crm.user is None:
        try: crm.login(ask("Username"), getpass.getpass("Password: "))
        except CRMError as e: print(" ", e)
    print(f"Welcome, {crm.user['name']} ({crm.user['role']})")
    I = lambda p: ask(p, int)
    menu = [("Add customer", "manage_customers", lambda: print("ID:", crm.add_customer(ask("Name"), ask("Email"), ask("Phone"), ask("Address"), ask("Company")))),
            ("Search customers", "view_customers", lambda: table(crm.search_customers(ask("Search")))),
            ("Register lead", "register_lead", lambda: print("ID:", crm.register_lead(I("Customer ID"), ask("Source")))),
            ("Assign lead", "assign_lead", lambda: crm.assign_lead(I("Lead ID"), I("Employee ID"))),
            ("Update lead status", "register_lead", lambda: crm.update_lead_status(I("Lead ID"), ask("New/Contacted/Qualified/Unqualified"))),
            ("Schedule follow-up", "schedule_followup", lambda: crm.schedule_followup(I("Lead ID"), ask("Date YYYY-MM-DD"), ask("Remarks"))),
            ("My due follow-ups", "schedule_followup", lambda: table(crm.due_followups())),
            ("Record interaction", "record_interaction", lambda: crm.record_interaction(I("Customer ID"), ask("Call/Email/Meeting"), ask("Notes"))),
            ("Interaction history", "view_customers", lambda: table(crm.interaction_history(I("Customer ID")))),
            ("Create deal", "manage_deals", lambda: print("ID:", crm.create_deal(I("Customer ID"), I("Product ID"), ask("Amount", float)))),
            ("Update deal stage", "manage_deals", lambda: crm.update_deal_stage(I("Deal ID"), ask("New/In Progress/Won/Lost"))),
            ("Create ticket", "create_ticket", lambda: print("ID:", crm.create_ticket(I("Customer ID"), ask("Subject"), ask("Low/Medium/High")))),
            ("Update ticket", "update_ticket", lambda: crm.update_ticket(I("Ticket ID"), ask("Open/In Progress/Escalated/Resolved"))),
            ("Add feedback", "create_ticket", lambda: crm.add_feedback(I("Customer ID"), I("Rating 1-5"), ask("Comments"))),
            ("Sales & support report", "view_reports", lambda: table(crm.sales_support_report(), "Sales and Support Report")),
            ("Add employee", "manage_employees", lambda: crm.add_employee(ask("Name"), ask("Role"), ask("Username"), getpass.getpass("Password: "))),
            ("Audit trail", "manage_employees", lambda: table(crm.audit_trail()))]
    items = [m for m in menu if crm.user["role"] in ACCESS[m[1]]]
    while True:
        print("\n" + "\n".join(f" {i:>2}. {m[0]}" for i, m in enumerate(items, 1)))
        choice = I("Choose (0 = logout)")
        if choice == 0: break
        if 1 <= choice <= len(items):
            try: items[choice - 1][2]()
            except (CRMError, sqlite3.IntegrityError) as e: print("  !", e)

# ---------------- test cases TC01-TC12 (report section 5.1) ----------------
class CRMTests(unittest.TestCase):
    def setUp(self): self.crm = CRM(":memory:"); seed_demo(self.crm)
    def as_(self, user): self.crm.login(user, user + "123")
    def one(self, sql): return self.crm._q(sql)[0][0]
    def test_tc01_tc02_login(self):
        self.assertEqual(self.crm.login("ravi", "ravi123"), REP)
        with self.assertRaisesRegex(CRMError, "Invalid username"): self.crm.login("ravi", "wrong")
    def test_tc03_add_customer(self):
        self.as_("ravi")
        self.crm.add_customer("New Co", "new@example.com", "9123456789")
        self.assertEqual(len(self.crm.search_customers("New Co")), 1)
        with self.assertRaisesRegex(CRMError, "Duplicate"): self.crm.add_customer("Again", "new@example.com")
        with self.assertRaisesRegex(CRMError, "email"): self.crm.add_customer("Bad", "nope")
    def test_tc04_tc05_register_and_assign_lead(self):
        self.as_("manager")
        lid = self.crm.register_lead(self.crm.add_customer("A", "a@example.com"))
        self.crm.assign_lead(lid, 4)
        self.assertEqual(self.one(f"SELECT assigned_to FROM lead WHERE lead_id={lid}"), 4)
    def test_tc06_schedule_followup(self):
        self.as_("ravi")
        fid = self.crm.schedule_followup(1, date.today().isoformat())
        self.assertIn(fid, [r["followup_id"] for r in self.crm.due_followups()])
        with self.assertRaises(CRMError): self.crm.schedule_followup(1, "2000-01-01")
    def test_tc07_tc08_interaction_and_deal_stage(self):
        self.as_("ravi")
        n = len(self.crm.interaction_history(1))
        self.crm.record_interaction(1, "Email", "Sent quotation")
        self.assertEqual(len(self.crm.interaction_history(1)), n + 1)
        self.crm.update_deal_stage(1, "Won")
        self.assertEqual(self.one("SELECT stage FROM deal WHERE deal_id=1"), "Won")
    def test_tc09_tc10_ticket_create_and_resolve(self):
        self.as_("sita")
        self.assertIsInstance(self.crm.create_ticket(3, "Login problem"), int)
        self.crm.update_ticket(1, status="Resolved")
        self.assertEqual(self.one("SELECT status FROM support_ticket WHERE ticket_id=1"), "Resolved")
    def test_tc11_sales_report(self):
        self.as_("manager")
        rep = {r["customer"]: r for r in self.crm.sales_support_report()}
        self.assertEqual((rep["ABC Technologies"]["assigned_to"], rep["ABC Technologies"]["ticket"]), ("Ravi", "TKT-101"))
        self.assertEqual((rep["Green Stores"]["ticket_status"], rep["Bright Solutions"]["ticket"]), ("Resolved", "-"))
    def test_tc12_unauthorized_access(self):
        self.as_("ravi")
        with self.assertRaises(AccessDenied): self.crm.sales_support_report()
        self.as_("sita")
        with self.assertRaises(AccessDenied): self.crm.add_customer("X", "x@example.com")

if __name__ == "__main__":
    unittest.main(argv=["crm"], verbosity=2) if sys.argv[1:] == ["test"] else run_cli()
