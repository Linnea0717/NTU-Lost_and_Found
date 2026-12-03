/* =====================================================================
   Admin（所有 /api/admin/* 只接受 role = admin）
   ===================================================================== */
/* 系統紀錄（GET /api/admin/logs?type=，分頁；分頁籤數字用 meta.type_counts，各項上限 1000） */
const LOG_TYPES = {item:'物品狀態', sale:'交易', reclaim:'領回', track:'追蹤'};
const itemLink = it => it ? `<a href="#/item/${esc(it.item_id)}">${esc(it.name)}</a>` : '—';
const LOG_TEXT = {
  item_status: l => [itemLink(l.item), tag(l.status)],
  sale_ordered: l => [itemLink(l.item), `預約（${esc(l.sale_id)}）`],
  sale_picked_up: l => [itemLink(l.item), `登記取貨（${esc(l.sale_id)}）`],
  reclaimed: l => [itemLink(l.item), `領回者 ${esc(l.claimant_name)}`],
  track_created: l => [esc(l.track_id), '建立追蹤'],
  notification_sent: l => [itemLink(l.item), `寄送通知（${esc(l.track_id)}）`],
};
async function adDash(q={}){
  const type = LOG_TYPES[q.type] ? q.type : '';
  const {data:rows, meta, error} = await listOrError(()=>api('/admin/logs', {query:{type, page:q.page, page_size:PAGE_SIZE}}));
  const counts = meta.type_counts || {};
  const cnt = n => n >= PAGE_CAP ? `${PAGE_CAP}+` : n;
  return `
  <div class="page-head"><div><h2>管理總覽</h2><p>系統紀錄</p></div></div>
  <div class="card">
    <div class="log-head"><h3>系統紀錄</h3><span class="muted small">${error ? '' : meta.total_capped ? '只顯示最近 1000 筆' : `共 ${meta.total} 筆`}</span></div>
    <div class="tabs log-tabs">${[['','全部'], ...Object.entries(LOG_TYPES)].map(([k,l])=>`<a class="${type===k?'on':''}" href="#/ad/dash${k?'?type='+k:''}">${l}${k?`<span class="count">${cnt(counts[k]||0)}</span>`:''}</a>`).join('')}</div>
    ${error ? `<div class="empty">${esc(error)}</div>` : `<div class="table-wrap" style="border:none"><table><thead><tr><th>時間</th><th>類型</th><th>對象</th><th>內容</th><th>操作者／相關單位</th></tr></thead>
    <tbody>${rows.map(l=>{ const [what, detail] = (LOG_TEXT[l.event] || (()=>[itemLink(l.item), esc(l.event)]))(l);
      return `<tr><td class="log-time">${fmt(l.time)}</td><td><span class="log-type log-type--${l.type}">${LOG_TYPES[l.type]||l.type}</span></td><td>${what}</td><td>${detail}</td><td>${esc(l.actor?.user_name||'—')}</td></tr>`; }).join('') || '<tr><td colspan="5" class="muted">沒有紀錄</td></tr>'}</tbody></table></div>
    ${pager(meta, '#/ad/dash', q)}`}
  </div>`;
}

/* 保存天數設定：可販售類別（有 SELL_RULE，即 max_preserve_days 不為 null）的最長保存天數
   修改：PUT /api/admin/types/{type_id}（name、max_claim_days、overdue_action、max_preserve_days 都要送；小於招領天數時 422） */
async function adRules(){
  await reloadTypes();
  const rules = REF.types.filter(t=>t.max_preserve_days!=null);
  return `
  <div class="page-head"><div><h2>保存天數設定</h2><p>可販售類別自登記日起算；逾期未售出即轉為待丟棄</p></div></div>
  <div class="dash-rules">
    <div class="card">
      <div class="table-wrap" style="border:none"><table class="rule-table">
        <thead><tr><th>類別</th><th>招領天數</th><th>最長保存天數</th></tr></thead>
        <tbody>${rules.map(t=>`<tr><td>${ico(t)} ${esc(t.name)}</td><td>${t.max_claim_days}</td><td><input type="number" min="1" max="3650" step="1" data-rule="${t.type_id}" value="${t.max_preserve_days}"> 天</td></tr>`).join('') || '<tr><td colspan="3" class="muted">沒有可販售的類別</td></tr>'}</tbody>
      </table></div>
    </div>
  </div>`;
}
bind['ad/rules'] = () => document.querySelectorAll('[data-rule]').forEach(i=>i.onchange=()=>{
  const t = typ(i.dataset.rule), v = Number(i.value);
  if(!Number.isInteger(v) || v < t.max_claim_days){ toast('最長保存天數不應小於招領天數'); i.value = t.max_preserve_days; return; }
  act(i, async ()=>{
    try { await api(`/admin/types/${t.type_id}`, {method:'PUT', body:{name:t.name, max_claim_days:t.max_claim_days, overdue_action:t.overdue_action, max_preserve_days:v}}); }
    catch(e) { i.value = t.max_preserve_days; throw e; }
    t.max_preserve_days = v; toast('已儲存');
  });
});

