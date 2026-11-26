/* =====================================================================
   Admin
   ===================================================================== */
function adDash(){
  const role = r => DB.users.filter(u=>u.role===r).length;
  const cnt = s => DB.items.filter(i=>i.current_status===s).length;
  const max = Math.max(...Object.keys(STATUS).map(cnt), 1);
  const recent = [...DB.itemStatus].sort((a,b)=>D(b.last_update_time)-D(a.last_update_time)).slice(0,10);
  const pendingSales = DB.sales.filter(s=>s.status==='pending_payment');
  const dupRisk = DB.items.filter(i=>DB.sales.filter(s=>s.item_id===i.item_id && s.status==='pending_payment').length>1);
  return `
  <div class="page-head"><div><h2>管理總覽</h2><p>平台整體狀況與資料完整性檢查</p></div></div>
  <div class="grid g4">
    <div class="stat"><div class="l">Member</div><div class="n">${role('member')}</div></div>
    <div class="stat"><div class="l">Authority</div><div class="n">${role('authority')}</div></div>
    <div class="stat"><div class="l">拾獲物總數</div><div class="n">${DB.items.length}</div></div>
    <div class="stat"><div class="l">有效追蹤</div><div class="n">${DB.tracks.filter(t=>t.status==='active').length}</div></div>
  </div>
  <div class="grid g2" style="margin-top:16px">
    <div class="card"><h3 style="margin-bottom:12px">全平台物品狀態</h3>
      ${Object.keys(STATUS).map(s=>`<div class="bar-row"><span>${STATUS[s]}</span><div class="bar"><i style="width:${cnt(s)/max*100}%"></i></div><b>${cnt(s)}</b></div>`).join('')}
    </div>
    <div class="card"><h3 style="margin-bottom:12px">資料完整性檢查</h3>
      <div class="row small" style="padding:6px 0;border-bottom:1px solid var(--line)"><span>同一物品重複有效預約</span><span class="spacer"></span>${dupRisk.length?`<b style="color:var(--danger)">${dupRisk.length} 筆</b>`:'<span class="tag">正常</span>'}</div>
      <div class="row small" style="padding:6px 0;border-bottom:1px solid var(--line)"><span>role=authority 但缺 AUTHORITIES 紀錄</span><span class="spacer"></span>${(n=>n?`<b style="color:var(--danger)">${n} 筆</b>`:'<span class="tag">正常</span>')(DB.users.filter(u=>u.role==='authority'&&!DB.authorities.some(a=>a.user_id===u.user_id)).length)}</div>
      <div class="row small" style="padding:6px 0;border-bottom:1px solid var(--line)"><span>overdue_action=sell 但缺 SELL_RULE</span><span class="spacer"></span>${(n=>n?`<b style="color:var(--danger)">${n} 筆</b>`:'<span class="tag">正常</span>')(DB.types.filter(t=>t.overdue_action==='sell'&&!rule(t.type_id)).length)}</div>
      <div class="row small" style="padding:6px 0"><span>進行中的待付款交易</span><span class="spacer"></span><b>${pendingSales.length}</b></div>
    </div>
  </div>
  <div class="card" style="margin-top:16px"><h3 style="margin-bottom:12px">最近狀態變更紀錄</h3>
    <div class="table-wrap" style="border:none"><table><thead><tr><th>時間</th><th>物品</th><th>保管單位</th><th>狀態</th></tr></thead>
    <tbody>${recent.map(r=>{const it=item(r.item_id); return `<tr><td>${fmt(r.last_update_time)}</td><td><a href="#/item/${it.item_id}">${esc(it.name)}</a></td><td>${esc(usr(it.authority_id).user_name)}</td><td>${tag(r.status)}</td></tr>`;}).join('')}</tbody></table></div>
  </div>`;
}

