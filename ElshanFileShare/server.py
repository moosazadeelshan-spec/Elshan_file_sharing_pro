# server.py - سرور اصلی FileShare
# برنامه‌نویس: الشن | ۱۵ ساله
# تاریخ: ۱۴۰۴

from flask import Flask, render_template, request, send_file, jsonify
import os
import json
import uuid
import time
import threading
import hashlib
from datetime import datetime, timedelta
from io import BytesIO
import base64
import qrcode
from werkzeug.utils import secure_filename
import config as cfg

# ========== راه‌اندازی اپلیکیشن Flask ==========
app = Flask(__name__)
app.secret_key = str(uuid.uuid4())

# ========== ساخت پوشه‌ها و فایل‌های اولیه ==========
os.makedirs(cfg.UPLOAD_FOLDER, exist_ok=True)
os.makedirs('templates', exist_ok=True)
os.makedirs('static', exist_ok=True)

# فایل‌های داده رو چک کن و اگه نبودن بساز
for file_path, default_value in [
    (cfg.DATA_FILE, {}),
    (cfg.HISTORY_FILE, {}),
    (cfg.CHAT_FILE, []),
    (cfg.DEVICES_FILE, {})
]:
    if not os.path.exists(file_path):
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(default_value, f, indent=2, ensure_ascii=False)

# ========== مدیریت کاربران همزمان ==========
active_users = {}
user_lock = threading.Lock()

def get_active_users_count():
    """تعداد کاربران فعال در ۳۰ ثانیه اخیر رو برمیگردونه"""
    now = time.time()
    return sum(1 for last_seen in active_users.values() if now - last_seen < 30)

def is_user_limit_ok():
    """چک میکنه که هنوز جا برای کاربر جدید هست یا نه"""
    with user_lock:
        return get_active_users_count() < cfg.MAX_CONCURRENT_USERS

# ========== مدیریت دستگاه‌های آنلاین ==========
def update_device_info(ip_address, user_agent_string):
    """اطلاعات دستگاه کاربر رو ذخیره و بروزرسانی میکنه"""
    try:
        # خوندن دستگاه‌های موجود
        with open(cfg.DEVICES_FILE, 'r', encoding='utf-8') as f:
            devices_data = json.load(f)
        
        # ساخت شناسه یکتا برای دستگاه
        device_id = hashlib.md5(ip_address.encode()).hexdigest()[:8]
        
        # بروزرسانی اطلاعات
        devices_data[device_id] = {
            'ip': ip_address,
            'user_agent': user_agent_string[:100] if user_agent_string else 'Unknown',
            'last_seen': datetime.now().isoformat(),
            'online': True
        }
        
        # حذف دستگاه‌هایی که بیش از ۵ دقیقه پیش آنلاین بودن
        current_time = datetime.now()
        devices_data = {
            device_id: info 
            for device_id, info in devices_data.items()
            if current_time - datetime.fromisoformat(info['last_seen']) < timedelta(minutes=5)
        }
        
        # ذخیره اطلاعات
        with open(cfg.DEVICES_FILE, 'w', encoding='utf-8') as f:
            json.dump(devices_data, f, indent=2, ensure_ascii=False)
            
    except Exception as error:
        print(f"خطا در بروزرسانی دستگاه‌ها: {error}")

# ========== پاکسازی خودکار فایل‌های منقضی ==========
def clean_expired_files():
    """هر دقیقه یکبار فایل‌های منقضی شده رو حذف میکنه"""
    while True:
        time.sleep(60)  # هر ۶۰ ثانیه یکبار
        
        try:
            # خوندن فایل‌های موجود
            with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
                all_files = json.load(f)
            
            current_time = datetime.now()
            expired_codes = []
            
            # پیدا کردن فایل‌های منقضی شده
            for file_code, file_info in all_files.items():
                created_time = datetime.fromisoformat(file_info['created'])
                if current_time - created_time > timedelta(minutes=cfg.FILE_EXPIRE_MINUTES):
                    # حذف فایل از دیسک
                    if os.path.exists(file_info['filepath']):
                        os.remove(file_info['filepath'])
                        print(f"🗑️ فایل منقضی حذف شد: {file_info.get('filename', 'ناشناس')}")
                    expired_codes.append(file_code)
            
            # حذف فایل‌های منقضی از دیتابیس
            for file_code in expired_codes:
                del all_files[file_code]
            
            # ذخیره دیتابیس بروز شده
            if expired_codes:
                with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
                    json.dump(all_files, f, indent=2, ensure_ascii=False)
                    
        except Exception as error:
            print(f"خطا در پاکسازی فایل‌ها: {error}")

