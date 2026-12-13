/* Review workbench: conversation + notes + multitrack timeline over one built lesson.
   Plain files are the interface: review.json (notes + conversation) and extracted PNG frames. */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const api = (path, opts) => fetch(path, opts).then((r) => {
  if (!r.ok) throw new Error(`${r.status} ${path}`);
  return r.headers.get('content-type')?.includes('json') ? r.json() : r.text();
});

const S = {
  lessons: [], id: null, timeline: null, notes: [], conversation: [], signoff: null,
  frame: 0, playing: false, pps: 0, tool: null, range: null,
  current: null, draft: null, drag: null, raf: null, source: null,
};
const STATUS = { todo: '待办', fixed: '已修', verified: '已验', reopened: '重开' };
const KIND = { region: '圈区域', frame: '单帧', range: '时间段', text: '改文案' };

/* ── boot ─────────────────────────────────────────────────────────── */
async function init() {
  S.lessons = (await api('/api/lessons')).lessons;
  const pick = $('#lesson');
  S.lessons.forEach((lesson) => {
    const option = document.createElement('option');
    option.value = lesson.id;
    option.textContent = `${lesson.id} · ${lesson.shots} 镜 · ${fmtSec(lesson.seconds)}`;
    pick.append(option);
  });
  const wanted = new URLSearchParams(location.search).get('lesson');
  const preferred = S.lessons.find((l) => l.id === wanted)
    || S.lessons.find((l) => l.id.includes('lesson-02')) || S.lessons[0];
  if (!preferred) return;
  pick.value = preferred.id;
  pick.onchange = () => load(pick.value);
  bind();
  await load(preferred.id);
}

async function load(id) {
  S.id = id;
  const data = await api(`/api/lesson?id=${id}`);
  S.timeline = data.timeline;
  S.notes = data.notes.notes || [];
  S.conversation = data.notes.conversation || [];
  S.signoff = data.notes.signoff || null;
  S.source = null;
  S.frame = 0;
  S.range = null;
  $('#video').src = data.video;
  $('#video').load();
  $('#chips').innerHTML = `
    <span class="chip">时长 <b>${fmtSec(S.timeline.frames / S.timeline.fps)}</b></span>
    <span class="chip">镜头 <b>${S.timeline.shots.length}</b></span>
    <span class="chip">帧率 <b>${S.timeline.fps} fps</b></span>
    <span class="chip">批注 <b>${S.notes.length}</b></span>
    <span class="chip" id="signChip">签收 <b>${S.signoff ? '已签 · ' + S.signoff.at.slice(5, 16).replace('T', ' ') : '未签'}</b></span>`;
  renderAll();
  sync();
  loadSource();
}

function renderAll() {
  renderNotes();
  renderThread();
  renderAssets();
  renderCuebar();
  layoutTimeline();
  updateTransport();
}

/* ── formatting ────────────────────────────────────────────────────── */
function fmtSec(sec) {
  const m = Math.floor(sec / 60), s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}
