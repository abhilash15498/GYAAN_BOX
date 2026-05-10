const API_BASE = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1' 
    ? ""  // Same origin if served by FastAPI
    : "https://gyanbox-ksa0.onrender.com";

// --- State Management ---
const State = {
    topics: [],
    currentTopic: null,
    currentQuiz: null,
    currentQuestionIndex: 0,
    answers: [], // Stores user's selected options
    userStats: {
        accuracy: 0,
        topicsCount: 0,
        weakTopics: []
    }
};

// --- Initialization ---


function setupSearch() {
    const searchInput = document.querySelector('.search-wrapper input');
    if (!searchInput) return;

    searchInput.addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        const filtered = State.topics.filter(t => t.name.toLowerCase().includes(query));
        renderTopics(filtered);
    });

    // CMD + K / CTRL + K to focus search
    window.addEventListener('keydown', (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
            e.preventDefault();
            searchInput.focus();
        }
    });
}

async function refreshData() {
    await fetchTopics();
    await fetchStats();
}

// --- Navigation ---
function showScreen(screenId) {
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    document.getElementById(screenId).classList.add('active');

    // Update sidebar active state
    document.querySelectorAll('.nav-item').forEach(item => {
        if (item.innerText.toLowerCase().includes(screenId.split('-')[0])) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });

    window.scrollTo(0, 0);
}

// --- Helpers ---
function getHeaders(extraHeaders = {}) {
    const headers = { ...extraHeaders };
    const savedKey = localStorage.getItem('gyaanbox_groq_key');
    if (savedKey) {
        headers['X-Groq-Key'] = savedKey;
    }
    return headers;
}

// --- API Calls ---

async function fetchTopics() {
    try {
        const resp = await fetch(`${API_BASE}/topics`, { headers: getHeaders() });
        const data = await resp.json();
        State.topics = data.topics;
        renderTopics();
    } catch (err) {
        console.error("Failed to fetch topics", err);
        showToast("Server connection failed.", true);
    }
}

async function fetchStats() {
    try {
        const resp = await fetch(`${API_BASE}/weakness`, { headers: getHeaders() });
        const data = await resp.json();

        // Calculate average accuracy
        if (data.weak_topics.length > 0) {
            const totalAcc = data.weak_topics.reduce((acc, t) => acc + t.accuracy, 0);
            // Assuming t.accuracy is already a float like 0.85 or a percentage like 85
            // If totalAcc is sum of percentages, just average it. 
            // If totalAcc is sum of floats, multiply by 100.
            // Based on 5000% error, it's likely returning values like 85 and I'm multiplying by 100.
            State.userStats.accuracy = Math.round(totalAcc / data.weak_topics.length);
        } else {
            State.userStats.accuracy = 0;
        }

        State.userStats.topicsCount = State.topics.length;
        State.userStats.weakTopics = data.weak_topics;

        updateStatsUI();
    } catch (err) {
        console.error("Failed to fetch stats", err);
    }
}

// --- UI Rendering ---

function renderTopics(filteredTopics = null) {
    const dashboardList = document.getElementById('dashboard-topic-list');
    const fullList = document.getElementById('full-topic-list');
    
    const topicsToRender = filteredTopics || State.topics;

    if (!topicsToRender || topicsToRender.length === 0) {
        const emptyMsg = `<div style="text-align: center; color: var(--text-muted); padding: 2rem;">No topics found.</div>`;
        if (dashboardList) dashboardList.innerHTML = emptyMsg;
        if (fullList) fullList.innerHTML = emptyMsg;
        return;
    }

    const html = (topics) => topics.map(topic => `
        <div class="topic-item">
            <div class="topic-info">
                <div class="topic-icon"><i class="fa-solid fa-atom"></i></div>
                <div>
                    <div class="topic-name">${topic.name}</div>
                    <div class="topic-subject">${topic.total_attempts > 0 ? topic.total_attempts + ' Attempts' : 'New Module'}</div>
                </div>
            </div>
            <div class="progress-container">
                <div class="progress-bar" style="width: ${topic.accuracy}%"></div>
            </div>
            <div style="font-weight: 600; color: var(--text-secondary); text-align: center;">${topic.accuracy}%</div>
            <button class="btn-study" onclick="viewTopic('${topic.name}')">Study</button>
        </div>
    `).join('');

    if (dashboardList) dashboardList.innerHTML = html(State.topics.slice(0, 5));
    if (fullList) fullList.innerHTML = html(State.topics);
}

