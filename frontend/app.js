const API_BASE = "http://localhost:8000";

// --- Navigation ---
function showSection(name) {
    document.querySelectorAll('main section').forEach(s => s.classList.add('hidden'));
    document.getElementById(`section-${name}`).classList.remove('hidden');
}

// --- Upload Logic ---
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');

dropZone.onclick = () => fileInput.click();

fileInput.onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    document.getElementById('upload-status').innerText = "Processing study materials... please wait.";
    
    try {
        const resp = await fetch(`${API_BASE}/upload`, { method: 'POST', body: formData });
        const data = await resp.json();
        
        if (resp.ok) {
            document.getElementById('upload-status').innerText = "✅ Notes analyzed successfully!";
            renderTopics(data.topics);
        } else {
            document.getElementById('upload-status').innerText = `Error: ${data.detail}`;
        }
    } catch (err) {
        document.getElementById('upload-status').innerText = "Upload failed. Is the server running?";
    }
};

function renderTopics(topics) {
    const container = document.getElementById('topic-list-container');
    const grid = document.getElementById('topics-grid');
    const select = document.getElementById('quiz-topic-select');
    
    container.classList.remove('hidden');
    grid.innerHTML = '';
    
    topics.forEach(topic => {
        const card = document.createElement('div');
        card.className = 'option-btn';
        card.innerText = topic;
        grid.appendChild(card);
        
        const opt = document.createElement('option');
        opt.value = topic;
        opt.innerText = topic;
        select.appendChild(opt);
    });
}

// --- Quiz Logic ---
let currentQuiz = [];
let currentQuestionIndex = 0;

async function startQuiz() {
    const topic = document.getElementById('quiz-topic-select').value;
    const mode = (topic === 'full' || topic === 'weakness') ? topic : 'topic';
    
    const body = { mode, num_questions: 5 };
    if (mode === 'topic') body.topic = topic;

    document.getElementById('quiz-container').innerHTML = "<p>Generating fresh MCQs...</p>";

    try {
        const resp = await fetch(`${API_BASE}/generate-mcq`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        const data = await resp.json();
        
        if (resp.ok) {
            currentQuiz = data.questions;
            currentQuestionIndex = 0;
            renderQuestion();
        }
    } catch (err) {
        alert("Failed to start quiz.");
    }
}

function renderQuestion() {
    const q = currentQuiz[currentQuestionIndex];
    const container = document.getElementById('quiz-container');
    
    container.innerHTML = `
        <div class="card glass" style="width: 100%; grid-column: 1/-1;">
            <h3>Question ${currentQuestionIndex + 1} of ${currentQuiz.length}</h3>
            <p style="font-size: 1.4rem; margin: 1rem 0;">${q.question}</p>
            <div class="options-list">
                ${Object.entries(q.options).map(([key, opt]) => `
                    <button class="option-btn" onclick="submitAnswer('${q.question_id}', '${key}')">
                        <strong>${key}:</strong> ${opt.text}
                    </button>
                `).join('')}
            </div>
        </div>
    `;
}

async function submitAnswer(qId, label) {
    try {
        const resp = await fetch(`${API_BASE}/submit-answer`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question_id: qId, selected_option: label })
        });
        const result = await resp.json();
        
        showFeedback(result);
    } catch (err) {
        alert("Submission failed.");
    }
}

function showFeedback(result) {
    const modal = document.getElementById('feedback-modal');
    const title = document.getElementById('feedback-title');
    const text = document.getElementById('feedback-text');
    
    title.innerText = result.is_correct ? "✨ Correct!" : "💡 Learning Opportunity";
    title.style.color = result.is_correct ? "#00f2ff" : "#ff4d4d";
    
    text.innerHTML = `
        <p>${result.explanation}</p>
        ${result.misconception ? `<p style="color: #ffaa00;"><strong>Insight:</strong> It looks like you might have some ${result.misconception.replace('_', ' ')}.</p>` : ''}
    `;
    
    modal.classList.remove('hidden');
    fetchResources(currentQuiz[currentQuestionIndex].topic);
}

async function fetchResources(topic) {
    const vContainer = document.getElementById('video-links');
    vContainer.innerHTML = "Fetching resources...";
    
    try {
        const resp = await fetch(`${API_BASE}/videos?topic=${encodeURIComponent(topic)}`);
        const data = await resp.json();
        
        vContainer.innerHTML = data.videos.map(v => `
            <a href="${v.url}" target="_blank" class="option-btn" style="display: block; text-decoration: none; margin-bottom: 5px;">
                📺 ${v.title}
            </a>
        `).join('');
    } catch (err) {
        vContainer.innerHTML = "Resources currently unavailable.";
    }
}

function closeModal() {
    document.getElementById('feedback-modal').classList.add('hidden');
    currentQuestionIndex++;
    if (currentQuestionIndex < currentQuiz.length) {
        renderQuestion();
    } else {
        document.getElementById('quiz-container').innerHTML = `
            <div class="card glass" style="grid-column: 1/-1; text-align: center;">
                <h2>Quiz Complete!</h2>
                <p>Check the Weakness section for your analysis.</p>
                <button class="btn-primary" onclick="showSection('analytics'); fetchWeakness();">View Analytics</button>
            </div>
        `;
    }
}

async function fetchWeakness() {
    const container = document.getElementById('weakness-data');
    try {
        const resp = await fetch(`${API_BASE}/weakness`);
        const data = await resp.json();
        
        if (data.weak_topics.length === 0) return;
        
        container.innerHTML = `
            <div class="grid">
                ${data.weak_topics.map(t => `
                    <div class="card glass" style="padding: 1.5rem; border-color: ${t.accuracy < 70 ? '#ff4d4d' : '#00f2ff'}">
                        <h3>${t.topic}</h3>
                        <p>Accuracy: ${t.accuracy}%</p>
                        <p>Mistakes: ${t.wrong_attempts} / ${t.total_attempts}</p>
                    </div>
                `).join('')}
            </div>
            <div style="margin-top: 2rem;">
                <h3>Common Misconceptions</h3>
                <ul>
                    ${data.frequent_misconceptions.map(m => `<li>${m.tag.replace('_', ' ')} (${m.count} times)</li>`).join('')}
                </ul>
            </div>
        `;
    } catch (err) {
        container.innerHTML = "Failed to fetch analytics.";
    }
}

async function generateTTS() {
    const topic = currentQuiz[currentQuestionIndex-1].topic;
    try {
        const resp = await fetch(`${API_BASE}/tts`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ topic })
        });
        const data = await resp.json();
        const audio = new Audio(`${API_BASE}${data.audio_path}`);
        audio.play();
    } catch (err) {
        alert("Audio generation failed.");
    }
}
