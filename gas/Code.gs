/**
 * 玉野市 地理トレーニング 学習記録用 Apps Script
 * 1) このコードを貼り付けて保存 → 関数「setup」を1回実行
 * 2) 「デプロイ」→「新しいデプロイ」→ 種類「ウェブアプリ」
 *    実行ユーザー：自分 ／ アクセスできるユーザー：全員
 *
 * 注意：アプリは公開ページなので、このウェブアプリのURLも誰でも分かる。
 * 「メンバー」シートの名前と、その名前の成績（地点ごとの正誤）はURLを知る人なら取得できる。
 * → メンバー名は本名ではなく、本人が分かる程度の表示名（例：「ミヤケ」「T.M」）にすること。
 */
const SS = SpreadsheetApp.getActiveSpreadsheet();
const MAX_ROWS = 100000;              // 記録シートの上限（これを超えたら受け付けない）
const GRADES = ['正確', '惜しい', '要復習', '時間切れ'];
const MODES = ['名称', '写真', '町位置', '町名4択', 'パズル'];
const DAY = 864e5;

function setup() {
  const m = SS.getSheetByName('メンバー') || SS.insertSheet('メンバー');
  if (m.getLastRow() === 0) m.appendRow(['表示名（A2から下に1人1行。公開されるので本名は避ける）']);
  const r = SS.getSheetByName('記録') || SS.insertSheet('記録');
  if (r.getLastRow() === 0) {
    r.appendRow(['日時', '名前', '地点ID', '地点名', '種別', 'ずれ(m)', '判定', '出題形式', '回答秒数']);
    r.setFrozenRows(1);
  }
  const s = SS.getSheetByName('個人別') || SS.insertSheet('個人別');
  s.clear();
  s.getRange('A1').setFormula('=QUERY(記録!A:I,"select B, count(G), avg(F), avg(I), max(A) where B is not null group by B label count(G) \'回答数\', avg(F) \'平均ずれ(m)\', avg(I) \'平均秒数\', max(A) \'最終学習\'",1)');
  s.getRange('G1').setFormula('=QUERY(記録!A:I,"select B, count(G) where G = \'正確\' group by B label count(G) \'正確の数\'",1)');
  s.getRange('J1').setFormula('=QUERY(記録!A:I,"select B, count(G) where G = \'時間切れ\' group by B label count(G) \'時間切れ\'",1)');
  const w = SS.getSheetByName('苦手地点') || SS.insertSheet('苦手地点');
  w.clear();
  w.getRange('A1').setFormula('=QUERY(記録!A:I,"select B, D, count(G), avg(F) where G <> \'正確\' and B is not null group by B, D order by B, count(G) desc label count(G) \'ミス回数\', avg(F) \'平均ずれ(m)\'",1)');
}

function members_() {
  const m = SS.getSheetByName('メンバー');
  if (!m || m.getLastRow() < 2) return [];
  return m.getRange(2, 1, m.getLastRow() - 1, 1).getValues().map(r => String(r[0]).trim()).filter(Boolean);
}

function json_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

const G2K = { '正確': 'ok', '惜しい': 'near' };   // それ以外（要復習・時間切れ）は ng

function doGet(e) {
  const p = e.parameter || {};
  if (p.action === 'members') return json_({ members: members_() });
  if (p.action === 'stats') {
    const name = String(p.name || '');
    if (members_().indexOf(name) < 0) return json_({ stats: {} });
    const r = SS.getSheetByName('記録');
    const stats = {};
    if (r && r.getLastRow() > 1) {
      r.getRange(2, 1, r.getLastRow() - 1, 9).getValues().forEach(v => {
        if (v[1] !== name) return;
        const id = String(v[2]);
        const s = stats[id] || (stats[id] = { n: 0, ok: 0, near: 0, ng: 0, sum: 0, d: 0, name: v[3], h: [], last: 0 });
        const k = G2K[v[6]] || 'ng';
        s.n++; s[k]++;
        if (v[5] !== '' && v[5] !== null) { s.sum += Number(v[5]) || 0; s.d++; }
        s.h.push(k); if (s.h.length > 5) s.h.shift();          // 直近5回（記録は時系列順）
        const t = v[0] instanceof Date ? v[0].getTime() : 0; if (t > s.last) s.last = t;
      });
    }
    return json_({ stats });
  }
  return json_({ error: 'unknown action' });
}

function pick_(v, list, def) { v = String(v); return list.indexOf(v) >= 0 ? v : def; }
function num_(v, lo, hi) { const n = Math.round(Number(v)); return isFinite(n) ? Math.min(hi, Math.max(lo, n)) : lo; }

function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); } catch (err) { return json_({ error: 'bad json' }); }
  const ok = members_(), now = Date.now(), unknown = [];
  const recs = [];
  (Array.isArray(d.records) ? d.records : []).slice(0, 50).forEach(x => {
    const name = String(x.name);
    if (ok.indexOf(name) < 0) { if (unknown.indexOf(name) < 0) unknown.push(name); return; }
    const id = String(x.id);
    if (!/^[A-Za-z0-9_.\-]{1,40}$/.test(id)) return;
    let t = Number(x.t); if (!(t > now - 30 * DAY && t < now + DAY)) t = now;   // 端末時計のずれ・不正値は受信時刻に
    recs.push([new Date(t), name, id, String(x.pin).slice(0, 80), String(x.kind).slice(0, 20),
      x.m === '' ? '' : num_(x.m, 0, 100000), pick_(x.gr, GRADES, '要復習'), pick_(x.mode, MODES, '名称'), num_(x.sec, 0, 600)]);
  });
  if (recs.length) {
    const lock = LockService.getScriptLock(); lock.waitLock(10000);
    try {
      const r = SS.getSheetByName('記録');
      if (r.getLastRow() + recs.length > MAX_ROWS) return json_({ error: '記録の上限に達しました。管理者に連絡してください' });
      r.getRange(r.getLastRow() + 1, 1, recs.length, 9).setValues(recs);
    } finally { lock.releaseLock(); }
  }
  return json_({ ok: true, saved: recs.length, unknown });
}
