/**
 * Interactive Frontend JavaScript for Resume Screening AI Agent
 */

let allResults = [];
let rawResultsEnvelope = null;
let currentFilter = 'all';
let customFiles = [];

// DOM Elements
const jdInput = document.getElementById('jdInput');
const jdCharCount = document.getElementById('jdCharCount');
const btnResetJd = document.getElementById('btnResetJd');
const sampleResumesList = document.getElementById('sampleResumesList');
const resumesCountBadge = document.getElementById('resumesCountBadge');
const tabSampleResumes = document.getElementById('tabSampleResumes');
const tabUploadResumes = document.getElementById('tabUploadResumes');
const sampleResumesView = document.getElementById('sampleResumesView');
const uploadResumesView = document.getElementById('uploadResumesView');
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const uploadedFilesList = document.getElementById('uploadedFilesList');
const llmModeSelect = document.getElementById('llmModeSelect');
const btnRunScreening = document.getElementById('btnRunScreening');
const progressCard = document.getElementById('progressCard');
const progressMessage = document.getElementById('progressMessage');
const progressPct = document.getElementById('progressPct');
const progressBarFill = document.getElementById('progressBarFill');
const progressLog = document.getElementById('progressLog');
const candidatesList = document.getElementById('candidatesList');
const emptyState = document.getElementById('emptyState');
const searchInput = document.getElementById('searchInput');
const filterPills = document.getElementById('filterPills');
const btnDownloadJson = document.getElementById('btnDownloadJson');
const btnDownloadCsv = document.getElementById('btnDownloadCsv');
const btnDownloadExcel = document.getElementById('btnDownloadExcel');
const resultsRoleBadge = document.getElementById('resultsRoleBadge');
const candidateModal = document.getElementById('candidateModal');
const btnModalClose = document.getElementById('btnModalClose');
const modalCandidateName = document.getElementById('modalCandidateName');
const modalSourceFile = document.getElementById('modalSourceFile');
const modalBody = document.getElementById('modalBody');

// KPI Elements
const kpiTotal = document.getElementById('kpiTotal');
const kpiSuccess = document.getElementById('kpiSuccess');
const kpiTopName = document.getElementById('kpiTopName');
const kpiTopScore = document.getElementById('kpiTopScore');
const kpiAvgScore = document.getElementById('kpiAvgScore');
const kpiQualified = document.getElementById('kpiQualified');
const kpiStrongCount = document.getElementById('kpiStrongCount');

// Filter counts
const countAll = document.getElementById('countAll');
const countStrong = document.getElementById('countStrong');
const countPotential = document.getElementById('countPotential');
const countWeak = document.getElementById('countWeak');

// 1. Initialize & Fetch Sample Data
document.addEventListener('DOMContentLoaded', async () => {
    await loadInitialData();
    setupEventListeners();
});

async function loadInitialData() {
    try {
        const response = await fetch('/api/sample-data');
        if (!response.ok) throw new Error('Failed to load sample dataset');
        const data = await response.json();

        // Populate JD input
        jdInput.value = data.job_description;
        updateCharCount();

        // Populate Sample Resumes List
        renderSampleResumes(data.resumes);
        resumesCountBadge.textContent = `${data.resumes.length} Resumes`;
    } catch (err) {
        console.error('Error loading initial data:', err);
    }
}

function renderSampleResumes(resumes) {
    sampleResumesList.innerHTML = '';
    resumes.forEach((filename) => {
        const ext = filename.split('.').pop().toLowerCase();
        const row = document.createElement('div');
        row.className = 'sample-resume-item';
        row.innerHTML = `
            <span>📄 ${filename}</span>
            <span class="file-format-badge format-${ext}">.${ext}</span>
        `;
        sampleResumesList.appendChild(row);
    });
}

function updateCharCount() {
    const len = jdInput.value.length;
    jdCharCount.textContent = `${len.toLocaleString()} characters`;
}

