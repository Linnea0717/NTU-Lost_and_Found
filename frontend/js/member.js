/* =====================================================================
   Member
   ===================================================================== */
function mProfile(){
  const u = usr(meId());
  const tracks = DB.tracks.filter(t=>t.user_id===u.user_id);
  const sales = DB.sales.filter(s=>s.buyer_user_id===u.user_id);
  /* 找回紀錄（GET /api/me/reclaimed）：以帳號電話比對領回者電話，只回物品摘要與領回時間 */
  const mine = DB.reclaimed.filter(r=>r.claimant_phone_number===u.phone_number).sort((a,b)=>D(b.reclaimed_time)-D(a.reclaimed_time));
  const reclaimedCnt = mine.length;
  return `
  <div class="page-head"><div><h2>Profile</h2></div></div>
  <div class="card row" style="gap:28px;align-items:center;padding:26px">
    <div class="avatar">${esc(u.user_name[0])}</div>
    <div style="flex:1;min-width:240px">
      <h2 style="margin-bottom:14px">${esc(u.user_name)}</h2>
      <dl class="kv"><dt>電子郵件</dt><dd>${esc(u.email)}</dd><dt>電話號碼</dt><dd>${esc(u.phone_number)}</dd></dl>
    </div>
    <div class="profile-actions"><button class="btn" id="edit-profile">編輯資料</button><button class="btn" id="change-pw">修改密碼</button><button class="btn danger" id="delete-account">刪除帳號</button></div>
  </div>
  <div class="grid stat-row" style="margin-top:16px">
    <a class="stat" href="#/m/tracks" style="text-decoration:none"><div class="l">追蹤中</div><div class="n">${tracks.filter(t=>t.status==='active').length}</div></a>
    <a class="stat" href="#/m/orders" style="text-decoration:none"><div class="l">待付款預約</div><div class="n">${sales.filter(s=>s.status==='pending_payment').length}</div></a>
    <div class="stat"><div class="l">曾領回物品</div><div class="n">${reclaimedCnt}</div></div>
  </div>
  <h3 class="sec-title">找回紀錄</h3>
  ${mine.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>物品</th><th>拾獲地點</th><th>保管單位</th><th>領回時間</th></tr></thead>
    <tbody>${mine.map(r=>{ const it = item(r.item_id); return `<tr data-href="#/item/${it.item_id}">
      <td><a href="#/item/${it.item_id}"><b>${ico(typ(it.type_id))} ${esc(it.name)}</b></a></td>
      <td>${esc(bld(it.found_building_id).name)} ${esc(it.found_floor||'')}</td>
      <td>${esc(usr(it.authority_id).user_name)}</td><td>${fmt(r.reclaimed_time)}</td></tr>`; }).join('')}</tbody></table></div>`
  : `<div class="empty">沒有找回紀錄</div>`}`;
}
bind['m/profile'] = () => {
  document.querySelectorAll('.item-table tr[data-href]').forEach(tr=>tr.onclick = e => { if(!e.target.closest('a')) go(tr.dataset.href); });
  /* 刪除帳號（DELETE /api/me）：soft delete，users.status = deleted，之後拒絕登入 */
  $('#delete-account').onclick = () => { const u = usr(meId());
    modal('刪除帳號', `<p>確定要刪除「${esc(u.user_name)}」的帳號嗎？刪除後將無法再登入。</p>
      <label class="field">請輸入「刪除」以確認<input name="confirm" required autocomplete="off"></label>`, fd=>{
      if(fd.confirm.trim() !== '刪除'){ toast('請輸入「刪除」以確認'); return false; }
      u.status = 'deleted'; saveDB(); location.href = 'guest.html#/';
      return false;
    }, '刪除帳號');
  };
  /* 修改密碼（PUT /api/me/password：old_passwd、new_passwd） */
  $('#change-pw').onclick = () => { const u = usr(meId());
    modal('修改密碼', `<div class="form-grid pw-grid">
      <label class="field">目前密碼<input type="password" name="old_passwd" required autocomplete="current-password"><small class="err" data-err="old_passwd"></small></label>
      <label class="field">新密碼<input type="password" name="new_passwd" required autocomplete="new-password"><small class="hint">至少 8 個字元，且不可與目前密碼相同</small><small class="err" data-err="new_passwd"></small></label>
      <label class="field">確認新密碼<input type="password" name="new_passwd2" required autocomplete="new-password"><small class="err" data-err="new_passwd2"></small></label></div>`, (fd, f)=>{
      const err = {};
      if(u.passwd && fd.old_passwd !== u.passwd) err.old_passwd = '目前密碼不正確';
      if(fd.new_passwd.length < 8) err.new_passwd = '新密碼至少 8 個字元';
      else if(fd.new_passwd === fd.old_passwd) err.new_passwd = '新密碼不可與目前密碼相同';
      if(fd.new_passwd2 !== fd.new_passwd) err.new_passwd2 = '兩次輸入的新密碼不一致';
      if(!showErrors(f, err)) return false;
      u.passwd = fd.new_passwd; toast('密碼已更新');
    }, '更新密碼');
  };
  $('#edit-profile').onclick = () => { const u = usr(meId());
    modal('編輯個人資料', `<div class="form-grid">
      <label class="field">使用者名稱<input name="user_name" value="${esc(u.user_name)}" required maxlength="20"></label>
      <label class="field">電話號碼<input name="phone_number" value="${esc(u.phone_number)}" required></label>
      <label class="field">電子郵件<input type="email" name="email" value="${esc(u.email)}" required></label></div>`, fd=>{
      const phone = normPhone(fd.phone_number);
      if(!/^[0-9]+$/.test(phone)){ toast('電話號碼只能包含數字'); return false; }
      if(DB.users.some(x=>x!==u && (x.email===fd.email || x.phone_number===phone))){ toast('電話或 Email 已被使用'); return false; }
      Object.assign(u,{user_name:fd.user_name, phone_number:phone, email:fd.email}); toast('已更新');
    }, '儲存');
  };
};

function trackMatches(t, it){
  if(t.types.length && !t.types.includes(it.type_id)) return false;
  if(t.buildings.length && !t.buildings.includes(it.found_building_id)) return false;
  if(t.keywords.length && !t.keywords.some(k=>(it.name+it.description).toLowerCase().includes(k.toLowerCase()))) return false;
  if(t.colors.length && !t.colors.some(c=>it.colors.includes(c))) return false;
  return true;
}
/* 失物追蹤說明（依 LostAndFound_report 1.1.3）：開頭一句＋四張小卡，每張用列點 */
const TRACK_TIPS = [
  ['設定條件', ['可指定物品類別、拾獲建築物、顏色與關鍵字']],
  ['比對與通知', ['系統每天 18:00 比對當天新登記的拾獲物', '符合的物品整合成一封信，寄到你帳號的電子郵件']],
  ['追蹤期間', ['從建立日的隔天起算，期間內可隨時暫停或恢復']],
]
function trackSteps(){
  return `<section class="track-guide" aria-label="失物追蹤說明">
    <ol class="tg-cards">${TRACK_TIPS.map(([t, pts], i)=>`<li class="tg-card">
      <h4><span class="tg-num">${i+1}</span>${t}</h4>
      <ul>${pts.map(x=>`<li>${x}</li>`).join('')}</ul></li>`).join('')}</ol>
  </section>`;
}
function mTracks(){
  const tracks = DB.tracks.filter(t=>t.user_id===meId()).sort((a,b)=>D(b.created_at)-D(a.created_at));
  return `
  <div class="page-head"><div><h2>失物追蹤</h2><p>在<a href="#/items">拾獲物清單</a>上沒有看到你的東西？可能還沒有人撿到或登記。建立追蹤後，之後有符合條件的拾獲物登記時，系統會寄信通知你。</p></div>
    <div class="row"><button class="btn primary" id="new-track">＋ 建立追蹤</button></div></div>
  ${trackSteps()}
  ${tracks.length ? `<div class="table-wrap"><table class="item-table track-table">
    <thead><tr><th>追蹤</th><th>類別</th><th>建築物</th><th>關鍵字</th><th>顏色</th><th>期間</th><th>通知紀錄</th><th>狀態</th><th></th></tr></thead>
    <tbody>${tracks.map(t=>{
      const ns = DB.notifications.filter(n=>n.track_id===t.track_id).sort((a,b)=>D(b.notify_date)-D(a.notify_date));
      const any = '<span class="tk-any">不限</span>';
      return `<tr>
      <td><span class="tk-id">${esc(t.track_id)}</span></td>
      <td>${t.types.length?`<div class="row small">${t.types.map(id=>`<span class="chip">${esc(typ(id).name)}</span>`).join('')}</div>`:any}</td>
      <td>${t.buildings.length?`<div class="row small">${t.buildings.map(b=>`<span class="chip tk-bld">${esc(bld(b).name)}</span>`).join('')}</div>`:any}</td>
      <td>${t.keywords.length?`<div class="row small">${t.keywords.map(k=>`<span class="chip tk-kw">#${esc(k)}</span>`).join('')}</div>`:any}</td>
      <td>${t.colors.length?`<div class="row small">${colorChips(t.colors)}</div>`:any}</td>
      <td>${fmtD(t.created_at)}<div class="muted small">至 ${fmtD(t.expires_at)}</div></td>
      <td>${ns.length?ns.map(n=>`<div><a href="#/item/${n.item_id}">${esc(item(n.item_id).name)}</a><div class="muted small">${fmt(n.notify_date)}</div></div>`).join(''):'<span class="tk-any">尚無</span>'}</td>
      <td>${tag(t.status)}</td>
      <td><div class="row" style="flex-wrap:nowrap">${['active','paused'].includes(t.status)?`<button class="btn sm" data-edit="${t.track_id}">編輯</button><button class="btn sm" data-toggle="${t.track_id}">${t.status==='active'?'暫停':'恢復'}</button>`:''}<button class="btn sm danger" data-del="${t.track_id}">刪除</button></div></td>
    </tr>`;}).join('')}</tbody></table></div>` : `<div class="empty">還沒有追蹤條件，按右上角「建立追蹤」開始。</div>`}`;
}
/* 追蹤到期：建立日（臺北時間）隔天起算 duration_days 天，到期日 00:00（API 第 5 節） */
const trackExpiry = (created, days) => { const e = new Date(created); e.setHours(0,0,0,0); e.setDate(e.getDate()+1+Number(days)); return e; };
const trackDays = t => { const c = new Date(t.created_at); c.setHours(0,0,0,0); return Math.round((D(t.expires_at) - c)/DAY) - 1; };
/* 建立（POST /api/me/tracks）與修改（PUT /api/me/tracks/{id}）共用表單；修改後 expires_at 仍以原 created_at 計算 */
function trackModal(t){
  if(t && !['active','paused'].includes(t.status)) return handleApiError(new ApiError(409, {message:'已到期或已找到的追蹤不可修改', code:'TRACK_EXPIRED'}));
  const has = (arr, v) => t ? arr.includes(v) : false, ck = (name, v, label) => `<label><input type="checkbox" name="${name}" value="${v}"${has(t?.[{t:'types',b:'buildings'}[name]]||[], v)?' checked':''}>${label}</label>`;
  modal(t ? `修改追蹤條件：${esc(t.track_id)}` : '建立失物追蹤', `
    <div class="form-grid">
      <label class="field">追蹤天數（建立日隔天起算）<input type="number" name="days" min="1" max="180" value="${t ? trackDays(t) : 30}" required></label>
    </div>
    ${t ? '<p class="muted small" style="margin:8px 0 0">已通知過的物品會保留在通知紀錄中；新條件只用於之後新登記的物品。</p>' : ''}
    <div class="field" style="margin-top:12px">物品類別（可複選，不選代表不限）<div class="checks">${DB.types.map(x=>ck('t', x.type_id, esc(x.name))).join('')}</div></div>
    <label class="field" style="margin-top:12px">關鍵字（以逗號分隔）<input name="kw" value="${esc((t?.keywords||[]).join(', '))}" placeholder="例如：摺疊, 小熊吊飾"></label>
    <div class="field" style="margin-top:12px">拾獲建築物（可複選，不選代表不限）<div class="checks">${DB.buildings.map(x=>ck('b', x.building_id, esc(x.name))).join('')}</div></div>
    <div class="field" style="margin-top:12px">顏色（可複選，不選代表不限）${colorChecks('c', t?.colors||[])}</div>`,
  fd=>{
    const cond = {types:fd._all.getAll('t'), buildings:fd._all.getAll('b'), keywords:fd.kw.split(/[,，]/).map(x=>x.trim()).filter(Boolean), colors:fd._all.getAll('c')};
    if(t){ Object.assign(t, cond, {expires_at:trackExpiry(t.created_at, fd.days).toISOString()}); toast('已更新追蹤條件'); return; }
    const created = tick();
    DB.tracks.push({track_id:nextId(DB.tracks,'track_id','TR'), user_id:meId(), created_at:created.toISOString(), expires_at:trackExpiry(created, fd.days).toISOString(), status:'active', ...cond});
    toast('已建立追蹤');
  }, t ? '儲存' : '建立');
}
bind['m/tracks'] = () => {
  $('#new-track').onclick = () => trackModal();
  document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>trackModal(DB.tracks.find(x=>x.track_id===b.dataset.edit)));
  document.querySelectorAll('[data-toggle]').forEach(b=>b.onclick=()=>{ const t=DB.tracks.find(x=>x.track_id===b.dataset.toggle); t.status = t.status==='active'?'paused':'active'; render(); });
  document.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>modal('刪除追蹤', `<p>確定要刪除 ${esc(b.dataset.del)} 嗎？相關通知紀錄也會一併刪除。</p>`, ()=>{
    DB.tracks = DB.tracks.filter(x=>x.track_id!==b.dataset.del);
    DB.notifications = DB.notifications.filter(x=>x.track_id!==b.dataset.del); toast('已刪除');
  }, '刪除'));
};

function mOrders(q){
  const tab = q.tab || 'pending_payment';
  const mine = DB.sales.filter(s=>s.buyer_user_id===meId()).sort((a,b)=>D(b.order_time)-D(a.order_time));
  const list = mine.filter(s=>s.status===tab);
  return `
  <div class="page-head"><div><h2>我的預約與交易</h2><p>預約成立後 7 天內需至保管單位完成付款與取貨。</p></div></div>
  <div class="tabs">${Object.entries(SALE_STATUS).map(([k,l])=>`<button class="${tab===k?'on':''}" data-tab="${k}">${l}<span class="count">${mine.filter(s=>s.status===k).length}</span></button>`).join('')}</div>
  ${list.length ? `<div class="grid">${list.map(s=>{
    const x = DB.sellingItems.find(si=>si.item_id===s.item_id && si.session_id===s.session_id), ss = sess(s.session_id), dl = payDeadline(s);
    const left = Math.ceil((dl-NOW)/DAY);
    return `<div class="card row" style="border-left:5px solid var(--accent);gap:18px">
      <div class="photo" style="width:96px;font-size:34px">${ico(typ(item(s.item_id).type_id))}</div>
      <div style="flex:1;min-width:200px">
        <div class="row"><b class="ord-name">${esc(x.selling_name)}</b>${tag(s.status)}</div>
        <dl class="ord-kv">
          <dt>販售場次</dt><dd>${esc(sessLabel(ss))}</dd>
          <dt>付款取貨</dt><dd>${esc(usr(ss.authority_id).user_name)}</dd>
          <dt>下單時間</dt><dd>${fmt(s.order_time)}</dd>
          ${s.status==='pending_payment'?`<dt>付款期限</dt><dd><b>${fmt(dl)}</b><span class="ord-left">剩 ${left} 天</span></dd>`:''}
          ${s.pickup_time?`<dt>取貨時間</dt><dd>${fmt(s.pickup_time)}</dd>`:''}
        </dl>
      </div>
      <span class="price">NT$ ${x.price}</span>
      ${s.status==='pending_payment'?`<button class="btn danger" data-cancel="${s.sale_id}">取消預約</button>`:''}
    </div>`;}).join('')}</div>` : `<div class="empty">沒有「${SALE_STATUS[tab]}」的交易。</div>`}`;
}
bind['m/orders'] = () => {
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go('#/m/orders?tab='+b.dataset.tab));
  document.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>modal('取消預約', '<p>確定要取消這筆預約嗎？取消後物品會重新開放其他人預約。</p>', ()=>{
    cancelSale(DB.sales.find(s=>s.sale_id===b.dataset.cancel), 'cancelled'); toast('已取消預約');
  }, '取消預約'));
};
