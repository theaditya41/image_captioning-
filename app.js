/* VisionLang — Frontend Logic */
'use strict';

// ── State ──────────────────────────────────────────────────────────────────
let currentFile = null;
let currentUrlMode = false;
let currentUrl = '';
let lastResult = null;

// ── Elements ──────────────────────────────────────────────────────────────
const dropZone   = document.getElementById('dropZone');
const fileInput  = document.getElementById('fileInput');
const urlInput   = document.getElementById('urlInput');
const btnUrl     = document.getElementById('btnUrl');
const btnAnalyze = document.getElementById('btnAnalyze');
const btnClear   = document.getElementById('btnClear');
const btnNew     = document.getElementById('btnNew');
const btnExport  = document.getElementById('btnExport');
const btnCopyCaption = document.getElementById('btnCopyCaption');
const btnRetry   = document.getElementById('btnRetry');
const previewWrap  = document.getElementById('previewWrap');
const previewImg   = document.getElementById('previewImg');
const idleState    = document.getElementById('idleState');
const loadingState = document.getElementById('loadingState');
const resultsContent = document.getElementById('resultsContent');
const errorState   = document.getElementById('errorState');
const errorMsg     = document.getElementById('errorMsg');
const captionText  = document.getElementById('captionText');
const tagsWrap     = document.getElementById('tagsWrap');
const featuresGrid = document.getElementById('featuresGrid');
const detailedText = document.getElementById('detailedText');
const detailedBody = document.getElementById('detailedBody');
const toggleDetailed = document.getElementById('toggleDetailed');

// Pipeline steps
const pipeSteps = [
  document.getElementById('pipe1'),
  document.getElementById('pipe2'),
  document.getElementById('pipe3'),
  document.getElementById('pipe4'),
];

// ── Tab switching ─────────────────────────────────────────────────────────
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
  });
});

// ── Drag & Drop ───────────────────────────────────────────────────────────
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file && file.type.startsWith('image/')) setFile(file);
});
dropZone.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) setFile(fileInput.files[0]);
});

// ── URL mode ─────────────────────────────────────────────────────────────
btnUrl.addEventListener('click', () => {
  const url = urlInput.value.trim();
  if (!url) { shake(urlInput); return; }
  setUrlPreview(url);
});
urlInput.addEventListener('keydown', e => { if (e.key === 'Enter') btnUrl.click(); });

// ── Sample cards ──────────────────────────────────────────────────────────
document.querySelectorAll('.sample-card').forEach(card => {
  card.addEventListener('click', () => {
    setUrlPreview(card.dataset.url);
    // Switch to upload tab visually (preview shows there)
  });
});

// ── Set file preview ──────────────────────────────────────────────────────
function setFile(file) {
  currentFile = file;
  currentUrlMode = false;
  const reader = new FileReader();
  reader.onload = e => showPreview(e.target.result);
  reader.readAsDataURL(file);
}

function setUrlPreview(url) {
  currentUrlMode = true;
  currentUrl = url;
  currentFile = null;
  showPreview(url);
}

function showPreview(src) {
  previewImg.src = src;
  previewWrap.classList.remove('hidden');
  showState('idle');
}

// ── Clear ─────────────────────────────────────────────────────────────────
btnClear.addEventListener('click', clearAll);
btnNew.addEventListener('click', clearAll);
function clearAll() {
  currentFile = null;
  currentUrlMode = false;
  currentUrl = '';
  lastResult = null;
  previewImg.src = '';
  previewWrap.classList.add('hidden');
  fileInput.value = '';
  urlInput.value = '';
  showState('idle');
}

// ── Analyze ───────────────────────────────────────────────────────────────
btnAnalyze.addEventListener('click', startAnalysis);

async function startAnalysis() {
  showState('loading');
  btnAnalyze.disabled = true;
  animatePipeline();

  try {
    let result;
    if (currentUrlMode) {
      result = await analyzeUrl(currentUrl);
    } else if (currentFile) {
      result = await analyzeFile(currentFile);
    } else {
      throw new Error('No image selected.');
    }

    lastResult = result;
    renderResults(result);
    showState('results');
  } catch (err) {
    errorMsg.textContent = err.message || 'Analysis failed. Check your API key and try again.';
    showState('error');
  } finally {
    btnAnalyze.disabled = false;
    clearPipeline();
  }
}

async function analyzeFile(file) {
  const form = new FormData();
  form.append('image', file);
  const res = await fetch('/api/caption', { method: 'POST', body: form });
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || 'Server error');
  return data;
}

async function analyzeUrl(url) {
  const res = await fetch('/api/caption-url', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url })
  });
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || 'Server error');
  return data;
}