function updateStatsUI() {
    document.getElementById('stat-accuracy').innerText = `${State.userStats.accuracy}%`;
    document.getElementById('stat-topics').innerText = State.userStats.topicsCount;
}

// --- Upload Logic ---

function openUpload() { document.getElementById('upload-overlay').style.display = 'flex'; }
function closeUpload() {
    document.getElementById('upload-overlay').style.display = 'none';
    document.getElementById('upload-progress-container').style.display = 'none';
}

const fileInput = document.getElementById('file-input');
fileInput.onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    const progressContainer = document.getElementById('upload-progress-container');
    const progressBar = document.getElementById('upload-progress-bar');
    const progressText = document.getElementById('upload-status-text');
    const percentText = document.getElementById('upload-percent');

    progressContainer.style.display = 'block';
    progressText.innerText = "Analyzing PDF...";
    progressBar.style.width = '30%';
    percentText.innerText = '30%';

    try {
        const resp = await fetch(`${API_BASE}/upload`, { 
            method: 'POST', 
            headers: getHeaders(), // Note: FormData handles boundary, don't set Content-Type
            body: formData 
        });
        const data = await resp.json();

        if (resp.ok) {
            progressBar.style.width = '100%';
            percentText.innerText = '100%';
            progressText.innerText = "Success!";
            showToast("PDF Indexed Successfully!");
            setTimeout(async () => {
                closeUpload();
                await refreshData();
            }, 1000);
        } else {
            showToast(`Upload Error: ${data.detail}`, true);
            progressContainer.style.display = 'none';
        }
    } catch (err) {
        showToast("Network Error during upload", true);
        progressContainer.style.display = 'none';
    }
};

// --- Topic Detail ---

async function viewTopic(topic) {
    State.currentTopic = topic;
    document.getElementById('detail-topic-name').innerText = topic;
    document.getElementById('detail-summary').innerHTML = "Generating summary...";

    showScreen('topic-detail-screen');

    try {
        const resp = await fetch(`${API_BASE}/summary`, {
            method: 'POST',
            headers: getHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({ topic })
        });
        const data = await resp.json();

        if (data.summaries && data.summaries.length > 0) {
            document.getElementById('detail-summary').innerHTML = data.summaries[0].summary.replace(/\n/g, '<br>');
        }
    } catch (err) {
        document.getElementById('detail-summary').innerText = "Failed to load summary.";
    }

    document.getElementById('start-quiz-btn').onclick = () => startQuiz(topic);
}

// --- Quiz Logic ---

async function startQuiz(topic, mode = 'topic') {
    State.currentTopic = topic;
    State.currentQuestionIndex = 0;
    State.answers = [];

    document.getElementById('quiz-topic-title').innerText = topic || "Adaptive Practice";
    document.getElementById('question-text').innerText = "Generating questions...";
    document.getElementById('options-grid').innerHTML = '';
    document.getElementById('next-q-btn').style.display = 'none';
    document.getElementById('explanation-box').style.display = 'none';

    showScreen('quiz-screen');

    try {
        const resp = await fetch(`${API_BASE}/generate-mcq`, {
            method: 'POST',
            headers: getHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({
                mode: mode,
                topic: topic,
                num_questions: 5
            })
        });
        const data = await resp.json();
        State.currentQuiz = data.questions;
        document.getElementById('total-q-num').innerText = State.currentQuiz.length;
        loadQuestion();
    } catch (err) {
        console.error("Quiz Error:", err);
        showToast("Failed to start quiz: " + err.message, true);
        showScreen('dashboard-screen');
    }
}

