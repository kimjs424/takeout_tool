/* ---------- 아이폰 정리 (v16) ---------- */
const IPB="{{IPHONE_BASE}}";
const IP_VID=/\.(mp4|mov|m4v|3gp|avi|mkv|mpg|mpeg|wmv)$/i;
let ipKind="all",ipPg=0,ipSel={},ipDf="diff",ipDp=0,ipS=null;
const ipKN={exact:"완전 동일",shot:"같은 촬영(형식·화질만 다름)",match:"원본 매칭(카톡 등)"};
const ipDN={diff:"촬영일과 다름",est:"추정 날짜",none:"촬영일을 못 찾음",manual:"직접 입력",ok:"이미 맞음",all:"전체"};
function ipCnt(){let n=0;Object.values(ipSel).forEach(s=>n+=s.size);$("ipcnt").textContent=n;return n}
async function loadIp(first){
  if(!first)ipSel={};
  let d;try{d=await j("/api/ip/state")}catch(e){return}
  if(first&&d.last&&d.last.extra&&!$("ipextra").value)$("ipextra").value=d.last.extra.join("\n");
  ipS=d.summary;$("ipres").style.display=ipS?"":"none";$("ipdupcard").style.display=ipS?"":"none";{const n=$("ipdupnote");if(n)n.style.display=ipS?"none":""}$("ipdtcard").style.display=ipS?"":"none";{const n=$("ipdtnote");if(n)n.style.display=ipS?"none":""}
  if(!ipS)return;
  const sl=d.src_label,s=ipS;
  const srcs=Object.entries(s.src).map(([k,v])=>`<span class="badge">${esc(sl[k]||k)} ${v.toLocaleString()}</span>`).join(" ");
  const ext=Object.entries(s.ext).map(([k,v])=>`${esc(k)} <b>${v.toLocaleString()}</b>`).join(" · ");
  const dts=Object.entries(s.dates).map(([k,v])=>`${esc(k)} <b>${v.toLocaleString()}</b>`).join(" · ");
  $("ipsum").innerHTML=`<div style="line-height:1.9">
   <b>사진·영상 ${s.total.toLocaleString()}개</b> (검사한 폴더 ${s.targets.length}곳)<br>
   <b>출처 판정</b> ${srcs}<br>
   <b>구글 json</b>: 있음 ${s.google.toLocaleString()} · 없음 ${s.no_json.toLocaleString()} <span class="sub">(json 이 없는 아이폰형 사진은 구글을 거치지 않은 원본일 가능성이 높습니다)</span><br>
   <b>형식</b> ${ext}<br><b>촬영일을 찾은 곳</b> ${dts}<br>
   <b>묶음</b>: 라이브포토 짝 ${s.live.toLocaleString()} · 편집본(IMG_E) ${s.edited.toLocaleString()} · AAE 편집정보 ${s.aae.toLocaleString()}</div>`
   +(s.heic&&!s.heif_ok?`<div class="sub" style="margin-top:8px;color:var(--red)">⚠ HEIC ${s.heic.toLocaleString()}장은 촬영일·카메라 정보를 읽었지만, <b>그림 비교(카톡 원본 찾기)와 미리보기</b>는 pillow-heif 가 있어야 합니다:  py -m pip install pillow-heif  (설치 후 처리 프로그램을 다시 시작하세요)</div>`:"");
  if(s.match_done){const m=s.match_info;$("ipmatchnote").innerHTML=`원본 찾기 결과: 날짜 없는 사진 ${m.queries.toLocaleString()}장 중 <b>${m.matched.toLocaleString()}장</b> 짝 찾음 · 못 찾은 ${m.orphan.toLocaleString()}장은 유일본일 수 있어 그대로 둠`+(m.heif_skipped?` · HEIC ${m.heif_skipped.toLocaleString()}장 비교 못 함`:"")}
  else $("ipmatchnote").textContent="";
  const g=s.groups||{},chip=(k,l,n)=>`<button class="chip ${ipKind===k?"on":""}" onclick="ipFil('${k}')">${l} <b>${n.toLocaleString()}</b></button>`;
  $("ipchips").innerHTML=chip("all","전체",(g.exact||0)+(g.shot||0)+(g.burst||0)+(g.match||0))+chip("exact","완전 동일",g.exact||0)+chip("shot","같은 촬영",g.shot||0)+chip("burst","⚠ 연사 의심",g.burst||0)+chip("match","원본 매칭",g.match||0);
  $("ipburstnote").innerHTML=(s.burst_pix?`밀리초 정보가 없는 사진 중 <b>그림이 거의 똑같아 백업·복사본으로 판단한 묶음 ${s.burst_pix.toLocaleString()}개</b>는 '같은 촬영'에 들어 있고 자동 추천에도 포함됩니다 (🖼 표시). `:"")
   +(s.burst_split?`그림이 서로 달라 다른 컷(연사)으로 보고 묶지 않은 사진 ${s.burst_split.toLocaleString()}장. `:"")
   +(g.burst?`<b>⚠ 연사 의심 ${g.burst.toLocaleString()}개</b>는 밀리초도 없고 그림도 비교하지 못한 묶음(주로 HEIC — pillow-heif 가 있으면 비교됩니다)입니다. 백업·복사본인 경우가 많으니 눈으로 확인한 뒤 [추천대로 선택 (연사 의심 포함)]을 쓰세요. `:"")
   +(s.burst_skip?`연사 구간에서 어느 컷의 사본인지 확실하지 않은 사진 ${s.burst_skip.toLocaleString()}장은 묶지 않았습니다.`:"");
  await ipGroups();await ipDates()}
