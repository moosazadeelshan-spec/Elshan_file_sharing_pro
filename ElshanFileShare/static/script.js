// script.js - FileShare
// برنامه‌نویس: الشن | ۱۵ ساله

let currentFiles = [];
let currentCode = null;
let timerInterval = null;

// ─── Theme Toggle ───
const themeToggle = document.getElementById('themeToggle');
const html = document.documentElement;
const themeIcon = themeToggle.querySelector('.theme-icon');

themeToggle.addEventListener('click', () => {
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', newTheme);
    themeIcon.textContent = newTheme === 'dark' ? '☀️' : '🌙';
    localStorage.setItem('theme', newTheme);
});

// Load saved theme
const savedTheme = localStorage.getItem('theme') || 'dark';
html.setAttribute('data-theme', savedTheme);
themeIcon.textContent = savedTheme === 'dark' ? '☀️' : '🌙';

// ─── Tabs ───
document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        
        tab.classList.add('active');
        const targetId = tab.dataset.tab + 'Tab';
        document.getElementById(targetId).classList.add('active');
        
        if (tab.dataset.tab === 'devices') loadDevices();
        if (tab.dataset.tab === 'chat') loadAllChats();
    });
});

// ─── Server Status ───
async function updateServerStatus() {
    try {
        const res = await fetch('/api/server-status');
        const data = await res.json();
        document.getElementById('userCount').textContent = data.active_users;
        
        const dot = document.querySelector('.status-dot');
        if (data.active_users >= data.max_users) {
            dot.classList.remove('online');
        } else {
            dot.classList.add('online');
        }
    } catch (e) {
        console.error('Server status error:', e);
    }
}

setInterval(updateServerStatus, 5000);
updateServerStatus();

// ─── File Drop Zone ───
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const filesList = document.getElementById('filesList');
const uploadBtn = document.getElementById('uploadBtn');

dropZone.addEventListener('click', () => fileInput.click());

dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    const files = Array.from(e.dataTransfer.files);
    addFiles(files);
});

fileInput.addEventListener('change', () => {
    const files = Array.from(fileInput.files);
    addFiles(files);
});

function addFiles(files) {
    const totalSize = currentFiles.reduce((sum, f) => sum + f.size, 0) +
                      files.reduce((sum, f) => sum + f.size, 0);
    
    if (totalSize > 1024 * 1024 * 1024) {
        alert('⚠️ حجم کل فایل‌ها بیشتر از ۱ گیگابایته!');
        return;
    }
    
    currentFiles = [...currentFiles, ...files];
    renderFilesList();
    uploadBtn.disabled = currentFiles.length === 0;
}

function removeFile(index) {
    currentFiles.splice(index, 1);
    renderFilesList();
    uploadBtn.disabled = currentFiles.length === 0;
}

function renderFilesList() {
    filesList.innerHTML = currentFiles.map((file, i) => `
        <div class="file-item">
            <span>📄 ${file.name} (${formatSize(file.size)})</span>
            <button class="remove-file" onclick="removeFile(${i})">✕</button>
        </div>
    `).join('');
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
}

// ─── Upload ───
uploadBtn.addEventListener('click', uploadFiles);

async function uploadFiles() {
    if (currentFiles.length === 0) return;
    
    const progressDiv = document.getElementById('uploadProgress');
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');
    const progressFilename = document.getElementById('progressFilename');
    const resultDiv = document.getElementById('uploadResult');
    
    progressDiv.style.display = 'block';
    uploadBtn.disabled = true;
    resultDiv.style.display = 'none';
    
    const formData = new FormData();
    currentFiles.forEach(file => formData.append('files', file));
    formData.append('message', document.getElementById('messageInput').value);
    
    try {
        const xhr = new XMLHttpRequest();
        
        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const percent = Math.round((e.loaded / e.total) * 100);
                progressFill.style.width = percent + '%';
                progressText.textContent = percent + '%';
                progressFilename.textContent = 'در حال آپلود...';
            }
        });
        
        xhr.addEventListener('load', () => {
            progressDiv.style.display = 'none';
            
            if (xhr.status === 200) {
                const data = JSON.parse(xhr.responseText);
                showUploadResult(data);
                playNotification();
                currentFiles = [];
                renderFilesList();
                document.getElementById('messageInput').value = '';
            } else {
                const data = JSON.parse(xhr.responseText);
                alert('❌ ' + (data.error || 'خطا در آپلود'));
            }
            
            uploadBtn.disabled = true;
        });
        
        xhr.open('POST', '/api/upload');
        xhr.send(formData);
        
    } catch (e) {
        progressDiv.style.display = 'none';
        alert('❌ خطا در ارتباط با سرور');
        uploadBtn.disabled = false;
    }
}