function loadQuestion() {
    const q = State.currentQuiz[State.currentQuestionIndex];
    document.getElementById('current-q-num').innerText = State.currentQuestionIndex + 1;
    document.getElementById('question-text').innerText = q.question;
    document.getElementById('explanation-box').style.display = 'none';
    document.getElementById('next-q-btn').style.display = 'none';

    const optionsGrid = document.getElementById('options-grid');
    optionsGrid.innerHTML = Object.entries(q.options).map(([key, opt]) => `
        <div class="option-card" onclick="selectOption('${key}')" id="opt-${key}">
            <div class="option-label">${key}</div>
            <div class="option-text">${opt.text}</div>
        </div>
    `).join('');

    // Update progress
    const progress = ((State.currentQuestionIndex) / State.currentQuiz.length) * 100;
    document.getElementById('quiz-progress').style.width = `${progress}%`;
}

async function selectOption(key) {
    const q = State.currentQuiz[State.currentQuestionIndex];

    // Disable other clicks
    document.querySelectorAll('.option-card').forEach(c => c.style.pointerEvents = 'none');

    const card = document.getElementById(`opt-${key}`);
    card.classList.add('selected');

    try {
        const resp = await fetch(`${API_BASE}/submit-answer`, {
            method: 'POST',
            headers: getHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({
                question_id: q.question_id,
                selected_option: key
            })
        });
        const result = await resp.json();

        // Show feedback
        if (result.is_correct) {
            card.classList.add('correct');
            document.getElementById('feedback-title').innerText = "Correct!";
            document.getElementById('feedback-title').style.color = "var(--correct)";
        } else {
            card.classList.add('wrong');
            document.getElementById(`opt-${result.correct_answer}`).classList.add('correct');
            document.getElementById('feedback-title').innerText = "Incorrect";
            document.getElementById('feedback-title').style.color = "var(--wrong)";
        }

        document.getElementById('explanation-text').innerText = result.explanation;
        document.getElementById('explanation-box').style.display = 'block';
        document.getElementById('next-q-btn').style.display = 'block';

        State.answers.push(result);
    } catch (err) {
        showToast("Error submitting answer", true);
    }
}

document.getElementById('next-q-btn').onclick = () => {
    State.currentQuestionIndex++;
    if (State.currentQuestionIndex < State.currentQuiz.length) {
        loadQuestion();
    } else {
        showResults();
    }
};

function showResults() {
    const correctCount = State.answers.filter(a => a.is_correct).length;
    document.getElementById('result-score').innerText = `${correctCount}/${State.currentQuiz.length}`;

    // Update simple analysis
    const weaknesses = State.answers.filter(a => !a.is_correct).map(a => a.misconception).filter(m => m);
    const tagList = document.getElementById('misconception-tags');
    if (weaknesses.length > 0) {
        tagList.innerHTML = [...new Set(weaknesses)].map(tag => `
            <span class="nav-item active" style="font-size: 0.7rem; padding: 0.3rem 0.8rem;"># ${tag}</span>
        `).join('');
    } else {
        tagList.innerHTML = `<span style="color: var(--correct);">Great job! No misconceptions detected.</span>`;
    }

    showScreen('results-screen');
    refreshData(); // Refresh stats in background
}

function quitQuiz() {
    if (confirm("Quit this session? Progress will not be saved.")) {
        showScreen('dashboard-screen');
    }
}

function startAdaptiveQuiz() {
    startQuiz(null, 'weakness');
}

// --- Audio & Video Logic ---

async function openAudio() {
    const topic = State.currentTopic;
    document.getElementById('audio-topic-name').innerText = topic;
    document.getElementById('audio-overlay').style.display = 'flex';

    try {
        const resp = await fetch(`${API_BASE}/tts`, {
            method: 'POST',
            headers: getHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({ topic })
        });
        const data = await resp.json();
        const player = document.getElementById('audio-player');
        player.src = `${API_BASE}${data.audio_path}`;
        player.play();
    } catch (err) {
        showToast("Audio generation failed.", true);
    }
}