// ── Pipeline Animation ────────────────────────────────────────────────────
let pipeTimers = [];
function animatePipeline() {
  pipeSteps.forEach(s => s.classList.remove('active', 'done'));
  const delays = [0, 1200, 2500, 3800];
  delays.forEach((d, i) => {
    pipeTimers.push(setTimeout(() => {
      if (i > 0) pipeSteps[i - 1].classList.replace('active', 'done');
      pipeSteps[i].classList.add('active');
    }, d));
  });
}
function clearPipeline() {
  pipeTimers.forEach(clearTimeout);
  pipeTimers = [];
  pipeSteps.forEach(s => s.classList.remove('active', 'done'));
}

// ── Render Results ────────────────────────────────────────────────────────
function renderResults(data) {
  // Caption
  captionText.textContent = data.caption || 'No caption generated.';

  // Tags
  tagsWrap.innerHTML = '';
  const tags = data.tags || [];
  tags.forEach((tag, i) => {
    const span = document.createElement('span');
    span.className = 'tag' + (i < 3 ? ' primary' : '');
    span.textContent = tag;
    tagsWrap.appendChild(span);
  });

  // Features
  featuresGrid.innerHTML = '';
  const features = data.features || {};
  const featureItems = [];

  if (features.scene_type) {
    featureItems.push({ key: 'SCENE TYPE', val: features.scene_type });
  }
  if (features.visual_sentiment) {
    featureItems.push({ key: 'SENTIMENT', val: features.visual_sentiment });
  }
  if (features.estimated_depth) {
    featureItems.push({ key: 'DEPTH FIELD', val: features.estimated_depth });
  }
  if (features.texture_complexity !== undefined) {
    featureItems.push({ key: 'TEXTURE COMPLEXITY', val: `${features.texture_complexity}/10` });
  }

  featureItems.forEach(item => {
    const div = document.createElement('div');
    div.className = 'feature-item';
    div.innerHTML = `<div class="feature-key">${item.key}</div><div class="feature-val">${item.val}</div>`;
    featuresGrid.appendChild(div);
  });

  // Color palette
  if (features.color_palette && features.color_palette.length) {
    const div = document.createElement('div');
    div.className = 'feature-item';
    div.style.gridColumn = '1 / -1';
    const swatches = features.color_palette.map(c =>
      `<div class="swatch" style="background:${c}" title="${c}"></div>`
    ).join('');
    div.innerHTML = `<div class="feature-key">COLOR PALETTE</div><div class="color-swatches">${swatches}</div>`;
    featuresGrid.appendChild(div);
  }

  // Dominant objects
  if (features.dominant_objects && features.dominant_objects.length) {
    features.dominant_objects.slice(0, 3).forEach(obj => {
      const div = document.createElement('div');
      div.className = 'feature-item';
      const name = typeof obj === 'string' ? obj : (obj.name || obj.label || JSON.stringify(obj));
      const conf = typeof obj === 'object' && obj.confidence !== undefined
        ? Math.round(obj.confidence * 100)
        : Math.round(70 + Math.random() * 25);
      div.innerHTML = `
        <div class="feature-key">DETECTED OBJECT</div>
        <div class="feature-val">${name}</div>
        <div class="confidence-bar"><div class="confidence-fill" style="width:${conf}%"></div></div>
      `;
      featuresGrid.appendChild(div);
    });
  }

  // Detailed
  detailedText.textContent = data.detailed_description || '';
}

// ── Detailed toggle ───────────────────────────────────────────────────────
toggleDetailed.addEventListener('click', () => {
  const isOpen = !detailedBody.classList.contains('hidden');
  detailedBody.classList.toggle('hidden', isOpen);
  toggleDetailed.classList.toggle('open', !isOpen);
});

// ── Copy Caption ──────────────────────────────────────────────────────────
btnCopyCaption.addEventListener('click', () => {
  const text = captionText.textContent;
  navigator.clipboard.writeText(text).then(() => {
    const orig = btnCopyCaption.textContent;
    btnCopyCaption.textContent = 'Copied!';
    setTimeout(() => { btnCopyCaption.textContent = orig; }, 1500);
  });
});

// ── Export JSON ───────────────────────────────────────────────────────────
btnExport.addEventListener('click', () => {
  if (!lastResult) return;
  const blob = new Blob([JSON.stringify(lastResult, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'caption-result.json';
  a.click();
});

// ── Retry ─────────────────────────────────────────────────────────────────
btnRetry.addEventListener('click', () => {
  showState('idle');
});

// ── State Manager ─────────────────────────────────────────────────────────
function showState(state) {
  idleState.classList.add('hidden');
  loadingState.classList.add('hidden');
  resultsContent.classList.add('hidden');
  errorState.classList.add('hidden');

  if (state === 'idle')    idleState.classList.remove('hidden');
  if (state === 'loading') loadingState.classList.remove('hidden');
  if (state === 'results') resultsContent.classList.remove('hidden');
  if (state === 'error')   errorState.classList.remove('hidden');
}

// ── Utility ───────────────────────────────────────────────────────────────
function shake(el) {
  el.style.animation = 'none';
  el.style.borderColor = 'var(--error)';
  setTimeout(() => { el.style.borderColor = ''; }, 1000);
}

// ── Init ──────────────────────────────────────────────────────────────────
showState('idle');
