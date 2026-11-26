/* =====================================================================
   訪客（Guest）：公開頁面，四個角色頁面都會載入
   首頁、依地點、依類別、拾獲物清單、物品頁、拍賣會
   ===================================================================== */
function pageHome(){
  return `
  <section class="hero home">
    <div class="home-brand">
      <div class="home-heading">
        <h1 class="home-title">NTU Lost &amp; Found<svg class="home-ticks" viewBox="0 0 40 34" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round"><path d="M6 4 4 13"/><path d="M19 9l-6 8"/><path d="M33 19l-9 4"/></g></svg></h1>
        <p class="home-tagline">選課不一定選得到，但失物一定找得到！</p>
      </div>
      <div class="mascot-wrap" aria-hidden="true">
        <img class="spark s1" src="assets/float-umbrella.png" alt=""><img class="spark s2" src="assets/float-keys.png" alt=""><img class="spark s3" src="assets/float-headphones.png" alt=""><img class="spark s4" src="assets/float-badge.png" alt="">
        <img class="mascot" src="assets/mascot.png" alt="">
      </div>
    </div>
    <form class="home-search" id="home-search" role="search">
      <div class="searchbox">
        <input name="kw" placeholder="輸入物品名稱或特徵，例如：藍色雨傘、學生證" aria-label="查詢拾獲物">
        <button class="btn primary">查詢</button>
      </div>
      <div class="home-filters">
        <label class="hf"><span>類別</span><select name="type">${typeOptions('','全部類別')}</select></label>
        <label class="hf"><span>拾獲建築物</span><select name="building">${bldOptions('','全部建築物')}</select></label>
        <label class="hf"><span>樓層</span><select name="floor">${opt('','全部樓層')}${floorList().map(f=>opt(f,f)).join('')}</select></label>
        <label class="hf"><span>顏色</span><select name="color">${opt('','全部顏色')}${itemColors().map(c=>opt(c,c)).join('')}</select></label>
        <div class="hf hf-range"><span>拾獲日期</span><div class="hf-dates"><input type="date" name="from" aria-label="拾獲日期（起）"><i aria-hidden="true">–</i><input type="date" name="to" aria-label="拾獲日期（迄）"></div></div>
      </div>
    </form>
    <nav class="qcards" aria-label="快速查詢">
      <a class="qcard qcard--place" href="#/map">
        <span class="qcard-text">
          <b class="qcard-title">依地點快速查詢</b>
          <span class="qcard-sub">從校園地圖開始，尋找遺失物品。</span>
          <svg class="qcard-arrow" viewBox="0 0 28 14" aria-hidden="true"><path d="M1 7h24M19 1.5 25.5 7 19 12.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </span>
        <img class="qcard-art" src="assets/home/find-by-place.png" alt="" loading="lazy">
      </a>
      <a class="qcard qcard--item" href="#/types">
        <span class="qcard-text">
          <b class="qcard-title">依物品類別快速查詢</b>
          <span class="qcard-sub">透過分類查詢，找回遺失物品。</span>
          <svg class="qcard-arrow" viewBox="0 0 28 14" aria-hidden="true"><path d="M1 7h24M19 1.5 25.5 7 19 12.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </span>
        <img class="qcard-art" src="assets/home/find-by-item.png" alt="" loading="lazy">
      </a>
    </nav>
  </section>
  <section class="news" aria-labelledby="news-title">
    <div class="news-head">
      <h2 id="news-title">最新公告</h2>
    </div>
    <ul class="news-list">
      ${[...ANNOUNCEMENTS].sort((a,b)=>b.date.localeCompare(a.date)).map(n=>{
        const inner = `<span class="news-tag news-tag--${{'拍賣':'sale','提醒':'tip','系統':'sys'}[n.tag]||'sys'}">${esc(n.tag)}</span>
          <time class="news-date" datetime="${n.date}">${fmtD(n.date)}</time>
          <span class="news-text"><b>${esc(n.title)}</b><span>${esc(n.body)}</span></span>`;
        return `<li>${n.href ? `<a class="news-item" href="${n.href}">${inner}<span class="news-go" aria-hidden="true">→</span></a>` : `<div class="news-item">${inner}</div>`}</li>`;
      }).join('')}
    </ul>
  </section>
  <footer class="site-footer">
    <div class="sf-brand">
      <a class="sf-logo" href="#/"><img src="assets/logo.png" alt=""><b>NTU Lost &amp; Found</b></a>
      <span>© ${NOW.getFullYear()} NTU Lost &amp; Found 臺大整合式失物招領平台</span>
      <span>聯絡信箱：<a class="sf-mail" href="mailto:NTU_bridge_trial11@demogfe.com">NTU_bridge_trial11@demogfe.com</a></span>
    </div>
    <p class="sf-slogan">PICK UP · KEEP SAFE · REUNITE</p>
    <nav class="sf-links" aria-label="頁尾連結">
      <a href="#/map" aria-label="依地點查詢" title="依地點查詢"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/></svg></a>
      <a href="#/types" aria-label="依類別查詢" title="依類別查詢"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg></a>
      <a href="https://github.com/Linnea0717/NTU-Lost_and_Found" target="_blank" rel="noopener" aria-label="GitHub" title="GitHub"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 19c-4 1.3-4-2-6-2.5m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12 12 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg></a>
    </nav>
  </footer>`;
}
bind.home = () => {
  /* 首頁搜尋：關鍵字＋篩選條件（與拾獲物清單相同） → 拾獲物清單 */
  $('#home-search').onsubmit = e => { e.preventDefault();
    const p = new URLSearchParams();
    for(const [k,v] of new FormData(e.target)){ const val = String(v).trim(); if(val) p.set(k, val); }
    go('#/items' + (p.toString() ? '?'+p : ''));
  };
  /* 已選條件的欄位加上 is-set 樣式 */
  const mark = () => document.querySelectorAll('.home-filters .hf').forEach(hf =>
    hf.classList.toggle('is-set', [...hf.querySelectorAll('select,input')].some(el => el.value)));
  $('#home-search').addEventListener('input', mark); $('#home-search').addEventListener('change', mark);
};