function tc(frame) {
  const sec = frame / S.timeline.fps;
  const m = Math.floor(sec / 60), s = Math.floor(sec % 60), cs = Math.floor((sec * 100) % 100);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.${String(cs).padStart(2, '0')}`;
}
const frameOf = (sec) => Math.round(sec * S.timeline.fps);
const secondsOf = (frame) => frame / S.timeline.fps;

function shotAt(frame) {
  return S.timeline.shots.find((shot) => frame >= shot.startFrame && frame < shot.startFrame + shot.frames)
    || S.timeline.shots[S.timeline.shots.length - 1];
}
function chapterColors() {
  const chapters = [...new Set(S.timeline.shots.map((shot) => shot.course_board?.chapter || ''))];
  const palette = ['#dfe8da', '#e6e2ef', '#e9e6da', '#dae6ea', '#efe0dc', '#e2e9ef', '#e8efe2'];
  const map = {};
  chapters.forEach((chapter, index) => { map[chapter] = palette[index % palette.length]; });
  return map;
}

/* ── transport ─────────────────────────────────────────────────────── */
function seek(frame, pause = true) {
  S.frame = Math.max(0, Math.min(Math.round(frame), S.timeline.frames - 1));
  const video = $('#video');
  video.currentTime = secondsOf(S.frame);
  if (pause && S.playing) stop();
  updateTransport();
}
function updateTransport() {
  if (!S.timeline) return;
  $('#timecode').textContent = tc(S.frame);
  $('#tcFrame').textContent = `frame ${S.frame}`;
  const shot = shotAt(S.frame);
  $('#hud').textContent = `${shot.id} · ${shot.course_board?.chapter || ''} · ${shot.headline}`;
  $$('.block').forEach((block) => block.classList.toggle('cur', block.dataset.shot === shot.id));
  positionPlayhead();
  trackSegments();
  if (shot.id !== S.current?.shot && !S.draft) renderCuebar();
  S.current = { ...S.current, shot: shot.id };
}
function positionPlayhead() {
  if (!S.timeline) return;
  const lane = $('#lane0');
  if (!lane) return;
  const left = lane.offsetLeft + secondsOf(S.frame) * S.pps;
  $('#playhead').style.left = `${left}px`;
  $('#playheadTime').textContent = tc(S.frame);
  const scroller = $('#timeline');
  if (S.playing && (left < scroller.scrollLeft + 80 || left > scroller.scrollLeft + scroller.clientWidth - 120)) {
    scroller.scrollLeft = left - scroller.clientWidth / 2;
  }
}
async function play() {
  await $('#video').play();
  S.playing = true;
  $('#play').textContent = '❚❚';
  const loop = () => {
    if (!S.playing) return;
    S.frame = Math.min(S.timeline.frames - 1, Math.round($('#video').currentTime * S.timeline.fps));
    updateTransport();
    if (S.frame >= S.timeline.frames - 1) return stop();
    S.raf = requestAnimationFrame(loop);
  };
  loop();
}
function stop() {
  S.playing = false;
  $('#video').pause();
  $('#play').textContent = '▶';
  cancelAnimationFrame(S.raf);
}

/* ── timeline ──────────────────────────────────────────────────────── */
function layoutTimeline() {
  if (!S.timeline) return;
  const scroller = $('#timeline');
  const laneWidth = Math.max(scroller.clientWidth - 78, 320);
  S.pps = S.ppsOverride || laneWidth / secondsOf(S.timeline.frames);
  const total = secondsOf(S.timeline.frames) * S.pps;
  scroller.style.overflowX = total > laneWidth ? 'auto' : 'hidden';

  const ruler = $('#ruler');
  ruler.style.width = `${total + 78}px`;
  ruler.innerHTML = '';
  const step = S.pps > 60 ? 5 : S.pps > 26 ? 15 : 30;
  for (let sec = 0; sec <= secondsOf(S.timeline.frames); sec += step) {
    const tick = document.createElement('span');
    tick.className = 'tick';
    tick.style.left = `${78 + sec * S.pps}px`;
    tick.textContent = fmtSec(sec);
    ruler.append(tick);
  }
  const marks = $('#marks');
  marks.style.width = `${total + 78}px`;
  marks.innerHTML = '';
  S.notes.forEach((note) => {
    const frame = note.frame ?? note.range?.[0];
    if (frame == null) return;
    const tick = document.createElement('span');
    tick.className = `noteTick ${note.status}`;
    tick.style.left = `${78 + secondsOf(frame) * S.pps}px`;
    tick.title = `${note.id} · ${note.comment}`;
    tick.onclick = (event) => { event.stopPropagation(); openNote(note); seek(frame); };
    marks.append(tick);
  });

  const tracks = $('#tracks');
  tracks.innerHTML = '';
  const colors = chapterColors();
  const lanes = [['画面', 'shot'], ['字幕', 'cue'], ['配音', 'voice'], ['配乐', 'music']];
  lanes.forEach(([name, kind], index) => {
    const track = document.createElement('div');
    track.className = 'track';
    track.innerHTML = `<div class="lane" id="lane${index}"><span class="label">${name}</span></div>`;
    const lane = track.firstChild;
    lane.style.width = `${total}px`;
    if (kind === 'shot') {
      S.timeline.shots.forEach((shot) => {
        const block = document.createElement('div');
        block.className = 'block shot';
        block.dataset.shot = shot.id;
        block.style.left = `${secondsOf(shot.startFrame) * S.pps}px`;
        block.style.width = `${Math.max(6, secondsOf(shot.frames) * S.pps - 1)}px`;
        block.style.background = colors[shot.course_board?.chapter || ''];
        block.textContent = shot.headline;
        block.onclick = () => seek(shot.startFrame);
        lane.append(block);
      });
    }
    if (kind === 'cue' || kind === 'voice') {
      S.timeline.shots.forEach((shot) => {
        (shot.voiceCues || []).forEach((cue, cueIndex) => {
          const block = document.createElement('div');
          block.className = `block ${kind === 'voice' ? 'voice' : 'cue'}`;
          const from = shot.startFrame + cue.from;
          block.style.left = `${secondsOf(from) * S.pps}px`;
          block.style.width = `${Math.max(4, secondsOf(cue.frames) * S.pps - 1)}px`;
          block.title = cue.speech || cue.caption;
          block.onclick = () => { seek(from); openTextEdit(shot.id, cueIndex, cue); };
          lane.append(block);
        });
      });
    }
    if (kind === 'music') {
      const block = document.createElement('div');
      block.className = 'block music';
      block.style.left = '0px';
      block.style.width = `${total}px`;
      block.textContent = S.timeline.music ? `配乐 ${S.timeline.music} · 章节处自动垫重音` : '本课没有配乐';
      lane.append(block);
      const chapters = new Set();
      S.timeline.shots.forEach((shot) => {
        const chapter = shot.course_board?.chapter;
        if (!chapter || chapters.has(chapter)) return;
        chapters.add(chapter);
        const accent = document.createElement('div');
        accent.className = 'accent';
        accent.style.left = `${secondsOf(shot.startFrame) * S.pps}px`;
        accent.title = `${chapter} 起`;
        lane.append(accent);
      });
    }
    tracks.append(track);
  });

  const playhead = $('#playhead');
  playhead.style.height = `${tracks.offsetHeight + 22}px`;
  positionPlayhead();
}

/* ── notes ─────────────────────────────────────────────────────────── */
function renderNotes() {
  const list = $('#noteList');
  const status = $('#statusFilter').value, kind = $('#kindFilter').value;
  const notes = S.notes.filter((note) => (!status || note.status === status) && (!kind || note.kind === kind));
  $('#noteCount').textContent = S.notes.length;
  list.innerHTML = '';
  if (!notes.length) {
    list.innerHTML = `<div class="empty">还没有批注。<br/>暂停在任意一帧，按 N 新建；<br/>或按 R 拖一个框，把有问题的区域圈出来。</div>`;
    return;
  }
  notes.forEach((note) => {
    const card = document.createElement('article');
    card.className = `note ${note.status} ${S.draft?.id === note.id ? 'active' : ''}`;
    const where = noteWhere(note);
    card.innerHTML = `
      <div class="noteTop">
        <span class="id">${note.id}</span>
        <span class="tag">${KIND[note.kind] || note.kind}</span>
        <span class="tag">${note.priority}</span>
        <span class="tag status">${STATUS[note.status]}</span>
      </div>
      <div class="noteBody">${escapeHtml(note.comment || '')}</div>
      ${note.textEdit ? `<div class="noteBody" style="color:var(--muted);font-size:12px">建议：${escapeHtml(note.textEdit.suggested || '')}</div>` : ''}
      <div class="noteWhere">${where} · ${note.category}</div>
      ${note.before ? `<div class="thumbs"><img src="${note.before}" loading="lazy" />${note.after ? `<img src="${note.after}" loading="lazy" />` : ''}</div>` : ''}`;
    card.onclick = () => openNote(note);
    list.append(card);
  });
}
function noteWhere(note) {
  if (note.kind === 'text' && note.textEdit) return `${note.textEdit.shotId} 第 ${note.textEdit.cueIndex + 1} 句`;
  if (note.kind === 'range' && note.range) return `${tc(note.range[0])} – ${tc(note.range[1])}`;
  if (note.frame != null) return `frame ${note.frame} · ${tc(note.frame)}`;
  return '—';
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
}

function mathHtml(value) {
  /* Render a formula with KaTeX when it looks like LaTeX; plain text otherwise.
     The plan quotes the lesson's own notation, so the reviewer sees the same
     symbols the video shows. */
  const text = String(value ?? '');
  // A notation that mixes prose and mathematics in one line ("η(x) = … （‖x‖ < 1）")
  // is not one formula; KaTeX would typeset the prose as symbols. Only a line
  // that is mathematics throughout is rendered.
  const prose = /[\u4e00-\u9fff]|[（）：，；]/.test(text);
  const latexish = /\\[A-Za-z]+|[=∧∀∃∫‖^_≤≥]|\^\{|_\{/.test(text);
  if (prose || !latexish || !window.katex) return escapeHtml(text);
  try {
    return window.katex.renderToString(text, { throwOnError: false, displayMode: false });
  } catch {
    return escapeHtml(text);
  }
}

function newNote(patch = {}) {
  const shot = shotAt(S.frame);
  const id = `n${Date.now().toString(36)}`;
  return {
    id, kind: 'frame', frame: S.frame, category: '画面', priority: 'P1',
    status: 'todo', comment: '', created: new Date().toISOString(),
    shotId: shot.id, chapter: shot.course_board?.chapter || '', ...patch,
  };
}
async function openNote(note) {
  S.draft = JSON.parse(JSON.stringify(note));
  fillDrawer();
  $('#drawer').classList.add('open');
  renderNotes();
}
function fillDrawer() {
  const note = S.draft;
  $('#drawerTitle').textContent = note.id ? `批注 ${note.id}` : '新建批注';
  $('#fKind').value = note.kind || 'frame';
  $('#fWhere').value = noteWhere(note);
  $('#fCategory').value = note.category || '画面';
  $('#fPriority').value = note.priority || 'P1';
  $('#fComment').value = note.comment || '';
  $('#rangeField').classList.toggle('hidden', note.kind !== 'range');
  $('#rangeBox').textContent = note.range ? `${tc(note.range[0])} – ${tc(note.range[1])}（${note.range[1] - note.range[0]} 帧）` : '未设置，用 I / O 键设置';
  $('#textField').classList.toggle('hidden', note.kind !== 'text');
  $('#fOriginal').value = note.textEdit?.original || '';
  $('#fSuggested').value = note.textEdit?.suggested || '';
  const compare = $('#compare');
  compare.classList.toggle('hidden', !note.before);
  $('#beforeImg').src = note.before || '';
  $('#afterImg').src = note.after || '';
  $$('#statusBtns button').forEach((button) => button.classList.toggle('on', button.dataset.status === note.status));
}
function closeDrawer() {
  S.draft = null;
  $('#drawer').classList.remove('open');
  renderNotes();
}
async function saveNote() {
  const note = S.draft;
  note.kind = $('#fKind').value;
  note.category = $('#fCategory').value;
  note.priority = $('#fPriority').value;
  note.comment = $('#fComment').value.trim();
  note.status = $$('#statusBtns button').find((b) => b.classList.contains('on'))?.dataset.status || note.status || 'todo';
  if (note.kind === 'text') {
    note.textEdit = { ...note.textEdit, original: $('#fOriginal').value, suggested: $('#fSuggested').value };
    note.shotId = note.textEdit.shotId;
  }
  if (!note.comment && note.kind !== 'text') return toast('先写清楚要改什么');
  const existing = S.notes.findIndex((item) => item.id === note.id);
  if (existing >= 0) S.notes[existing] = note; else S.notes.push(note);
  await persist();
  closeDrawer();
  layoutTimeline();
  toast(`已保存 ${note.id}`);
}
async function deleteNote() {
  if (!S.draft?.id) return closeDrawer();
  S.notes = S.notes.filter((note) => note.id !== S.draft.id);
  await persist();
  closeDrawer();
  layoutTimeline();
}
async function persist() {
  await api(`/api/notes?id=${S.id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ notes: S.notes, conversation: S.conversation, video: S.video, signoff: S.signoff }),
  });
}

