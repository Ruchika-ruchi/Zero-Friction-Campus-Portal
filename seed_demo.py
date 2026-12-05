import os
import pymysql
from werkzeug.security import generate_password_hash

conn = pymysql.connect(
    host=os.getenv("DB_HOST", "localhost"),
    user=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "campus_portal"),
    autocommit=True
)
accounts = [
    ("admin", "admin123", "Demo Administrator", "admin"),
    ("security", "security123", "Demo Security Staff", "security"),
    ("incharge", "incharge123", "Demo Lab In-charge", "lab_incharge"),
    ("student", "student123", "Demo Student", "user"),
]
with conn.cursor() as cur:
    for username, password, full_name, role in accounts:
        cur.execute(
            "INSERT IGNORE INTO users (username,password_hash,full_name,role) VALUES (%s,%s,%s,%s)",
            (username, generate_password_hash(password), full_name, role)
        )
    cur.execute("INSERT IGNORE INTO assets (name,asset_code,description) VALUES "
                "('Laptop','AST001','Department laptop'),('Projector','AST002','Classroom projector'),('Desktop Computer','AST003','Office desktop')")
    cur.execute("INSERT IGNORE INTO lab_equipment (name,equipment_code,description) VALUES "
                "('Digital Multimeter','LAB001','Electrical measurement instrument'),('Oscilloscope','LAB002','Lab testing instrument'),('Arduino Kit','LAB003','Microcontroller kit')")
conn.close()
print("Demo accounts and sample inventory created.")
print("admin/admin123 | security/security123 | incharge/incharge123 | student/student123")
