from datetime import datetime
import os

LOG_PATH = "data/logs.txt"

def log(msg):
    os.makedirs("data", exist_ok=True)
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")