function ipFil(k){ipKind=k;ipPg=0;loadIpKeep()}
async function loadIpKeep(){const sv=ipSel;await loadIp(true);ipSel=sv;ipCnt()}
async function ipScan(){
  const extra=$("ipextra").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  const r=await post("/api/ip/scan",{extra});if(!r.ok)return toast(r.error||"시작하지 못했습니다.");pollJob()}
async function ipMatch(){const r=await post("/api/ip/match",{});if(!r.ok)return toast(r.error||"시작하지 못했습니다.");pollJob()}
async function ipGroups(){
  const n=12,d=await j(`/api/ip/groups?kind=${ipKind}&p=${ipPg}&n=${n}`),tot=Math.max(1,Math.ceil(d.total/n));
  $("iplist").innerHTML=d.groups.length?d.groups.map(g=>{
    const sel=ipSel[g.id]||new Set();
    return `<div class="ipg"><h4><span class="badge">${ipKN[g.kind]}</span>${g.amb?'<span class="ipw">⚠ 연사 의심</span>':""}${g.pix?'<span class="badge" title="촬영 시각이 같고 그림이 거의 똑같음">🖼 그림 비교로 복사본 확인</span>':""}<span class="sub">${esc(g.note||"")}</span></h4>`+
    g.members.map((m,i)=>`<div class="ipm ${i?"":"keep"}">
      <div>${i?`<input type="checkbox" data-g="${g.id}" data-p="${esc(m.p)}" ${sel.has(m.p)?"checked":""} onchange="ipTog(this)">`:'<span title="남길 파일(추천)">✅</span>'}</div>
      ${ipThumb(m)}
      <div class="nm"><b>${i?"":"남김 추천 · "}${esc(m.name)}</b> <span class="badge">${esc(m.srcl)}</span>${m.google?' <span class="badge">구글 json</span>':""}${m.live?' <span class="badge">라이브</span>':""}${m.edited?' <span class="badge">편집본</span>':""}
        <div class="sub" style="font-size:11px">${esc(m.dir)}</div>
        <div class="sub">${fmt(m.size)}${m.w?` · ${m.w}×${m.h}`:""} · 촬영 ${m.ts?dts(m.ts):"-"}${m.tsl?` (${esc(m.tsl)})`:""}${m.kind==="photo"?` · 밀리초 <b>${m.sub?esc(m.sub):"없음"}</b>`:""} · 점수 ${m.score} <span style="opacity:.7">[${esc(m.why.join(", "))}]</span></div>
        ${m.warn?`<div class="ipw">⚠ ${esc(m.warn)}</div>`:""}</div></div>`).join("")+`</div>`}).join(""):`<div class="empty" style="padding:24px">해당하는 중복 묶음이 없습니다.</div>`;
  $("ippg").innerHTML=d.total>n?`<button class="btn sm" onclick="ipPgMv(-1)" ${ipPg?"":"disabled"}>◀ 이전</button> <b>${ipPg+1}</b> / ${tot} <button class="btn sm" onclick="ipPgMv(1)" ${ipPg<tot-1?"":"disabled"}>다음 ▶</button>`:"";
  ipCnt()}
