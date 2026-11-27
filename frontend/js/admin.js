/* =====================================================================
   Admin
   ===================================================================== */
/* 系統紀錄：彙整物品狀態變更、交易、領回、追蹤與通知，依時間新到舊 */
const LOG_TYPES = {item:'物品狀態', sale:'交易', reclaim:'領回', track:'追蹤'};
function activityLog(){
  const L = [];
  DB.itemStatus.forEach(r=>{ const it = item(r.item_id); if(it) L.push({t:r.last_update_time, type:'item', what:`<a href="#/item/${it.item_id}">${esc(it.name)}</a>`, who:usr(it.authority_id).user_name, detail:tag(r.status)}); });
  DB.sales.forEach(sa=>{ const x = DB.sellingItems.find(si=>si.item_id===sa.item_id && si.session_id===sa.session_id), name = esc(x?.selling_name || item(sa.item_id)?.name || sa.item_id);
    L.push({t:sa.order_time, type:'sale', what:name, who:usr(sa.buyer_user_id).user_name, detail:`預約 ${sa.sale_id}`});
    if(sa.pickup_time) L.push({t:sa.pickup_time, type:'sale', what:name, who:usr(sess(sa.session_id)?.authority_id).user_name, detail:'登記取貨'}); });
  DB.reclaimed.forEach(r=>{ const it = item(r.item_id); if(it) L.push({t:r.reclaimed_time, type:'reclaim', what:`<a href="#/item/${it.item_id}">${esc(it.name)}</a>`, who:usr(it.authority_id).user_name, detail:`領回者 ${esc(r.claimant_name)}`}); });
  DB.tracks.forEach(t=>L.push({t:t.created_at, type:'track', what:esc(t.track_id), who:usr(t.user_id).user_name, detail:'建立追蹤'}));
  DB.notifications.forEach(n=>{ const t = DB.tracks.find(x=>x.track_id===n.track_id), it = item(n.item_id);
    L.push({t:n.notify_date, type:'track', what:it?`<a href="#/item/${it.item_id}">${esc(it.name)}</a>`:esc(n.item_id), who:t?usr(t.user_id).user_name:'—', detail:`寄送通知（${esc(n.track_id)}）`}); });
  return L.sort((a,b)=>D(b.t)-D(a.t));
}
function adDash(q={}){
  const cnt = k => DB.items.filter(i=>i.current_status===k).length, max = Math.max(...Object.keys(STATUS).map(cnt), 1);
  const type = LOG_TYPES[q.type] ? q.type : '';
  const all = activityLog(), {rows, meta} = paginate(type ? all.filter(l=>l.type===type) : all, q);
  return `
  <div class="page-head"><div><h2>管理總覽</h2><p>物品狀態、保存天數設定與系統紀錄</p></div></div>
  <div class="grid dash-grid">
    <div class="card"><div class="log-head"><h3>全平台物品狀態</h3><span class="muted small">共 ${DB.items.length} 件</span></div>
      ${Object.keys(STATUS).map(k=>`<div class="bar-row"><span>${STATUS[k]}</span><div class="bar"><i style="width:${cnt(k)/max*100}%"></i></div><b>${cnt(k)}</b></div>`).join('')}
    </div>
    <div class="card"><div class="log-head"><h3>最長保存天數</h3><span class="muted small">可販售類別，自登記日起算；逾期未售出即轉為待丟棄</span></div>
      <div class="table-wrap" style="border:none"><table class="rule-table">
        <thead><tr><th>類別</th><th>招領天數</th><th>最長保存天數</th></tr></thead>
        <tbody>${DB.sellRules.map(r=>{ const t = typ(r.type_id);
          return `<tr><td>${ico(t)} ${esc(t.name)}</td><td>${t.max_claim_days}</td><td><input type="number" min="1" data-rule="${r.type_id}" value="${r.max_preserve_days}"> 天</td></tr>`; }).join('')}</tbody>
      </table></div>
    </div>
  </div>
  <div class="card" style="margin-top:16px">
    <div class="log-head"><h3>系統紀錄</h3><span class="muted small">共 ${meta.total} 筆</span></div>
    <div class="tabs log-tabs">${[['','全部'], ...Object.entries(LOG_TYPES)].map(([k,l])=>`<a class="${type===k?'on':''}" href="#/ad/dash${k?'?type='+k:''}">${l}<span class="count">${k?all.filter(x=>x.type===k).length:all.length}</span></a>`).join('')}</div>
    <div class="table-wrap" style="border:none"><table><thead><tr><th>時間</th><th>類型</th><th>對象</th><th>內容</th><th>操作者／相關單位</th></tr></thead>
    <tbody>${rows.map(l=>`<tr><td class="log-time">${fmt(l.t)}</td><td><span class="log-type log-type--${l.type}">${LOG_TYPES[l.type]}</span></td><td>${l.what}</td><td>${l.detail}</td><td>${esc(l.who)}</td></tr>`).join('') || '<tr><td colspan="5" class="muted">沒有紀錄</td></tr>'}</tbody></table></div>
    ${pager(meta, '#/ad/dash', q)}
  </div>`;
}