// 2. Setup Event Listeners
function setupEventListeners() {
    jdInput.addEventListener('input', updateCharCount);

    btnResetJd.addEventListener('click', async () => {
        await loadInitialData();
    });

    // Tabs
    tabSampleResumes.addEventListener('click', () => {
        tabSampleResumes.classList.add('active');
        tabUploadResumes.classList.remove('active');
        sampleResumesView.classList.add('active');
        uploadResumesView.classList.remove('active');
    });

    tabUploadResumes.addEventListener('click', () => {
        tabUploadResumes.classList.add('active');
        tabSampleResumes.classList.remove('active');
        uploadResumesView.classList.add('active');
        sampleResumesView.classList.remove('active');
    });

    // File Drag & Drop
    dropZone.addEventListener('click', () => fileInput.click());
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        handleFiles(e.dataTransfer.files);
    });
    fileInput.addEventListener('change', () => handleFiles(fileInput.files));

    // Screening Execution
    btnRunScreening.addEventListener('click', runScreening);

    // Search and Filters
    searchInput.addEventListener('input', () => filterAndRenderResults());

    filterPills.querySelectorAll('.filter-pill').forEach((pill) => {
        pill.addEventListener('click', () => {
            filterPills.querySelectorAll('.filter-pill').forEach((p) => p.classList.remove('active'));
            pill.classList.add('active');
            currentFilter = pill.dataset.filter;
            filterAndRenderResults();
        });
    });

    // Downloads
    btnDownloadJson.addEventListener('click', downloadJson);
    btnDownloadCsv.addEventListener('click', downloadCsv);
    btnDownloadExcel.addEventListener('click', downloadExcel);

    // Modal close
    btnModalClose.addEventListener('click', () => candidateModal.classList.add('hidden'));
    candidateModal.addEventListener('click', (e) => {
        if (e.target === candidateModal) candidateModal.classList.add('hidden');
    });
}

function handleFiles(files) {
    const validFiles = Array.from(files).filter(f => /\.(pdf|docx|txt)$/i.test(f.name));
    customFiles = validFiles;
    renderUploadedFilesList();
}

function renderUploadedFilesList() {
    uploadedFilesList.innerHTML = '';
    customFiles.forEach((file, index) => {
        const ext = file.name.split('.').pop().toLowerCase();
        const row = document.createElement('div');
        row.className = 'uploaded-file-row';
        row.innerHTML = `
            <span>📄 ${file.name}</span>
            <span class="file-format-badge format-${ext}">.${ext}</span>
        `;
        uploadedFilesList.appendChild(row);
    });
    resumesCountBadge.textContent = `${customFiles.length} Uploaded`;
}

// 3. Screening Execution
async function runScreening() {
    const jdText = jdInput.value.trim();
    if (!jdText) {
        alert('Please enter or paste a Job Description.');
        return;
    }

    const isSampleMode = tabSampleResumes.classList.contains('active');
    if (!isSampleMode && customFiles.length === 0) {
        alert('Please upload at least one resume (.pdf, .docx, .txt) or select the Sample Resumes tab.');
        return;
    }

    const llmMode = llmModeSelect.value;

    // UI Loading State
    btnRunScreening.disabled = true;
    progressCard.classList.remove('hidden');
    progressBarFill.style.width = '15%';
    progressPct.textContent = '15%';
    progressMessage.textContent = 'Parsing Job Description & Generating Embeddings...';
    progressLog.innerHTML = '<div>• Extracting requirements schema...</div>';

    const formData = new FormData();
    formData.append('jd_text', jdText);
    formData.append('use_sample_resumes', isSampleMode ? 'true' : 'false');
    formData.append('llm_mode', llmMode);

    if (!isSampleMode) {
        customFiles.forEach((file) => {
            formData.append('files', file);
        });
    }

    try {
        progressBarFill.style.width = '45%';
        progressPct.textContent = '45%';
        progressMessage.textContent = 'Evaluating candidate resumes with Groq LLM & MiniLM...';
        progressLog.innerHTML += '<div>• Computing dense chunk-mean embeddings...</div>';

        const response = await fetch('/api/screen', {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || 'Screening request failed');
        }

        progressBarFill.style.width = '90%';
        progressPct.textContent = '90%';
        progressMessage.textContent = 'Applying deterministic scoring and ranking ties...';

        const envelope = await response.json();
        rawResultsEnvelope = envelope;
        allResults = envelope.results || [];

        progressBarFill.style.width = '100%';
        progressPct.textContent = '100%';
        progressMessage.textContent = 'Screening Complete!';

        setTimeout(() => {
            progressCard.classList.add('hidden');
        }, 1200);

        // Update Dashboard
        updateKPIs(envelope);
        filterAndRenderResults();

        btnDownloadJson.disabled = false;
        btnDownloadCsv.disabled = false;
        btnDownloadExcel.disabled = false;
        resultsRoleBadge.textContent = `Job: ${envelope.job_title || 'Evaluated Role'}`;

    } catch (err) {
        console.error('Screening Error:', err);
        progressMessage.textContent = `Error: ${err.message}`;
        progressBarFill.style.background = '#f43f5e';
    } finally {
        btnRunScreening.disabled = false;
    }
}