# راه‌اندازی ترد پاکسازی در پس‌زمینه
cleanup_thread = threading.Thread(target=clean_expired_files, daemon=True)
cleanup_thread.start()

# ========== روت‌های اصلی صفحه‌ها ==========

@app.route('/')
def home_page():
    """صفحه اصلی برنامه"""
    return render_template('index.html')

@app.route('/admin')
def admin_dashboard():
    """پنل مدیریت (در صورت نیاز)"""
    return render_template('admin.html')

@app.before_request
def track_user_activity():
    """قبل از هر درخواست، کاربر رو ردیابی کن"""
    if request.endpoint not in ('static',):
        user_ip = request.remote_addr
        
        # بروزرسانی زمان آخرین فعالیت کاربر
        with user_lock:
            active_users[user_ip] = time.time()
        
        # بروزرسانی اطلاعات دستگاه
        user_agent = request.headers.get('User-Agent', 'Unknown')
        update_device_info(user_ip, user_agent)

# ========== API: وضعیت سرور ==========

@app.route('/api/server-status')
def get_server_status():
    """وضعیت فعلی سرور رو برمیگردونه"""
    try:
        # دریافت تعداد فایل‌ها
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            files_data = json.load(f)
        
        # دریافت تعداد دستگاه‌ها
        with open(cfg.DEVICES_FILE, 'r', encoding='utf-8') as f:
            devices_data = json.load(f)
        
        # دریافت تعداد کاربران فعال
        with user_lock:
            online_users = get_active_users_count()
        
        return jsonify({
            'active_users': online_users,
            'max_users': cfg.MAX_CONCURRENT_USERS,
            'files_count': len(files_data),
            'online_devices': len(devices_data),
            'status': 'آنلاین',
            'uptime': 'فعال ✨'
        })
        
    except Exception as error:
        return jsonify({'error': str(error)}), 500

# ========== API: لیست دستگاه‌ها ==========

@app.route('/api/devices')
def get_online_devices():
    """لیست دستگاه‌های آنلاین رو برمیگردونه"""
    try:
        with open(cfg.DEVICES_FILE, 'r', encoding='utf-8') as f:
            devices_data = json.load(f)
        return jsonify(list(devices_data.values()))
    except Exception:
        return jsonify([])

# ========== API: آپلود فایل ==========

