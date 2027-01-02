import { api, TOKEN } from './api.js';
import { icon, hydrateIcons } from './icons.js';

const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// M7 named empty state: icon + title + guidance (+ optional real action). See DESIGN.md §7.
function emptyState(iconName, title, hint, action = '') {
  return `<div class="empty-state">${icon(iconName)}<strong>${esc(title)}</strong><p>${esc(hint)}</p>${action}</div>`;
}

const fmt = s => {
  const v = Math.max(0, Number(s) || 0);
  const m = Math.floor(v / 60), sec = Math.floor(v % 60);
  return `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}.${String(Math.round((v % 1) * 100)).padStart(2, '0')}`;
};

const state = {
  capabilities: null, projects: [], activeId: null, doc: null, view: 'projects',
  selectedCard: null, t: 0, playing: false, exactFrame: false, job: null,
  direction: sessionStorage.getItem('zkr_dir') || 'auto', pollTimer: null,
  stylesInfo: null, presets: [], reframe: {}, motion: null,
  denoiseInfo: null, ttsInfo: null, denoiseReport: null, ttsSegments: [], voiceProfiles: [],
};

function status(text, kind = '') {
  const box = $('status');
  box.className = 'toolbar-status' + (kind ? ' ' + kind : '');
  $('statusText').textContent = text;
}

function toast(msg, isError = false) {
  const t = $('toast');
  t.textContent = msg;
  t.hidden = false;
  t.classList.toggle('error', isError);
  if (!isError) { clearTimeout(state._tt); state._tt = setTimeout(() => { t.hidden = true; }, 5000); }
}

async function refresh() {
  try {
    state.capabilities = await api('/api/capabilities');
    state.projects = (await api('/api/projects')).projects;
    const active = state.activeId || state.projects[0]?.id || null;
    if (active && state.projects.some(p => p.id === active)) {
      state.activeId = active;
      state.doc = await api(`/api/projects/${active}/state`);
    } else {
      state.activeId = null;
      state.doc = null;
    }
    const [s, dp, tv, vp] = await Promise.allSettled([
      api('/api/styles'), api('/api/audio/denoise-presets'),
      api('/api/audio/tts-voices'), api('/api/voice-profiles'),
    ]);
    state.stylesInfo = s.status === 'fulfilled' ? s.value : null;
    state.denoiseInfo = dp.status === 'fulfilled' ? dp.value : null;
    state.ttsInfo = tv.status === 'fulfilled' ? tv.value : null;
    state.voiceProfiles = vp.status === 'fulfilled' ? vp.value.profiles : [];
    if (state.activeId) {
      const [p, rf, mo, dr, ts] = await Promise.allSettled([
        api(`/api/projects/${state.activeId}/presets`),
        api(`/api/projects/${state.activeId}/reframe`),
        api(`/api/projects/${state.activeId}/motion`),
        api(`/api/projects/${state.activeId}/denoise-report`),
        api(`/api/projects/${state.activeId}/tts/segments`),
      ]);
      state.presets = p.status === 'fulfilled' ? p.value.presets : [];
      state.reframe = rf.status === 'fulfilled' ? (rf.value.reframe || {}) : {};
      state.motion = mo.status === 'fulfilled' ? mo.value.motion : null;
      state.denoiseReport = dr.status === 'fulfilled' ? dr.value.report : null;
      state.ttsSegments = ts.status === 'fulfilled' ? ts.value.segments : [];
    }
    renderAll();
  } catch (err) {
    status('خطأ · Error', 'error');
    toast(err.message, true);
  }
}

function applyDirection() {
  const lang = state.doc?.project?.language || 'ar';
  const dir = state.direction === 'auto' ? ((lang === 'en' || lang === 'fr') ? 'ltr' : 'rtl') : state.direction;
  document.documentElement.dir = dir;
  document.documentElement.lang = dir === 'rtl' ? 'ar' : (lang === 'fr' ? 'fr' : 'en');
}

function renderAll() {
  applyDirection();
  hydrateIcons();
  renderToolbar();
  renderNav();
  renderProjects();
  renderMedia();
  renderPipeline();
  renderExport();
  renderSettings();
  renderPreviewShell();
  renderInspector();
  renderStyle();
  renderReframe();
  renderMotion();
  renderAudio();
  renderTts();
  renderProfiles();
  syncJobButtons();
}

function renderToolbar() {
  const p = state.doc?.project;
  $('toolbarProject').innerHTML = p
    ? `<strong>${esc(p.name)}</strong> · <span class="tabular">${esc(p.status)}</span>`
    : 'لا يوجد مشروع مفتوح · No project open';
  const hist = state.doc?.history || { can_undo: false, can_redo: false };
  $('btnUndo').innerHTML = icon('undo');
  $('btnRedo').innerHTML = icon('redo');
  $('btnUndo').disabled = !hist.can_undo || !!state.job;
  $('btnRedo').disabled = !hist.can_redo || !!state.job;
  $('btnPrimary').textContent = state.view === 'export' ? 'تصدير نهائي' : 'معالجة · Process';
}

function renderNav() {
  document.querySelectorAll('.nav-item').forEach(b => {
    if (b.dataset.view === state.view) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  });
  const showInspector = (state.view === 'captions' || state.view === 'media') && !!state.doc;
  $('inspector').hidden = !showInspector;
  $('workspace').classList.toggle('single', !showInspector);
}

function navigate(view) {
  state.view = view;
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + view));
  renderNav();
  renderToolbar();
  if (view === 'captions' || view === 'media') { renderPreviewShell(); syncPreview(); renderInspector(); }
  $('main').focus();
}