/* 帳號管理（GET /api/admin/users：?role=、?status=、?q= 比對 user_name、email、phone_number；分頁） */
const ROLE_ZH = {member:'一般會員', authority:'官方機構', admin:'系統管理員'};
async function adUsers(q){
  const r = q.role||'', st = q.status||'';
  const {data:rows, meta, error} = await listOrError(()=>api('/admin/users', {query:{role:r, status:st, q:q.q, page:q.page, page_size:PAGE_SIZE}}));
  PAGE.users = rows;
  const sel = 'padding:8px;border:1px solid var(--line);border-radius:8px';
  return `
  <div class="page-head"><div><h2>使用者管理</h2><p>建立官方機構帳號、停用或恢復帳號</p></div><button class="btn primary" id="new-authority">＋ 建立 Authority 帳號</button></div>
  <form class="row" id="ufilter" style="margin-bottom:14px">
    <input name="q" value="${esc(q.q||'')}" placeholder="搜尋名稱、Email、電話" style="padding:8px 12px;border:1px solid var(--line);border-radius:8px;flex:1;min-width:200px">
    <select name="role" style="${sel}">${opt('','全部角色',r)}${Object.entries(ROLE_ZH).map(([k,l])=>opt(k,l,r)).join('')}</select>
    <select name="status" style="${sel}">${opt('','全部狀態',st)}${opt('active','啟用中',st)}${opt('deleted','已停用',st)}</select>
    <button class="btn primary">搜尋</button>
  </form>
  ${error ? `<div class="empty">${esc(error)}</div>` : `<div class="table-wrap"><table>
    <thead><tr><th>ID</th><th>名稱</th><th>Email</th><th>電話</th><th>角色</th><th>所屬建築物</th><th>狀態</th><th></th></tr></thead>
    <tbody>${rows.map(u=>{ const off = u.status==='deleted';
      /* Admin 不能停用自己或其他 Admin（403） */
      const canToggle = u.role!=='admin' && u.user_id!==meId();
      return `<tr class="${off?'row-off':''}"><td>${u.user_id}</td><td>${esc(u.user_name)}</td><td>${esc(u.email)}</td><td>${esc(u.phone_number)}</td>
      <td>${ROLE_ZH[u.role]}</td>
      <td>${u.building?esc(u.building.name):'<span class="muted">—</span>'}</td>
      <td><span class="tag ${off?'dim':''}">${off?'已停用':'啟用中'}</span></td>
      <td><div class="row" style="flex-wrap:nowrap">${canToggle?`<button class="btn sm ${off?'':'danger'}" data-toggle-user="${u.user_id}">${off?'恢復':'停用'}</button>`:'<span class="muted small">不可停用</span>'}</div></td></tr>`;}).join('') || '<tr><td colspan="8" class="muted">沒有符合的帳號</td></tr>'}</tbody>
  </table></div>${pager(meta, '#/ad/users', q)}`}`;
}
bind['ad/users'] = () => {
  $('#ufilter').onsubmit = e => { e.preventDefault(); const p = formQuery(e.target); go('#/ad/users'+(p?'?'+p:'')); };
  /* 停用／恢復（PUT /api/admin/users/{id}/status） */
  document.querySelectorAll('[data-toggle-user]').forEach(b=>b.onclick=()=>{ const u = PAGE.users.find(x=>x.user_id===b.dataset.toggleUser), off = u.status==='deleted';
    modal(off?'恢復帳號':'停用帳號', `<p>確定要${off?'恢復':'停用'}「${esc(u.user_name)}」嗎？${off?'恢復後可再次登入。':u.role==='authority'?'停用後無法登入，其保管的物品與場次維持原狀。':'停用後無法登入，效果與會員自行刪除帳號相同。'}</p>`, async ()=>{
      await api(`/admin/users/${u.user_id}/status`, {method:'PUT', body:{status: off ? 'active' : 'deleted'}}); toast(off?'已恢復帳號':'已停用帳號');
    }, off?'恢復':'停用');
  });
  /* 建立 Authority（POST /api/admin/authorities：user_name、email、phone_number、passwd、building_id）
     處室名稱不可與其他 Authority（含已停用者）重複，下拉選單先排除已有帳號的處室 */
  $('#new-authority').onclick = e => act(e.currentTarget, async ()=>{
    const {data:auths} = await api('/admin/users', {query:{role:'authority', page_size:100}});
    const used = new Set(auths.map(a=>a.user_name));
    modal('建立 Authority 帳號', `<div class="form-grid">
      <label class="field">處室 *<select name="user_name" required>${opt('','（請選擇處室）')}${OFFICES.filter(o=>!used.has(o)).map(o=>opt(o,o)).join('')}</select><small class="err" data-err="user_name"></small></label>
      <label class="field">電子郵件 *<input type="email" name="email" required><small class="err" data-err="email"></small></label>
      <label class="field">電話號碼 *<input type="tel" name="phone_number" required><small class="err" data-err="phone_number"></small></label>
      <label class="field">初始密碼 *<input type="password" name="passwd" required autocomplete="new-password"><small class="hint">至少 8 個字元</small><small class="err" data-err="passwd"></small></label>
      <label class="field">所屬建築物 *<select name="building_id" required>${bldOptions('', '（請選擇）')}</select><small class="err" data-err="building_id"></small></label>
    </div>`, async (fd, f)=>{
      const phone = normPhone(fd.phone_number), err = {};
      if(!fd.user_name) err.user_name = '請選擇處室';
      if(!/^[0-9]+$/.test(phone)) err.phone_number = '電話號碼只能包含數字';
      if(fd.passwd.length < 8) err.passwd = '密碼至少 8 個字元';
      if(!fd.building_id) err.building_id = '請選擇所屬建築物';
      if(!showErrors(f, err)) return false;
      const n = await api('/admin/authorities', {method:'POST', body:{user_name:fd.user_name, email:fd.email.trim(), phone_number:phone, passwd:fd.passwd, building_id:fd.building_id}});
      toast(`已建立 ${n.user_id}`);
    }, '建立');
  });
};