function showUploadResult(data) {
    const resultDiv = document.getElementById('uploadResult');
    resultDiv.style.display = 'block';
    
    let html = '<h4>✅ فایل‌ها با موفقیت آپلود شدن!</h4>';
    
    data.files.forEach(file => {
        html += `
            <div style="margin: 16px 0; padding: 16px; background: var(--bg); border-radius: 10px;">
                <p><strong>📄 ${file.filename}</strong></p>
                <p>📦 حجم: ${formatSize(file.size)}</p>
                <p>🔑 کد: <strong style="font-size: 24px; letter-spacing: 4px; color: var(--primary);">${file.code}</strong></p>
                <p>⏰ منقضی میشه تو: ${Math.floor(file.expires_in / 60)} دقیقه</p>
                <div class="qr-section">
                    <p>📱 اسکن کن:</p>
                    <img src="data:image/png;base64,${file.qr_code}" alt="QR Code" style="background: white; padding: 10px; border-radius: 10px;">
                </div>
                <button onclick="copyToClipboard('${file.code}')" class="btn btn-primary" style="margin-top: 8px;">📋 کپی کد</button>
            </div>
        `;
    });
    
    resultDiv.innerHTML = html;
}

function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        alert('✅ کد کپی شد: ' + text);
    });
}

// ─── Check Code ───
document.getElementById('checkCodeBtn').addEventListener('click', checkCode);
document.getElementById('codeInput').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') checkCode();
});

async function checkCode() {
    const code = document.getElementById('codeInput').value.trim().toLowerCase();
    if (!code || code.length !== 6) {
        alert('لطفاً یه کد ۶ رقمی معتبر وارد کن');
        return;
    }
    
    try {
        const res = await fetch(`/api/check/${code}`);
        const data = await res.json();
        
        const filePreview = document.getElementById('filePreview');
        const errorResult = document.getElementById('errorResult');
        
        if (data.valid) {
            errorResult.style.display = 'none';
            filePreview.style.display = 'block';
            
            document.getElementById('previewFilename').textContent = '📄 ' + data.filename;
            document.getElementById('previewSize').textContent = formatSize(data.size);
            document.getElementById('previewMessage').textContent = data.message || 'ندارد';
            document.getElementById('previewDownloads').textContent = data.download_count;
            
            // QR Code
            const qrContainer = document.getElementById('qrCodeContainer');
            qrContainer.innerHTML = '';
            if (typeof QRCode !== 'undefined') {
                new QRCode(qrContainer, {
                    text: code,
                    width: 150,
                    height: 150,
                    colorDark: "#000000",
                    colorLight: "#ffffff"
                });
            }
            
            // Image preview
            const imagePreview = document.getElementById('imagePreview');
            if (data.is_image) {
                imagePreview.style.display = 'block';
                document.getElementById('previewImage').src = `/api/preview/${code}?t=${Date.now()}`;
            } else {
                imagePreview.style.display = 'none';
            }
            
            // Timer
            startTimer(data.remaining_seconds);
            
            currentCode = code;
            
        } else {
            filePreview.style.display = 'none';
            errorResult.style.display = 'block';
            errorResult.innerHTML = `<p>${data.error}</p>`;
            currentCode = null;
        }
        
    } catch (e) {
        alert('❌ خطا در ارتباط با سرور');
    }
}

function startTimer(seconds) {
    if (timerInterval) clearInterval(timerInterval);
    
    const timerDisplay = document.getElementById('timerDisplay');
    
    function updateTimer() {
        if (seconds <= 0) {
            timerDisplay.textContent = 'منقضی شد!';
            document.getElementById('expireTimer').style.background = '#ff4757';
            document.getElementById('downloadBtn').disabled = true;
            clearInterval(timerInterval);
            return;
        }
        
        const mins = Math.floor(seconds / 60);
        const secs = seconds % 60;
        timerDisplay.textContent = `${mins}:${secs.toString().padStart(2, '0')}`;
        
        if (seconds < 60) {
            document.getElementById('expireTimer').style.background = '#ff4757';
        } else if (seconds < 180) {
            document.getElementById('expireTimer').style.background = '#ffa502';
        }
        
        seconds--;
    }
    
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

// ─── Download ───
document.getElementById('downloadBtn').addEventListener('click', downloadFile);

function downloadFile() {
    if (!currentCode) return;
    
    const downloadUrl = `/api/download/${currentCode}`;
    
    // Create invisible link for download
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = '';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    
    // Notify server download complete after delay
    setTimeout(async () => {
        try {
            await fetch(`/api/download-complete/${currentCode}`, { method: 'POST' });
            document.getElementById('filePreview').style.display = 'none';
            document.getElementById('codeInput').value = '';
            currentCode = null;
            if (timerInterval) clearInterval(timerInterval);
        } catch (e) {
            console.error('Download complete error:', e);
        }
    }, 2000);
    
    playNotification();
}

// ─── Chat ───
document.getElementById('sendChatBtn').addEventListener('click', sendChat);

async function sendChat() {
    const code = document.getElementById('chatCodeInput').value.trim();
    const message = document.getElementById('chatMessageInput').value.trim();
    
    if (!message) return;
    
    try {
        await fetch('/api/chat/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code, message })
        });
        
        document.getElementById('chatMessageInput').value = '';
        
        if (code) {
            loadChat(code);
        } else {
            loadAllChats();
        }
    } catch (e) {
        console.error('Chat error:', e);
    }
}