function renderProjects() {
  const cap = state.capabilities;
  if (cap) {
    const fill = (id, obj, current) => {
      const el = $(id);
      if (!el.dataset.ready) {
        el.innerHTML = Object.keys(obj).map(k => `<option value="${esc(k)}">${esc(obj[k].name || k)}</option>`).join('');
        el.dataset.ready = '1';
      }
      if (current) el.value = current;
    };
    fill('newStyle', cap.styles, $('newStyle').value || 'zkr-bold-ar');
    fill('newSafe', cap.safe_zones, $('newSafe').value || 'reels');
  }
  const list = $('projectList');
  list.innerHTML = state.projects.length
    ? state.projects.map(p => `<button type="button" class="list-row" role="option" data-project="${esc(p.id)}" aria-selected="${p.id === state.activeId}">
        <span class="name">${esc(p.name)}</span><span class="meta tabular">${esc(p.status)} · ${esc(p.updated_at.slice(0, 10))}</span></button>`).join('')
    : emptyState('folder', 'لا توجد مشاريع بعد', 'املأ نموذج «مشروع جديد» على الجانب — كل شيء يعمل محلياً دون حساب أو اتصال.');
  // M7 first-run strip: only with zero projects; every action is a real control.
  const fr = $('firstRun');
  if (fr) {
    fr.innerHTML = state.projects.length ? '' : `<div class="first-run">
      <h2>ابدأ في ثلاث خطوات</h2>
      <p>أنشئ مشروعاً، استورد فيديو أو صوتاً، ثم شغّل المعالجة لإنتاج فيديو عمودي جاهز للنشر مع ترجمة عربية.</p>
      <button type="button" class="btn" data-action="firstrun-focus">املأ اسم المشروع</button>
      <button type="button" class="btn" data-view-go="media">الانتقال إلى الوسائط</button>
    </div>`;
  }
  const p = state.doc?.project;
  $('projectMeta').innerHTML = p ? `
    <h2>تفاصيل المشروع</h2>
    <div class="field"><label for="renameInput">إعادة التسمية</label>
      <div class="row"><input id="renameInput" value="${esc(p.name)}" maxlength="120"><button type="button" class="btn" data-action="rename">حفظ الاسم</button></div></div>
    <dl class="kv"><dt>المعرف</dt><dd><bdi class="tabular">${esc(p.id)}</bdi></dd>
      <dt>اللغة</dt><dd>${esc(p.language)}</dd><dt>النمط</dt><dd>${esc(p.style)}</dd>
      <dt>المنطقة الآمنة</dt><dd>${esc(p.safe_zone)}</dd></dl>` : '';
}

function renderMedia() {
  const d = state.doc;
  const info = $('mediaInfo');
  if (!d) { info.innerHTML = ''; return; }
  const s = d.source, pr = d.probe, pl = d.cut_plan;
  const v = pr?.streams?.find(x => x.codec_type === 'video');
  const a = pr?.streams?.find(x => x.codec_type === 'audio');
  info.innerHTML = [
    ['الملف', s ? `<bdi>${esc(s.name)}</bdi>` : 'لم يتم الاستيراد'],
    ['الحجم', s ? `${(s.size_bytes / 1048576).toFixed(1)} MB` : '—'],
    ['المدة', pr ? `<span class="tabular">${fmt(pr.duration_s)}</span>` : '—'],
    ['الفيديو', v ? `${esc(v.codec_name)} · ${v.width}×${v.height}` : '—'],
    ['الصوت', a ? `${esc(a.codec_name)} · ${a.sample_rate} Hz` : '—'],
    ['الصمت المكتشف', pl ? `${pl.silences.length} نافذة · محفوظ ${fmt(pl.kept_total_s)}` : '—'],
  ].map(([k, val]) => `<dt>${k}</dt><dd>${val}</dd>`).join('');

  const dur = pr?.duration_s || 0;
  $('rulerMid').textContent = dur ? fmt(dur / 2) : '—';
  $('rulerEnd').textContent = dur ? fmt(dur) : '—';
  const ranges = pl?.kept || [];
  const clipHtml = ranges.map(([s0, e0]) =>
    `<div class="clip" style="left:${(s0 / dur * 100).toFixed(2)}%;width:${((e0 - s0) / dur * 100).toFixed(2)}%" title="${fmt(s0)} – ${fmt(e0)}"></div>`).join('');
  $('videoTrack').querySelectorAll('.clip').forEach(x => x.remove());
  $('audioTrack').querySelectorAll('.clip').forEach(x => x.remove());
  if (dur) {
    $('videoTrack').insertAdjacentHTML('afterbegin', clipHtml);
    $('audioTrack').insertAdjacentHTML('afterbegin', clipHtml);
  }
  updatePlayhead();
}

function updatePlayhead() {
  const dur = state.doc?.cut_plan?.kept_total_s || state.doc?.probe?.duration_s || 0;
  const pct = dur ? Math.min(100, state.t / dur * 100) : 0;
  ['playheadA', 'playheadB'].forEach(id => { const p = $(id); if (p) p.style.left = pct.toFixed(2) + '%'; });
  const scrub = $('scrub');
  if (scrub) { scrub.max = String(Math.max(0.1, dur)); scrub.value = String(Math.min(state.t, dur)); }
  const tc = $('timecode');
  if (tc) tc.textContent = `${fmt(state.t)} / ${fmt(dur)}`;
}

function renderPreviewShell() {
  const host = $('stageHost');
  if (!state.doc) { host.innerHTML = '<p class="muted">افتح مشروعاً لعرض المعاينة.</p>'; return; }
  if (host.querySelector('.stage-frame')?.dataset.project !== state.activeId) { host.innerHTML = ''; }
  if (!host.querySelector('.stage-frame')) {
    host.innerHTML = `<div class="stage-area">
      <div class="stage-frame" id="stageFrame" data-project="${esc(state.activeId)}">
        <video id="previewVideo" playsinline preload="metadata" aria-label="معاينة الفيديو"></video>
        <img id="exactFrame" class="exact-frame" alt="إطار مصيّر بدقة" hidden>
        <div class="safe-line safe-bottom"></div><div class="safe-line safe-left"></div><div class="safe-line safe-right"></div>
        <div class="stage-caption" id="stageCaption" lang="ar" dir="rtl"></div>
      </div>
      <div class="stage-controls">
        <button type="button" class="btn icon-only" id="btnPlay" aria-label="تشغيل · Play"></button>
        <button type="button" class="btn icon-only" id="btnExact" aria-label="إطار مصيّر · Exact frame" title="Exact compositor frame"></button>
        <input type="range" class="scrub" id="scrub" min="0" max="1" step="0.033" value="0" aria-label="موضع التشغيل">
        <span class="timecode tabular" id="timecode">00:00.00</span>
      </div>
      <p class="muted">الخطوط المتقطعة تحدد المنطقة الآمنة. «إطار مصيّر» يعرض إطاراً حقيقياً من محرّك Chrome، لا تقديراً بصرياً.</p>
    </div>`;
    $('btnPlay').innerHTML = icon('play');
    $('btnExact').innerHTML = icon('frame');
    const vid = $('previewVideo');
    if (state.doc?.preview_exists) {
      vid.src = `/api/projects/${state.activeId}/media/proxy.mp4?session=${encodeURIComponent(TOKEN)}&cb=${Date.now()}`;
    }
    vid.addEventListener('timeupdate', () => { state.t = vid.currentTime; updatePlayhead(); syncPreview(false); });
    vid.addEventListener('play', () => { state.playing = true; $('btnPlay').innerHTML = icon('pause'); });
    vid.addEventListener('pause', () => { state.playing = false; $('btnPlay').innerHTML = icon('play'); });
    $('btnPlay').addEventListener('click', () => {
      if (vid.paused) vid.play().catch(e => toast(e.message, true)); else vid.pause();
    });
    $('btnExact').addEventListener('click', () => { state.exactFrame = !state.exactFrame; syncPreview(true); });
    $('scrub').addEventListener('input', e => {
      state.t = Number(e.target.value); vid.currentTime = state.t; updatePlayhead(); syncPreview(state.exactFrame);
    });
  }
  syncPreview(state.exactFrame);
}

