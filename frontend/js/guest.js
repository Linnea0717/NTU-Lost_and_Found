/* =====================================================================
   訪客（Guest）：公開頁面，四個角色頁面都會載入
   首頁、依地點、依類別、拾獲物清單、物品頁、拍賣會
   ===================================================================== */
/* 首頁左側跳轉選單：[區塊 data-sec, 顯示文字] */
const HOME_TOC = [['search','搜尋失物'],['about','關於平台'],['news','最新公告']];
function pageHome(){
  return `
  <nav class="home-toc" aria-label="頁面導覽">
    <ol>${HOME_TOC.map(([k,l])=>`<li><button type="button" data-toc="${k}">${l}</button></li>`).join('')}</ol>
  </nav>
  <section class="hero home" data-sec="search">
    <div class="home-brand">
      <div class="home-heading">
        <h1 class="home-title">NTU Lost &amp; Found<svg class="home-ticks" viewBox="0 0 40 34" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round"><path d="M6 4 4 13"/><path d="M19 9l-6 8"/><path d="M33 19l-9 4"/></g></svg></h1>
        <p class="home-sub">臺大整合式失物招領平台</p>
      </div>
      <div class="mascot-wrap" aria-hidden="true">
        <img class="spark s1" src="assets/float-umbrella.png" alt=""><img class="spark s2" src="assets/float-keys.png" alt=""><img class="spark s3" src="assets/float-headphones.png" alt=""><img class="spark s4" src="assets/float-badge.png" alt="">
        <img class="mascot" src="assets/mascot.png" alt="">
      </div>
    </div>
    <form class="home-search" id="home-search" role="search">
      <div class="searchbox">
        <input name="q" placeholder="輸入物品名稱或特徵，例如：藍色雨傘、學生證" aria-label="查詢拾獲物">
        <button class="btn primary">查詢</button>
      </div>
      <div class="home-filters">
        <label class="hf"><span>類別</span><select name="type_id">${typeOptions('','全部類別')}</select></label>
        <label class="hf"><span>拾獲建築物</span><select name="building_id">${bldOptions('','全部建築物')}</select></label>
        <label class="hf"><span>樓層</span><select name="floor">${opt('','全部樓層')}${floorList().map(f=>opt(f,f)).join('')}</select></label>
        <div class="hf hf-msel"><span>顏色（可複選）</span>${colorMulti()}</div>
        <div class="hf hf-range"><span>拾獲日期</span><div class="hf-dates"><input type="date" name="found_from" aria-label="拾獲日期（起）"><i aria-hidden="true">–</i><input type="date" name="found_to" aria-label="拾獲日期（迄）"></div></div>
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
  <section class="about" aria-labelledby="about-title" data-sec="about">
    <div class="about-intro">
      <h2 id="about-title">關於平台</h2>
      <div class="about-split">
        <p class="about-q">翻遍<mark>駐警隊</mark>、<mark>總圖書館</mark>的失物招領公告，甚至滑遍<mark>臺大交流版</mark>，卻還是找不到自己的失物？</p>
        <span class="about-arrow" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 12h13M13 6.5 18.5 12 13 17.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
        <div class="about-a">
          <p class="about-head">NTU Lost &amp; Found<br>讓尋找失物變得<mark>更簡單</mark>！</p>
          <p class="about-body">我們將分散於校園各處的失物招領資訊整合至同一平台，透過快速查詢與失物追蹤功能，減少失主尋找物品所需的時間與心力，並提升校園失物管理效率。此外，平台也提供逾期物品販售服務，改善物品長期閒置的問題，共同打造更便利、友善且永續的校園生活。</p>
        </div>
      </div>
    </div>
    <ul class="about-points">
      <li class="ap ap--search">
        <svg class="ap-art" viewBox="0 0 64 64" aria-hidden="true">
          <circle cx="27" cy="27" r="15" fill="#FFFDF6" stroke="#5E6548" stroke-width="4"/>
          <path d="M21 22a8 8 0 0 1 7-5" fill="none" stroke="#BFD3A6" stroke-width="3.5" stroke-linecap="round"/>
          <path d="M38.5 38.5 50 50" stroke="#A8794E" stroke-width="7" stroke-linecap="round"/>
          <circle cx="22.5" cy="30" r="1.8" fill="#5E6548"/><circle cx="31.5" cy="30" r="1.8" fill="#5E6548"/>
          <path d="M24.5 34q2.5 2 5 0" fill="none" stroke="#5E6548" stroke-width="1.8" stroke-linecap="round"/>
          <circle cx="19.5" cy="33.5" r="2" fill="#F4B9A8" opacity=".8"/><circle cx="34.5" cy="33.5" r="2" fill="#F4B9A8" opacity=".8"/>
          <path d="M50 10v6M47 13h6" stroke="#E2B65E" stroke-width="2.6" stroke-linecap="round"/>
        </svg>
        <b>一站查詢</b><span>分散於校園各處的失物招領資訊，整合至同一平台，輕鬆查詢拾獲物品。</span></li>
      <li class="ap ap--track">
        <svg class="ap-art" viewBox="0 0 64 64" aria-hidden="true">
          <path d="M18 44V30a14 14 0 0 1 28 0v14l4 5H14z" fill="#F7D98B" stroke="#5E6548" stroke-width="3.5" stroke-linejoin="round"/>
          <circle cx="32" cy="14" r="3" fill="#5E6548"/>
          <path d="M27 53a5 5 0 0 0 10 0" fill="#A8794E" stroke="#5E6548" stroke-width="3" stroke-linecap="round"/>
          <circle cx="27.5" cy="35" r="1.8" fill="#5E6548"/><circle cx="36.5" cy="35" r="1.8" fill="#5E6548"/>
          <path d="M29.5 39.5q2.5 2 5 0" fill="none" stroke="#5E6548" stroke-width="1.8" stroke-linecap="round"/>
          <circle cx="24.5" cy="38.5" r="2" fill="#F4B9A8" opacity=".9"/><circle cx="39.5" cy="38.5" r="2" fill="#F4B9A8" opacity=".9"/>
          <path d="M51 20q4 5 0 10M55 17q6 8 0 16M13 20q-4 5 0 10" fill="none" stroke="#E2B65E" stroke-width="2.6" stroke-linecap="round"/>
        </svg>
        <b>失物追蹤</b><span>設定失物追蹤，有符合條件的新物品登記時，就會收到通知。</span></li>
      <li class="ap ap--sale">
        <svg class="ap-art" viewBox="0 0 64 64" aria-hidden="true">
          <path d="M12 30V15a3 3 0 0 1 3-3h15a3 3 0 0 1 2.1.9l19 19a3 3 0 0 1 0 4.2L36.1 51.1a3 3 0 0 1-4.2 0l-19-19A3 3 0 0 1 12 30z" fill="#F6C8A8" stroke="#5E6548" stroke-width="3.5" stroke-linejoin="round"/>
          <circle cx="21" cy="21" r="3.2" fill="#FFFDF6" stroke="#5E6548" stroke-width="2.5"/>
          <path d="M33 40.5c-4-3-7-5.6-7-8.3a3.3 3.3 0 0 1 7-1.2 3.3 3.3 0 0 1 7 1.2c0 2.7-3 5.3-7 8.3z" fill="#E8796B"/>
          <path d="M50 8v6M47 11h6M56 20v4M54 22h4" stroke="#E2B65E" stroke-width="2.4" stroke-linecap="round"/>
        </svg>
        <b>逾期拍賣</b><span>逾期物品販售服務，讓仍具使用價值的物品找到新主人，延續它們的價值。</span></li>
    </ul>
    <div class="found-card">
      <div class="found-text">
        <h3><svg class="found-warn" viewBox="0 0 24 24" aria-hidden="true"><path d="M10.3 3.9 2.4 17.6A2 2 0 0 0 4.1 20.6h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" fill="#F2B84B"/><path d="M12 9v5" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/><circle cx="12" cy="17.2" r="1.4" fill="#fff"/></svg>撿到別人的東西？</h3>
        <p>拾獲物品後，請送交<b>就近的行政單位</b>，由管理人員統一保管並於本平台登記，方便失主查詢相關資訊及前往認領。為保障物品安全與個人隱私，請勿自行留存拾獲物品，或於網路上公開他人的證件及個人資料。</p>
      </div>
    </div>
  </section>
  <section class="news" aria-labelledby="news-title" data-sec="news">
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
      <span>© ${new Date().getFullYear()} NTU Lost &amp; Found 臺大整合式失物招領平台</span>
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
  /* 跳轉選單：點擊平滑捲動到該區塊（不改網址 hash，避免觸發路由）；捲動時標示目前區塊 */
  const head = () => ($('.topbar')?.offsetHeight || 0) + 16;
  /* 點選後先固定標示該項，等捲動結束再恢復自動判斷（避免捲到頁底時跳到「最新公告」） */
  let tocLock = null, lockTimer;
  const unlockLater = ms => { clearTimeout(lockTimer); lockTimer = setTimeout(()=>tocLock = null, ms); };
  document.querySelectorAll('[data-toc]').forEach(b=>b.onclick=()=>{
    const el = $(`[data-sec="${b.dataset.toc}"]`); if(!el) return;
    tocLock = b.dataset.toc; tocMark(tocLock); unlockLater(1000);
    window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - head(), behavior:'smooth'});
  });
  const tocMark = k => document.querySelectorAll('[data-toc]').forEach(b=>b.classList.toggle('on', b.dataset.toc===k));
  /* 目前區塊＝最後一個頂端已捲過導覽列下方的區塊；捲到底時標示最後一個 */
  const tocUpdate = () => {
    if(!$('.home-toc')) return window.removeEventListener('scroll', tocScroll);
    const line = head() + 120, atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    let cur = HOME_TOC[0][0];
    HOME_TOC.forEach(([k])=>{ const el = $(`[data-sec="${k}"]`); if(el && el.getBoundingClientRect().top <= line) cur = k; });
    tocMark(atBottom ? HOME_TOC[HOME_TOC.length-1][0] : cur);
    /* 頁尾捲到選單位置時淡出，避免蓋住頁尾文字 */
    const toc = $('.home-toc'), foot = $('.site-footer');
    if(foot) toc.classList.toggle('away', foot.getBoundingClientRect().top < toc.getBoundingClientRect().bottom + 24);
  };
  const tocScroll = () => { if(tocLock) return unlockLater(200); tocUpdate(); };   /* 只讀 5 個區塊位置，直接計算即可 */
  window.removeEventListener('scroll', window._tocScroll || (()=>{}));
  window._tocScroll = tocScroll;
  window.addEventListener('scroll', tocScroll, {passive:true});
  tocUpdate();
  /* 選單頂端對齊首頁大標題（首頁標題位置隨視窗高度變動，所以用量的） */
  const tocAlign = () => { const toc = $('.home-toc'), title = $('.home-title'); if(!toc || !title) return window.removeEventListener('resize', tocAlign);
    toc.style.top = Math.max(head(), title.getBoundingClientRect().top + window.scrollY + 4) + 'px'; };
  window.removeEventListener('resize', window._tocAlign || (()=>{}));
  window._tocAlign = tocAlign; window.addEventListener('resize', tocAlign);
  tocAlign(); document.fonts?.ready.then(tocAlign);
  /* 首頁搜尋：關鍵字＋篩選條件（與拾獲物清單相同） → 拾獲物清單 */
  $('#home-search').onsubmit = e => { e.preventDefault(); const p = formQuery(e.target); go('#/items' + (p ? '?'+p : '')); };
  bindMsel($('#home-search'));
  /* 已選條件的欄位加上 is-set 樣式 */
  const mark = () => document.querySelectorAll('.home-filters .hf').forEach(hf =>
    hf.classList.toggle('is-set', [...hf.querySelectorAll('select,input')].some(el => el.type==='checkbox' ? el.checked : el.value)));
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
/* 依地點搜尋：各建築物招領中件數（GET /api/buildings/claiming-counts），地圖座標由前端維護（MAP_POS） */
async function pageMap(){
  const counts = await api('/buildings/claiming-counts');
  const cnt = id => counts[id] || 0;
  const total = Object.values(counts).reduce((a,b)=>a+b, 0);
  const pins = REF.buildings.filter(b=>MAP_POS[b.building_id]).map(b=>{ const n=cnt(b.building_id), [x,y] = MAP_POS[b.building_id];
    return `<a class="bpin ${n?'has':''}" data-b="${b.building_id}" style="left:${x}%;top:${y}%" href="#/items?building_id=${b.building_id}&status=claiming" aria-label="${esc(b.name)}，招領中 ${n} 件">
      ${n?`<span class="bpin-n">${n}</span>`:'<span class="bpin-dot"></span>'}<span class="bpin-tip">${esc(b.name)}${n?`・${n} 件`:''}</span></a>`; }).join('');
  const active = REF.buildings.filter(b=>cnt(b.building_id)).sort((a,b)=>cnt(b.building_id)-cnt(a.building_id));
  const groups = (active.length ? [['目前有招領物品', active]] : []).concat(bldGroups());
  const marks = Object.entries(LANDMARKS).map(([id,label])=>{ const p = MAP_POS[id]; if(!p) return '';
    return `<span class="blandmark ${cnt(id)?'below':''}" style="left:${p[0]}%;top:${p[1]}%">${esc(label)}</span>`; }).join('');
  const list = groups.map(([d,bs])=>`<div class="bgroup"><div class="bgroup-h">${esc(d)}</div>${bs.map(b=>{ const n=cnt(b.building_id);
    return `<a class="brow ${n?'':'zero'}" data-b="${b.building_id}" data-name="${esc(b.name)}" href="#/items?building_id=${b.building_id}&status=claiming"><span>${esc(b.name)}${MAP_POS[b.building_id]?'':'<span class="brow-off" title="地圖上未標示">・未標示</span>'}</span><span class="brow-n">${n}</span></a>`; }).join('')}</div>`).join('');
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

/* 依類別搜尋：各類別招領中件數（GET /api/types/claiming-counts） */
async function pageTypes(){
  const counts = await api('/types/claiming-counts');
  return `
  <div class="page-head"><div><h2>依物品類別快速查詢</h2><p>選擇物品類別，查看目前招領中的物品。</p></div></div>
  <div class="grid type-grid">${REF.types.map(t=>`<a class="type-card" href="#/items?type_id=${t.type_id}&status=claiming"><div class="ico">${ico(t)}</div><b>${esc(t.name)}</b><span class="muted small">招領中 ${counts[t.type_id]||0} 件</span></a>`).join('')}</div>`;
}

/* 線框圖：一排「目前篩選條件」＋「查詢框」，進階條件收在可展開區塊 */
function filterBar(q, statuses, base){
  const adv = ['type_id','building_id','floor','color','found_from','found_to','sort'].some(k=>q[k]);   /* 狀態有預設值（招領中），不因它展開 */
  return `<form id="filter" class="filter-wrap">
    <div class="filter-row">
      <div class="filter-chips">${activeChips(q, base)}</div>
      <div class="filter-search">
        <input name="q" value="" data-cur="${esc(q.q||'')}" placeholder="查詢：名稱、描述、地點、類別" aria-label="關鍵字查詢">
        <button class="btn primary sm">查詢</button>
      </div>
    </div>
    <details class="filter-more" ${adv?'open':''}>
      <summary>進階篩選</summary>
    <div class="form-grid">
      <label class="field">類別<select name="type_id">${typeOptions(q.type_id,'全部類別')}</select></label>
      <label class="field">拾獲建築物<select name="building_id">${bldOptions(q.building_id,'全部建築物')}</select></label>
      <label class="field">樓層<select name="floor">${opt('','全部樓層',q.floor)}${floorList().map(f=>opt(f,f,q.floor)).join('')}</select></label>
      <div class="field">顏色（可複選）${colorMulti(qList(q.color))}</div>
      <label class="field">狀態<select name="status">${opt('all','全部狀態',q.status||'all')}${statuses.map(s=>opt(s,STATUS[s],q.status)).join('')}</select></label>
      <label class="field">拾獲日期（起）<input type="date" name="found_from" value="${esc(q.found_from||'')}"></label>
      <label class="field">拾獲日期（迄）<input type="date" name="found_to" value="${esc(q.found_to||'')}"></label>
      <label class="field">排序<select name="sort">${opt('','最新登記',q.sort)}${opt('found_time_desc','最新拾獲',q.sort)}</select></label>
    </div>
    <div class="row" style="margin-top:12px"><button class="btn primary">套用篩選</button><button type="button" class="btn" id="clear-filter">清除全部</button></div>
    </details>
  </form>`;
}
function activeChips(q, base){
  const L = {q:v=>`關鍵字：${v}`, type_id:v=>`類別：${typ(v).name}`, building_id:v=>`建築：${bld(v).name}`, floor:v=>`樓層：${v}`, color:v=>`顏色：${v}`, status:v=>`狀態：${STATUS[v]||v}`, found_from:v=>`自 ${v}`, found_to:v=>`至 ${v}`, sort:v=>v==='found_time_desc'?'依拾獲時間排序':''};
  const cs = Object.entries(q).filter(([k,v])=>v && L[k] && !(k==='status' && v==='all')).flatMap(([k,v])=>MULTI_KEYS.includes(k) ? qList(v).map(x=>[k,x]) : [[k,v]]);
  const without = (k, v) => { const p = new URLSearchParams(q);
    const rest = MULTI_KEYS.includes(k) ? qList(q[k]).filter(x=>x!==v) : [];
    rest.length ? p.set(k, rest.join(',')) : k==='status' ? p.set('status','all') : p.delete(k);   /* 移除狀態條件＝看全部狀態（不回到預設的招領中） */
    p.delete('page'); return base + (p.toString()?'?'+p:''); };
  return cs.length ? cs.map(([k,v])=>`<a class="chip chip-x" href="${without(k,v)}" title="移除此條件">${esc(L[k](v))}<span aria-hidden="true">×</span></a>`).join(' ') : '<span class="muted small">全部物品（未設定篩選條件）</span>';
}
function bindFilter(base){
  const f = $('#filter'); if(!f) return;
  /* 查詢後關鍵字改顯示在上方標籤、輸入框清空；輸入框空白時（例如只套用進階篩選）沿用目前的關鍵字 */
  f.onsubmit = e => { e.preventDefault(); const kw = f.elements.q; if(!kw.value.trim()) kw.value = kw.dataset.cur;
    const p = formQuery(f); go(base + (p?'?'+p:'')); };
  bindMsel(f);
  $('#clear-filter').onclick = () => go(base);
}

/* 拾獲物清單（GET /api/items）：預設只看「招領中」（API 第 4 節），分頁每頁 20 筆、最多前 1000 筆 */
async function pageItems(q){
  q = {status:'claiming', ...q};
  const {data:rows, meta, error} = await listOrError(()=>api('/items', {query:itemQuery(q)}));
  return `
  <div class="page-head"><div><h2>拾獲物清單</h2><p>${error ? '' : totalText(meta)}</p></div></div>
  ${filterBar(q, Object.keys(STATUS), '#/items')}
  ${error ? `<div class="empty">${esc(error)}</div>` : rows.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>物品</th><th>類別</th><th>顏色</th><th>描述</th><th>拾獲地點</th><th>拾獲時間</th><th>狀態</th></tr></thead>
    <tbody>${rows.map(i=>`<tr data-href="#/item/${i.item_id}">
      <td><a href="#/item/${i.item_id}"><b>${ico(i.type)} ${esc(i.name)}</b></a></td>
      <td>${esc(i.type.name)}</td>
      <td><div class="row small">${colorChips(i.colors)}</div></td>${descCell(i.description)}
      <td>${esc(i.found_building.name)} ${esc(i.found_floor||'')}</td>
      <td>${fmt(i.found_time)}</td>
      <td>${tag(i.current_status)}</td>
    </tr>`).join('')}</tbody></table></div>${pager(meta, '#/items', q)}`
  : `<div class="empty">沒有符合條件的物品。</div>`}`;
}
const bindRowLinks = () => document.querySelectorAll('.item-table tr[data-href]').forEach(tr=>tr.onclick = e => { if(!e.target.closest('a,button')) go(tr.dataset.href); });
bind.items = () => { bindFilter('#/items'); bindRowLinks(); };

/* 販售商品照片：有上傳照片用照片，否則用物品類別插圖 */
const salePhoto = (x, t) => x.photo_url ? `<img src="${esc(x.photo_url)}" alt="${esc(x.selling_name)}">` : ico(t);
/* 拾獲紀錄頁（GET /api/items/{item_id} → ItemDetail） */
async function pageItem(id){
  const it = await api(`/items/${encodeURIComponent(id)}`);
  return `
  <div class="page-head"><div><h2>${ico(it.type)} ${esc(it.name)}</h2><p>物品編號 ${esc(it.item_id)}</p></div></div>
  <div class="card item-record">
    <h3 style="margin-bottom:12px">拾獲紀錄</h3>
    <dl class="kv">
      <dt>物品名稱</dt><dd>${esc(it.name)}</dd>
      <dt>物品類別</dt><dd>${esc(it.type.name)}</dd>
      <dt>顏色</dt><dd>${it.colors.length?colorChips(it.colors):'—'}</dd>
      <dt>物品描述</dt><dd>${esc(it.description||'—')}</dd>
      <dt>拾獲時間</dt><dd>${fmt(it.found_time)}</dd>
      <dt>登記時間</dt><dd>${fmt(it.record_time)}</dd>
      <dt>拾獲建築物</dt><dd>${esc(it.found_building.name)}</dd>
      <dt>拾獲樓層</dt><dd>${esc(it.found_floor||'—')}</dd>
      <dt>拾獲位置描述</dt><dd>${esc(it.location_description||'—')}</dd>
      <dt>保管單位</dt><dd>${authLink(it.authority)}</dd>
      <dt>招領期限</dt><dd>${fmtD(it.claim_deadline)}</dd>
      <dt>目前狀態</dt><dd>${tag(it.current_status)}</dd>
    </dl>
  </div>`;
}

/* 保管單位詳情（GET /api/authorities/{authority_id} → Authority：名稱、所在建築物、聯絡方式）
   下方列出該單位進行中與即將開始的拍賣會（GET /api/sessions?authority_id=&phase=ongoing&phase=upcoming） */
async function pageAuthority(aid){
  const [a, {data:ss}] = await Promise.all([api(`/authorities/${encodeURIComponent(aid)}`), api('/sessions', {query:{authority_id:aid, phase:['ongoing','upcoming'], page_size:100}})]);
  const b = bld(a.building?.building_id);
  return `
  <div class="page-head"><div><h2>${esc(a.user_name)}</h2><p>保管單位</p></div></div>
  <div class="card auth-card">
    <dl class="kv">
      <dt>所在建築物</dt><dd>${esc(a.building?.name||'—')}${b.department?`<div class="muted small">${esc(b.department)}</div>`:''}</dd>
      <dt>電子郵件</dt><dd><a href="mailto:${esc(a.email)}">${esc(a.email)}</a></dd>
      <dt>電話</dt><dd><a href="tel:${esc(a.phone_number)}">${esc(a.phone_number)}</a></dd>
    </dl>
    <p class="muted small auth-note">領回物品或拍賣付款取貨，請先以電話或電子郵件與保管單位確認服務時間。</p>
  </div>
  <h3 class="sec-title">拍賣會</h3>
  ${ss.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>場次</th><th>開放時間</th><th>商品數</th><th>狀態</th></tr></thead>
    <tbody>${ss.map(s=>`<tr data-href="#/session/${s.session_id}">
      <td><a href="#/session/${s.session_id}"><b>${esc(sessDate(s))}</b></a><div class="muted small">${esc(s.session_id)}</div></td>
      <td>${fmt(s.start_time)}<div class="muted small">至 ${fmt(s.end_time)}</div></td>
      <td>${s.item_count} 件</td>
      <td><span class="tag ${s.phase==='ongoing'?'':'tag-soon'}">${PHASE[s.phase]}</span></td></tr>`).join('')}</tbody></table></div>`
  : '<div class="empty">目前沒有進行中或即將開始的拍賣會。</div>'}`;
}
bind.authority = bindRowLinks;

/* 拍賣會列表（GET /api/sessions?phase=ongoing&phase=upcoming）：已結束不列出；API 依進行中、尚未開始排序 */
async function pageSessions(){
  const {data:list} = await api('/sessions', {query:{phase:['ongoing','upcoming'], page_size:100}});
  return `
  <div class="page-head"><div><h2>拍賣會列表</h2><p>超過認領期限仍無人領回的物品，由保管單位以固定價格重新上架，定時開賣、先搶先得。</p></div></div>
  ${saleSteps()}
  ${list.length ? `<div class="table-wrap"><table class="item-table">
    <thead><tr><th>場次</th><th>保管單位</th><th>開放時間</th><th>商品數</th><th>狀態</th></tr></thead>
    <tbody>${list.map(s=>{ const ph = s.phase;
      return `<tr data-href="#/session/${s.session_id}" class="${ph==='ongoing'?'sess-live':''}">
      <td><a href="#/session/${s.session_id}"><b>${esc(sessDate(s))}</b></a><div class="muted small">${esc(s.session_id)}</div></td>
      <td>${authLink(s.authority)}<div class="muted small">${esc(s.authority.building?.name||'')}</div></td>
      <td>${fmt(s.start_time)}<div class="muted small">至 ${fmt(s.end_time)}</div></td>
      <td>${s.item_count} 件</td>
      <td>${ph==='ongoing' ? `<div class="live-cell"><span class="live-badge"><span class="sb-pulse" aria-hidden="true"></span>進行中</span><a class="live-cta" href="#/session/${s.session_id}"><span class="lc-time">剩 ${timeLeft(s.end_time)}</span><span class="lc-go">去逛逛 →</span></a></div>` : `<span class="tag tag-soon">${PHASE[ph]}</span>`}</td>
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
  const ms = D(to) - Date.now(); if(ms <= 0) return '';
  const d = Math.floor(ms/DAY), h = Math.floor(ms%DAY/36e5), m = Math.floor(ms%36e5/6e4);
  return d ? `${d} 天 ${h} 小時` : h ? `${h} 小時 ${m} 分` : `${m} 分鐘`;
}
bind.sessions = bindRowLinks;

/* 上架品在某場次中的預約狀態：availability 以此場次的交易判斷（API 第 1 節）；my_sale 只有商品詳情有 */
function listingState(x, ph, mySale){
  const canBuy = x.availability==='available' && ph==='ongoing' && state.role==='member';
  const label = mySale ? (mySale.status==='completed'?'已購買':'待付款') : x.availability!=='available' ? AVAILABILITY[x.availability]
    : ph==='upcoming' ? '尚未開賣' : ph==='ended' ? '場次已結束' : state.role!=='member' ? '登入後預約' : '立即預約';
  return {canBuy, label, taken: x.availability!=='available'};
}
/* 場次頁（GET /api/sessions/{id} → SessionDetail）：在其他場次已被預約的物品不會出現在 items */
async function pageSession(id){
  const s = await api(`/sessions/${encodeURIComponent(id)}`), ph = s.phase;
  PAGE.session = s;
  return `
  <div class="page-head"><div><h2>${esc(sessLabel(s))}</h2><p>${fmt(s.start_time)} – ${fmt(s.end_time)}</p></div>
    <div class="sess-banner sess-banner--${ph}"><div class="sb-main">${ph==='ongoing' ? `<span class="sb-pulse" aria-hidden="true"></span>開賣中・距離結束還有 <b>${timeLeft(s.end_time)}</b>`
      : ph==='upcoming' ? `<b>${timeLeft(s.start_time)}</b> 後開賣，開賣前僅能瀏覽商品`
      : '本場次已結束'}</div></div></div>
  ${ph==='ended'?`<div class="notice" style="margin-bottom:16px">已成立的預約仍可在付款期限內完成交易。</div>`:''}
  ${state.role==='guest' && ph==='ongoing'?`<div class="login-banner"><span class="login-banner-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/></svg></span><div class="login-banner-text"><b>想帶走喜歡的物品嗎？</b><span>登入 Member 帳號即可預約購買，預約後 7 天內至保管單位付款取貨。</span></div><div class="login-banner-act"><a class="btn" href="#/register">註冊</a><a class="btn primary" href="#/login">登入預約</a></div></div>`:''}
  <div class="deals">${s.items.map(x=>{
    const {canBuy, label, taken} = listingState(x, ph);
    return `<div class="deal ${taken?'deal--taken':''}">
      <div class="deal-photo">${salePhoto(x, x.type)}
        <span class="deal-only">${taken ? AVAILABILITY[x.availability] : '僅此一件'}</span>
        <span class="deal-price"><small>NT$</small>${x.price}</span>
      </div>
      <div class="deal-body">
        <b class="deal-name">${esc(x.selling_name)}</b>
        <span class="deal-desc">${esc(x.description||'')}</span>
        <button class="btn deal-btn ${canBuy?'primary':''}" ${canBuy?`data-reserve="${x.item_id}"`:'disabled'}>${label}</button>
        <a class="btn deal-btn deal-info" href="#/session/${s.session_id}/${x.item_id}">查看商品資訊</a>
      </div>
    </div>`;
  }).join('') || '<div class="empty">此場次尚無商品</div>'}</div>`;
}
/* 上架品頁（GET /api/sessions/{sid}/items/{iid} → SellingItemDetail）：刊登資訊（展示名稱、照片、售價）與我的預約狀態 */
async function pageListing(sid, iid){
  let x;
  try { x = await api(`/sessions/${encodeURIComponent(sid)}/items/${encodeURIComponent(iid)}`); }
  catch(err) { if(err.code==='ITEM_RESERVED_ELSEWHERE' || err.status===404) return `<div class="empty">${esc(err.message)}。<a href="#/session/${esc(sid)}">回場次</a></div>`; throw err; }
  const s = x.session;
  PAGE.session = {...s, items:[x]};
  const {canBuy, label, taken} = listingState(x, s.phase, x.my_sale);
  return `
  <div class="listing ${taken?'deal--taken':''}">
    <div class="listing-photo deal-photo">${salePhoto(x, x.type)}
      <span class="deal-only">${taken ? label : '僅此一件'}</span>
    </div>
    <div class="listing-info">
      <h2>${esc(x.selling_name)}</h2>
      <div class="listing-price"><small>NT$</small>${x.price}</div>
      <button class="btn deal-btn listing-btn ${canBuy?'primary':''}" ${canBuy?`data-reserve="${x.item_id}"`:'disabled'}>${label}</button>
      ${x.my_sale?.status==='pending_payment' ? `<p class="muted small" style="margin:8px 0 0">請於 <b>${fmt(x.my_sale.payment_deadline)}</b> 前完成付款，詳見<a href="#/m/orders">我的預約</a>。</p>`:''}
      ${state.role==='guest' && s.phase==='ongoing' && !taken ? `<p class="muted small" style="margin:8px 0 0"><a href="#/login">登入 Member 帳號</a>後才能預約購買。</p>`:''}
      <div class="card listing-card">
        <h3 style="margin-bottom:12px">商品資訊</h3>
        <dl class="kv">
          <dt>販售場次</dt><dd><a class="sess-btn" href="#/session/${s.session_id}">${esc(sessLabel(s))} →</a></dd>
          <dt>付款取貨</dt><dd>${authLink(s.authority)}（${esc(s.authority.building?.name||'')}）</dd>
          <dt>類別</dt><dd>${esc(x.type.name)}</dd>
          <dt>顏色</dt><dd>${x.colors.length?colorChips(x.colors):'—'}</dd>
          <dt>外觀描述</dt><dd>${esc(x.description||'—')}</dd>
        </dl>
      </div>
      <a class="listing-origin" href="#/item/${x.item_id}">查看此物品的拾獲紀錄 →</a>
    </div>
  </div>`;
}
/* 預約（POST /api/sessions/{sid}/items/{iid}/reserve）：多人同時預約只有一人成功，其餘 409 ITEM_ALREADY_RESERVED */
bind.session = () => {
  const s = PAGE.session;
  document.querySelectorAll('[data-reserve]').forEach(b=>b.onclick=()=>{
    const x = s.items.find(i=>i.item_id===b.dataset.reserve);
    modal('確認預約購買', `<p><b>${esc(x.selling_name)}</b>　NT$ ${x.price}</p>
      <p class="muted small">預約成立後物品將為你保留，請於 <b>${fmt(new Date(Date.now()+7*DAY))}</b> 前至「${esc(s.authority.user_name)}」完成付款與取貨，逾期將自動取消。</p>`, async ()=>{
      try { await api(`/sessions/${s.session_id}/items/${x.item_id}/reserve`, {method:'POST'}); }
      catch(err) { if(err.code==='ITEM_ALREADY_RESERVED'){ toast('手腳慢了一步，此物品已被預約'); return; } throw err; }
      toast('預約成功！可在「我的預約與交易」查看');
    }, '確認預約');
  });
};

/* ---------------- 登入（POST /api/auth/login：email、passwd）---------------- */
function pageLogin(){
  return `
  <div class="login-wrap">
    <div class="page-head"><div><h2>登入</h2><p>使用註冊時的電子郵件與密碼登入。</p></div></div>
    <form class="card auth-form" id="login-form" novalidate>
      <p class="form-err" id="login-err" role="alert" hidden></p>
      <label class="field">電子郵件<input type="email" name="email" required autocomplete="email" placeholder="例如：b13705999@ntu.edu.tw"><small class="err" data-err="email"></small></label>
      <label class="field">密碼<input type="password" name="passwd" required autocomplete="current-password"><small class="err" data-err="passwd"></small></label>
      <button class="btn primary auth-submit">登入</button>
    </form>
    <p class="auth-switch">還沒有帳號？<a href="#/register">註冊一般會員</a></p>
  </div>`;
}
bind.login = () => {
  const f = $('#login-form'), box = $('#login-err'), btn = f.querySelector('.auth-submit');
  f.onsubmit = async e => { e.preventDefault();
    const d = Object.fromEntries(new FormData(f)), err = {};
    if(!d.email.trim()) err.email = '請輸入電子郵件';
    if(!d.passwd) err.passwd = '請輸入密碼';
    box.hidden = true;
    if(!showErrors(f, err)) return;
    btn.disabled = true;
    /* 帳號不存在或密碼錯誤：401 INVALID_CREDENTIALS；帳號已停用：403 ACCOUNT_DISABLED */
    try { finishLogin(await api('/auth/login', {method:'POST', body:{email:d.email.trim(), passwd:d.passwd}})); }
    catch(e2) { btn.disabled = false;
      if(e2.errors) showErrors(f, Object.fromEntries(Object.entries(e2.errors).map(([k,v])=>[k,[].concat(v).join('、')])));
      box.textContent = e2.message; box.hidden = false; }
  };
};

/* ---------------- 註冊（POST /api/auth/register）：建立 Member 帳號，註冊後直接登入 ---------------- */
function pageRegister(){
  return `
  <div class="login-wrap">
    <div class="page-head"><div><h2>註冊</h2><p>建立一般會員帳號，即可使用失物追蹤與拍賣預約。</p></div></div>
    <form class="card auth-form" id="register-form" novalidate>
      <label class="field">使用者名稱 *<input name="user_name" required maxlength="20" autocomplete="nickname"><small class="err" data-err="user_name"></small></label>
      <label class="field">電子郵件 *<input type="email" name="email" required autocomplete="email" placeholder="例如：b13705999@ntu.edu.tw"><small class="err" data-err="email"></small></label>
      <label class="field">電話號碼 *<input type="tel" name="phone_number" required autocomplete="tel" placeholder="例如：0912345678"><small class="err" data-err="phone_number"></small></label>
      <label class="field">密碼 *<input type="password" name="passwd" required minlength="8" autocomplete="new-password"><small class="hint">至少 8 個字元</small><small class="err" data-err="passwd"></small></label>
      <label class="field">確認密碼 *<input type="password" name="passwd2" required autocomplete="new-password"><small class="err" data-err="passwd2"></small></label>
      <button class="btn primary auth-submit">註冊並登入</button>
    </form>
    <p class="auth-switch">已經有帳號？<a href="#/login">登入</a></p>
  </div>`;
}
bind.register = () => {
  const f = $('#register-form'), btn = f.querySelector('.auth-submit');
  f.onsubmit = async e => { e.preventDefault();
    const d = Object.fromEntries(new FormData(f)), phone = normPhone(d.phone_number), err = {};
    if(!d.user_name.trim()) err.user_name = '請輸入使用者名稱';
    if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email.trim())) err.email = '請輸入正確的電子郵件';
    if(!/^[0-9]+$/.test(phone)) err.phone_number = '電話號碼只能包含數字';
    if(d.passwd.length < 8) err.passwd = '密碼至少 8 個字元';
    if(d.passwd2 !== d.passwd) err.passwd2 = '兩次輸入的密碼不一致';
    if(!showErrors(f, err)) return;
    btn.disabled = true;
    /* email、phone_number 與其他帳號重複時 422，errors 的 key 為重複的欄位 */
    try { finishLogin(await api('/auth/register', {method:'POST', body:{user_name:d.user_name.trim(), email:d.email.trim(), phone_number:phone, passwd:d.passwd}})); }
    catch(e2) { btn.disabled = false; handleApiError(e2, f); }
  };
};

/* ---------------- 個人資料（GET／PUT /api/me、PUT /api/me/password）：Member、Authority、Admin 共用 ---------------- */
function profileCard(u, extra=''){
  return `<div class="card row" style="gap:28px;align-items:center;padding:26px">
    <div class="avatar">${esc(u.user_name[0])}</div>
    <div style="flex:1;min-width:240px">
      <h2 style="margin-bottom:14px">${esc(u.user_name)}</h2>
      <dl class="kv"><dt>電子郵件</dt><dd>${esc(u.email)}</dd><dt>電話號碼</dt><dd>${esc(u.phone_number)}</dd>
        ${u.role==='authority' ? `<dt>所屬建築物</dt><dd>${esc(u.building?.name||'—')}</dd>` : ''}</dl>
    </div>
    <div class="profile-actions"><button class="btn" id="edit-profile">編輯資料</button><button class="btn" id="change-pw">修改密碼</button>${u.role==='member'?'<button class="btn danger" id="delete-account">刪除帳號</button>':''}${extra}</div>
  </div>`;
}
/* Authority、Admin 的個人資料頁 */
const pageMyProfile = async () => { state.user = await api('/me'); return `<div class="page-head"><div><h2>Profile</h2></div></div>${profileCard(state.user)}`; };
function bindProfile(){
  /* 刪除帳號（DELETE /api/me）：只有 Member 可以，soft delete（users.status = deleted），之後拒絕登入。
     Authority、Admin 不能自行刪除；Authority 帳號由 Admin 停用（API 第 2 節） */
  $('#delete-account') && ($('#delete-account').onclick = () => { const u = state.user;
    modal('刪除帳號', `<p>確定要刪除「${esc(u.user_name)}」的帳號嗎？刪除後將無法再登入。追蹤與預約紀錄會保留供保管單位查詢。</p>
      <label class="field">請輸入「刪除」以確認<input name="confirm" required autocomplete="off"></label>`, async fd=>{
      if(fd.confirm.trim() !== '刪除'){ toast('請輸入「刪除」以確認'); return false; }
      await api('/me', {method:'DELETE'});
      clearToken(); state.redirecting = true; location.href = 'guest.html#/';
      return false;
    }, '刪除帳號');
  });
  /* 修改密碼（PUT /api/me/password：old_passwd、new_passwd；舊密碼錯誤或新舊相同時 422） */
  $('#change-pw').onclick = () => {
    modal('修改密碼', `<div class="form-grid pw-grid">
      <label class="field">目前密碼<input type="password" name="old_passwd" required autocomplete="current-password"><small class="err" data-err="old_passwd"></small></label>
      <label class="field">新密碼<input type="password" name="new_passwd" required autocomplete="new-password"><small class="hint">至少 8 個字元，且不可與目前密碼相同</small><small class="err" data-err="new_passwd"></small></label>
      <label class="field">確認新密碼<input type="password" name="new_passwd2" required autocomplete="new-password"><small class="err" data-err="new_passwd2"></small></label></div>`, async (fd, f)=>{
      const err = {};
      if(fd.new_passwd.length < 8) err.new_passwd = '新密碼至少 8 個字元';
      else if(fd.new_passwd === fd.old_passwd) err.new_passwd = '新密碼不可與目前密碼相同';
      if(fd.new_passwd2 !== fd.new_passwd) err.new_passwd2 = '兩次輸入的新密碼不一致';
      if(!showErrors(f, err)) return false;
      await api('/me/password', {method:'PUT', body:{old_passwd:fd.old_passwd, new_passwd:fd.new_passwd}});
      toast('密碼已更新');
    }, '更新密碼');
  };
  /* 編輯資料（PUT /api/me：user_name、phone_number、email 三者都送）；Authority 名稱為處室，由系統管理員設定，不能自行修改 */
  $('#edit-profile').onclick = () => { const u = state.user, fixedName = u.role==='authority';
    modal('編輯個人資料', `<div class="form-grid">
      <label class="field">${fixedName?'處室名稱':'使用者名稱'}<input name="user_name" value="${esc(u.user_name)}" required maxlength="20"${fixedName?' readonly':''}>${fixedName?'<small class="hint">處室名稱由系統管理員設定</small>':''}<small class="err" data-err="user_name"></small></label>
      <label class="field">電話號碼<input name="phone_number" value="${esc(u.phone_number)}" required><small class="err" data-err="phone_number"></small></label>
      <label class="field">電子郵件<input type="email" name="email" value="${esc(u.email)}" required><small class="err" data-err="email"></small></label></div>`, async (fd, f)=>{
      const phone = normPhone(fd.phone_number);
      if(!showErrors(f, /^[0-9]+$/.test(phone) ? {} : {phone_number:'電話號碼只能包含數字'})) return false;
      state.user = await api('/me', {method:'PUT', body:{user_name:fixedName ? u.user_name : fd.user_name.trim(), phone_number:phone, email:fd.email.trim()}});
      toast('已更新');
    }, '儲存');
  };
}
bind['a/profile'] = bindProfile;
bind['ad/profile'] = bindProfile;