/* ── text edits ────────────────────────────────────────────────────── */
function renderCuebar() {
  const shot = shotAt(S.frame);
  const bar = $('#cuebar');
  const cues = (shot.voiceCues || []).map((cue, index) => ({ cue, index }));
  bar.innerHTML = `<h3>${shot.id} 文案与配音 · 第 ${cues.length} 句</h3>` + cues.map(({ cue, index }) => `
    <div class="cueLine">
      <span class="idx">${index + 1}</span>
      <div class="cueText">
        <div>${escapeHtml(cue.speech || cue.caption)}</div>
        <div class="cueSub">字幕：${escapeHtml(cue.caption)}</div>
        ${cue.spoken && cue.spoken !== (cue.speech || cue.caption) ? `<div class="cueSub">TTS 读法：${escapeHtml(cue.spoken)}</div>` : ''}
      </div>
      <button data-shot="${shot.id}" data-cue="${index}">改这句</button>
    </div>`).join('');
  $$('#cuebar button').forEach((button) => button.onclick = () => openTextEdit(button.dataset.shot, +button.dataset.cue));
}
async function openTextEdit(shotId, cueIndex, cue) {
  const shot = S.timeline.shots.find((item) => item.id === shotId);
  if (!shot) return;
  const voice = cue || shot.voiceCues[cueIndex];
  seek(shot.startFrame + voice.from);
  const note = newNote({
    kind: 'text', category: '文案', frame: shot.startFrame + voice.from,
    shotId,
    textEdit: { shotId, cueIndex, field: 'speech', original: voice.speech || voice.caption, suggested: '' },
  });
  await openNote(note);
  $('#fSuggested').focus();
}