let exactTimer = null;
function syncPreview(loadExact = false) {
  const cap = $('stageCaption');
  const frame = $('exactFrame');
  const vid = $('previewVideo');
  if (!cap || !state.doc?.captions) return;
  const doc = state.doc.captions;
  const st = state.capabilities?.styles?.[doc.style] || {};
  const z = state.capabilities?.safe_zones?.[doc.safe_zone] || {};
  const pos = doc.position || {};
  const margin = Math.max(0.10, (z.side_x || 0.08) + 0.02, Number(pos.margin_x || st.margin_x || 0.10));
  const bottom = Math.max(0.22, (z.bottom || 0.20) + 0.02, Number(pos.bottom || st.bottom || 0.22));
  cap.style.left = (margin * 100).toFixed(1) + '%';
  cap.style.right = (margin * 100).toFixed(1) + '%';
  cap.style.bottom = (bottom * 100).toFixed(1) + '%';
  cap.style.fontFamily = (doc.style === 'zkr-bilingual') ? "'ZKRArabic','ZKRLatin',sans-serif" : "'ZKRArabic','ZKRLatin',sans-serif";
  cap.style.fontSize = (doc.style === 'zkr-bold-ar') ? 'clamp(14px, 5cqw, 21px)' : 'clamp(13px, 4.2cqw, 18px)';
  const card = doc.cards.find(c => state.t >= c.s && state.t < c.e);
  cap.textContent = card ? card.text : '';
  cap.dir = card?.rtl ? 'rtl' : 'ltr';
  frame.hidden = !state.exactFrame;
  vid.hidden = !!state.exactFrame;
  if (state.exactFrame && loadExact) {
    clearTimeout(exactTimer);
    exactTimer = setTimeout(async () => {
      try {
        const r = await api(`/api/projects/${state.activeId}/preview-frame?t=${state.t.toFixed(3)}&width=360&height=640`,
                            { method: 'POST' });
        const blob = await r.blob();
        frame.src = URL.createObjectURL(blob);
      } catch (err) { toast(err.message, true); }
    }, 120);
  }
  updatePlayhead();
}

function renderInspector() {
  const box = $('inspectorContent');
  if (!state.doc) { box.innerHTML = ''; return; }
  const doc = state.doc.captions || { cards: [], style: 'zkr-bold-ar', safe_zone: 'reels' };
  const cap = state.capabilities;
  const sel = doc.cards.find(c => c.id === state.selectedCard) || doc.cards[0];
  if (sel) state.selectedCard = sel.id;
  const styles = Object.entries(cap?.styles || {}).map(([k, v]) => `<option value="${k}" ${doc.style === k ? 'selected' : ''}>${esc(v.name)}</option>`).join('');
  const zones = Object.entries(cap?.safe_zones || {}).map(([k, v]) => `<option value="${k}" ${doc.safe_zone === k ? 'selected' : ''}>${esc(v.label)}</option>`).join('');
  box.innerHTML = `
    <h2>محرر الترجمة</h2>
    <div class="row" style="margin-block-end:12px">
      <button type="button" class="btn" data-action="cap-add">${icon('plus')} إضافة</button>
      <button type="button" class="btn" data-action="cap-split" ${sel ? '' : 'disabled'}>تقسيم</button>
      <button type="button" class="btn" data-action="cap-merge" ${sel ? '' : 'disabled'}>دمج</button>
      <button type="button" class="btn danger" data-action="cap-delete" ${sel ? '' : 'disabled'}>حذف</button>
    </div>
    <div class="cap-list" id="capList">
      ${doc.cards.length ? doc.cards.map(c => `<button type="button" class="cap-item" data-card="${esc(c.id)}" aria-selected="${c.id === sel?.id}">
        <span class="cap-time tabular">${fmt(c.s)}</span><span class="cap-text">${esc(c.text)}</span></button>`).join('')
        : '<p class="muted">لا توجد بطاقات ترجمة. شغّل النسخ الصوتي ثم توليد الترجمة، أو أضف بطاقة يدوياً.</p>'}
    </div>
    <div class="sep"></div>
    <div class="cap-editor">
      <h3>تعديل البطاقة ${sel ? `<span class="tabular muted">${esc(sel.id)}</span>` : ''}</h3>
      ${sel ? `
        <div class="field"><label for="capText" dir="auto">النص · Text</label>
          <textarea id="capText" dir="auto" spellcheck="false">${esc(sel.text)}</textarea></div>
        <div class="row">
          <div class="field"><label for="capStart">البداية (ث)</label><input id="capStart" class="tabular" type="number" step="0.01" min="0" value="${sel.s}"></div>
          <div class="field"><label for="capEnd">النهاية (ث)</label><input id="capEnd" class="tabular" type="number" step="0.01" min="0" value="${sel.e}"></div>
          <button type="button" class="btn" data-action="cap-save">حفظ</button>
        </div>
        ${state.doc.transcript?.word_timestamps ? `<p class="muted">توقيت الكلمات متاح من النسخ الصوتي المحلي (${state.doc.transcript.words} كلمة).</p>` : ''}
      ` : ''}
    </div>
    <div class="sep"></div>
    <h3>النمط والمنطقة الآمنة</h3>
    <div class="field"><label for="styleSelect">النمط · licensed styles</label><select id="styleSelect">${styles}</select></div>
    <div class="field"><label for="safeSelect">المنطقة الآمنة</label><select id="safeSelect">${zones}</select></div>
    <div class="row">
      <div class="field"><label for="posMargin">الهامش الأفقي ${Math.round((doc.position?.margin_x || 0.10) * 100)}%</label>
        <input id="posMargin" type="range" min="0.10" max="0.24" step="0.01" value="${doc.position?.margin_x || 0.10}"></div>
      <div class="field"><label for="posBottom">الارتفاع من الأسفل ${Math.round((doc.position?.bottom || 0.22) * 100)}%</label>
        <input id="posBottom" type="range" min="0.22" max="0.45" step="0.01" value="${doc.position?.bottom || 0.22}"></div>
    </div>
    <div class="row"><button type="button" class="btn" data-action="style-save">تطبيق النمط</button>
      <button type="button" class="btn" data-action="preview-render">معاينة الإطارات</button></div>
  `;
  if (sel) {
    $('capText').addEventListener('input', e => { $('stageCaption').textContent = e.target.value; });
  }
}