/* 帳號管理（GET /api/admin/users：?role=、?status=、?q= 比對 user_name、email、phone_number；分頁） */
const ROLE_ZH = {member:'一般會員', authority:'官方機構', admin:'系統管理員'};
function adUsers(q){
  const kw = (q.q||'').toLowerCase(), r = q.role||'', st = q.status||'';
  const list = DB.users.filter(u=>(!r||u.role===r) && (!st||userStatus(u)===st) && (!kw || (u.user_name+u.email+u.phone_number).toLowerCase().includes(kw)));
  const {rows, meta} = paginate(list, q);
  const sel = 'padding:8px;border:1px solid var(--line);border-radius:8px';
  return `
  <div class="page-head"><div><h2>使用者管理</h2><p>建立官方機構帳號、停用或恢復帳號</p></div><button class="btn primary" id="new-authority">＋ 建立 Authority 帳號</button></div>
  <form class="row" id="ufilter" style="margin-bottom:14px">
    <input name="q" value="${esc(q.q||'')}" placeholder="搜尋名稱、Email、電話" style="padding:8px 12px;border:1px solid var(--line);border-radius:8px;flex:1;min-width:200px">
    <select name="role" style="${sel}">${opt('','全部角色',r)}${Object.entries(ROLE_ZH).map(([k,l])=>opt(k,l,r)).join('')}</select>
    <select name="status" style="${sel}">${opt('','全部狀態',st)}${opt('active','啟用中',st)}${opt('deleted','已停用',st)}</select>
    <button class="btn primary">搜尋</button>
  </form>
  <div class="table-wrap"><table>
    <thead><tr><th>ID</th><th>名稱</th><th>Email</th><th>電話</th><th>角色</th><th>所屬建築物</th><th>狀態</th><th></th></tr></thead>
    <tbody>${rows.map(u=>{ const a = DB.authorities.find(x=>x.user_id===u.user_id), off = userStatus(u)==='deleted';
      /* Admin 不能停用自己或其他 Admin（403） */
      const canToggle = u.role!=='admin' && u.user_id!==meId();
      return `<tr class="${off?'row-off':''}"><td>${u.user_id}</td><td>${esc(u.user_name)}</td><td>${esc(u.email)}</td><td>${esc(u.phone_number)}</td>
      <td>${ROLE_ZH[u.role]}</td>
      <td>${u.role==='authority'&&a?esc(bld(a.building_id).name):'<span class="muted">—</span>'}</td>
      <td><span class="tag ${off?'dim':''}">${off?'已停用':'啟用中'}</span></td>
      <td><div class="row" style="flex-wrap:nowrap">${canToggle?`<button class="btn sm ${off?'':'danger'}" data-toggle-user="${u.user_id}">${off?'恢復':'停用'}</button>`:'<span class="muted small">不可停用</span>'}</div></td></tr>`;}).join('') || '<tr><td colspan="8" class="muted">沒有符合的帳號</td></tr>'}</tbody>
  </table></div>${pager(meta, '#/ad/users', q)}`;
}
bind['ad/users'] = () => {
  $('#ufilter').onsubmit = e => { e.preventDefault(); const p = formQuery(e.target); go('#/ad/users'+(p?'?'+p:'')); };
  /* 停用／恢復（PUT /api/admin/users/{id}/status） */
  document.querySelectorAll('[data-toggle-user]').forEach(b=>b.onclick=()=>{ const u = usr(b.dataset.toggleUser), off = userStatus(u)==='deleted';
    modal(off?'恢復帳號':'停用帳號', `<p>確定要${off?'恢復':'停用'}「${esc(u.user_name)}」嗎？${off?'恢復後可再次登入。':u.role==='authority'?'停用後無法登入，其保管的物品與場次維持原狀。':'停用後無法登入，效果與會員自行刪除帳號相同。'}</p>`, ()=>{
      u.status = off ? 'active' : 'deleted'; toast(off?'已恢復帳號':'已停用帳號');
    }, off?'恢復':'停用');
  });
  /* 建立 Authority（POST /api/admin/authorities：user_name、email、phone_number、passwd、building_id；同一個 transaction 寫入 users 與 authorities） */
  $('#new-authority').onclick = () => modal('建立 Authority 帳號', `<div class="form-grid">
      <label class="field">處室 *<select name="user_name" required>${opt('','（請選擇處室）')}${OFFICES.filter(o=>!DB.users.some(u=>u.role==='authority' && u.user_name===o)).map(o=>opt(o,o)).join('')}</select><small class="err" data-err="user_name"></small></label>
      <label class="field">電子郵件 *<input type="email" name="email" required><small class="err" data-err="email"></small></label>
      <label class="field">電話號碼 *<input type="tel" name="phone_number" required><small class="err" data-err="phone_number"></small></label>
      <label class="field">初始密碼 *<input type="password" name="passwd" required autocomplete="new-password"><small class="hint">至少 8 個字元</small><small class="err" data-err="passwd"></small></label>
      <label class="field">所屬建築物 *<select name="building_id" required>${bldOptions('', '（請選擇）')}</select><small class="err" data-err="building_id"></small></label>
    </div>`, (fd, f)=>{
    const phone = normPhone(fd.phone_number), err = {};
    if(!OFFICES.includes(fd.user_name)) err.user_name = '請選擇處室';
    else if(DB.users.some(u=>u.role==='authority' && u.user_name===fd.user_name)) err.user_name = '此處室已有帳號';
    if(DB.users.some(u=>u.email.toLowerCase()===fd.email.toLowerCase())) err.email = 'email 已被使用';
    if(!/^[0-9]+$/.test(phone)) err.phone_number = '電話號碼只能包含數字';
    else if(DB.users.some(u=>u.phone_number===phone)) err.phone_number = '電話號碼已被使用';
    if(fd.passwd.length < 8) err.passwd = '密碼至少 8 個字元';
    if(!fd.building_id) err.building_id = '請選擇所屬建築物';
    if(!showErrors(f, err)) return false;
    const id = nextId(DB.users.filter(u=>u.role==='authority'), 'user_id', 'A', 2);
    DB.users.push({user_id:id, user_name:fd.user_name.trim(), phone_number:phone, email:fd.email.trim(), role:'authority', passwd:fd.passwd, status:'active'});
    DB.authorities.push({user_id:id, building_id:fd.building_id});
    toast(`已建立 ${id}`);
  }, '建立');
};

/* 最長保存天數（PUT /api/admin/types/{id} 的 max_preserve_days） */
bind['ad/dash'] = () => document.querySelectorAll('[data-rule]').forEach(i=>i.onchange=()=>{
  const r = rule(i.dataset.rule);
  if(Number(i.value) < typ(r.type_id).max_claim_days){ toast('最長保存天數不應小於招領天數'); i.value=r.max_preserve_days; return; }
  r.max_preserve_days = Number(i.value); toast('已儲存');
});
