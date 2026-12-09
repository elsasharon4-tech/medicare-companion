import os
import smtplib
from email.message import EmailMessage

MAIL_USER = os.environ["MAIL_USER"]
MAIL_PASSWORD = os.environ["MAIL_PASSWORD"]

msg = EmailMessage()
msg["Subject"] = "MediCare test"
msg["From"] = MAIL_USER
msg["To"] = MAIL_USER  # send to yourself for the test
msg.set_content("Hello! This is a test email from MediCare Companion.")

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
    server.login(MAIL_USER, MAIL_PASSWORD)
    server.send_message(msg)

print("Email sent!")