/* ── conversation ──────────────────────────────────────────────────── */
function renderThread() {
  const thread = $('#thread');
  thread.innerHTML = '';
  if (!S.conversation.length) {
    thread.innerHTML = `<div class="msg agent"><span class="who">Agent</span>我已经读过这版时间线：${S.timeline?.shots.length || 0} 个镜头、${fmtSec((S.timeline?.frames || 0) / (S.timeline?.fps || 30))}。把要改的地方圈出来，或者直接在这里说。</div>`;
    return;
  }
  S.conversation.forEach((message) => {
    const node = document.createElement('div');
    node.className = `msg ${message.role}`;
    node.innerHTML = `<span class="who">${message.role === 'user' ? '审片人' : 'Agent'} · ${message.time || ''}</span>${escapeHtml(message.text)}`;
    thread.append(node);
  });
  thread.scrollTop = thread.scrollHeight;
}
async function sendTalk(text) {
  S.conversation.push({ role: 'user', text, time: new Date().toLocaleTimeString('zh-CN', { hour12: false }) });
  renderThread();
  await persist();
}

/* ── assets ────────────────────────────────────────────────────────── */
function renderAssets() {
  const list = $('#assetList');
  list.innerHTML = '';
  S.timeline.shots.forEach((shot) => {
    const node = document.createElement('div');
    node.className = 'asset';
    node.innerHTML = `<span class="kind">镜头</span><span>${shot.id} · ${escapeHtml(shot.headline)}</span>
      <span class="tc">${tc(shot.startFrame)}</span>`;
    node.onclick = () => seek(shot.startFrame);
    list.append(node);
  });
  if (S.timeline.music) {
    const node = document.createElement('div');
    node.className = 'asset';
    node.innerHTML = `<span class="kind">配乐</span><span>${S.timeline.music}</span><span class="tc">整片循环 · 章节处垫重音</span>`;
    node.onclick = () => seek(0);
    list.append(node);
  }
}

