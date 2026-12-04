// Emotion-Aware Customer Support Agent - Frontend
// Handles recording, upload, UI interactions, and API communication

let mediaRecorder;
let audioChunks = [];
let recordingStartTime;
let recordingTimerInterval;
let isRecording = false;

// DOM Elements
const recordBtn = document.getElementById('recordBtn');
const recordingTimer = document.getElementById('recordingTimer');
const visualizer = document.getElementById('visualizer');
const fileInput = document.getElementById('fileInput');
const uploadZone = document.getElementById('uploadZone');
const fileChip = document.getElementById('fileChip');
const fileChipName = document.getElementById('fileChipName');
const processingOverlay = document.getElementById('processingOverlay');
const resultsSection = document.getElementById('resultsSection');
const historyList = document.getElementById('historyList');
const toast = document.getElementById('toast');
const statusText = document.getElementById('statusText');

// Tab switching
const tabBtns = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        tabBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        tabContents.forEach(c => c.style.display = 'none');
        document.getElementById(tab + '-tab').style.display = 'block';
    });
});

// Recording
recordBtn.addEventListener('click', toggleRecording);

async function toggleRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        await startRecording();
    }
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
        audioChunks = [];

        mediaRecorder.ondataavailable = e => {
            if (e.data.size > 0) audioChunks.push(e.data);
        };

        mediaRecorder.onstop = () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
            const formData = new FormData();
            formData.append('audio', audioBlob, 'recording.webm');
            sendAudio(formData, '/api/process-recording');
            stream.getTracks().forEach(t => t.stop());
        };

        mediaRecorder.start(100);
        isRecording = true;
        recordingStartTime = Date.now();

        recordBtn.classList.add('recording');
        recordBtn.innerHTML = '<i class="fas fa-stop"></i>';
        visualizer.classList.add('recording');
        statusText.textContent = 'Recording...';

        recordingTimerInterval = setInterval(updateTimer, 1000);
    } catch (err) {
        showToast('Microphone access denied. Please allow microphone permissions.', 'error');
        console.error(err);
    }
}

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }
    isRecording = false;
    recordBtn.classList.remove('recording');
    recordBtn.innerHTML = '<i class="fas fa-microphone"></i>';
    visualizer.classList.remove('recording');
    statusText.textContent = 'Processing...';
    clearInterval(recordingTimerInterval);
    recordingTimer.textContent = '00:00';
}

function updateTimer() {
    const elapsed = Math.floor((Date.now() - recordingStartTime) / 1000);
    const mins = String(Math.floor(elapsed / 60)).padStart(2, '0');
    const secs = String(elapsed % 60).padStart(2, '0');
    recordingTimer.textContent = `${mins}:${secs}`;
}

// File Upload
fileInput.addEventListener('change', handleFileSelect);

uploadZone.addEventListener('dragover', e => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('dragover');
});

uploadZone.addEventListener('drop', e => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        fileInput.files = files;
        handleFileSelect();
    }
});

function handleFileSelect() {
    const file = fileInput.files[0];
    if (!file) return;

    const allowed = ['wav', 'mp3', 'm4a', 'webm', 'ogg'];
    const ext = file.name.split('.').pop().toLowerCase();

    if (!allowed.includes(ext)) {
        showToast('Invalid file type. Please upload WAV, MP3, M4A, WebM, or OGG.', 'error');
        fileInput.value = '';
        return;
    }

    if (file.size > 16 * 1024 * 1024) {
        showToast('File too large. Maximum size is 16MB.', 'error');
        fileInput.value = '';
        return;
    }

    fileChipName.textContent = file.name;
    fileChip.style.display = 'inline-flex';

    const formData = new FormData();
    formData.append('file', file);
    sendAudio(formData, '/api/upload');
}

// Send audio to backend
async function sendAudio(formData, endpoint) {
    if (processingOverlay.classList.contains('active')) return;

    processingOverlay.classList.add('active');
    recordBtn.disabled = true;
    fileInput.disabled = true;
    statusText.textContent = 'Preparing your reply...';

    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        if (result.success) {
            displayResult(result.data);
            loadHistory();
            showToast('Reply ready — send another voice note to continue.', 'success');
        } else {
            showToast(result.error || 'Processing failed', 'error');
        }
    } catch (err) {
        showToast('Network error. Please try again.', 'error');
        console.error(err);
    } finally {
        processingOverlay.classList.remove('active');
        recordBtn.disabled = false;
        fileInput.disabled = false;
        statusText.textContent = 'Ready to listen';
        fileChip.style.display = 'none';
        fileInput.value = '';
    }
}

