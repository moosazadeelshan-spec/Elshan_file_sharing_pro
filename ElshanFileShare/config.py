# config.py - تنظیمات پروژه FileShare
# برنامه‌نویس: الشن | ۱۵ ساله

MAX_FILE_SIZE = 1 * 1024 * 1024 * 1024  # 1 گیگابایت
MAX_CONCURRENT_USERS = 100
DAILY_DOWNLOAD_LIMIT = 50
FILE_EXPIRE_MINUTES = 10
SERVER_PORT = 5000
SERVER_HOST = '0.0.0.0'

UPLOAD_FOLDER = 'uploads'
DATA_FILE = 'data.json'
HISTORY_FILE = 'history.json'
CHAT_FILE = 'chat_messages.json'
DEVICES_FILE = 'devices.json'

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}