@app.route('/api/upload', methods=['POST'])
def upload_new_file():
    """دریافت و ذخیره فایل‌های آپلودی"""
    
    # چک کردن محدودیت تعداد کاربران
    if not is_user_limit_ok():
        return jsonify({'error': '🚫 سرور شلوغه! لطفاً چند دقیقه دیگه تلاش کن'}), 503
    
    # چک کردن وجود فایل در درخواست
    if 'files' not in request.files:
        return jsonify({'error': 'فایلی انتخاب نشده'}), 400
    
    uploaded_files = request.files.getlist('files')
    
    # فیلتر کردن فایل‌های خالی
    valid_files = [f for f in uploaded_files if f and f.filename != '']
    if not valid_files:
        return jsonify({'error': 'فایلی انتخاب نشده'}), 400
    
    # محاسبه حجم کل فایل‌ها
    total_size_bytes = 0
    for single_file in valid_files:
        single_file.seek(0, 2)  # رفتن به انتهای فایل
        total_size_bytes += single_file.tell()
        single_file.seek(0)     # برگشت به ابتدای فایل
    
    # چک کردن محدودیت حجم کل
    if total_size_bytes > cfg.MAX_FILE_SIZE:
        size_in_gb = total_size_bytes / (1024 ** 3)
        return jsonify({'error': f'حجم کل فایل‌ها ({size_in_gb:.1f}GB) بیشتر از {cfg.MAX_FILE_SIZE/(1024**3):.0f} گیگابایته!'}), 413
    
    # دریافت پیام همراه (اختیاری)
    attached_message = request.form.get('message', '')
    
    # لیست فایل‌های آپلود شده
    uploaded_files_info = []
    
    # پردازش هر فایل
    for index, current_file in enumerate(valid_files):
        # تولید کد یکتای ۶ رقمی
        unique_code = str(uuid.uuid4())[:6]
        
        # ایمن‌سازی نام فایل
        safe_filename = secure_filename(current_file.filename)
        
        # مسیر ذخیره فایل
        file_save_path = os.path.join(cfg.UPLOAD_FOLDER, f"{unique_code}_{safe_filename}")
        
        # ذخیره فایل روی دیسک
        current_file.save(file_save_path)
        
        # دریافت حجم واقعی فایل
        actual_file_size = os.path.getsize(file_save_path)
        
        # خوندن دیتابیس فعلی فایل‌ها
        try:
            with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
                all_files_data = json.load(f)
        except:
            all_files_data = {}
        
        # ذخیره اطلاعات فایل در دیتابیس
        all_files_data[unique_code] = {
            'filename': safe_filename,
            'filepath': file_save_path,
            'size': actual_file_size,
            'created': datetime.now().isoformat(),
            'expires': (datetime.now() + timedelta(minutes=cfg.FILE_EXPIRE_MINUTES)).isoformat(),
            'message': attached_message if index == 0 else '',  # فقط برای اولین فایل پیام بذار
            'download_count': 0,
            'uploader_ip': request.remote_addr
        }
        
        # ذخیره دیتابیس بروز شده
        with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_files_data, f, indent=2, ensure_ascii=False)
        
        # ساخت QR کد برای این فایل
        qr_generator = qrcode.QRCode(version=1, box_size=10, border=2)
        qr_generator.add_data(unique_code)
        qr_generator.make(fit=True)
        
        qr_image = qr_generator.make_image(fill_color="black", back_color="white")
        
        # تبدیل QR کد به Base64 برای نمایش در صفحه
        image_buffer = BytesIO()
        qr_image.save(image_buffer, format="PNG")
        qr_base64_string = base64.b64encode(image_buffer.getvalue()).decode()
        
        # اضافه کردن اطلاعات به لیست نهایی
        uploaded_files_info.append({
            'code': unique_code,
            'filename': safe_filename,
            'size': actual_file_size,
            'qr_code': qr_base64_string,
            'expires_in': cfg.FILE_EXPIRE_MINUTES * 60
        })
        
        print(f"✅ آپلود شد: {safe_filename} | کد: {unique_code} | حجم: {actual_file_size/1024**2:.1f}MB")
    
    # برگردوندن نتیجه نهایی
    return jsonify({
        'files': uploaded_files_info,
        'message': attached_message,
        'success': True
    })

# ========== API: بررسی کد فایل ==========

@app.route('/api/check/<file_code>')
def check_file_validity(file_code):
    """بررسی میکنه که کد وارد شده معتبر هست یا نه"""
    try:
        # خوندن دیتابیس فایل‌ها
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        # چک کردن وجود کد
        if file_code not in all_files_data:
            return jsonify({'valid': False, 'error': '❌ کد نامعتبر است'}), 404
        
        file_info = all_files_data[file_code]
        expire_time = datetime.fromisoformat(file_info['expires'])
        current_time = datetime.now()
        
        # چک کردن انقضای فایل
        if current_time > expire_time:
            # حذف فایل منقضی شده
            del all_files_data[file_code]
            with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_files_data, f, indent=2, ensure_ascii=False)
            
            if os.path.exists(file_info['filepath']):
                os.remove(file_info['filepath'])
            
            return jsonify({'valid': False, 'error': '⏰ فایل منقضی شده است'}), 410
        
        # محاسبه زمان باقی مانده
        remaining_seconds = int((expire_time - current_time).total_seconds())
        
        # تشخیص نوع فایل برای پیش‌نمایش
        file_extension = os.path.splitext(file_info['filename'])[1].lower()
        is_image_file = file_extension in cfg.IMAGE_EXTENSIONS
        
        return jsonify({
            'valid': True,
            'filename': file_info['filename'],
            'size': file_info['size'],
            'message': file_info.get('message', ''),
            'remaining_seconds': remaining_seconds,
            'download_count': file_info.get('download_count', 0),
            'is_image': is_image_file
        })
        
    except Exception as error:
        return jsonify({'valid': False, 'error': str(error)}), 500