async function loadChat(code) {
    try {
        const res = await fetch(`/api/chat/${code}`);
        const messages = await res.json();
        
        const chatBox = document.getElementById('chatMessages');
        if (messages.length === 0) {
            chatBox.innerHTML = '<div class="chat-empty">💭 پیامی برای این کد نیست</div>';
        } else {
            chatBox.innerHTML = messages.map(m => `
                <div class="chat-message">
                    <div class="chat-header">🕐 ${m.time} | 📁 ${m.code}</div>
                    <div class="chat-text">${escapeHtml(m.message)}</div>
                </div>
            `).join('');
            chatBox.scrollTop = chatBox.scrollHeight;
        }
    } catch (e) {
        console.error('Load chat error:', e);
    }
}

async function loadAllChats() {
    try {
        const res = await fetch('/api/chat/all');
        const messages = await res.json();
        
        const chatBox = document.getElementById('chatMessages');
        if (messages.length === 0) {
            chatBox.innerHTML = '<div class="chat-empty">💭 هنوز پیامی نیست...</div>';
        } else {
            chatBox.innerHTML = messages.map(m => `
                <div class="chat-message">
                    <div class="chat-header">🕐 ${m.time} | 📁 ${m.code}</div>
                    <div class="chat-text">${escapeHtml(m.message)}</div>
                </div>
            `).join('');
            chatBox.scrollTop = chatBox.scrollHeight;
        }
    } catch (e) {
        console.error('Load all chats error:', e);
    }
}

document.getElementById('chatCodeInput').addEventListener('input', (e) => {
    const code = e.target.value.trim();
    if (code.length === 6) {
        loadChat(code);
    } else if (code.length === 0) {
        loadAllChats();
    }
});

// ─── Devices ───
async function loadDevices() {
    try {
        const res = await fetch('/api/devices');
        const devices = await res.json();
        
        const devicesList = document.getElementById('devicesList');
        if (devices.length === 0) {
            devicesList.innerHTML = '<div class="loading">😴 دستگاهی آنلاین نیست</div>';
        } else {
            devicesList.innerHTML = devices.map(d => `
                <div class="device-card">
                    <div class="device-icon">${getDeviceIcon(d.user_agent)}</div>
                    <div class="device-ip">${d.ip}</div>
                    <div class="device-status">🟢 آنلاین</div>
                    <small style="color: var(--text-secondary);">${d.user_agent.substring(0, 30)}...</small>
                </div>
            `).join('');
        }
    } catch (e) {
        console.error('Devices error:', e);
    }
}

function getDeviceIcon(ua) {
    if (!ua) return '💻';
    ua = ua.toLowerCase();
    if (ua.includes('android')) return '📱';
    if (ua.includes('iphone') || ua.includes('ipad')) return '🍎';
    if (ua.includes('windows')) return '🪟';
    if (ua.includes('linux')) return '🐧';
    if (ua.includes('mac')) return '🍏';
    return '💻';
}

// ─── About Modal ───
const aboutModal = document.getElementById('aboutModal');
const aboutBtn = document.getElementById('aboutBtn');
const closeAbout = document.getElementById('closeAboutModal');

aboutBtn.addEventListener('click', () => aboutModal.classList.add('show'));
closeAbout.addEventListener('click', () => aboutModal.classList.remove('show'));
aboutModal.addEventListener('click', (e) => {
    if (e.target === aboutModal) aboutModal.classList.remove('show');
});

// ─── Notification Sound ───
function playNotification() {
    try {
        const audio = document.getElementById('notificationSound');
        audio.currentTime = 0;
        audio.play().catch(() => {});
    } catch (e) {}
}

// ─── Helpers ───
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ─── Periodic Refresh ───
setInterval(() => {
    const activeTab = document.querySelector('.tab.active');
    if (activeTab && activeTab.dataset.tab === 'devices') {
        loadDevices();
    }
}, 10000);

// ─── Initialize ───
console.log('📁 FileShare Ready!');
console.log('👨‍💻 برنامه‌نویس: الشن | ۱۵ ساله');