function renderPipeline() {
  const jobs = state.doc?.jobs || [];
  $('jobPanel').innerHTML = jobs.length ? jobs.map(j => `
    <div class="job-row"><div class="job-name"><strong>${esc(j.operation)}</strong>
      <div class="job-stage tabular">${esc(j.stage)} · ${j.percent}%</div>
      <div class="progress"><span style="width:${j.percent}%"></span></div>
      ${j.error ? `<p class="warm" role="alert">${esc(j.error)}</p>` : ''}</div>
      <span class="muted tabular">${j.status}</span></div>`).join('')
    : '<p class="muted">لم تُشغّل أي مهمة بعد.</p>';
}

function renderExport() {
  const d = state.doc;
  if (!d) { $('exportPanel').innerHTML = ''; return; }
  const qa = d.qa;
  const files = d.exports;
  $('exportPanel').innerHTML = `
    <h2>ملفات الإخراج · 1080×1920</h2>
    <dl class="kv">
      <dt>MP4 H.264 / AAC</dt><dd>${files['final.mp4'] ? `<a href="/api/projects/${state.activeId}/exports/final.mp4?session=${encodeURIComponent(TOKEN)}" download>تنزيل final.mp4</a>` : 'لم يُنشأ'}</dd>
      <dt>SRT</dt><dd>${files['subtitles.srt'] ? `<a href="/api/projects/${state.activeId}/exports/subtitles.srt?session=${encodeURIComponent(TOKEN)}" download>تنزيل subtitles.srt</a>` : 'لم يُنشأ'}</dd>
      <dt>TXT</dt><dd>${files['transcript.txt'] ? `<a href="/api/projects/${state.activeId}/exports/transcript.txt?session=${encodeURIComponent(TOKEN)}" download>تنزيل transcript.txt</a>` : 'لم يُنشأ'}</dd>
      <dt>فحص الجودة</dt><dd>${qa ? (qa.ok ? '<span class="teal">ناجح · Passed</span>' : '<span class="warm">يحتاج مراجعة</span>') : 'لم يُشغّل'}</dd>
    </dl>
    ${qa ? `<div class="sep"></div><h2>قائمة التحقق</h2><ul class="qa-list">
      ${Object.entries(qa.assertions).map(([k, v]) => `<li class="${v ? 'pass' : ''}"><span>${esc(k)}</span><span class="muted" style="margin-inline-start:auto">${v ? 'pass' : 'fail'}</span></li>`).join('')}
    </ul><p class="muted tabular">${fmt(qa.duration_s)} · ${qa.loudness.integrated_lufs} LUFS · ${qa.loudness.true_peak_dbfs} dBTP</p>` : ''}
  `;
}

function renderSettings() {
  const cap = state.capabilities;
  const p = state.doc?.project;
  $('settingsPanel').innerHTML = `
    <h2>مساحة العمل</h2>
    <p class="tabular"><bdi>${esc(cap?.workspace || '')}</bdi></p>
    <p>العمل محلي بالكامل؛ لا تُرسل الوسائط أو المشاريع إلى أي خدمة خارجية.</p>
    <div class="sep"></div>
    <h2>إعدادات المشروع</h2>
    <div class="field"><label for="promptInput">كلمات توجيهية للنسخ الصوتي · initial_prompt (اختياري)</label>
      <textarea id="promptInput" placeholder="أسماء أو مصطلحات خاصة">${esc(p?.initial_prompt || '')}</textarea></div>
    <button type="button" class="btn" data-action="save-prompt">حفظ</button>
    <div class="sep"></div>
    <h2>اتجاه الواجهة</h2>
    <div class="field"><label for="dirSelect">Direction</label>
      <select id="dirSelect"><option value="auto" ${state.direction === 'auto' ? 'selected' : ''}>تلقائي · Auto</option>
      <option value="rtl" ${state.direction === 'rtl' ? 'selected' : ''}>RTL</option>
      <option value="ltr" ${state.direction === 'ltr' ? 'selected' : ''}>LTR</option></select></div>
    <div class="sep"></div>
    <h2>التراخيص والخطوط</h2>
    <p>IBM Plex Sans Arabic و Inter مرخّصان بموجب OFL-1.1 من google/fonts. لا تُستخدم أي أصول محظورة.</p>
    <p class="muted">الاعتماديات المسجلة: ${esc('m1/licences/registry.json')}</p>`;
}