/* 地圖圖例：對應 assets/ntu-map.webp 的配色 */
const MAP_LEGEND = [['#F7C9CB','行政單位'],['#F9C08C','教學館／圖書館'],['#FBE39A','系所與研究單位'],['#CFEBDD','學生活動中心／餐廳'],['#D9CCE6','學生宿舍'],['#E1EDCB','草地／農場']];
const campusLegend = () => `<div class="campus-legend">${MAP_LEGEND.map(([c,l])=>`<span><i style="background:${c}"></i>${l}</span>`).join('')}</div>`;
/* 地圖文字層（底圖沒有文字）：座標為 1515×1038 */
const MAP_LABELS = [   /* [文字, x, y, 旋轉角度, 樣式]：x、y 為道路中心線上的點 */
  ['新生南路',414,301,-80,'road'],['辛亥路',950,150,0,'road'],['辛亥路',1289,264,44,'road'],['基隆路',1012,648,-46,'road'],
  ['羅斯福路',508,753,52,'road'],['舟山路',761,606,-25,'lane'],['長興街',1285,586,40,'lane'],['椰林大道',600,490,0,'lane'],
  ['醉月湖',665,345,0,'water'],['運動場',488,250,0,'place'],['大門',338,520,0,'gate'],
];
/* 地標建築：在地圖上直接標名稱 */
const LANDMARKS = {BD014:'總圖書館', BD006:'普通教學館', BD011:'共同教學館', BD001:'綜合體育館', BD003:'新生教學館', BD013:'活大', BD025:'二活', BD301:'社科院'};
const campusLabels = () => `<svg class="campus-labels" viewBox="0 0 1515 1038" aria-hidden="true">${MAP_LABELS.map(([t,x,y,r,k])=>`<text class="ml-${k}" x="${x}" y="${y}" transform="rotate(${r} ${x} ${y})">${t}</text>`).join('')}</svg>`;
function pageMap(){
  const cnt = id => DB.items.filter(i=>i.found_building_id===id && i.current_status==='claiming').length;
  const total = DB.buildings.reduce((n,b)=>n+cnt(b.building_id),0);
  const pins = DB.buildings.filter(b=>b.x!=null).map(b=>{ const n=cnt(b.building_id);
    return `<a class="bpin ${n?'has':''}" data-b="${b.building_id}" style="left:${b.x}%;top:${b.y}%" href="#/items?building=${b.building_id}&status=claiming" aria-label="${esc(b.name)}，招領中 ${n} 件">
      ${n?`<span class="bpin-n">${n}</span>`:'<span class="bpin-dot"></span>'}<span class="bpin-tip">${esc(b.name)}${n?`・${n} 件`:''}</span></a>`; }).join('');
  const active = DB.buildings.filter(b=>cnt(b.building_id)).sort((a,b)=>cnt(b.building_id)-cnt(a.building_id));
  const groups = (active.length ? [['目前有招領物品', active]] : []).concat(bldGroups());
  const marks = Object.entries(LANDMARKS).map(([id,label])=>{ const b = bld(id); if(b.x==null) return '';
    return `<span class="blandmark ${cnt(id)?'below':''}" style="left:${b.x}%;top:${b.y}%">${esc(label)}</span>`; }).join('');
  const list = groups.map(([d,bs])=>`<div class="bgroup"><div class="bgroup-h">${esc(d)}</div>${bs.map(b=>{ const n=cnt(b.building_id);
    return `<a class="brow ${n?'':'zero'}" data-b="${b.building_id}" data-name="${esc(b.name)}" href="#/items?building=${b.building_id}&status=claiming"><span>${esc(b.name)}${b.x==null?'<span class="brow-off" title="地圖上未標示">・未標示</span>':''}</span><span class="brow-n">${n}</span></a>`; }).join('')}</div>`).join('');
  return `
  <div class="page-head"><div><h2>依地點快速查詢</h2><p>點選地圖上的標記或右側建築物，查看在該處拾獲、仍在招領中的物品。</p></div></div>
  <div class="campus">
    <div class="campus-map-wrap"><div class="campus-map" id="campus-map">
      <img src="assets/ntu-map.webp" alt="臺大校園 Q 版地圖" draggable="false">
      ${campusLabels()}
      ${marks}
      ${pins}
    </div></div>
    <aside class="campus-side">
      <input class="campus-search" id="bsearch" type="search" placeholder="搜尋建築物，例如：總圖、管一" aria-label="搜尋建築物">
      <label class="campus-toggle"><input type="checkbox" id="ball"> 在地圖上顯示所有建築</label>
      <div class="campus-list" id="blist">${list}<p class="muted small" id="bempty" hidden>找不到符合的建築物</p></div>
    </aside>
  </div>
  ${campusLegend()}
  <p class="muted small" style="margin-top:6px">標記數字為該建築物目前「招領中」的物品數，共 ${total} 件。地圖為示意，位置參考國立臺灣大學校園地圖。</p>`;
}
bind['map'] = () => {
  const map = $('#campus-map');
  $('#ball').onchange = e => map.classList.toggle('show-all', e.target.checked);
  $('#bsearch').oninput = e => { const k = e.target.value.trim().toLowerCase(); let any=false;
    document.querySelectorAll('#blist .brow').forEach(r=>{ const on = !k || r.dataset.name.toLowerCase().includes(k); r.hidden=!on; any ||= on; });
    document.querySelectorAll('#blist .bgroup').forEach(g=>g.hidden=![...g.querySelectorAll('.brow')].some(r=>!r.hidden));
    $('#bempty').hidden = any; };
  const hl = (id,on) => { const p = map.querySelector(`.bpin[data-b="${id}"]`); if(p){ p.classList.toggle('hl',on); if(on) p.scrollIntoView({block:'nearest',inline:'nearest'}); } };
  document.querySelectorAll('#blist .brow').forEach(r=>{ r.onmouseenter=r.onfocus=()=>hl(r.dataset.b,true); r.onmouseleave=r.onblur=()=>hl(r.dataset.b,false); });
};