// 4. Update KPI Metrics
function updateKPIs(envelope) {
    const total = envelope.counts.processed;
    const succeeded = envelope.counts.succeeded;
    const failed = envelope.counts.failed;

    kpiTotal.textContent = total;
    kpiSuccess.textContent = `${succeeded} succeeded · ${failed} errors`;

    if (allResults.length > 0) {
        const top = allResults[0];
        kpiTopName.textContent = top.candidate_name;
        kpiTopScore.textContent = `Score: ${top.final_score.toFixed(2)}`;

        const avg = allResults.reduce((acc, curr) => acc + curr.final_score, 0) / allResults.length;
        kpiAvgScore.textContent = avg.toFixed(2);

        const strong = allResults.filter(r => r.recommendation === 'strong_match').length;
        const potential = allResults.filter(r => r.recommendation === 'potential_match').length;
        const weak = allResults.filter(r => r.recommendation === 'weak_match').length;

        kpiQualified.textContent = `${strong + potential}`;
        kpiStrongCount.textContent = `${strong} strong / ${potential} potential / ${weak} weak`;

        countAll.textContent = allResults.length;
        countStrong.textContent = strong;
        countPotential.textContent = potential;
        countWeak.textContent = weak;
    }
}

// 5. Filter & Render Results
function filterAndRenderResults() {
    const query = searchInput.value.toLowerCase().trim();

    const filtered = allResults.filter((candidate) => {
        // Filter Pill Match
        if (currentFilter !== 'all' && candidate.recommendation !== currentFilter) {
            return false;
        }
        // Search Query Match
        if (query) {
            const nameMatch = candidate.candidate_name.toLowerCase().includes(query);
            const skillMatch = candidate.matched_skills.some(s => s.toLowerCase().includes(query));
            return nameMatch || skillMatch;
        }
        return true;
    });

    if (filtered.length === 0) {
        candidatesList.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🔍</div>
                <h3>No Matching Candidates</h3>
                <p>No candidates found matching the current search query or filter selection.</p>
            </div>
        `;
        return;
    }

    candidatesList.innerHTML = '';
    filtered.forEach((cand) => {
        const card = createCandidateCard(cand);
        candidatesList.appendChild(card);
    });
}

function createCandidateCard(cand) {
    const card = document.createElement('div');
    card.className = 'candidate-card';

    const rankClass = cand.rank <= 3 ? `top-${cand.rank}` : '';
    const ext = cand.source_file.split('.').pop().toLowerCase();

    card.innerHTML = `
        <div class="candidate-main-row">
            <div class="candidate-identity">
                <div class="rank-badge ${rankClass}">#${cand.rank}</div>
                <div>
                    <h3 class="candidate-name">${cand.candidate_name}</h3>
                    <div class="candidate-meta">
                        <span>📄 ${cand.source_file}</span>
                        <span class="file-format-badge format-${ext}">.${ext}</span>
                    </div>
                </div>
            </div>
            <div class="candidate-score-block">
                <span class="rec-badge rec-${cand.recommendation}">${cand.recommendation.replace('_', ' ')}</span>
                <div class="score-display">
                    <div class="score-number">${cand.final_score.toFixed(2)}</div>
                    <div class="score-label">Final Score</div>
                </div>
            </div>
        </div>

        <div class="subscores-bar">
            <div class="subscore-item">Semantic: <strong>${cand.semantic_score.toFixed(1)}</strong></div>
            <div class="subscore-item">Skills: <strong>${cand.skill_score.toFixed(1)}</strong></div>
            <div class="subscore-item">Exp: <strong>${cand.experience_score.toFixed(1)}</strong></div>
            <div class="subscore-item">Edu: <strong>${cand.education_score.toFixed(1)}</strong></div>
            <div class="subscore-item">LLM: <strong>${cand.llm_score.toFixed(1)}</strong></div>
            ${cand.mandatory_penalty > 0 ? `<div class="subscore-item"><span class="penalty-pill">-${cand.mandatory_penalty} penalty</span></div>` : ''}
        </div>

        <div class="skills-summary-row">
            ${cand.matched_skills.slice(0, 5).map(s => `<span class="chip chip-matched">✓ ${s}</span>`).join('')}
            ${cand.missing_skills.slice(0, 3).map(s => `<span class="chip chip-missing">✗ ${s}</span>`).join('')}
            ${cand.missing_skills.length > 3 ? `<span class="chip chip-missing">+${cand.missing_skills.length - 3} more</span>` : ''}
        </div>
    `;

    card.addEventListener('click', () => openCandidateModal(cand));
    return card;
}

// 6. Candidate Detail Modal
function openCandidateModal(cand) {
    modalCandidateName.textContent = cand.candidate_name;
    modalSourceFile.textContent = `Source: ${cand.source_file} · Rank #${cand.rank}`;

    modalBody.innerHTML = `
        <div class="modal-section">
            <h4>Deterministic Sub-Score Audit</h4>
            <div class="audit-grid">
                <div class="audit-item">
                    <div class="audit-label">Final Weighted Score</div>
                    <div class="audit-val">${cand.final_score.toFixed(2)}</div>
                </div>
                <div class="audit-item">
                    <div class="audit-label">Semantic Match (40%)</div>
                    <div class="audit-val">${cand.semantic_score.toFixed(2)}</div>
                </div>
                <div class="audit-item">
                    <div class="audit-label">Explicit Skills (25%)</div>
                    <div class="audit-val">${cand.skill_score.toFixed(2)}</div>
                </div>
                <div class="audit-item">
                    <div class="audit-label">Experience Match (15%)</div>
                    <div class="audit-val">${cand.experience_score.toFixed(2)}</div>
                </div>
                <div class="audit-item">
                    <div class="audit-label">Education Match (10%)</div>
                    <div class="audit-val">${cand.education_score.toFixed(2)}</div>
                </div>
                <div class="audit-item">
                    <div class="audit-label">Mandatory Penalty</div>
                    <div class="audit-val" style="color: ${cand.mandatory_penalty > 0 ? '#f43f5e' : '#34d399'}">-${cand.mandatory_penalty.toFixed(1)}</div>
                </div>
            </div>
        </div>

        <div class="modal-section">
            <h4>Matched Required Skills (${cand.matched_skills.length})</h4>
            <div class="skills-summary-row" style="margin-bottom: 12px;">
                ${cand.matched_skills.length > 0 ? cand.matched_skills.map(s => `<span class="chip chip-matched">✓ ${s}</span>`).join('') : '<span style="color: var(--text-muted); font-size: 0.8rem;">None</span>'}
            </div>

            <h4>Missing Required Skills (${cand.missing_skills.length})</h4>
            <div class="skills-summary-row">
                ${cand.missing_skills.length > 0 ? cand.missing_skills.map(s => `<span class="chip chip-missing">✗ ${s}</span>`).join('') : '<span class="chip chip-matched">All requirements satisfied</span>'}
            </div>
        </div>

        <div class="modal-section">
            <h4>Evidence-Based Strengths</h4>
            <ul class="bullet-list">
                ${cand.strengths.length > 0 ? cand.strengths.map(st => `<li>${st}</li>`).join('') : '<li>General profile matches baseline requirements.</li>'}
            </ul>
        </div>

        <div class="modal-section">
            <h4>Concerns & Neutral Default Flags</h4>
            <ul class="bullet-list danger">
                ${cand.concerns.length > 0 ? cand.concerns.map(c => `<li>${c}</li>`).join('') : '<li>No critical gaps or concerns identified.</li>'}
            </ul>
        </div>
    `;

    candidateModal.classList.remove('hidden');
}

// 7. Download Handlers
function downloadJson() {
    if (!rawResultsEnvelope) return;
    const blob = new Blob([JSON.stringify(rawResultsEnvelope, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `screening_results_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
}

function downloadCsv() {
    if (!allResults || allResults.length === 0) return;
    window.location.href = '/api/results/csv';
}

function downloadExcel() {
    if (!allResults || allResults.length === 0) return;
    window.location.href = '/api/results/excel';
}
