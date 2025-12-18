import os

DEFAULT_TO = ["recipient@email.com"]  # 👈 default recipient(s)
GMAIL_USER = "me@gmail.com"     # 👈 your Gmail address
GMAIL_APP_PASSWORD = os.getenv("my_gmail_pw")  # load from env variable
