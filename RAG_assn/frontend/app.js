// DOM Elements
const chat = document.getElementById('chat');
const questionInput = document.getElementById('question');
const sendBtn = document.getElementById('send-btn');
const sourcesPanel = document.getElementById('sources-panel');
const sourcesList = document.getElementById('sources-list');
const themeToggle = document.getElementById('theme-toggle');
const fileList = document.getElementById('file-list');
const noPdfs = document.getElementById('no-pdfs');
const chatMain = document.getElementById('chat-main');
const uploadInput = document.getElementById('pdf-upload');

// Theme Toggle
themeToggle.addEventListener('click', () => {
    const isDark = document.body.dataset.theme === 'dark';
    document.body.dataset.theme = isDark ? 'light' : 'dark';
    themeToggle.textContent = isDark ? 'Moon' : 'Sun';
});

// Auto-resize textarea
questionInput.addEventListener('input', () => {
    questionInput.style.height = 'auto';
    questionInput.style.height = Math.min(questionInput.scrollHeight, 200) + 'px';
});

// Load files + control visibility
async function loadFileList() {
    try {
        const res = await fetch('/files');
        const data = await res.json();
        const files = data.files || [];

        if (files.length === 0) {
            noPdfs.style.display = 'flex';
            chatMain.classList.remove('active');
        } else {
            noPdfs.style.display = 'none';
            chatMain.classList.add('active');
        }

        fileList.innerHTML = files.map(f => `
            <div class="file-item">
                <span title="${f}">${f.length > 30 ? f.slice(0, 27) + '...' : f}</span>
                <button class="delete-btn" data-file="${f}">Delete</button>
            </div>
        `).join('');

        // Delete handlers
        document.querySelectorAll('.delete-btn').forEach(btn => {
            btn.onclick = async () => {
                if (confirm(`Delete "${btn.dataset.file}"? This will clear the chat index.`)) {
                    await fetch('/delete', {
                        method: 'DELETE',
                        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                        body: `filename=${encodeURIComponent(btn.dataset.file)}`
                    });
                    loadFileList();
                }
            };
        });
    } catch (err) {
        console.error("Load files failed:", err);
    }
}

// Upload handler
uploadInput.addEventListener('change', async () => {
    const files = uploadInput.files;
    if (!files.length) return;

    for (const file of files) {
        const form = new FormData();
        form.append('file', file);
        await fetch('/upload', { method: 'POST', body: form });
    }
    uploadInput.value = '';
    loadFileList();
});

// Send message
async function sendMessage() {
    const question = questionInput.value.trim();
    if (!question) return;

    addMessage(question, 'user');
    questionInput.value = '';
    questionInput.style.height = 'auto';
    sendBtn.disabled = true;
    sendBtn.innerHTML = '<div class="spinner"></div> Thinking...';

    try {
        const res = await fetch('/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: question })
        });
        const data = await res.json();

        if (!res.ok) {
            addMessage(`Error ${res.status}: ${data.detail || 'Server error'}`, 'assistant');
            return;
        }

        addMessage(data.answer || 'No answer received.', 'assistant');

        // Sources panel
        if (data.sources && data.sources.length > 0) {
            sourcesList.innerHTML = data.sources.map(s => `
                <div class="source-item">
                    <strong>${s.file} (Page ${s.page})</strong><br>
                    <small>${(s.snippet || '').slice(0, 280)}...</small>
                </div>
            `).join('');
            sourcesPanel.classList.remove('hidden');
        } else {
            sourcesPanel.classList.add('hidden');
        }
    } catch (err) {
        addMessage('Connection failed. Is the backend running?', 'assistant');
        console.error(err);
    } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = 'Send';
        chat.scrollTop = chat.scrollHeight;
    }
}

// Add message to chat
function addMessage(text, type) {
    const div = document.createElement('div');
    div.className = `message ${type}`;
    
    const safeText = text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');

    div.innerHTML = `
        <div class="avatar">${type === 'user' ? 'You' : 'AI'}</div>
        <div class="content"><p>${safeText.replace(/\n/g, '<br>')}</p></div>
    `;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

// Enter to send
questionInput.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

sendBtn.addEventListener('click', sendMessage);

// Init
loadFileList();
questionInput.focus();