# ========== API: دانلود فایل ==========

@app.route('/api/download/<file_code>')
def download_shared_file(file_code):
    """دریافت فایل با استفاده از کد"""
    try:
        # خوندن دیتابیس فایل‌ها
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        # چک کردن وجود کد
        if file_code not in all_files_data:
            return jsonify({'error': 'کد نامعتبر است'}), 404
        
        file_info = all_files_data[file_code]
        downloader_ip = request.remote_addr
        
        # مدیریت تاریخچه دانلود
        try:
            with open(cfg.HISTORY_FILE, 'r', encoding='utf-8') as f:
                download_history = json.load(f)
        except:
            download_history = {}
        
        today_date = datetime.now().strftime('%Y-%m-%d')
        
        # مقداردهی اولیه برای آی‌پی جدید
        if downloader_ip not in download_history:
            download_history[downloader_ip] = {}
        if today_date not in download_history[downloader_ip]:
            download_history[downloader_ip][today_date] = 0
        
        # چک کردن محدودیت روزانه
        if download_history[downloader_ip][today_date] >= cfg.DAILY_DOWNLOAD_LIMIT:
            return jsonify({'error': f'📊 محدودیت روزانه ({cfg.DAILY_DOWNLOAD_LIMIT} دانلود) تمام شد!'}), 429
        
        # بروزرسانی آمار
        download_history[downloader_ip][today_date] += 1
        file_info['download_count'] = file_info.get('download_count', 0) + 1
        all_files_data[file_code] = file_info
        
        # ذخیره دیتابیس بروز شده
        with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_files_data, f, indent=2, ensure_ascii=False)
        with open(cfg.HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(download_history, f, indent=2, ensure_ascii=False)
        
        print(f"📥 دانلود شد: {file_info['filename']} | توسط: {downloader_ip}")
        
        # ارسال فایل برای دانلود
        return send_file(
            file_info['filepath'],
            as_attachment=True,
            download_name=file_info['filename']
        )
        
    except Exception as error:
        return jsonify({'error': str(error)}), 500

# ========== API: تکمیل دانلود ==========

@app.route('/api/download-complete/<file_code>', methods=['POST'])
def download_complete_handler(file_code):
    """بعد از دانلود موفق، فایل رو حذف کن"""
    try:
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        if file_code in all_files_data:
            file_info = all_files_data[file_code]
            
            # حذف فایل از دیسک
            if os.path.exists(file_info['filepath']):
                os.remove(file_info['filepath'])
            
            # حذف از دیتابیس
            del all_files_data[file_code]
            
            with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_files_data, f, indent=2, ensure_ascii=False)
            
            print(f"🗑️ فایل بعد از دانلود حذف شد: {file_info['filename']}")
        
        return jsonify({'success': True})
        
    except Exception as error:
        return jsonify({'error': str(error)}), 500

# ========== API: سیستم چت ==========

@app.route('/api/chat/send', methods=['POST'])
def send_chat_message():
    """ارسال پیام جدید در چت"""
    try:
        request_data = request.get_json()
        message_text = request_data.get('message', '')
        file_code = request_data.get('code', '')
        
        if not message_text.strip():
            return jsonify({'error': 'پیام نمی‌تواند خالی باشد'}), 400
        
        # خوندن پیام‌های موجود
        try:
            with open(cfg.CHAT_FILE, 'r', encoding='utf-8') as f:
                all_messages = json.load(f)
        except:
            all_messages = []
        
        # اضافه کردن پیام جدید
        all_messages.append({
            'id': str(uuid.uuid4())[:8],
            'code': file_code,
            'message': message_text,
            'time': datetime.now().strftime('%H:%M'),
            'date': datetime.now().strftime('%Y-%m-%d')
        })
        
        # نگهداری فقط ۱۰۰ پیام آخر
        if len(all_messages) > 100:
            all_messages = all_messages[-100:]
        
        # ذخیره پیام‌ها
        with open(cfg.CHAT_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_messages, f, indent=2, ensure_ascii=False)
        
        return jsonify({'success': True})
        
    except Exception as error:
        return jsonify({'error': str(error)}), 500