function ipThumb(m){
  const v=IP_VID.test(m.name),t=`/api/ip/thumb?p=${q(m.p)}`;
  return `<div class="ipt" data-p="${esc(m.p)}" data-v="${v?1:0}" onclick="ipOpen(this)" title="클릭하면 크게 보기${v?' · 재생':''}">`+
   (v?`<video preload="metadata" muted playsinline poster="${t}" src="${IPB}/api/ip/raw?p=${q(m.p)}#t=0.5"></video><span class="ipplay">▶</span>`:`<img loading="lazy" src="${t}" alt="">`)+`</div>`}
function ipClose(){const o=document.querySelector(".iplb");if(o){const v=o.querySelector("video");if(v){v.pause();v.removeAttribute("src");v.load()}o.remove()}}
document.addEventListener("keydown",e=>{if(e.key==="Escape")ipClose()});
function ipOpen(el){
  ipClose();const p=el.dataset.p,v=el.dataset.v==="1",raw=`${IPB}/api/ip/raw?p=${q(p)}`;
  const o=document.createElement("div");o.className="iplb";
  o.innerHTML=(v?`<video class="iplbm" controls autoplay src="${raw}"></video>`:`<img class="iplbm" src="${raw}" alt="">`)+
   `<div class="ipmsg" style="display:none"></div><div class="ipbar"><span>${esc(base(p))}</span>
    <button class="btn sm" data-a="rev">📂 폴더에서 보기</button><button class="btn sm" data-a="x">닫기 ✕ (Esc)</button></div>`;
  o.addEventListener("click",e=>{if(e.target===o||e.target.dataset.a==="x")ipClose()});
  o.querySelector('[data-a="rev"]').onclick=async()=>{const r=await post("/api/ip/reveal",{p});if(!r.ok)toast(r.error||"열지 못했습니다.")};
  const m=o.querySelector(".iplbm"),msg=o.querySelector(".ipmsg");
  m.addEventListener("error",()=>{msg.style.display="";msg.innerHTML=v
    ?"이 브라우저가 이 영상을 재생하지 못합니다 (아이폰 영상은 HEVC 코덱이라 Chrome 에서는 안 나올 수 있습니다 — Edge 는 'HEVC 비디오 확장'이 있으면 재생됩니다).<br>아래 <b>📂 폴더에서 보기</b>를 눌러 기본 플레이어로 열어 보세요."
    :"이 형식은 브라우저에서 바로 볼 수 없습니다 (HEIC 는 pillow-heif 필요: py -m pip install pillow-heif · DNG 는 미지원).<br><b>📂 폴더에서 보기</b>로 사진 앱에서 열어 보세요.";m.style.display="none"});
  document.body.appendChild(o)}
function ipPgMv(d){ipPg=Math.max(0,ipPg+d);ipGroups()}
function ipTog(el){const g=el.dataset.g,p=el.dataset.p;(ipSel[g]=ipSel[g]||new Set());el.checked?ipSel[g].add(p):ipSel[g].delete(p);ipCnt()}
async function ipRec(kinds,amb){
  const d=await j("/api/ip/recommend?kinds="+kinds+(amb?"&amb=1":""));ipSel={};
  for(const [g,ps] of Object.entries(d.sel))ipSel[g]=new Set(ps);
  toast(d.n?`추천대로 ${d.n.toLocaleString()}개를 선택했습니다 ${amb?"연사 의심 묶음도 포함 — 눈으로 한 번 확인하세요. ":"(라이브 영상 손실 경고가 있는 것은 제외). "}아래 [삭제 대기함으로 보내기]를 눌러야 실행됩니다.`:"추천할 항목이 없습니다.");
  ipGroups()}