function closeAudio() {
    document.getElementById('audio-overlay').style.display = 'none';
    document.getElementById('audio-player').pause();
}

async function openVideos() {
    const topic = State.currentTopic;
    document.getElementById('video-overlay').style.display = 'flex';
    const list = document.getElementById('video-list');
    list.innerHTML = "Searching for helpful videos...";

    try {
        const resp = await fetch(`${API_BASE}/videos?topic=${encodeURIComponent(topic)}`, {
            headers: getHeaders()
        });
        const data = await resp.json();

        list.innerHTML = data.videos.map(v => {
            let thumbUrl = 'https://via.placeholder.com/320x180/302b63/00f2fe?text=Video';
            const videoIdMatch = v.url.match(/(?:v=|\/)([0-9A-Za-z_-]{11}).*/);
            if (videoIdMatch && videoIdMatch[1]) {
                thumbUrl = `https://img.youtube.com/vi/${videoIdMatch[1]}/mqdefault.jpg`;
            }

            return `
            <div class="glass-card" style="padding: 1rem;">
                <div style="background: url('${thumbUrl}') center/cover no-repeat; aspect-ratio: 16/9; border-radius: 8px; margin-bottom: 1rem; display: flex; align-items: center; justify-content: center; position: relative;">
                    <div style="background: rgba(0,0,0,0.5); width: 100%; height: 100%; position: absolute; border-radius: 8px;"></div>
                    <i class="fa-brands fa-youtube" style="font-size: 3rem; color: #f00; z-index: 10;"></i>
                    <a href="${v.url}" target="_blank" style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; z-index: 20;"></a>
                </div>
                <h4 style="font-size: 0.9rem; margin-bottom: 0.5rem; height: 2.5rem; overflow: hidden;">${v.title}</h4>
                <p style="font-size: 0.75rem; color: var(--text-muted); line-height: 1.4;">${v.reason}</p>
                <a href="${v.url}" target="_blank" class="btn-study" style="display: block; text-align: center; margin-top: 1rem; text-decoration: none;">Watch Now</a>
            </div>
            `;
        }).join('');
    } catch (err) {
        list.innerHTML = "Failed to load video suggestions.";
    }
}

function closeVideos() { document.getElementById('video-overlay').style.display = 'none'; }

// --- Settings Logic ---

async function clearAllData() {
    if (!confirm("Are you sure? This will delete ALL your uploaded files, indexed topics, and quiz history. This action cannot be undone.")) {
        return;
    }

    try {
        const resp = await fetch(`${API_BASE}/reset`, { 
            method: 'DELETE',
            headers: getHeaders()
        });
        if (resp.ok) {
            showToast("Library cleared successfully.");
            await refreshData();
            showScreen('dashboard-screen');
        } else {
            const data = await resp.json();
            showToast("Error: " + data.detail, true);
        }
    } catch (err) {
        showToast("Server connection failed.", true);
    }
}

function saveSettings() {
    const groqKey = document.getElementById('groq-key-input').value.trim();
    if (groqKey) {
        localStorage.setItem('gyaanbox_groq_key', groqKey);
        showToast("Configuration saved! (Note: Key is stored locally in browser)");
    } else {
        localStorage.removeItem('gyaanbox_groq_key');
        showToast("Configuration cleared.");
    }
}

// --- Helpers ---

function showToast(msg, isError = false) {
    const toast = document.getElementById('toast');
    const toastMsg = document.getElementById('toast-msg');
    toastMsg.innerText = msg;
    toast.style.borderColor = isError ? "var(--wrong)" : "var(--accent)";
    toast.style.transform = 'translateY(0)';
    setTimeout(() => {
        toast.style.transform = 'translateY(200%)';
    }, 4000);
}

window.onload = async () => {
    console.log("GyaanBox UI Initializing...");
    
    // Load saved settings
    const savedKey = localStorage.getItem('gyaanbox_groq_key');
    if (savedKey && document.getElementById('groq-key-input')) {
        document.getElementById('groq-key-input').value = savedKey;
    }

    await refreshData();
    showScreen('dashboard-screen');
    setupSearch();
};