@app.route('/api/chat/<file_code>')
def get_chat_messages(file_code):
    """دریافت پیام‌های مربوط به یک کد خاص"""
    try:
        with open(cfg.CHAT_FILE, 'r', encoding='utf-8') as f:
            all_messages = json.load(f)
        
        # فیلتر کردن پیام‌های مربوط به این کد
        filtered_messages = [msg for msg in all_messages if msg['code'] == file_code]
        return jsonify(filtered_messages)
        
    except Exception:
        return jsonify([])

# ========== API: مدیریت فایل‌ها (قسمت ادمین) ==========

@app.route('/api/files')
def get_all_files_list():
    """دریافت لیست همه فایل‌ها (برای پنل مدیریت)"""
    try:
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        files_list = []
        for file_code, file_info in all_files_data.items():
            files_list.append({
                'code': file_code,
                'filename': file_info['filename'],
                'size': file_info['size'],
                'created': file_info['created'],
                'expires': file_info['expires'],
                'download_count': file_info.get('download_count', 0),
                'message': file_info.get('message', '')
            })
        
        return jsonify(files_list)
        
    except Exception:
        return jsonify([])

@app.route('/api/delete/<file_code>', methods=['DELETE'])
def delete_file_by_admin(file_code):
    """حذف فایل توسط ادمین"""
    try:
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        if file_code in all_files_data:
            file_info = all_files_data[file_code]
            
            # حذف فایل فیزیکی
            if os.path.exists(file_info['filepath']):
                os.remove(file_info['filepath'])
            
            # حذف از دیتابیس
            del all_files_data[file_code]
            
            with open(cfg.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_files_data, f, indent=2, ensure_ascii=False)
            
            return jsonify({'success': True, 'message': f'{file_info["filename"]} با موفقیت حذف شد'})
        
        return jsonify({'error': 'کد مورد نظر یافت نشد'}), 404
        
    except Exception as error:
        return jsonify({'error': str(error)}), 500

# ========== API: پیش‌نمایش عکس ==========

@app.route('/api/preview/<file_code>')
def preview_image_file(file_code):
    """نمایش عکس برای پیش‌نمایش"""
    try:
        with open(cfg.DATA_FILE, 'r', encoding='utf-8') as f:
            all_files_data = json.load(f)
        
        if file_code in all_files_data:
            file_info = all_files_data[file_code]
            file_extension = os.path.splitext(file_info['filename'])[1].lower()
            
            if file_extension in cfg.IMAGE_EXTENSIONS:
                return send_file(file_info['filepath'])
        
        return jsonify({'error': 'پیش‌نمایش برای این فایل وجود ندارد'}), 404
        
    except Exception:
        return jsonify({'error': 'خطا در بارگذاری پیش‌نمایش'}), 500

# ==============================================
# ========== راه‌اندازی سرور ==========
# ==============================================

# این متغیر برای اجرا توسط Gunicorn در هاست‌ها استفاده میشه
application = app

# این قسمت فقط زمانی اجرا میشه که فایل رو مستقیماً با پایتون اجرا کنی
if __name__ == '__main__':
    print("=" * 60)
    print("📁 FileShare - سیستم اشتراک‌گذاری فایل")
    print("=" * 60)
    print(f"👨‍💻 برنامه‌نویس: الشن | ۱۵ ساله")
    print(f"📡 آدرس سرور: http://127.0.0.1:{cfg.SERVER_PORT}")
    print(f"👥 حداکثر کاربران همزمان: {cfg.MAX_CONCURRENT_USERS}")
    print(f"📦 حداکثر حجم هر آپلود: {cfg.MAX_FILE_SIZE/(1024**3):.0f} گیگابایت")
    print(f"⏰ زمان انقضای فایل‌ها: {cfg.FILE_EXPIRE_MINUTES} دقیقه")
    print(f"📊 محدودیت دانلود روزانه: {cfg.DAILY_DOWNLOAD_LIMIT} عدد")
    print("=" * 60)
    print("✅ سرور با موفقیت راه‌اندازی شد!")
    print("برای مشاهده برنامه، مرورگر خود را باز کرده و به آدرس بالا بروید")
    print("برای خروج، کلید Ctrl+C را فشار دهید")
    print("=" * 60)
    
    app.run(
        host='127.0.0.1',
        port=cfg.SERVER_PORT,
        debug=False,
        threaded=True
    )