/* ── region drawing ────────────────────────────────────────────────── */
function setTool(tool) {
  S.tool = tool;
  $('#stage').classList.toggle('drawing', Boolean(tool));
  $$('.tool').forEach((button) => button.classList.remove('on'));
  if (tool) $(tool === 'rect' ? '#toolRect' : '#toolFree').classList.add('on');
  if (tool) { stop(); toast(tool === 'rect' ? '拖动框选区域，松开即生成批注' : '按住画一圈，松开即生成批注'); }
}
function overlayPoint(event) {
  const canvas = $('#overlay');
  const rect = canvas.getBoundingClientRect();
  return { x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height };
}
function drawOverlay(draft) {
  const canvas = $('#overlay');
  const context = canvas.getContext('2d');
  const { width, height } = canvas;
  context.clearRect(0, 0, width, height);
  if (!draft) return;
  context.strokeStyle = '#c8451d';
  context.lineWidth = 3;
  context.setLineDash([7, 5]);
  context.beginPath();
  if (draft.mode === 'rect') {
    context.strokeRect(draft.x * width, draft.y * height, draft.w * width, draft.h * height);
  } else {
    draft.points.forEach((point, index) => index ? context.lineTo(point.x * width, point.y * height) : context.moveTo(point.x * width, point.y * height));
    context.stroke();
  }
}
async function finishRegion(draft) {
  drawOverlay(null);
  const canvas = $('#overlay');
  const rounded = (value) => Math.round(value * 1000) / 1000;
  const region = draft.mode === 'rect'
    ? { mode: 'rect', x: rounded(draft.x), y: rounded(draft.y), w: rounded(draft.w), h: rounded(draft.h) }
    : { mode: 'free', points: draft.points.map((point) => ({ x: rounded(point.x), y: rounded(point.y) })) };
  const note = newNote({ kind: 'region', category: '画面', region });
  note.frame = S.frame;
  note.before = await snap(note.id);
  await openNote(note);
  $('#fComment').focus();
}
async function snap(id, tag = 'before') {
  const frame = S.frame;
  const url = `/api/frame?id=${S.id}&frame=${frame}&tag=${tag}-${id}`;
  await fetch(url);
  return url;
}