function renderStyle() {
  const info = state.stylesInfo;
  if (!info || !state.doc) return;
  const list = $('presetList');
  if (list && !list.dataset.built) {
    list.innerHTML = info.styles.map(s => `<button type="button" class="list-row" data-style-id="${esc(s.id)}" aria-selected="false">
      <span class="name">${esc(s.name)}</span><span class="muted">${esc(s.font_ar.replace('.ttf', ''))}</span></button>`).join('');
    list.dataset.built = '1';
  }
  const active = state.doc.project.style;
  list?.querySelectorAll('[data-style-id]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.styleId === active)));
  const custom = state.presets.filter(p => !p.builtin);
  if (custom.length && list) {
    list.insertAdjacentHTML('beforeend', custom.map(p => `<button type="button" class="list-row" data-style-id="${esc(p.id)}" aria-selected="${p.id === active}">
      <span class="name">${esc(p.name)}</span><span class="meta">custom</span></button>`).join(''));
  }
  const base = $('stBase');
  if (base && !base.dataset.ready) {
    base.innerHTML = info.styles.map(s => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('');
    base.dataset.ready = '1';
  }
  const safe = $('stSafe');
  if (safe && !safe.dataset.ready) {
    safe.innerHTML = Object.entries(state.capabilities?.safe_zones || {}).map(([k, v]) =>
      `<option value="${k}">${esc(v.label)}</option>`).join('');
    safe.dataset.ready = '1';
  }
  safe && (safe.value = state.doc.project.safe_zone);
  const cur = info.styles.find(s => s.id === active) || info.styles[0];
  if (cur && $('stScale') && !$('stScale').dataset.touched) {
    $('stScale').value = String(cur.font_scale); $('stLine').value = String(cur.line_height);
    $('stAccent').value = cur.accent; $('stBg').value = cur.bg; $('stInk').value = cur.ink;
    $('stAlign').value = cur.align;
  }
  ['stScale', 'stLine', 'stAccent', 'stBg', 'stInk', 'stAlign'].forEach(id => {
    const el = $(id); if (el) el.dataset.touched = el.dataset.touched || '';
  });
  updateStylePreview();
}

function updateStylePreview() {
  const cap = $('stylePreviewCaption');
  if (!cap || !$('stScale')) return;
  cap.style.fontSize = Math.round(Number($('stScale').value) * 360) + 'px';
  cap.style.lineHeight = $('stLine').value;
  cap.style.color = $('stInk').value;
  cap.style.background = $('stBg').value;
  cap.style.textAlign = $('stAlign').value;
  cap.style.borderInlineStart = '3px solid ' + $('stAccent').value;
  $('stScaleVal').textContent = Math.round(Number($('stScale').value) * 1000) / 10 + '%';
  $('stLineVal').textContent = $('stLine').value;
}

function renderReframe() {
  const rf = state.reframe;
  const box = $('reframeStatus');
  if (!box || !state.doc) return;
  if (!rf.enabled) {
    box.innerHTML = '<p class="muted">التأطير الذكي متوقف · حالياً تأطير مركزي حتمي.</p>';
  } else {
    const w = rf.warnings || [];
    box.innerHTML = `<dl class="kv">
      <dt>الطريقة</dt><dd>${esc(rf.method)}</dd>
      <dt>العينات</dt><dd class="tabular">${rf.detected_samples || 0}/${rf.sample_count || 0} وجه · ثقة ${rf.confidence_mean || 0}</dd>
      <dt>التحذيرات</dt><dd>${w.length ? esc(w.slice(0, 3).map(x => x.code).join(', ')) : 'لا يوجد'}</dd>
    </dl>`;
  }
  const subj = $('rfSubject');
  if (subj) {
    const count = Math.max(1, Math.min(4, Math.ceil((rf.sample_count || 1) / 10)));
    subj.innerHTML = '<option value="">تلقائي · الأكبر</option>' +
      Array.from({ length: count }, (_, i) => `<option value="${i}">الشخص ${i + 1}</option>`).join('');
  }
  const track = $('cropTrack');
  const keys = rf.keyframes || [];
  if (track) {
    const span = Math.max(1, rf.source?.width || 1);
    track.innerHTML = keys.map(k => `<div class="crop-seg ${k.manual ? 'manual' : ''}"
      style="left:${(k.x / span * 100).toFixed(2)}%;width:${(k.w / span * 100).toFixed(2)}%"
      title="${esc(k.t)}s"></div>`).join('');
  }
  const ki = $('rfKeyIndex');
  if (ki) {
    ki.innerHTML = keys.map((k, i) => `<option value="${i}">${esc(k.t)}s${k.manual ? ' · يدوي' : ''}</option>`).join('');
    const cur = keys[Number(ki.value) || 0];
    if (cur) { $('rfX').value = String(Math.round(cur.x)); $('rfY').value = String(Math.round(cur.y)); }
  }
}

function renderMotion() {
  const sel = $('moPreset');
  if (!sel || !state.motion) return;
  if (!sel.dataset.ready) {
    sel.innerHTML = Object.keys(state.stylesInfo?.motion_presets || {}).map(k =>
      `<option value="${k}">${k}</option>`).join('');
    sel.dataset.ready = '1';
  }
  sel.value = state.motion.preset;
  $('moEnter').value = String(state.motion.entrance_ms);
  $('moExit').value = String(state.motion.exit_ms);
  $('moReduced').checked = !!state.motion.reduced_motion;
}

function renderAudio() {
  const info = state.denoiseInfo;
  if (!info) return;
  const sel = $('dnPreset');
  if (sel && !sel.dataset.ready) {
    sel.innerHTML = Object.entries(info.presets).map(([k, v]) => `<option value="${k}">${esc(v.label)}</option>`).join('');
    sel.dataset.ready = '1';
  }
  const eng = $('dnEngine');
  if (eng) {
    const df = eng.querySelector('option[value="deepfilter"]');
    if (df) { df.disabled = !info.deepfilter_available; df.textContent = info.deepfilter_available ? 'DeepFilterNet3' : 'DeepFilterNet3 (غير مثبّت)'; }
    if (!info.deepfilter_available && eng.value === 'deepfilter') eng.value = 'ffmpeg';
  }
  const box = $('denoiseReport');
  if (!box || !state.activeId) return;
  const r = state.denoiseReport;
  if (!r || !r.engine) { box.innerHTML = emptyState('wave', 'لم يُطبّق تنظيف بعد', 'اختر القوة والمحرّك ثم اضغط «تنظيف نسخة من الصوت». يُحفظ الأصل دائماً ولا تُعدّل ملفاتك.'); return; }
  const tok = encodeURIComponent(TOKEN);
  box.innerHTML = `<dl class="kv">
    <dt>المحرّك / القوة</dt><dd>${esc(r.engine)} · ${esc(r.preset)}</dd>
    <dt>قبل → بعد (LUFS)</dt><dd class="tabular">${r.before.loudness.integrated_lufs} → ${r.after.loudness.integrated_lufs} (تعويض ${r.makeup_db} dB)</dd>
    <dt>الذروة الحقيقية</dt><dd class="tabular">${r.after.loudness.true_peak_dbfs} dBTP · تقييد: ${r.after.clipping ? 'نعم' : 'لا'}</dd>
    <dt>الزمن / RTF</dt><dd class="tabular">${r.elapsed_s}s · ${r.rtf}</dd></dl>
    <div class="sep"></div><div class="denoise-compare">
      <div><h3>الأصل · Original</h3><audio controls preload="none" src="/api/projects/${state.activeId}/audio/original.wav?session=${tok}"></audio></div>
      <div><h3>المعالَج · Processed</h3><audio controls preload="none" src="/api/projects/${state.activeId}/audio/denoised.wav?session=${tok}"></audio>
        <p><a href="/api/projects/${state.activeId}/audio/denoised.wav?session=${tok}" download>تنزيل denoised.wav</a></p></div>
    </div>`;
}

function renderTts() {
  const info = state.ttsInfo;
  const sel = $('ttsVoice');
  if (sel && info) {
    const lang = $('ttsLang').value;
    const prov = (info.providers || []).find(p => p.available && p.languages.includes(lang));
    const voices = prov ? prov.voices : [];
    sel.innerHTML = (voices.length ? voices : ['default']).map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
  }
  const box = $('ttsPanel');
  if (!box || !state.activeId) return;
  const tok = encodeURIComponent(TOKEN);
  const segs = state.ttsSegments || [];
  if (!segs.length) { box.innerHTML = emptyState('mic', 'لا توجد مقاطع مولّدة بعد', 'اكتب نصاً واضغط «توليد الصوت محلياً». تُولّد المقاطع على جهازك وتُوسم كصوت مُنشأ بالذكاء الاصطناعي.'); return; }
  const last = segs[segs.length - 1];
  box.innerHTML = `<h2>المقاطع المولّدة (AI-generated)</h2>
    <audio controls preload="none" src="/api/projects/${state.activeId}/audio/tts/${esc(last.id)}.wav?session=${tok}"></audio>
    <div class="list-rows">${segs.map(s => `<div class="list-row" role="option" aria-selected="false">
      <span class="name">${esc(s.text.slice(0, 60))}</span>
      <span class="meta tabular">${esc(s.provider)} · ${s.duration_s}s · @${s.start_s ?? '—'}s</span></div>`).join('')}</div>`;
}

function renderProfiles() {
  const box = $('profilesPanel');
  if (!box) return;
  const list = state.voiceProfiles || [];
  if (!list.length) { box.innerHTML = emptyState('profile', 'لا توجد ملفات موافقة محلية', 'أنشئ ملف موافقة أعلاه فقط إذا كان الصوت صوتك أو لديك إذن صريح. تُحفظ الملفات محلياً ويمكن حذفها متى شئت.'); return; }
  box.innerHTML = `<div class="list-rows">${list.map(p => `<div class="list-row" role="option" aria-selected="false">
    <span class="name">${esc(p.name)}</span>
    <span class="meta tabular">${esc(p.created_at.slice(0, 10))} · موافقة: ${p.consent_confirmed ? 'نعم' : 'لا'}</span>
    <button type="button" class="btn danger" data-action="profile-delete" data-id="${esc(p.id)}" aria-label="حذف ${esc(p.name)}">حذف</button>
  </div>`).join('')}</div><p class="muted">الملفات محفوظة محلياً في مساحة العمل ولا تُشارك عبر MCP إلا كبيانات وصفية.</p>`;
}

function syncJobButtons() {
  const busy = !!state.job && (state.job.status === 'queued' || state.job.status === 'running');
  document.querySelectorAll('[data-job]').forEach(b => { b.disabled = busy || !state.activeId; });
  $('btnPrimary').disabled = busy || !state.activeId;
  if (state.job) status(`${state.job.operation}: ${state.job.stage} ${state.job.percent}%`, busy ? 'busy' : (state.job.status === 'failed' ? 'error' : ''));
}

async function startJob(operation, params = {}) {
  if (!state.activeId) return;
  if (operation === 'denoise') {
    params = { preset: $('dnPreset').value, engine: $('dnEngine').value, makeup: $('dnMakeup').checked };
  } else if (operation === 'tts') {
    params = { text: $('ttsText').value, language: $('ttsLang').value,
               voice: $('ttsVoice').value === 'default' ? null : $('ttsVoice').value,
               speed: Number($('ttsSpeed').value) };
  }
  try {
    const j = await api(`/api/projects/${state.activeId}/jobs/${operation}`, { method: 'POST', body: { params } });
    state.job = j;
    syncJobButtons();
    clearInterval(state.pollTimer);
    state.pollTimer = setInterval(async () => {
      try {
        const cur = await api(`/api/jobs/${j.id}`);
        state.job = cur;
        renderPipeline();
        syncJobButtons();
        if (cur.status === 'done' || cur.status === 'failed') {
          clearInterval(state.pollTimer);
          await refresh();
          status(cur.status === 'done' ? 'اكتملت المهمة · Done' : 'فشلت المهمة · Failed', cur.status === 'failed' ? 'error' : '');
          if (cur.error) toast(cur.error, true);
          if (state.view === 'captions') syncPreview(true);
        }
      } catch (err) { clearInterval(state.pollTimer); toast(err.message, true); }
    }, 500);
  } catch (err) { toast(err.message, true); status('خطأ · Error', 'error'); }
}

async function callCaption(method, path, body) {
  try {
    await api(`/api/projects/${state.activeId}/captions${path}`, { method, ...(body ? { body } : {}) });
    await refresh();
    syncPreview(true);
  } catch (err) { toast(err.message, true); }
}

// Event wiring
document.querySelector('.rail').addEventListener('click', e => {
  const b = e.target.closest('[data-view]');
  if (b) navigate(b.dataset.view);
});

$('newProjectForm').addEventListener('submit', async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  try {
    const r = await api('/api/projects', { method: 'POST', body: Object.fromEntries(fd) });
    state.activeId = r.project.id;
    state.selectedCard = null;
    await refresh();
    navigate('media');
    toast('تم إنشاء المشروع · Project created');
  } catch (err) { toast(err.message, true); }
});

$('projectList').addEventListener('click', async e => {
  const row = e.target.closest('[data-project]');
  if (!row) return;
  state.activeId = row.dataset.project;
  state.selectedCard = null;
  await refresh();
});

$('mediaFile').addEventListener('change', async e => {
  const f = e.target.files?.[0];
  if (!f || !state.activeId) return;
  const fd = new FormData(); fd.append('file', f);
  try {
    await api(`/api/projects/${state.activeId}/import`, { method: 'POST', body: fd });
    await refresh();
    toast('تم استيراد الوسائط · Media imported');
  } catch (err) { toast(err.message, true); }
  e.target.value = '';
});

document.addEventListener('click', async e => {
  // M7 first-run strip actions (valid before any project exists)
  if (e.target.closest('[data-action="firstrun-focus"]')) { $('newName').focus(); return; }
  const viewGo = e.target.closest('[data-view-go]');
  if (viewGo) { navigate(viewGo.dataset.viewGo); return; }
  const jobBtn = e.target.closest('[data-job]');
  if (jobBtn) { startJob(jobBtn.dataset.job); return; }
  const styleBtn = e.target.closest('[data-style-id]');
  if (styleBtn) {
    const sid = styleBtn.dataset.styleId;
    $('stBase').value = sid;
    const s = (state.stylesInfo?.styles || []).find(x => x.id === sid) || state.presets.find(x => x.id === sid);
    if (s) {
      const cfg = { ...s, ...(s.overrides || {}) };
      $('stScale').value = String(cfg.font_scale || 0.046); $('stLine').value = String(cfg.line_height || 1.4);
      $('stAccent').value = cfg.accent || '#38BDF8'; $('stBg').value = cfg.bg || '#101622';
      $('stInk').value = cfg.ink || '#F8FAFC'; $('stAlign').value = cfg.align || 'center';
      updateStylePreview();
    }
    return;
  }
  const row = e.target.closest('[data-card]');
  if (row) {
    state.selectedCard = row.dataset.card;
    const c = state.doc?.captions?.cards.find(x => x.id === state.selectedCard);
    if (c) { state.t = c.s; const v = $('previewVideo'); if (v) v.currentTime = c.s; syncPreview(state.exactFrame); }
    renderInspector();
    return;
  }
  const act = e.target.closest('[data-action]')?.dataset.action;
  if (!act || !state.activeId) return;
  const sel = state.doc?.captions?.cards.find(c => c.id === state.selectedCard);
  if (act === 'rename') {
    const name = $('renameInput').value.trim();
    if (name) { await api(`/api/projects/${state.activeId}`, { method: 'PATCH', body: { name } }); await refresh(); }
  } else if (act === 'cap-add') {
    const dur = state.doc.cut_plan?.kept_total_s || 4;
    await callCaption('POST', '', { s: Number(state.t.toFixed(3)), e: Number(Math.min(dur, state.t + 2).toFixed(3)), text: 'نص جديد' });
  } else if (act === 'cap-save' && sel) {
    await callCaption('PATCH', '/' + sel.id, { text: $('capText').value, s: Number($('capStart').value), e: Number($('capEnd').value) });
  } else if (act === 'cap-split' && sel) {
    await callCaption('POST', '/' + sel.id + '/split');
  } else if (act === 'cap-merge' && sel) {
    await callCaption('POST', '/' + sel.id + '/merge');
  } else if (act === 'cap-delete' && sel) {
    await callCaption('DELETE', '/' + sel.id);
  } else if (act === 'style-save') {
    await api(`/api/projects/${state.activeId}/style`, { method: 'PATCH', body: {
      style: $('styleSelect').value, safe_zone: $('safeSelect').value,
      position: { margin_x: Number($('posMargin').value), bottom: Number($('posBottom').value) } } });
    await refresh(); syncPreview(true);
  } else if (act === 'preview-render') {
    startJob('preview');
  } else if (act === 'save-prompt') {
    await api(`/api/projects/${state.activeId}`, { method: 'PATCH', body: { initial_prompt: $('promptInput').value } });
    await refresh(); toast('تم حفظ الإعدادات');
  } else if (act === 'style-apply') {
    await api(`/api/projects/${state.activeId}/style`, { method: 'PATCH', body: {
      style: $('stBase').value, safe_zone: $('stSafe').value,
      position: { margin_x: 0.12, bottom: 0.24 } } });
    await refresh(); toast('تم تطبيق النمط');
  } else if (act === 'preset-save') {
    await api(`/api/projects/${state.activeId}/presets`, { method: 'POST', body: {
      name: $('stBase').selectedOptions[0]?.textContent + ' مخصص',
      base_style: $('stBase').value,
      overrides: { accent: $('stAccent').value, bg: $('stBg').value, ink: $('stInk').value,
                   font_scale: Number($('stScale').value), line_height: Number($('stLine').value),
                   align: $('stAlign').value } } });
    await refresh(); toast('تم حفظ النمط المخصص');
  } else if (act === 'preset-duplicate') {
    const custom = state.presets.find(p => !p.builtin);
    if (custom) {
      await api(`/api/projects/${state.activeId}/presets/${custom.id}/duplicate`,
                { method: 'POST', body: { name: custom.name + ' نسخة' } });
      await refresh();
    }
  } else if (act === 'preset-reset') {
    await api(`/api/projects/${state.activeId}/presets/reset`, { method: 'POST', body: {} });
    await refresh();
  } else if (act === 'reframe-plan' || act === 'reframe-center') {
    const enabled = act === 'reframe-plan';
    startJob('reframe-plan', { enabled, framing_bias: Number($('rfBias').value),
                               smoothing: Number($('rfSmooth').value),
                               subject_index: $('rfSubject').value === '' ? null : Number($('rfSubject').value) });
  } else if (act === 'reframe-override') {
    const idx = Number($('rfKeyIndex').value || 0);
    const k = state.reframe.keyframes?.[idx];
    if (k) {
      await api(`/api/projects/${state.activeId}/reframe/override`, { method: 'POST', body: {
        t: k.t, x: Number($('rfX').value), y: Number($('rfY').value) } });
      await refresh(); toast('تم تطبيق التجاوز اليدوي');
    }
  } else if (act === 'motion-save') {
    await api(`/api/projects/${state.activeId}/motion`, { method: 'PATCH', body: {
      preset: $('moPreset').value, reduced_motion: $('moReduced').checked,
      entrance_ms: Number($('moEnter').value), exit_ms: Number($('moExit').value) } });
    await refresh(); toast('تم تطبيق الحركة');
  } else if (act === 'tts-insert') {
    const segs = state.ttsSegments || [];
    if (segs.length) {
      await api(`/api/projects/${state.activeId}/tts/insert`, { method: 'POST', body: {
        segment_id: segs[segs.length - 1].id, start_s: Number($('ttsStart').value || 0) } });
      await refresh(); toast('تم إدراج الصوت المولّد في الخط الزمني');
    }
  } else if (act === 'profile-create') {
    await api('/api/voice-profiles', { method: 'POST', body: {
      name: $('vpName').value, purpose: $('vpPurpose').value,
      consent_statement: $('vpStatement').value, consent_confirmed: $('vpConsent').checked } });
    await refresh(); toast('تم إنشاء ملف الموافقة محلياً');
  } else if (act === 'profile-delete') {
    const id = e.target.closest('[data-id]')?.dataset.id;
    if (id) { await api(`/api/voice-profiles/${id}`, { method: 'DELETE' }); await refresh(); toast('تم حذف الملف'); }
  }
});

document.addEventListener('change', e => {
  if (e.target.id === 'ttsLang') renderTts();
  if (e.target.id === 'ttsSpeed') $('ttsSpeedVal').textContent = Number(e.target.value).toFixed(2);
});

$('btnUndo').addEventListener('click', async () => {
  await callCaption('POST', '/undo');
});
$('btnRedo').addEventListener('click', async () => {
  await callCaption('POST', '/redo');
});
$('btnPrimary').addEventListener('click', () => startJob(state.view === 'export' ? 'pipe' : 'pipe'));

// --- M7 rail keyboard: ↑/↓ roving focus across the 12 workspaces ---
document.querySelector('.rail').addEventListener('keydown', e => {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  const items = [...document.querySelectorAll('.nav-item')];
  const i = items.indexOf(document.activeElement);
  if (i < 0) return;
  e.preventDefault();
  const next = items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length];
  next.focus();
});

