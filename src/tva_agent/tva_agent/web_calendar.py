"""웹 캘린더 화면 (한 파일짜리 HTML). monitor_node가 / 와 /calendar 에서 보여준다."""

PAGE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>터틀 캘린더</title>
<style>
  :root { --bg:#f6f5f1; --card:#fff; --ink:#1f2328; --sub:#6b7076; --line:#e4e2dc;
          --accent:#2f7d6d; --accent-soft:#e3f1ed; --sun:#c4473a; --sat:#3a64c4; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;
         background:var(--bg); color:var(--ink); }
  header { display:flex; align-items:center; gap:8px; padding:14px 16px; }
  header h1 { font-size:20px; margin:0 auto 0 4px; font-weight:700; white-space:nowrap; }
  header strong, header button { white-space:nowrap; }
  @media (max-width: 480px) { header { gap:4px; padding:12px 10px; } header h1 { font-size:17px; } header strong { font-size:14px; } header button { padding:5px 9px; } }
  button { font:inherit; border:1px solid var(--line); background:var(--card); border-radius:8px;
           padding:6px 12px; cursor:pointer; color:var(--ink); }
  button.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
  button.danger { color:var(--sun); }
  .wrap { display:grid; grid-template-columns: minmax(0,2fr) minmax(280px,1fr); gap:16px; padding:0 16px 24px; }
  @media (max-width: 760px) { .wrap { grid-template-columns: 1fr; } }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px; }
  .grid { display:grid; grid-template-columns:repeat(7,1fr); gap:2px; }
  .dow { text-align:center; font-size:12px; color:var(--sub); padding:4px 0; }
  .dow:first-child { color:var(--sun); } .dow:last-child { color:var(--sat); }
  .day { min-height:84px; border-radius:8px; padding:4px; cursor:pointer; overflow:hidden; border:1px solid transparent; }
  .day:hover { background:#faf9f6; }
  .day.other { opacity:.35; }
  .day.sel { border-color:var(--accent); background:var(--accent-soft); }
  .num { font-size:13px; font-weight:600; display:inline-block; min-width:22px; height:22px; line-height:22px;
         text-align:center; border-radius:11px; }
  .day.today .num { background:var(--accent); color:#fff; }
  .day.sun .num { color:var(--sun); } .day.sat .num { color:var(--sat); }
  .day.today.sun .num, .day.today.sat .num { color:#fff; }
  .chip { font-size:11px; margin-top:2px; padding:1px 4px; border-radius:4px; background:var(--accent-soft);
          white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .chip.allday { background:#f3e9d8; }
  @media (max-width: 760px) { .day { min-height:56px; } .chip { display:none; }
    .day.has::after { content:""; display:block; width:6px; height:6px; border-radius:3px; background:var(--accent); margin:2px auto 0; } }
  h2 { font-size:16px; margin:4px 0 10px; }
  .ev { display:flex; gap:10px; align-items:center; padding:8px; border-radius:8px; cursor:pointer; }
  .ev:hover { background:#faf9f6; }
  .ev .t { font-variant-numeric:tabular-nums; color:var(--sub); width:72px; flex:none; font-size:14px; white-space:nowrap; }
  .ev .n { flex:1; } .ev .b { font-size:12px; color:var(--sub); }
  .empty { color:var(--sub); font-size:14px; padding:8px; }
  form { display:grid; gap:8px; margin-top:12px; border-top:1px solid var(--line); padding-top:12px; }
  label { font-size:12px; color:var(--sub); display:grid; gap:4px; }
  input, select { font:inherit; padding:8px; border:1px solid var(--line); border-radius:8px; background:#fff; width:100%; }
  .row { display:flex; gap:8px; } .row > * { flex:1; }
  .msg { font-size:13px; color:var(--sun); min-height:1em; }
  footer { color:var(--sub); font-size:12px; text-align:center; padding-bottom:16px; }
</style>
</head>
<body>
<header>
  <h1>🐢 터틀 캘린더</h1>
  <button id="prev" aria-label="이전 달">‹</button>
  <strong id="month"></strong>
  <button id="next" aria-label="다음 달">›</button>
  <button id="today">오늘</button>
</header>
<div class="wrap">
  <div class="card">
    <div class="grid" id="dows"></div>
    <div class="grid" id="days"></div>
  </div>
  <div class="card">
    <h2 id="seltitle"></h2>
    <div id="list"></div>
    <form id="form">
      <strong id="formtitle">새 일정</strong>
      <label>일정 이름<input id="f-title" maxlength="100" required placeholder="예: 치과"></label>
      <div class="row">
        <label>날짜<input id="f-date" type="date" required></label>
        <label>시각 (비우면 종일)<input id="f-time" type="time"></label>
      </div>
      <label>터틀이 미리 알려주기
        <select id="f-notify">
          <option value="0">알리지 않음</option><option value="5">5분 전</option>
          <option value="10" selected>10분 전</option><option value="30">30분 전</option>
          <option value="60">1시간 전</option>
        </select></label>
      <label>메모<input id="f-memo" maxlength="500"></label>
      <div class="msg" id="msg"></div>
      <div class="row">
        <button type="submit" class="primary" id="save">추가</button>
        <button type="button" id="cancel" hidden>취소</button>
        <button type="button" class="danger" id="del" hidden>삭제</button>
      </div>
    </form>
  </div>
</div>
<footer>터틀에게 "터틀아, 오늘 일정 뭐 있어?"라고 물어보세요. 말로 넣은 일정도 여기 바로 나와요.</footer>
<script>
const $ = (id) => document.getElementById(id);
const pad = (n) => String(n).padStart(2, '0');
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const DOW = ['일','월','화','수','목','금','토'];
let view = new Date(); view.setDate(1);
let selected = iso(new Date());
let events = [];
let editing = null;

DOW.forEach(d => { const el = document.createElement('div'); el.className = 'dow'; el.textContent = d; $('dows').appendChild(el); });

function timeLabel(t) {
  if (!t) return '종일';
  const [h, m] = t.split(':').map(Number);
  const ap = h < 12 ? '오전' : '오후'; const hh = h % 12 === 0 ? 12 : h % 12;
  return `${ap} ${hh}:${pad(m)}`;
}

async function load() {
  const first = new Date(view); first.setDate(1 - first.getDay());
  const last = new Date(first); last.setDate(first.getDate() + 41);
  try {
    const r = await fetch(`/api/events?from=${iso(first)}&to=${iso(last)}`);
    events = (await r.json()).events || [];
  } catch (e) { events = []; }
  render();
}

function render() {
  $('month').textContent = `${view.getFullYear()}년 ${view.getMonth() + 1}월`;
  const days = $('days'); days.innerHTML = '';
  const first = new Date(view); first.setDate(1 - first.getDay());
  const today = iso(new Date());
  for (let i = 0; i < 42; i++) {
    const d = new Date(first); d.setDate(first.getDate() + i);
    const key = iso(d);
    const mine = events.filter(e => e.date === key);
    const el = document.createElement('div');
    el.className = 'day' + (d.getMonth() !== view.getMonth() ? ' other' : '') + (key === today ? ' today' : '')
      + (key === selected ? ' sel' : '') + (d.getDay() === 0 ? ' sun' : '') + (d.getDay() === 6 ? ' sat' : '')
      + (mine.length ? ' has' : '');
    el.innerHTML = `<span class="num">${d.getDate()}</span>`;
    mine.slice(0, 3).forEach(e => {
      const c = document.createElement('div'); c.className = 'chip' + (e.time ? '' : ' allday');
      c.textContent = (e.time ? e.time + ' ' : '') + e.title; el.appendChild(c);
    });
    if (mine.length > 3) { const c = document.createElement('div'); c.className = 'chip'; c.textContent = `+${mine.length - 3}`; el.appendChild(c); }
    el.onclick = () => { selected = key; resetForm(); render(); };
    days.appendChild(el);
  }
  const sd = new Date(selected + 'T00:00');
  $('seltitle').textContent = `${sd.getMonth() + 1}월 ${sd.getDate()}일 ${DOW[sd.getDay()]}요일`;
  const list = $('list'); list.innerHTML = '';
  const mine = events.filter(e => e.date === selected);
  if (!mine.length) list.innerHTML = '<div class="empty">일정이 없어요.</div>';
  mine.forEach(e => {
    const row = document.createElement('div'); row.className = 'ev';
    row.innerHTML = `<span class="t"></span><span class="n"></span><span class="b"></span>`;
    row.querySelector('.t').textContent = timeLabel(e.time);
    row.querySelector('.n').textContent = e.title;
    row.querySelector('.b').textContent = e.time && e.notify ? `🔔 ${e.notify}분 전` : '';
    row.onclick = () => edit(e);
    list.appendChild(row);
  });
  if (!editing) $('f-date').value = selected;
}

function resetForm() {
  editing = null; $('form').reset(); $('f-date').value = selected; $('f-notify').value = '10';
  $('formtitle').textContent = '새 일정'; $('save').textContent = '추가';
  $('cancel').hidden = true; $('del').hidden = true; $('msg').textContent = '';
}

function edit(e) {
  editing = e.id; $('f-title').value = e.title; $('f-date').value = e.date; $('f-time').value = e.time || '';
  $('f-notify').value = String(e.notify ?? 10); $('f-memo').value = e.memo || '';
  $('formtitle').textContent = `${e.id}번 일정 고치기`; $('save').textContent = '저장';
  $('cancel').hidden = false; $('del').hidden = false; $('msg').textContent = '';
}

$('form').onsubmit = async (ev) => {
  ev.preventDefault();
  const body = { title: $('f-title').value, date: $('f-date').value, time: $('f-time').value || null,
                 notify: Number($('f-notify').value), memo: $('f-memo').value };
  const r = await fetch(editing ? `/api/events/${editing}` : '/api/events',
    { method: editing ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) { $('msg').textContent = j.error || '저장하지 못했어요.'; return; }
  selected = body.date; resetForm(); load();
};
$('del').onclick = async () => {
  if (!editing || !confirm('이 일정을 지울까요?')) return;
  await fetch(`/api/events/${editing}`, { method: 'DELETE' }); resetForm(); load();
};
$('cancel').onclick = () => resetForm();
$('prev').onclick = () => { view.setMonth(view.getMonth() - 1); load(); };
$('next').onclick = () => { view.setMonth(view.getMonth() + 1); load(); };
$('today').onclick = () => { view = new Date(); view.setDate(1); selected = iso(new Date()); resetForm(); load(); };
setInterval(() => { if (!editing && document.activeElement.tagName !== 'INPUT') load(); }, 15000);
resetForm(); load();
</script>
</body>
</html>
"""