function ipClear(){ipSel={};ipGroups()}
async function ipApply(){
  const groups=Object.entries(ipSel).map(([id,s])=>({id:+id,trash:[...s]})).filter(x=>x.trash.length),n=ipCnt();
  if(!n)return toast("선택한 파일이 없습니다.");
  const ok=await ask("선택한 파일을 삭제 대기함으로 보낼까요?",`<ul><li>대상: <b>${n.toLocaleString()}</b>개 (짝이 되는 라이브 영상·AAE·json 도 함께)</li>
   <li>각 묶음에서 ✅ 로 표시된 '남길 파일'은 그대로 둡니다.</li></ul><div class="sub">진짜 삭제가 아니라 삭제 대기함으로 이동하며, [작업기록·복원]에서 되돌릴 수 있습니다.</div>`,"삭제 대기함으로 보내기");
  if(!ok)return;
  const r=await post("/api/ip/apply",{groups});if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}
/* ----- 날짜 ----- */
(function(){const st=document.createElement("style");st.textContent=`.ipdr{display:grid;grid-template-columns:24px 96px minmax(0,1.3fr) minmax(0,1.7fr);gap:10px;padding:8px 4px;border-top:1px solid var(--line);font-size:12.5px;align-items:center}
.ipdr.dth{font-weight:800;color:var(--sub);border-top:0}.ipdr .nm{word-break:break-all}.ipde{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.ipdin{min-width:0!important;width:210px}`;document.head.appendChild(st)})();
let ipDSel=new Set(),ipDRows={};
const ipPad=n=>String(n).padStart(2,"0");
function ipLocal(t){const d=new Date(t*1000);return `${d.getFullYear()}-${ipPad(d.getMonth()+1)}-${ipPad(d.getDate())}T${ipPad(d.getHours())}:${ipPad(d.getMinutes())}:${ipPad(d.getSeconds())}`}
function ipEpoch(v){if(!v)return null;const t=new Date(v).getTime();return isNaN(t)?null:t/1000}
async function ipDates(){
  const n=Math.min(OPT.ui_plan_page||40,30),d=await j(`/api/ip/dates?f=${ipDf}&p=${ipDp}&n=${n}`),c=d.counts||{},tot=Math.max(1,Math.ceil(d.total/n));
  $("ipdchips").innerHTML=["diff","est","none","manual","ok","all"].map(k=>`<button class="chip ${ipDf===k?"on":""}" onclick="ipDfil('${k}')">${ipDN[k]} <b>${(k==="all"?Object.entries(c).filter(([x])=>x!=="manual").reduce((a,[,b])=>a+b,0):(c[k]||0)).toLocaleString()}</b></button>`).join("");
  $("ipdc").disabled=!d.win;$("ipdcnote").textContent=d.win?"":"(Windows 에서만 가능)";if(!d.win)$("ipdc").checked=false;
  ipDRows={};d.rows.forEach(r=>ipDRows[r.p]=r);
  const canEdit=r=>r.cat==="none"||r.cat==="est"||r.s==="직접 입력";
  const anyEdit=d.rows.some(canEdit);
  const hint=ipDf==="est"?`<div class="sub" style="margin-bottom:6px;line-height:1.7">추정 날짜 = 카톡 받은 날·파일명·영상 기록시각입니다. 사진을 보고 맞는 날짜를 직접 넣으세요. (원본과 짝지어진 사진은 원본의 촬영일을 써서 '촬영일과 다름'에 들어갑니다)</div>`
    :ipDf==="none"?`<div class="sub" style="margin-bottom:6px;line-height:1.7">파일 안에도 json 에도 파일명에도 날짜가 없는 사진입니다. 사진을 클릭해 크게 보고 날짜를 직접 넣으세요. 같은 폴더의 앞·뒤 사진 날짜를 힌트로 보여 줍니다. <a class="btn sm" href="/api/ip/none.csv">📄 목록 CSV</a></div>`:"";
  $("ipdnone").innerHTML=hint+(anyEdit?`<div class="tool" style="margin:0 0 6px"><button class="btn sm" onclick="ipDselAll(true)">이 페이지 전체 선택</button> <button class="btn sm" onclick="ipDselAll(false)">선택 해제</button>
    <span class="sub"><b id="ipdsn">${ipDSel.size}</b>개 선택</span><span class="grow"></span>
    <input class="inp ipdin" type="datetime-local" step="1" id="ipdbulk"><button class="btn primary needs-idle" onclick="ipSetBulk()">선택한 사진에 이 날짜 넣기</button>
    <button class="btn needs-idle" onclick="ipSetNb()" title="같은 폴더에서 이름 순서로 앞(없으면 뒤)에 있는 사진의 날짜를 각각 넣습니다">선택한 사진에 앞·뒤 사진 날짜 넣기</button>${ipDf==="est"?`<button class="btn needs-idle" onclick="ipSetConfirm()" title="사진을 보고 지금 표시된 추정 날짜가 맞을 때, 그 날짜를 그대로 '직접 입력'으로 결정합니다">✔ 선택한 추정 날짜 그대로 결정</button>`:""}</div>
   <div class="tool" style="margin:0 0 8px"><label class="oc"><input type="checkbox" id="ipdnow" checked> 입력하면 파일 날짜(아래 '바꿀 날짜')에도 바로 반영</label>
    <label class="oc"><input type="checkbox" id="ipdjson"> 사진 옆에 json(촬영일)도 만들기 — 사진뷰어가 파일명 날짜 대신 이 날짜를 읽게 됩니다</label></div>`:"");
  $("ipdlist").innerHTML=`<div class="ipdr dth"><div></div><div>사진</div><div>파일 · 현재 판정</div><div>촬영 날짜 (직접 입력)</div></div>`+
   (d.rows.length?d.rows.map(r=>{
     const ed=canEdit(r),nb=r.nb||{},fb=(k,l)=>nb[k]?`<button class="btn sm" data-t="${nb[k][1]}" title="${esc(nb[k][0])}" onclick="ipFillNb(this)">${l} ${dts(nb[k][1]).slice(0,19)}</button>`:"";
     return `<div class="ipdr" data-p="${esc(r.p)}"><div>${ed?`<input type="checkbox" data-p="${esc(r.p)}" ${ipDSel.has(r.p)?"checked":""} onchange="ipDck(this)">`:""}</div>
      ${ipThumb({p:r.p,name:base(r.p)})}
      <div class="nm" title="${esc(r.p)}"><b>${esc(base(r.p))}</b><div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
       <div class="sub">${r.t==null?'<span class="bad">촬영일을 못 찾음</span>':dts(r.t)+' <span class="badge">'+esc(r.s)+'</span>'}</div>
       <div class="sub" style="font-size:11px">만든 <span class="${r.dc?"bad":""}">${dts(r.c)}</span> · 수정 <span class="${r.dm?"bad":""}">${dts(r.m)}</span></div></div>
      <div>${ed?`<div class="ipde"><input class="inp ipdin" type="datetime-local" step="1" value="${r.t?ipLocal(r.t):""}"><button class="btn sm primary needs-idle" onclick="ipSetRow(this)">적용</button>
         ${r.s==="직접 입력"?'<button class="btn sm needs-idle" onclick="ipClearRow(this)">입력 지우기</button>':""}</div>
        <div class="ipde" style="margin-top:6px">${fb("prev","⬆ 앞 사진")}${fb("next","⬇ 뒤 사진")}</div>`:'<span class="sub">믿을 만한 날짜라 직접 입력은 필요 없습니다</span>'}</div></div>`}).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다.</div>`);
  $("ipdpg").innerHTML=d.total>n?`<button class="btn sm" onclick="ipDpMv(-1)" ${ipDp?"":"disabled"}>◀ 이전</button> <b>${ipDp+1}</b> / ${tot} <button class="btn sm" onclick="ipDpMv(1)" ${ipDp<tot-1?"":"disabled"}>다음 ▶</button>`:""}
function ipDck(el){el.checked?ipDSel.add(el.dataset.p):ipDSel.delete(el.dataset.p);const e=$("ipdsn");if(e)e.textContent=ipDSel.size}
function ipDselAll(on){document.querySelectorAll('#ipdlist .ipdr input[type=checkbox]').forEach(e=>{e.checked=on;ipDck(e)})}
function ipFillNb(btn){const i=btn.closest(".ipdr").querySelector("input[type=datetime-local]");i.value=ipLocal(+btn.dataset.t)}
async function ipSetItems(items){
  const body={items,m:$("ipdm").checked,c:$("ipdc").checked,apply:!!($("ipdnow")&&$("ipdnow").checked),json:!!($("ipdjson")&&$("ipdjson").checked)};
  const r=await post("/api/ip/date-set",body);
  if(!r.ok)return toast(r.error||"저장하지 못했습니다.");
  toast(`촬영일 ${r.n.toLocaleString()}개 저장`+(r.cleared?` · 지움 ${r.cleared}`:"")+(r.json?` · json ${r.json}개 만듦`:"")+(r.bad?` · 건너뜀 ${r.bad}`:"")+(body.apply&&r.n?(r.apply?" · 파일 날짜 반영 중":" · 파일 날짜 반영 안 됨"+(r.apply_msg?" ("+r.apply_msg+")":"")):""));
  ipDSel=new Set();await loadIpKeep();pollJob()}
function ipSetRow(btn){const row=btn.closest(".ipdr"),t=ipEpoch(row.querySelector("input[type=datetime-local]").value);
  if(t==null)return toast("날짜와 시간을 입력하세요.");ipSetItems([{p:row.dataset.p,t}])}
function ipClearRow(btn){ipSetItems([{p:btn.closest(".ipdr").dataset.p,t:null}])}
function ipSetBulk(){const t=ipEpoch($("ipdbulk").value);if(t==null)return toast("선택한 사진에 넣을 날짜와 시간을 입력하세요.");
  if(!ipDSel.size)return toast("먼저 사진을 선택하세요.");ipSetItems([...ipDSel].map(p=>({p,t})))}
function ipSetConfirm(){if(!ipDSel.size)return toast("먼저 사진을 선택하세요.");
  const items=[];ipDSel.forEach(p=>{const r=ipDRows[p];if(r&&r.t!=null)items.push({p,t:r.t})});
  if(!items.length)return toast("이 페이지에서 선택한 사진 중 결정할 추정 날짜가 있는 것이 없습니다.");ipSetItems(items)}
function ipSetNb(){if(!ipDSel.size)return toast("먼저 사진을 선택하세요.");
  const items=[];let skip=0;ipDSel.forEach(p=>{const nb=(ipDRows[p]||{}).nb||{},v=nb.prev||nb.next;v?items.push({p,t:v[1]}):skip++});
  if(!items.length)return toast("이 페이지에서 선택한 사진 중 앞·뒤 사진 날짜가 있는 것이 없습니다.");
  if(skip)toast(`앞·뒤 날짜를 알 수 없는 ${skip}개는 건너뜁니다.`);ipSetItems(items)}
function ipDfil(k){ipDf=k;ipDp=0;ipDates()}
function ipDpMv(d){ipDp=Math.max(0,ipDp+d);ipDates()}
async function ipDateApply(){
  const m=$("ipdm").checked,c=$("ipdc").checked,est=$("ipdest").checked;if(!m&&!c)return toast("바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const ok=await ask("촬영 날짜로 파일 날짜를 맞출까요?",`<ul><li>바꿀 날짜: ${[m?"파일 수정 날짜":"",c?"파일 만든 날짜":""].filter(Boolean).join(", ")}</li>
   <li>${est?"<b>추정 날짜(카톡 받은 날·파일명)도 포함</b>합니다.":"추정 날짜는 건드리지 않습니다."}</li></ul><div class="sub">사진 내용·파일 안의 촬영 정보는 바뀌지 않고, [작업기록·복원]에서 되돌릴 수 있습니다.</div>`,"맞추기");
  if(!ok)return;const r=await post("/api/ip/date-apply",{m,c,est});if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}
async function ipOrganize(){
  const dest=$("ipdest_dir").value.trim(),est=$("ipdest2").checked;if(!dest)return toast("옮길 폴더(정리완료 폴더)를 지정하세요.");
  const ok=await ask("날짜별 폴더로 옮길까요?",`<ul><li>옮길 곳: <b>${esc(dest)}</b> 아래 <b>연도/연-월</b> 폴더</li><li>라이브 영상·AAE·json 도 함께 옮깁니다.</li>
   <li>같은 이름의 파일이 이미 있으면 그 파일은 건드리지 않고 건너뜁니다.</li>${est?"<li><b>추정 날짜 파일도 포함</b></li>":"<li>추정 날짜·날짜 없는 파일은 옮기지 않습니다.</li>"}</ul>
   <div class="sub">[작업기록·복원]에서 원래 위치로 되돌릴 수 있습니다. 끝난 뒤에는 목록이 바뀌므로 다시 검사하세요.</div>`,"옮기기");
  if(!ok)return;const r=await post("/api/ip/organize",{dest,est});if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}