// Display results
function displayResult(data) {
    resultsSection.classList.add('visible');

    document.getElementById('transcriptText').textContent = data.transcript || '-';
    document.getElementById('responseText').textContent = data.response || '-';
    document.getElementById('timestamp').textContent = formatTime(data.timestamp);

    // Confidence bar
    const confidence = Math.round((data.confidence || 0) * 100);
    document.getElementById('confidenceFill').style.width = confidence + '%';
    document.getElementById('confidenceText').textContent = confidence + '%';

    // Emotion badge
    const badge = document.getElementById('emotionBadge');
    const emotion = (data.emotion || 'Neutral').toLowerCase();
    badge.className = 'emotion-badge ' + emotion;
    badge.innerHTML = `<i class="fas fa-${getEmotionIcon(emotion)}"></i> ${data.emotion}`;

    // Emotion metadata
    const metaContainer = document.getElementById('emotionMeta');
    const emotionData = data.emotion_data || {};

    metaContainer.innerHTML = `
        <div class="meta-chip">
            <i class="fas fa-brain"></i>
            <span class="meta-label">Analysis</span>
            <span class="meta-value">Groq LLM</span>
        </div>
        <div class="meta-chip">
            <i class="fas fa-bolt"></i>
            <span class="meta-label">Urgency</span>
            <span class="meta-value">${emotionData.urgency_level || 2}/5</span>
        </div>
        <div class="meta-chip">
            <i class="fas fa-theater-masks"></i>
            <span class="meta-label">Tone</span>
            <span class="meta-value">${capitalize(emotionData.recommended_tone || 'professional')}</span>
        </div>
        <div class="meta-chip">
            <i class="fas fa-language"></i>
            <span class="meta-label">Language</span>
            <span class="meta-value">${capitalize(data.language || 'unknown')}</span>
        </div>
    `;

    // Scroll to results
    setTimeout(() => {
        resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
}

function getEmotionIcon(emotion) {
    const icons = {
        angry: 'fa-angry',
        happy: 'fa-smile',
        frustrated: 'fa-exclamation-circle',
        sad: 'fa-sad-tear',
        urgent: 'fa-bolt',
        neutral: 'fa-meh'
    };
    return icons[emotion] || 'fa-meh';
}

function getEmotionColor(emotion) {
    const colors = {
        angry: '#ef4444',
        happy: '#22c55e',
        frustrated: '#f97316',
        sad: '#6366f1',
        urgent: '#eab308',
        neutral: '#6b7280'
    };
    return colors[emotion] || '#6b7280';
}

function capitalize(str) {
    return str.charAt(0).toUpperCase() + str.slice(1);
}

function formatTime(isoString) {
    if (!isoString) return '-';
    const d = new Date(isoString);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

// History
async function loadHistory() {
    try {
        const response = await fetch('/api/history');
        const result = await response.json();

        if (result.success && result.data.length > 0) {
            renderHistory(result.data);
        } else {
            historyList.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-comments"></i>
                    <p>No conversations yet. Start by recording or uploading audio.</p>
                </div>
            `;
        }
    } catch (err) {
        console.error('Failed to load history:', err);
    }
}

function renderHistory(items) {
    historyList.innerHTML = items.slice().reverse().map(item => {
        const emotion = (item.emotion || 'Neutral').toLowerCase();
        const color = getEmotionColor(emotion);
        const icon = getEmotionIcon(emotion);

        return `
            <div class="history-item">
                <div class="history-emotion-icon" style="background: ${color}20; color: ${color};">
                    <i class="fas ${icon}"></i>
                </div>
                <div class="history-content">
                    <div class="history-transcript">${escapeHtml(item.transcript)}</div>
                    <div class="history-response"><strong>Agent:</strong> ${escapeHtml(item.response || '')}</div>
                    <div class="history-meta">
                        <span class="history-time"><i class="fas fa-clock"></i> ${formatTime(item.timestamp)}</span>
                        <span style="color: ${color}; font-weight: 600;">${item.emotion}</span>
                        <span><i class="fas fa-chart-line"></i> ${Math.round((item.confidence || 0) * 100)}%</span>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Clear history
document.getElementById('clearHistory').addEventListener('click', async () => {
    if (!confirm('Clear all conversation history?')) return;

    try {
        const response = await fetch('/api/clear-history', { method: 'POST' });
        const result = await response.json();

        if (result.success) {
            loadHistory();
            showToast('History cleared', 'info');
        }
    } catch (err) {
        showToast('Failed to clear history', 'error');
    }
});

// Toast notifications
function showToast(message, type = 'info') {
    toast.textContent = message;
    toast.className = 'toast ' + type;
    toast.classList.add('show');

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// Load history on page load
loadHistory();