function adUsers(q){
  const kw = (q.kw||'').toLowerCase(), r = q.role||'';
  const list = DB.users.filter(u=>(!r||u.role===r) && (!kw || (u.user_id+u.user_name+u.email+u.phone_number).toLowerCase().includes(kw)));
  return `
  <div class="page-head"><div><h2>使用者管理</h2><p>管理帳號角色與官方帳號所屬建築物</p></div></div>
  <form class="row" id="ufilter" style="margin-bottom:14px">
    <input name="kw" value="${esc(q.kw||'')}" placeholder="搜尋 ID、名稱、Email、電話" style="padding:8px 12px;border:1px solid var(--line);border-radius:8px;flex:1;min-width:200px">
    <select name="role" style="padding:8px;border:1px solid var(--line);border-radius:8px">${opt('','全部角色',r)}${['member','authority','admin'].map(x=>opt(x,x,r)).join('')}</select>
    <button class="btn primary">搜尋</button>
  </form>
  <div class="table-wrap"><table>
    <thead><tr><th>ID</th><th>名稱</th><th>Email</th><th>電話</th><th>角色</th><th>所屬建築物（Authority）</th></tr></thead>
    <tbody>${list.map(u=>{ const a = DB.authorities.find(x=>x.user_id===u.user_id);
      return `<tr><td>${u.user_id}</td><td>${esc(u.user_name)}</td><td>${esc(u.email)}</td><td>${esc(u.phone_number)}</td>
      <td><select data-role-of="${u.user_id}">${['member','authority','admin'].map(x=>opt(x,x,u.role)).join('')}</select></td>
      <td>${u.role==='authority'?`<select data-bld-of="${u.user_id}">${bldOptions(a&&a.building_id, a?'':'（請選擇）')}</select>`:'<span class="muted">—</span>'}</td></tr>`;}).join('')}</tbody>
  </table></div>`;
}
bind['ad/users'] = () => {
  $('#ufilter').onsubmit = e => { e.preventDefault(); const p = new URLSearchParams(); for(const [k,v] of new FormData(e.target)) if(v) p.set(k,v); go('#/ad/users'+(p.toString()?'?'+p:'')); };
  document.querySelectorAll('[data-role-of]').forEach(s=>s.onchange=()=>{
    const u = usr(s.dataset.roleOf);
    if(u.role==='authority' && s.value!=='authority'){
      if(DB.items.some(i=>i.authority_id===u.user_id) || DB.sessions.some(x=>x.authority_id===u.user_id)){ toast('此 Authority 仍保管物品或擁有場次，無法變更（RESTRICT）'); s.value='authority'; return; }
      DB.authorities = DB.authorities.filter(a=>a.user_id!==u.user_id);
    }
    if(s.value==='authority' && !DB.authorities.some(a=>a.user_id===u.user_id)) DB.authorities.push({user_id:u.user_id, building_id:DB.buildings[0].building_id});
    u.role = s.value; render(); toast(`${u.user_name} 角色已改為 ${u.role}`);
  });
  document.querySelectorAll('[data-bld-of]').forEach(s=>s.onchange=()=>{ DB.authorities.find(a=>a.user_id===s.dataset.bldOf).building_id = s.value; toast('已更新所屬建築物'); });
};

function adBuildings(){
  const used = id => DB.items.some(i=>i.found_building_id===id) || DB.authorities.some(a=>a.building_id===id);
  return `
  <div class="page-head"><div><h2>建築物管理</h2></div><button class="btn primary" id="new-bld">＋ 新增建築物</button></div>
  <div class="table-wrap"><table>
    <thead><tr><th>ID</th><th>名稱</th><th>所屬院系</th><th>拾獲物數</th><th>Authority 數</th><th></th></tr></thead>
    <tbody>${DB.buildings.map(b=>`<tr><td>${b.building_id}</td>
      <td><input data-bf="name" data-b="${b.building_id}" value="${esc(b.name)}"></td>
      <td><input data-bf="department" data-b="${b.building_id}" value="${esc(b.department||'')}"></td>
      <td>${DB.items.filter(i=>i.found_building_id===b.building_id).length}</td>
      <td>${DB.authorities.filter(a=>a.building_id===b.building_id).length}</td>
      <td><button class="btn sm danger" data-delb="${b.building_id}" ${used(b.building_id)?'disabled title="仍被物品或 Authority 參考（RESTRICT）"':''}>刪除</button></td></tr>`).join('')}</tbody>
  </table></div>`;
}
bind['ad/buildings'] = () => {
  document.querySelectorAll('[data-bf]').forEach(i=>i.onchange=()=>{ DB.buildings.find(b=>b.building_id===i.dataset.b)[i.dataset.bf] = i.value; toast('已儲存'); });
  document.querySelectorAll('[data-delb]').forEach(b=>b.onclick=()=>{ DB.buildings = DB.buildings.filter(x=>x.building_id!==b.dataset.delb); DB.tracks.forEach(t=>t.buildings=t.buildings.filter(x=>x!==b.dataset.delb)); render(); toast('已刪除'); });
  $('#new-bld').onclick = () => modal('新增建築物', `<div class="form-grid"><label class="field">名稱<input name="name" required maxlength="100"></label><label class="field">所屬院系<input name="department" value="其他" maxlength="50"></label></div>`, fd=>{
    DB.buildings.push({building_id:nextId(DB.buildings,'building_id','BD',3), name:fd.name, department:fd.department||'其他', x:null, y:null}); toast('已新增');
  }, '新增');
};

