# Zero-Friction Digital Visitor, Asset & Lab Compliance Portal

A Flask + MySQL starter application based on the workflow discussed.

## Included workflow

### 1. Login and roles
- Admin: full access, can approve borrowing requests and scan QR codes.
- Security: can scan visitor and borrowing QR codes.
- Lab in-charge: can approve/reject asset and lab-equipment requests and scan QR codes.
- User: can register visitors and submit borrowing requests.

### 2. Visitor QR pass
- Register visitor name, USN (optional), department, destination and purpose.
- The system creates one visitor QR pass.
- Security scans the same QR at entry to mark the visitor `checked_in`.
- Security scans the same QR at exit to mark the visitor `checked_out`.
- Visitor checkout is blocked if the visitor still has any item marked `checked_out`.

### 3. Asset and lab-equipment requests
- Select a visitor who is currently checked in.
- Select an available asset or lab equipment item.
- Submit the request.
- Admin or lab in-charge approves/rejects it.
- A borrowing QR is generated only after approval.
- Security/lab in-charge scans the borrowing QR to issue the item (`checked_out`).
- Scan the same borrowing QR again when the item is returned; item becomes `available`.

### 4. Dashboard
Shows visitor counts, available/borrowed assets, available/borrowed equipment, pending requests and overdue requests.

## Setup (Windows)

### Step 1: Extract and open
Extract the ZIP and open the `campus_portal_project` folder in VS Code.

### Step 2: Create the database
1. Open MySQL Workbench.
2. Open `schema.sql`.
3. Execute the complete script (lightning icon).
4. Confirm that the `campus_portal` database appears.

### Step 3: Open VS Code terminal
Make sure the terminal is in the project folder, where `app.py` is located.

```powershell
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### Step 4: Set your MySQL password
In the SAME PowerShell terminal, replace the text with your own MySQL password:

```powershell
$env:DB_PASSWORD="YOUR_MYSQL_PASSWORD"
```

Do not share your MySQL password with anyone.

### Step 5: Create demo users and sample inventory

```powershell
python seed_demo.py
```

This creates four demo accounts and sample assets/equipment. Run it after importing `schema.sql`.

### Step 6: Start the application

```powershell
python app.py
```

Open: http://127.0.0.1:5000

## Demo login accounts

| Role | Username | Password |
|---|---|---|
| Admin | admin | admin123 |
| Security | security | security123 |
| Lab in-charge | incharge | incharge123 |
| User | student | student123 |

These are demo credentials only. Change them before any real deployment.

## Suggested demo sequence

1. Log in as `student`.
2. Register a visitor with a destination and purpose. Open the visitor detail page and show the QR.
3. Log out and log in as `security`; open **Scan QR** and scan the visitor QR to check in.
4. Log in as `student`; open **Borrow Requests**, choose the checked-in visitor and an available item, then submit.
5. Log in as `incharge`; approve the pending request.
6. Open **Borrow Requests** to view the generated borrowing QR.
7. Log in as `security` or `incharge`; scan the borrowing QR to issue the item.
8. Scan the same borrowing QR again to return it.
9. Scan the visitor QR again to check the visitor out.
10. Show the dashboard updates.

## QR scanning notes

The scanner page uses the `html5-qrcode` browser library from a CDN, so the device needs internet access for the camera scanner library to load. You can also paste/type the QR token manually in the scanner page. Camera access generally requires localhost or HTTPS and browser permission.

## Important implementation notes

- QR contents are random tokens; the application looks up the token in MySQL. Personal visitor details are not embedded directly in the QR.
- This starter uses application-level status changes. It does not physically control doors or gates. Security staff must verify the scan result.
- The current visitor QR identifies the visitor's registered destination. It does not track their live physical location.
- The same borrowing QR is used once to issue and again to return the item.
- For a real deployment, add stronger password policies, password change, CSRF protection, audit logs, backups, HTTPS, and more detailed role permissions.
- Do not use the demo credentials or development server for production.
