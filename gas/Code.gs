/**
 * 玉野市 地理トレーニング 学習記録用 Apps Script
 * 1) このコードを貼り付けて保存 → 関数「setup」を1回実行
 * 2) 「デプロイ」→「新しいデプロイ」→ 種類「ウェブアプリ」
 *    実行ユーザー：自分 ／ アクセスできるユーザー：全員
 */
const SS = SpreadsheetApp.getActiveSpreadsheet();

function setup() {
  const m = SS.getSheetByName('メンバー') || SS.insertSheet('メンバー');
  if (m.getLastRow() === 0) m.appendRow(['名前（A2から下に1人1行で入力）']);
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

function doGet(e) {
  const p = e.parameter || {};
  if (p.action === 'members') return json_({ members: members_() });
  if (p.action === 'stats') {
    const name = String(p.name || '');
    const r = SS.getSheetByName('記録');
    const stats = {};
    if (r && r.getLastRow() > 1) {
      r.getRange(2, 1, r.getLastRow() - 1, 9).getValues().forEach(v => {
        if (v[1] !== name) return;
        const id = String(v[2]);
        const s = stats[id] || (stats[id] = { n: 0, ok: 0, near: 0, ng: 0, sum: 0, d: 0, name: v[3] });
        s.n++;
        if (v[5] !== '' && v[5] !== null) { s.sum += Number(v[5]) || 0; s.d++; }
        if (v[6] === '正確') s.ok++; else if (v[6] === '惜しい') s.near++; else s.ng++;
      });
    }
    return json_({ stats });
  }
  return json_({ error: 'unknown action' });
}

function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); } catch (err) { return json_({ error: 'bad json' }); }
  const ok = members_();
  const recs = (Array.isArray(d.records) ? d.records : []).slice(0, 50)
    .filter(x => ok.indexOf(String(x.name)) >= 0)
    .map(x => [new Date(Number(x.t) || Date.now()), String(x.name), String(x.id).slice(0, 40), String(x.pin).slice(0, 80),
      String(x.kind).slice(0, 20), x.m === '' ? '' : Math.round(Number(x.m) || 0), String(x.gr).slice(0, 10), String(x.mode).slice(0, 10),
      Math.round(Number(x.sec) || 0)]);
  if (recs.length) {
    const lock = LockService.getScriptLock(); lock.waitLock(10000);
    try { const r = SS.getSheetByName('記録'); r.getRange(r.getLastRow() + 1, 1, recs.length, 9).setValues(recs); }
    finally { lock.releaseLock(); }
  }
  return json_({ ok: true, saved: recs.length });
}