/* ── agent handoff ────────────────────────────────────────────────── */
async function copyForAgent() {
  await sync(true);
  const lines = [
    `# 审片意见 · ${S.id}`,
    `时长 ${fmtSec(S.timeline.frames / S.timeline.fps)} · ${S.timeline.shots.length} 个镜头 · ${S.timeline.fps} fps`,
    `成片：newvideo/${S.id}/lesson.mp4`, '',
  ];
  const open = S.notes.filter((note) => note.status !== 'verified');
  lines.push(`未关闭批注 ${open.length} 条（共 ${S.notes.length} 条）`, '');
  open.forEach((note) => {
    lines.push(`## ${note.id} · ${KIND[note.kind]} · ${STATUS[note.status]} · ${note.priority} · ${note.category}`);
    lines.push(`- 位置：${noteWhere(note)}${note.shotId ? ` · 镜头 ${note.shotId}` : ''}`);
    if (note.frame != null) lines.push(`- 帧：${note.frame}（${tc(note.frame)}）`);
    if (note.range) lines.push(`- 时间段：${note.range[0]}–${note.range[1]} 帧`);
    if (note.region) lines.push(`- 区域（归一化 0–1）：\`${JSON.stringify(note.region)}\``);
    lines.push(`- 意见：${note.comment}`, `- 批注时画面：${note.before}`, '');
  });
  if (S.conversation.length) {
    lines.push('## 对话', '');
    S.conversation.forEach((message) => lines.push(`- ${message.role === 'user' ? '审片人' : 'Agent'}：${message.text}`));
    lines.push('');
  }
  const packet = {
    lesson: S.id, video: `newvideo/${S.id}/lesson.mp4`,
    review: `newvideo/${S.id}/review.json`, fps: S.timeline.fps,
    frames: S.timeline.frames, shots: S.timeline.shots.map((shot) => ({
      id: shot.id, headline: shot.headline, chapter: shot.course_board?.chapter,
      startFrame: shot.startFrame, frames: shot.frames,
      cues: (shot.voiceCues || []).map((cue) => ({ from: shot.startFrame + cue.from, frames: cue.frames, caption: cue.caption })),
    })),
    notes: S.notes, conversation: S.conversation,
  };
  const markdown = lines.join('\n');
  const json = JSON.stringify(packet, null, 2);
  try {
    await navigator.clipboard.writeText(`${markdown}\n\n\`\`\`json\n${json}\n\`\`\``);
    toast(`已复制 ${open.length} 条批注（Markdown + JSON）`);
  } catch {
    toast('浏览器不允许写剪贴板，改用「导出单文件审阅包」');
  }
  S.conversation.push({ role: 'agent', text: `已生成审阅包：${open.length} 条待处理批注，含帧号、区域坐标与逐句文案。`, time: new Date().toLocaleTimeString('zh-CN', { hour12: false }) });
  renderThread();
  await persist();
}
async function signOff() {
  const open = S.notes.filter((note) => note.status !== 'verified').length;
  if (open) return toast(`还有 ${open} 条批注没验收，先处理再签收`);
  const result = await api(`/api/signoff?id=${S.id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ notes: S.notes, reviewer: 'reviewer' }),
  });
  if (!result.ok) return toast(result.error);
  S.signoff = result.signoff;
  const chip = $('#signChip');
  if (chip) chip.innerHTML = `签收 <b>已签 · ${S.signoff.at.slice(5, 16).replace('T', ' ')}</b>`;
  toast('已签收：这一版成片通过人工复核');
}
async function sync(silent) {
  const result = await api(`/api/sync?id=${S.id}`);
  S.video = result.video;
  if (result.changed) {
    S.notes = (await api(`/api/notes?id=${S.id}`)).notes;
    renderNotes();
  }
  if (!silent) toast(result.changed ? '成片已更新：已修批注重新抓取同帧对比图' : '成片没有变化');
}

/* ── events ────────────────────────────────────────────────────────── */
function bind() {
  $('#signoff').onclick = signOff;
  $('#play').onclick = () => (S.playing ? stop() : play());
  $('#stepBack').onclick = () => seek(S.frame - 1);
  $('#stepFwd').onclick = () => seek(S.frame + 1);
  $('#prevShot').onclick = () => jumpShot(-1);
  $('#nextShot').onclick = () => jumpShot(1);
  $('#zoomIn').onclick = () => { S.ppsOverride = (S.ppsOverride || S.pps) * 1.35; layoutTimeline(); };
  $('#zoomOut').onclick = () => { S.ppsOverride = (S.ppsOverride || S.pps) / 1.35; layoutTimeline(); };
  $('#sync').onclick = () => sync(false);
  $('#copy').onclick = copyForAgent;
  $('#export').onclick = () => { window.location = `/api/export?id=${S.id}`; };
  $('#newNote').onclick = async () => {
    const note = newNote();
    note.before = await snap(note.id);
    openNote(note);
  };
  $('#drawerClose').onclick = closeDrawer;
  $('#deleteNote').onclick = deleteNote;
  $('#noteForm').onsubmit = (event) => { event.preventDefault(); saveNote(); };
  $('#fKind').onchange = () => { S.draft.kind = $('#fKind').value; fillDrawer(); };
  $('#statusFilter').onchange = renderNotes;
  $('#kindFilter').onchange = renderNotes;
  $('#talkForm').onsubmit = async (event) => {
    event.preventDefault();
    const text = $('#talkText').value.trim();
    if (!text) return;
    $('#talkText').value = '';
    await sendTalk(text);
  };
  $$('.sourceTab').forEach((tab) => tab.onclick = () => {
    $$('.sourceTab').forEach((other) => other.classList.remove('on'));
    tab.classList.add('on');
    $$('.sourcePane').forEach((pane) => pane.classList.add('hidden'));
    $(`#source-${tab.dataset.source}`).classList.remove('hidden');
    trackSegments();
  });
  $$('.tab').forEach((tab) => tab.onclick = () => {
    $$('.tab').forEach((other) => other.classList.remove('on'));
    tab.classList.add('on');
    $$('.tabpane').forEach((pane) => pane.classList.add('hidden'));
    $(`#pane-${tab.dataset.tab}`).classList.remove('hidden');
  });
  $$('#statusBtns button').forEach((button) => button.onclick = () => {
    $$('#statusBtns button').forEach((other) => other.classList.remove('on'));
    button.classList.add('on');
  });

  const canvas = $('#overlay');
  canvas.onpointerdown = (event) => {
    if (!S.tool) return;
    canvas.setPointerCapture(event.pointerId);
    S.drag = S.tool === 'rect' ? { mode: 'rect', ...overlayPoint(event), w: 0, h: 0 } : { mode: 'free', points: [overlayPoint(event)] };
  };
  canvas.onpointermove = (event) => {
    if (!S.drag) return;
    const point = overlayPoint(event);
    if (S.drag.mode === 'rect') {
      S.drag.w = point.x - S.drag.x; S.drag.h = point.y - S.drag.y;
    } else S.drag.points.push(point);
    drawOverlay(S.drag);
  };
  canvas.onpointerup = async () => {
    if (!S.drag) return;
    const draft = S.drag;
    S.drag = null;
    if (draft.mode === 'rect' && (Math.abs(draft.w) < 0.02 || Math.abs(draft.h) < 0.02)) return drawOverlay(null);
    setTool(null);
    await finishRegion(draft);
  };
  $('#toolRect').onclick = () => setTool(S.tool === 'rect' ? null : 'rect');
  $('#toolFree').onclick = () => setTool(S.tool === 'free' ? null : 'free');
  $('#rangeIn').onclick = () => setRange(0);
  $('#rangeOut').onclick = () => setRange(1);

  $('#timeline').onclick = (event) => {
    if (event.target.closest('.noteTick') || S.tool) return;
    const lane = $('#lane0');
    if (!lane) return;
    const rect = $('#timeline').getBoundingClientRect();
    const offset = event.clientX - rect.left + $('#timeline').scrollLeft - 78;
    seek(Math.round((offset / S.pps) * S.timeline.fps));
  };
  $('#video').ontimeupdate = () => {
    if (S.playing) return;
    S.frame = Math.round($('#video').currentTime * S.timeline.fps);
    updateTransport();
  };
  window.addEventListener('keydown', (event) => {
    if (event.target.matches('input,textarea,select')) return;
    const frame = S.timeline.fps;
    if (event.code === 'Space') { event.preventDefault(); S.playing ? stop() : play(); }
    else if (event.key === 'ArrowLeft') seek(S.frame - (event.shiftKey ? frame : 1));
    else if (event.key === 'ArrowRight') seek(S.frame + (event.shiftKey ? frame : 1));
    else if (event.key === '[') jumpShot(-1);
    else if (event.key === ']') jumpShot(1);
    else if (event.key === 'r' || event.key === 'R') setTool(S.tool === 'rect' ? null : 'rect');
    else if (event.key === 'f' || event.key === 'F') setTool(S.tool === 'free' ? null : 'free');
    else if (event.key === 'i' || event.key === 'I') setRange(0);
    else if (event.key === 'o' || event.key === 'O') setRange(1);
    else if (event.key === 'n' || event.key === 'N') $('#newNote').click();
    else if (event.key === 'Escape') { setTool(null); closeDrawer(); }
  });
  window.addEventListener('resize', () => { S.ppsOverride = null; layoutTimeline(); });
  const ro = new ResizeObserver(() => { if (!S.ppsOverride) layoutTimeline(); });
  ro.observe($('#timeline'));
}
function jumpShot(direction) {
  const shots = S.timeline.shots;
  const index = shots.findIndex((shot) => S.frame >= shot.startFrame && S.frame < shot.startFrame + shot.frames);
  const next = shots[Math.max(0, Math.min(shots.length - 1, index + direction))];
  seek(next.startFrame);
}
function setRange(side) {
  S.range = S.range || [S.frame, S.frame];
  S.range[side] = S.frame;
  if (S.range[0] > S.range[1]) S.range.reverse();
  if (!S.draft || S.draft.kind !== 'range') {
    const note = newNote({ kind: 'range', category: '节奏', range: [...S.range] });
    openNote(note);
  } else {
    S.draft.range = [...S.range];
    fillDrawer();
  }
  toast(`入点 ${tc(S.range[0])} · 出点 ${tc(S.range[1])}`);
}
let toastTimer;
function toast(text) {
  const node = $('#toast');
  node.textContent = text;
  node.classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('on'), 2600);
}