function pageTypes(){
  return `
  <div class="page-head"><div><h2>依物品類別快速查詢</h2><p>選擇物品類別，查看目前招領中的物品。</p></div></div>
  <div class="grid type-grid">${DB.types.map(t=>{
    const n = DB.items.filter(i=>i.type_id===t.type_id && i.current_status==='claiming').length;
    return `<a class="type-card" href="#/items?type=${t.type_id}&status=claiming"><div class="ico">${ico(t)}</div><b>${esc(t.name)}</b><span class="muted small">招領中 ${n} 件</span></a>`;
  }).join('')}</div>`;
}

function filterItems(list, q){
  return list.filter(i=>{
    if(q.kw){ const k=q.kw.toLowerCase(); if(!(i.name+i.description+i.location_description+typ(i.type_id).name).toLowerCase().includes(k)) return false; }
    if(q.type && i.type_id!==q.type) return false;
    if(q.building && i.found_building_id!==q.building) return false;
    if(q.color && !i.colors.includes(q.color)) return false;
    if(q.floor && String(i.found_floor||'').toUpperCase()!==q.floor.toUpperCase()) return false;
    if(q.status && i.current_status!==q.status) return false;
    if(q.from && D(i.found_time) < D(q.from)) return false;
    if(q.to && D(i.found_time) > D(q.to+'T23:59')) return false;
    return true;
  }).sort((a,b)=>D(b.found_time)-D(a.found_time));
}
/* 線框圖：一排「目前篩選條件」＋「查詢框」，進階條件收在可展開區塊 */
const itemColors = () => [...new Set(DB.items.flatMap(i=>i.colors))];
function filterBar(q, statuses, base){
  const colors = itemColors();
  const adv = ['type','building','floor','color','status','from','to'].some(k=>q[k]);
  return `<form id="filter" class="filter-wrap">
    <div class="filter-row">
      <div class="filter-chips">${activeChips(q, base)}</div>
      <div class="filter-search">
        <input name="kw" value="${esc(q.kw||'')}" placeholder="查詢：名稱、描述、地點" aria-label="關鍵字查詢">
        <button class="btn primary sm">查詢</button>
      </div>
    </div>
    <details class="filter-more" ${adv?'open':''}>
      <summary>進階篩選</summary>
    <div class="form-grid">
      <label class="field">類別<select name="type">${typeOptions(q.type,'全部類別')}</select></label>
      <label class="field">拾獲建築物<select name="building">${bldOptions(q.building,'全部建築物')}</select></label>
      <label class="field">樓層<select name="floor">${opt('','全部樓層',q.floor)}${floorList().map(f=>opt(f,f,q.floor)).join('')}</select></label>
      <label class="field">顏色<select name="color">${opt('','全部顏色',q.color)}${colors.map(c=>opt(c,c,q.color)).join('')}</select></label>
      <label class="field">狀態<select name="status">${opt('','全部狀態',q.status)}${statuses.map(s=>opt(s,STATUS[s],q.status)).join('')}</select></label>
      <label class="field">拾獲日期（起）<input type="date" name="from" value="${esc(q.from||'')}"></label>
      <label class="field">拾獲日期（迄）<input type="date" name="to" value="${esc(q.to||'')}"></label>
    </div>
    <div class="row" style="margin-top:12px"><button class="btn primary">套用篩選</button><button type="button" class="btn" id="clear-filter">清除全部</button></div>
    </details>
  </form>`;
}
function activeChips(q, base){
  const L = {kw:v=>`關鍵字：${v}`, type:v=>`類別：${typ(v).name}`, building:v=>`建築：${bld(v).name}`, floor:v=>`樓層：${v}`, color:v=>`顏色：${v}`, status:v=>`狀態：${STATUS[v]}`, from:v=>`自 ${v}`, to:v=>`至 ${v}`};
  const cs = Object.entries(q).filter(([k,v])=>v && L[k]);
  const without = k => { const p = new URLSearchParams(q); p.delete(k); return base + (p.toString()?'?'+p:''); };
  return cs.length ? cs.map(([k,v])=>`<a class="chip chip-x" href="${without(k)}" title="移除此條件">${esc(L[k](v))}<span aria-hidden="true">×</span></a>`).join(' ') : '<span class="muted small">全部物品（未設定篩選條件）</span>';
}
function bindFilter(base){
  const f = $('#filter'); if(!f) return;
  f.onsubmit = e => { e.preventDefault(); const p = new URLSearchParams(); for(const [k,v] of new FormData(f)) if(v) p.set(k,v); go(base + (p.toString()?'?'+p:'')); };
  $('#clear-filter').onclick = () => go(base);
}