// --- M7 command palette (DESIGN.md §7): Ctrl/Cmd+K, type-to-filter, ↑/↓ + Enter ---
const paletteState = { items: [], selected: 0 };
function paletteEntries() {
  return [...document.querySelectorAll('.nav-item')].map(b => {
    let group = '', el = b.previousElementSibling;
    while (el && !el.classList.contains('rail-group')) el = el.previousElementSibling;
    if (el) group = el.textContent.trim();
    return { view: b.dataset.view, label: b.querySelector('.label')?.textContent.trim() || b.dataset.view, group };
  });
}
function renderPalette(filter = '') {
  const q = filter.trim().toLowerCase();
  paletteState.items = paletteEntries().filter(x => !q || x.label.toLowerCase().includes(q) || x.view.includes(q));
  paletteState.selected = Math.min(paletteState.selected, Math.max(0, paletteState.items.length - 1));
  $('paletteList').innerHTML = paletteState.items.length
    ? paletteState.items.map((x, i) => `<button type="button" class="palette-item" role="option" data-palette-view="${esc(x.view)}" aria-selected="${i === paletteState.selected}">${esc(x.label)}<span class="meta">${esc(x.group)}</span></button>`).join('')
    : '<p class="palette-empty">لا توجد أقسام مطابقة · No matching sections</p>';
}
function openPalette() {
  const d = $('paletteDialog');
  paletteState.selected = 0;
  $('paletteInput').value = '';
  renderPalette('');
  if (!d.open) d.showModal();
  $('paletteInput').focus();
}
$('btnPalette').addEventListener('click', openPalette);
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); }
});
$('paletteInput').addEventListener('input', e => { paletteState.selected = 0; renderPalette(e.target.value); });
$('paletteInput').addEventListener('keydown', e => {
  const n = paletteState.items.length;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    paletteState.selected = n ? (paletteState.selected + (e.key === 'ArrowDown' ? 1 : -1) + n) % n : 0;
    renderPalette($('paletteInput').value);
  } else if (e.key === 'Enter') {
    e.preventDefault();
    const pick = paletteState.items[paletteState.selected];
    if (pick) { $('paletteDialog').close(); navigate(pick.view); }
  }
});
$('paletteList').addEventListener('click', e => {
  const b = e.target.closest('[data-palette-view]');
  if (b) { $('paletteDialog').close(); navigate(b.dataset.paletteView); }
});
document.addEventListener('input', e => {
  if (['stScale', 'stLine', 'stAccent', 'stBg', 'stInk', 'stAlign'].includes(e.target.id)) {
    e.target.dataset.touched = '1';
    updateStylePreview();
  }
  if (['rfBias', 'rfSmooth'].includes(e.target.id)) {
    $(e.target.id === 'rfBias' ? 'rfBiasVal' : 'rfSmoothVal').textContent = e.target.value;
  }
});

document.addEventListener('change', e => {
  if (e.target.id === 'dirSelect') {
    state.direction = e.target.value;
    sessionStorage.setItem('zkr_dir', state.direction);
    applyDirection();
  }
  if (e.target.id === 'rfKeyIndex') {
    const k = state.reframe.keyframes?.[Number(e.target.value) || 0];
    if (k) { $('rfX').value = String(Math.round(k.x)); $('rfY').value = String(Math.round(k.y)); }
  }
  const sid = e.target.closest?.('[data-style-id]')?.dataset.styleId;
  if (sid) {
    $('stBase').value = sid;
    const s = (state.stylesInfo?.styles || []).find(x => x.id === sid) || state.presets.find(x => x.id === sid);
    if (s) {
      const cfg = { ...s, ...(s.overrides || {}) };
      $('stScale').value = String(cfg.font_scale || 0.046); $('stLine').value = String(cfg.line_height || 1.4);
      $('stAccent').value = cfg.accent || '#38BDF8'; $('stBg').value = cfg.bg || '#101622';
      $('stInk').value = cfg.ink || '#F8FAFC'; $('stAlign').value = cfg.align || 'center';
      updateStylePreview();
    }
  }
});

refresh();