init();

/* ── 原片与教案: read the source before reviewing ─────────────────── */
async function loadSource() {
  S.source = await api(`/api/source?id=${S.id}`);
  renderPlan();
  renderSegments();
  // KaTeX loads with `defer`, which can land after this call. Re-render once it
  // is ready so the plan's formulas are typeset, not shown as raw LaTeX.
  if (!window.katex) {
    window.addEventListener('load', () => { if (window.katex) renderPlan(); });
  }
}

function chapterShots(board) {
  const ids = new Set(board.shots || []);
  return S.timeline.shots.filter((shot) => ids.has(shot.id));
}

function renderPlan() {
  const data = S.source;
  if (!data) return;
  const plan = data.plan;
  $('#planTitle').textContent = `${data.lesson} · ${plan.title || ''}`;
  $('#planMeta').textContent = [
    plan.audience ? `面向：${plan.audience}` : '',
    plan.fidelity === 'full' ? '内容忠于原片（不压缩）' : '',
    `原片时长 ${fmtSec(Number(data.source.duration || 0))}`,
  ].filter(Boolean).join(' · ');
  $('#planGoal').textContent = (plan.objectives || []).length
    ? `学完能：${(plan.objectives || []).join('；')}` : '';

  const outline = $('#outline');
  outline.innerHTML = '';
  (plan.boards || []).forEach((board, index) => {
    const shots = chapterShots(board);
    const node = document.createElement('section');
    node.className = 'chapter';
    node.innerHTML = `
      <header>
        <span class="num">${String(index + 1).padStart(2, '0')}</span>
        <h4>${escapeHtml(board.chapter || '')}</h4>
        ${shots.length ? `<button class="jump" data-shot="${shots[0].id}">${tc(shots[0].startFrame)} · ${shots.length} 镜</button>` : ''}
      </header>
      <p class="purpose">${escapeHtml(board.purpose || '')}</p>
      <ul class="items">${(board.items || []).map((item) => `<li>${mathHtml(item)}</li>`).join('')}</ul>
      ${board.animation ? `<p class="anim">动画：${escapeHtml(board.animation)}</p>` : ''}
      ${(board.sources || []).length ? `<p class="anim refs">文献（非原片内容）：${(board.sources || []).map((item) => `<a href="${escapeHtml(item.url || '#')}" target="_blank" rel="noopener">${escapeHtml(item.title || item.id || '')}</a>`).join('；')}</p>` : ''}
      <div class="shotRow">${shots.map((shot) => `<button class="shotTag" data-shot="${shot.id}">${escapeHtml(shot.headline)}</button>`).join('')}</div>`;
    node.querySelectorAll('[data-shot]').forEach((button) => {
      button.onclick = () => {
        const shot = S.timeline.shots.find((item) => item.id === button.dataset.shot);
        if (shot) seek(shot.startFrame);
      };
    });
    outline.append(node);
  });

  if ((data.knowledge.concepts || []).length) {
    const block = document.createElement('section');
    block.className = 'chapter concepts';
    block.innerHTML = `<header><span class="num">※</span><h4>本课涉及的数学对象</h4></header>` +
      (data.knowledge.concepts || []).map((item) => `
        <div class="concept">
          <div class="name">${escapeHtml(item.name || '')}${item.english ? `<span class="en">${escapeHtml(item.english)}</span>` : ''}</div>
          ${item.notation ? `<div class="notation">${mathHtml(item.notation)}</div>` : ''}
          <p>${escapeHtml(item.definition || '')}</p>
        </div>`).join('');
    outline.append(block);
  }
}