function pageItems(q){
  const list = filterItems(DB.items, q);
  return `
  <div class="page-head"><div><h2>拾獲物清單</h2><p>共 ${list.length} 件符合條件</p></div></div>
  ${filterBar(q, Object.keys(STATUS), '#/items')}
  ${list.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>物品</th><th>顏色</th><th>拾獲地點</th><th>拾獲時間</th><th>狀態</th></tr></thead>
    <tbody>${list.map(i=>`<tr data-href="#/item/${i.item_id}">
      <td><a href="#/item/${i.item_id}"><b>${ico(typ(i.type_id))} ${esc(i.name)}</b></a></td>
      <td><div class="row small">${colorChips(i.colors)}</div></td>
      <td>${esc(bld(i.found_building_id).name)} ${esc(i.found_floor||'')}<div class="muted small">${esc(i.location_description||'')}</div></td>
      <td>${fmt(i.found_time)}</td>
      <td>${tag(i.current_status)}</td>
    </tr>`).join('')}</tbody></table></div>`
  : `<div class="empty">沒有符合條件的物品。<a href="#/login">登入</a>後可以建立「失物追蹤」，有新物品時寄信通知你。</div>`}`;
}
bind.items = () => {
  bindFilter('#/items');
  document.querySelectorAll('.item-table tr[data-href]').forEach(tr=>tr.onclick = e => { if(!e.target.closest('a')) go(tr.dataset.href); });
};

/* 販售商品照片：有上傳照片用照片，否則用物品類別插圖（確保每件販售品都有圖） */
const salePhoto = (x, t) => x.photo_url ? `<img src="${esc(x.photo_url)}" alt="${esc(x.selling_name)}">` : ico(t);
/* 拾獲紀錄頁：只顯示 ITEM 資料表的欄位（外鍵以名稱呈現） */
function pageItem(id){
  const it = item(id);
  if(!it) return `<div class="empty">找不到物品 ${esc(id)}</div>`;
  const t = typ(it.type_id);
  return `
  <div class="page-head"><div><h2>${ico(t)} ${esc(it.name)}</h2><p>物品編號 ${esc(it.item_id)}</p></div></div>
  <div class="card item-record">
    <h3 style="margin-bottom:12px">拾獲紀錄</h3>
    <dl class="kv">
      <dt>物品名稱</dt><dd>${esc(it.name)}</dd>
      <dt>物品類別</dt><dd>${esc(t.name)}</dd>
      <dt>物品描述</dt><dd>${esc(it.description||'—')}</dd>
      <dt>拾獲時間</dt><dd>${fmt(it.found_time)}</dd>
      <dt>登記時間</dt><dd>${fmt(it.record_time)}</dd>
      <dt>拾獲建築物</dt><dd>${esc(bld(it.found_building_id).name)}</dd>
      <dt>拾獲樓層</dt><dd>${esc(it.found_floor||'—')}</dd>
      <dt>拾獲位置描述</dt><dd>${esc(it.location_description||'—')}</dd>
      <dt>保管單位</dt><dd>${esc(usr(it.authority_id).user_name)}</dd>
      <dt>目前狀態</dt><dd>${tag(it.current_status)}</dd>
    </dl>
  </div>`;
}

function pageSessions(){
  /* 只顯示進行中與尚未開始的場次（已結束不列出）；進行中在前，同組依開始時間排序 */
  const order = {live:0, upcoming:1};
  const list = DB.sessions.filter(s=>sessPhase(s)!=='ended')
    .sort((x,y)=>order[sessPhase(x)]-order[sessPhase(y)] || D(x.start_time)-D(y.start_time));
  return `
  <div class="page-head"><div><h2>拍賣會列表</h2><p>超過認領期限仍無人領回的物品，由保管單位以固定價格重新上架，定時開賣、先搶先得。</p></div></div>
  ${saleSteps()}
  ${list.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>場次</th><th>保管單位</th><th>開放時間</th><th>商品數</th><th>狀態</th></tr></thead>
    <tbody>${list.map(s=>{ const ph = sessPhase(s), n = DB.sellingItems.filter(x=>x.session_id===s.session_id).length;
      return `<tr data-href="#/session/${s.session_id}" class="${ph==='live'?'sess-live':''}">
      <td><a href="#/session/${s.session_id}"><b>${esc(s.title)}</b></a></td>
      <td>${esc(usr(s.authority_id).user_name)}<div class="muted small">${esc(authBld(s.authority_id).name)}</div></td>
      <td>${fmt(s.start_time)}<div class="muted small">至 ${fmt(s.end_time)}</div></td>
      <td>${n} 件</td>
      <td>${ph==='live' ? `<div class="live-cell"><span class="live-badge"><span class="sb-pulse" aria-hidden="true"></span>進行中</span><a class="live-cta" href="#/session/${s.session_id}"><span class="lc-time">剩 ${timeLeft(s.end_time)}</span><span class="lc-go">去逛逛 →</span></a></div>` : `<span class="tag tag-soon">${PHASE[ph]}</span>`}</td>
    </tr>`; }).join('')}</tbody></table></div>`
  : `<div class="empty">目前沒有進行中或即將開始的拍賣會。</div>`}`;
}
/* 拍賣規則（依 LostAndFound_report：定時販售、先搶先得、7 天付款期限、取消與逾期處理） */
function saleSteps(){
  const steps = [
    ['留意開賣時間', '每個場次有固定的開始與結束時間。開賣前只能瀏覽商品，時間一到才開放預約。'],
    ['先搶先得預約', '登入一般會員帳號後，依標示的固定價格預約。預約成功後，物品即保留。'],
    ['7 天內付款', '自預約成立起 7 天內，到舉辦場次的保管單位付款，由保管單位確認並登記。'],
    ['取貨完成', '依保管單位安排取回物品，交易完成。可在「我的預約」隨時查看交易狀態。'],
  ];
  return `<ol class="sale-steps" aria-label="購買流程">${steps.map(([t,d],i)=>`<li><span class="ss-num">${i+1}</span><b>${t}</b><p>${d}</p></li>`).join('')}</ol>`;
}
/* 距離某時間點還有多久（顯示用） */
function timeLeft(to){
  const ms = D(to) - NOW; if(ms <= 0) return '';
  const d = Math.floor(ms/DAY), h = Math.floor(ms%DAY/36e5), m = Math.floor(ms%36e5/6e4);
  return d ? `${d} 天 ${h} 小時` : h ? `${h} 小時 ${m} 分` : `${m} 分鐘`;
}
bind.sessions = () => {
  document.querySelectorAll('.item-table tr[data-href]').forEach(tr=>tr.onclick = e => { if(!e.target.closest('a')) go(tr.dataset.href); });
};
function pageSession(id){
  const s = sess(id);
  if(!s) return `<div class="empty">找不到場次</div>`;
  const ph = sessPhase(s);
  // 已在其他場次被預約 / 售出的物品要隱藏
  const list = DB.sellingItems.filter(x=>x.session_id===id).filter(x=>{
    const active = DB.sales.find(sa=>sa.item_id===x.item_id && ['pending_payment','completed'].includes(sa.status));
    return !active || active.session_id===id;
  });
  return `
  <div class="page-head"><div><h2>${esc(s.title)}</h2><p>${esc(usr(s.authority_id).user_name)}・${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div>
    <div class="sess-banner sess-banner--${ph}"><div class="sb-main">${ph==='live' ? `<span class="sb-pulse" aria-hidden="true"></span>開賣中・距離結束還有 <b>${timeLeft(s.end_time)}</b>`
      : ph==='upcoming' ? `<b>${timeLeft(s.start_time)}</b> 後開賣，開賣前僅能瀏覽商品`
      : '本場次已結束'}</div></div></div>
  ${ph==='ended'?`<div class="notice" style="margin-bottom:16px">已成立的預約仍可在付款期限內完成交易。</div>`:''}
  ${state.role==='guest' && ph==='live'?`<div class="notice" style="margin-bottom:16px"><a href="#/login">登入 Member 帳號</a>後才能預約購買。</div>`:''}
  <div class="deals">${list.map(x=>{
    const {it, sale, canBuy, label} = listingState(x, s);
    return `<div class="deal ${sale?'deal--taken':''}">
      <div class="deal-photo">${salePhoto(x, typ(it.type_id))}
        <span class="deal-only">${sale ? (sale.status==='completed'?'已售出':'已被預約') : '僅此一件'}</span>
        <span class="deal-price"><small>NT$</small>${x.price}</span>
      </div>
      <div class="deal-body">
        <b class="deal-name">${esc(x.selling_name)}</b>
        <span class="deal-desc">${esc(it.description||'')}</span>
        <button class="btn deal-btn ${canBuy?'primary':''}" ${canBuy?`data-reserve="${x.item_id}"`:'disabled'}>${label}</button>
        <a class="btn deal-btn deal-info" href="#/session/${id}/${it.item_id}">查看商品資訊</a>
      </div>
    </div>`;
  }).join('') || '<div class="empty">此場次尚無商品</div>'}</div>`;
}
/* 上架品（SELLING_ITEM）在某場次中的預約狀態 */
function listingState(x, s){
  const it = item(x.item_id), ph = sessPhase(s);
  const sale = DB.sales.find(sa=>sa.item_id===x.item_id && sa.session_id===s.session_id && ['pending_payment','completed'].includes(sa.status));
  const canBuy = !sale && ph==='live' && it.current_status==='selling' && state.role==='member';
  const label = sale ? (sale.status==='completed'?'已售出':'已被預約') : ph==='upcoming' ? '尚未開賣' : ph==='ended' ? '場次已結束' : it.current_status!=='selling' ? '不可預約' : state.role!=='member' ? '登入後預約' : '立即預約';
  return {it, sale, canBuy, label, ph};
}
/* 上架品頁：顯示 SELLING_ITEM 的刊登資訊（展示名稱、照片、售價），與拾獲物頁（ITEM）分開 */
function pageListing(sid, iid){
  const s = sess(sid), x = DB.sellingItems.find(l=>l.session_id===sid && l.item_id===iid);
  if(!s || !x) return `<div class="empty">找不到此上架商品。<a href="#/sessions">回拍賣會列表</a></div>`;
  const {it, sale, canBuy, label, ph} = listingState(x, s);
  const t = typ(it.type_id), a = usr(s.authority_id), ab = authBld(s.authority_id);
  const elsewhere = DB.sales.find(sa=>sa.item_id===iid && sa.session_id!==sid && ['pending_payment','completed'].includes(sa.status));
  if(elsewhere) return `<div class="empty">此商品已在其他場次被預約。<a href="#/session/${sid}">回 ${esc(s.title)}</a></div>`;
  return `
  <div class="listing ${sale?'deal--taken':''}">
    <div class="listing-photo deal-photo">${salePhoto(x, t)}
      <span class="deal-only">${sale ? label : '僅此一件'}</span>
    </div>
    <div class="listing-info">
      <h2>${esc(x.selling_name)}</h2>
      <div class="listing-price"><small>NT$</small>${x.price}</div>
      <button class="btn deal-btn listing-btn ${canBuy?'primary':''}" ${canBuy?`data-reserve="${x.item_id}"`:'disabled'}>${label}</button>
      ${state.role==='guest' && ph==='live' && !sale ? `<p class="muted small" style="margin:8px 0 0"><a href="#/login">登入 Member 帳號</a>後才能預約購買。</p>`:''}
      <div class="card listing-card">
        <h3 style="margin-bottom:12px">商品資訊</h3>
        <dl class="kv">
          <dt>販售場次</dt><dd><a class="sess-btn" href="#/session/${sid}">${esc(s.title)} →</a></dd>
          <dt>付款取貨</dt><dd>${esc(a.user_name)}（${esc(ab.name)}）</dd>
          <dt>類別</dt><dd>${esc(t.name)}</dd>
          <dt>顏色</dt><dd>${colorChips(it.colors)}</dd>
          <dt>外觀描述</dt><dd>${esc(it.description||'—')}</dd>
        </dl>
      </div>
      <a class="listing-origin" href="#/item/${it.item_id}">查看此物品的拾獲紀錄 →</a>
    </div>
  </div>`;
}
bind.session = (q, id) => {
  document.querySelectorAll('[data-reserve]').forEach(b=>b.onclick=()=>{
    const it = item(b.dataset.reserve), x = DB.sellingItems.find(s=>s.item_id===it.item_id && s.session_id===id);
    modal('確認預約購買', `<p><b>${esc(x.selling_name)}</b>　NT$ ${x.price}</p>
      <p class="muted small">預約成立後物品將為你保留，請於 <b>${fmt(new Date(NOW.getTime()+7*DAY))}</b> 前至「${esc(usr(sess(id).authority_id).user_name)}」完成付款與取貨，逾期將自動取消。</p>`, ()=>{
      if(it.current_status!=='selling'){ toast('手腳慢了一步，此物品已被預約'); return; }
      DB.sales.push({sale_id:nextId(DB.sales,'sale_id','SA'), item_id:it.item_id, session_id:id, buyer_user_id:meId(), order_time:tick().toISOString(), pickup_time:null, status:'pending_payment'});
      setStatus(it,'pending_payment');
      toast('預約成功！可在「我的預約與交易」查看');
    }, '確認預約');
  });
};

/* ---------------- 登入（示範）：選擇示範帳號後進入對應角色頁面 ---------------- */
function pageLogin(){
  const acct = [
    ['U001', '一般使用者', '查詢失物、建立失物追蹤、預約拍賣品', 'member.html#/'],
    ['A01',  '官方機構',   '登記拾獲物、處理領回、管理拍賣場次', 'authority.html#/a/dash'],
    ['U900', '系統管理者', '管理使用者、建築物、物品類別與規則', 'admin.html#/ad/dash'],
  ];
  return `
  <div class="login-wrap">
    <div class="page-head"><div><h2>登入</h2><p>示範環境：選擇一個帳號登入。</p></div></div>
    <div class="login-list">${acct.map(([id,role,desc,href])=>{ const u = usr(id);
      return `<a class="login-card" href="${href}"><span class="uavatar lg">${esc(u.user_name.slice(0,1))}</span>
        <span class="login-info"><b>${esc(u.user_name)}</b><span class="muted small">${role}・${esc(u.email)}</span><span class="small">${desc}</span></span>
        <span class="login-go" aria-hidden="true">→</span></a>`; }).join('')}</div>
  </div>`;
}
