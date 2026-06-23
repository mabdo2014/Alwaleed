import shutil
import os
from datetime import datetime

DB_FILE = "shop.db"
BACKUP_FOLDER = "backups"
MAX_BACKUPS = 30

os.makedirs(BACKUP_FOLDER, exist_ok=True)

timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
backup_filename = f"shop_backup_{timestamp}.db"
backup_path = os.path.join(BACKUP_FOLDER, backup_filename)

shutil.copy2(DB_FILE, backup_path)
print(f"Backup created: {backup_path}")

# حذف النسخ الأقدم إذا تجاوز العدد الحد المسموح
backups = sorted(
    [f for f in os.listdir(BACKUP_FOLDER) if f.endswith(".db")],
    key=lambda x: os.path.getctime(os.path.join(BACKUP_FOLDER, x))
)

if len(backups) > MAX_BACKUPS:
    for old_backup in backups[:-MAX_BACKUPS]:
        os.remove(os.path.join(BACKUP_FOLDER, old_backup))
        print(f"Old backup removed: {old_backup}")
