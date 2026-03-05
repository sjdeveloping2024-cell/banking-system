import serial
import serial.tools.list_ports
import time
import mysql.connector
import pandas as pd
from datetime import datetime, date
from reportlab.platypus import SimpleDocTemplate, Table
from reportlab.lib import colors

# -----------------------------
# SERIAL PORT DETECTION
# -----------------------------
def find_arduino():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        # Optional: filter by Arduino vendor/product IDs
        if "Arduino" in port.description or "CH340" in port.description:  
            return port.device
    # fallback: return first available port if Arduino not detected
    if ports:
        return ports[0].device
    return None

arduino_port = find_arduino()
if not arduino_port:
    raise Exception("No serial ports detected. Please connect Arduino.")

arduino = serial.Serial('COM3', 9600, timeout=1)
time.sleep(2)
print("[INFO] Connected to Arduino on COM3")

# -----------------------------
# DATABASE
# -----------------------------
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="saquilon",
    database="bank_system"
)
cursor = db.cursor(dictionary=True)

current_transaction = {"item": None, "amount": 0}

# -----------------------------
# SEND TO ARDUINO
# -----------------------------
def send_total_to_terminal(item, amount):
    current_transaction["item"] = item
    current_transaction["amount"] = float(amount)
    arduino.write(f"TOTAL:{amount}\n".encode())

# -----------------------------
# PROCESS PAYMENT
# -----------------------------
def process_uid(uid):
    cursor.execute("SELECT * FROM users WHERE rfid_uid=%s", (uid,))
    user = cursor.fetchone()

    if not user:
        arduino.write("FAILED\n".encode())
        return

    amount = current_transaction["amount"]

    if float(user["balance"]) >= amount:
        new_balance = float(user["balance"]) - amount

        cursor.execute("UPDATE users SET balance=%s WHERE id=%s",
                       (new_balance, user["id"]))

        txn_code = "TXN-" + datetime.now().strftime("%Y%m%d%H%M%S")

        cursor.execute("""
            INSERT INTO transactions
            (transaction_code, user_id, item_name, amount, status)
            VALUES (%s,%s,%s,%s,'success')
        """, (txn_code, user["id"],
              current_transaction["item"], amount))

        update_daily_summary(amount)
        log_action("Payment Success", user["id"])

        db.commit()
        arduino.write(f"SUCCESS:{new_balance}\n".encode())
    else:
        log_action("Payment Failed - Insufficient", user["id"])
        arduino.write("FAILED\n".encode())

# -----------------------------
# DAILY SUMMARY
# -----------------------------
def update_daily_summary(amount):
    today = date.today()
    cursor.execute("SELECT * FROM daily_summaries WHERE summary_date=%s", (today,))
    summary = cursor.fetchone()

    if summary:
        cursor.execute("""
            UPDATE daily_summaries
            SET total_income = total_income + %s,
                total_transactions = total_transactions + 1
            WHERE summary_date = %s
        """, (amount, today))
    else:
        cursor.execute("""
            INSERT INTO daily_summaries
            (summary_date, total_income, total_transactions)
            VALUES (%s,%s,1)
        """, (today, amount))

# -----------------------------
# TOTALS
# -----------------------------
def get_totals():
    cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE DATE(created_at)=CURDATE() AND status='success'")
    daily = cursor.fetchone()["total"] or 0

    cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE MONTH(created_at)=MONTH(CURDATE()) AND YEAR(created_at)=YEAR(CURDATE()) AND status='success'")
    monthly = cursor.fetchone()["total"] or 0

    cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE YEAR(created_at)=YEAR(CURDATE()) AND status='success'")
    yearly = cursor.fetchone()["total"] or 0

    return daily, monthly, yearly

# -----------------------------
# EXPORT
# -----------------------------
def export_excel():
    cursor.execute("SELECT * FROM transactions")
    data = cursor.fetchall()
    df = pd.DataFrame(data)
    filename = f"exports/report.xlsx"
    df.to_excel(filename, index=False)
    return filename

def export_pdf():
    cursor.execute("SELECT * FROM transactions")
    data = cursor.fetchall()

    filename = f"exports/report.pdf"
    doc = SimpleDocTemplate(filename)
    table = Table([list(data[0].keys())] +
                  [list(row.values()) for row in data])
    table.setStyle([('GRID', (0, 0), (-1, -1), 1, colors.black)])
    doc.build([table])
    return filename

# -----------------------------
# AUDIT
# -----------------------------
def log_action(action, ref_id):
    cursor.execute("INSERT INTO audit_logs (action, reference_id) VALUES (%s,%s)",
                   (action, ref_id))

def get_logs():
    cursor.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 20")
    return cursor.fetchall()

# -----------------------------
# SERIAL LISTENER
# -----------------------------
def listen_serial():
    while True:
        if arduino.in_waiting:
            data = arduino.readline().decode().strip()
            if data.startswith("UID:"):
                uid = data.replace("UID:", "")
                process_uid(uid)