function renderSegments() {
  const data = S.source;
  if (!data) return;
  const list = $('#segments');
  const segments = data.source.segments || [];
  $('#segCount').textContent = segments.length;
  $('#sourceHint').textContent = segments.length
    ? `原片 ${fmtSec(Number(data.source.duration || 0))} · 点时间码跳到成片对应位置`
    : '这一课还没有归档原片文案。';
  list.innerHTML = '';
  segments.forEach((segment, index) => {
    const node = document.createElement('p');
    node.className = 'segment';
    node.dataset.start = segment.start;
    node.innerHTML = `<button class="tc">${fmtSec(segment.start)}</button><span>${escapeHtml(segment.text)}</span>`;
    // The original and the remake do not share a clock, so the server resolves
    // each transcript line to the remake frame of the shot that cites it.
    node.querySelector('button').onclick = () => {
      if (segment.frame != null) seek(segment.frame);
      else if (S.timeline) toast('这一段原片没有对应的镜头');
    };
    list.append(node);
  });
}

function trackSegments() {
  if ($('#pane-source').classList.contains('hidden')) return;
  const nodes = $$('#segments .segment');
  const sec = secondsOf(S.frame);
  let active = null;
  nodes.forEach((node) => { if (sec >= Number(node.dataset.start)) active = node; });
  nodes.forEach((node) => node.classList.toggle('on', node === active));
}