function adTypes(){
  return `
  <div class="page-head"><div><h2>物品類別管理</h2><p>修改規則只影響尚未完成最終處理的物品；已領回、已售出、已丟棄的結果不會被覆寫。</p></div><button class="btn primary" id="new-type">＋ 新增類別</button></div>
  <div class="table-wrap"><table>
    <thead><tr><th>ID</th><th>圖示</th><th>名稱</th><th>最長招領天數</th><th>逾期處理</th><th>物品數</th></tr></thead>
    <tbody>${DB.types.map(t=>`<tr><td>${t.type_id}</td><td style="font-size:20px">${ico(t)}</td>
      <td><input data-tf="name" data-t="${t.type_id}" value="${esc(t.name)}"></td>
      <td><input type="number" min="1" data-tf="max_claim_days" data-t="${t.type_id}" value="${t.max_claim_days}"></td>
      <td><select data-tf="overdue_action" data-t="${t.type_id}">${overdueOpts(t.overdue_action)}</select></td>
      <td>${DB.items.filter(i=>i.type_id===t.type_id).length}</td></tr>`).join('')}</tbody>
  </table></div>`;
}
bind['ad/types'] = () => {
  document.querySelectorAll('[data-tf]').forEach(i=>i.onchange=()=>{
    const t = typ(i.dataset.t), f = i.dataset.tf;
    if(f==='name' && DB.types.some(x=>x!==t && x.name===i.value)){ toast('類別名稱不可重複（UNIQUE）'); i.value=t.name; return; }
    t[f] = f==='max_claim_days' ? Number(i.value) : i.value;
    if(f==='overdue_action'){
      if(i.value==='sell' && !rule(t.type_id)) DB.sellRules.push({type_id:t.type_id, max_preserve_days:60});
      if(i.value!=='sell') DB.sellRules = DB.sellRules.filter(r=>r.type_id!==t.type_id);
    }
    toast('已儲存' + (f==='overdue_action'?'（已同步 SELL_RULE）':''));
  });
  $('#new-type').onclick = () => modal('新增物品類別', `<div class="form-grid">
    <label class="field">名稱<input name="name" required maxlength="50"></label>
    <label class="field">圖示（emoji）<input name="icon" value="📦" maxlength="4"></label>
    <label class="field">最長招領天數<input type="number" name="days" min="1" value="30" required></label>
    <label class="field">逾期處理<select name="action">${overdueOpts('sell')}</select></label>
    <label class="field">最長存放天數（販售類）<input type="number" name="preserve" min="1" value="60"></label></div>`, fd=>{
    if(DB.types.some(x=>x.name===fd.name)){ toast('類別名稱不可重複'); return false; }
    const id = nextId(DB.types,'type_id','TYPE',2);
    DB.types.push({type_id:id, name:fd.name, icon:fd.icon||'📦', max_claim_days:Number(fd.days), overdue_action:fd.action});
    if(fd.action==='sell') DB.sellRules.push({type_id:id, max_preserve_days:Number(fd.preserve)});
    toast('已新增');
  }, '新增');
};

function adRules(){
  return `
  <div class="page-head"><div><h2>販售規則管理</h2><p>僅「逾期處理＝販售」的類別有販售規則。最長存放天數自登記日起算，超過仍未售出即轉為待丟棄。</p></div></div>
  <div class="table-wrap"><table>
    <thead><tr><th>類別</th><th>最長招領天數</th><th>最長存放天數</th><th>目前逾期待處理</th><th>販售中 / 待販售</th></tr></thead>
    <tbody>${DB.sellRules.map(r=>{ const t = typ(r.type_id), its = DB.items.filter(i=>i.type_id===r.type_id);
      return `<tr><td>${ico(t)} ${esc(t.name)}</td><td>${t.max_claim_days}</td>
      <td><input type="number" min="1" data-rule="${r.type_id}" value="${r.max_preserve_days}" style="max-width:110px"></td>
      <td>${its.filter(i=>i.current_status==='overdue_pending').length}</td><td>${its.filter(i=>['selling','pending_sale'].includes(i.current_status)).length}</td></tr>`;}).join('')}</tbody>
  </table></div>
  <p class="muted small" style="margin-top:10px">要新增販售規則，請到「物品類別管理」把逾期處理改為「販售」。</p>`;
}
bind['ad/rules'] = () => document.querySelectorAll('[data-rule]').forEach(i=>i.onchange=()=>{
  const r = rule(i.dataset.rule);
  if(Number(i.value) < typ(r.type_id).max_claim_days){ toast('最長存放天數不應小於招領天數'); i.value=r.max_preserve_days; return; }
  r.max_preserve_days = Number(i.value); toast('已儲存');
});
