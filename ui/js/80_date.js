/* ---------- 날짜 정보 보완 ---------- */
let dtf="diff",dtp=0,dtSum=null,dtg="all",dtG9={},dtFixJ=true,dtSel={},dtIds={},dtIdsSig="",dtMvCreate=true;
const dts=t=>t==null?"-":new Date(t*1000).toLocaleString("ko-KR",{hour12:false,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"});
function dtDefaults(){
  if(!$("dtrec")||!oSch.length)return;
  const it=oSch.find(x=>x.key==="date_order");if(it)$("dtorder").innerHTML=it.options.map(o=>`<option ${o===OPT.date_order?"selected":""}>${esc(o)}</option>`).join("");
  const fb=oSch.find(x=>x.key==="date_fallback");if(fb)$("dtfb").innerHTML=fb.options.map(o=>`<option ${o===OPT.date_fallback?"selected":""}>${esc(o)}</option>`).join("");
  $("dtrec").checked=!!OPT.date_recursive;$("dtname").checked=!!OPT.date_use_name;$("dttol").value=OPT.date_tol;
  $("dtm").checked=!!OPT.date_set_mtime;$("dtc").checked=!!OPT.date_set_ctime;
}
async function dtPreview(){
  const r=await post("/api/date/plan",{root:$("dtroot").value,recursive:$("dtrec").checked,order:$("dtorder").value,fallback:$("dtfb").value,use_name:$("dtname").checked,tol:$("dttol").value});
  if(!r.ok)return toast(r.error||"확인을 시작하지 못했습니다.");dtp=0;dtf="diff";pollJob()}
async function loadDate(first){
  const d=await j("/api/date/plan"),s=d.summary;dtSum=s;
  if(first&&!$("dtroot").value&&d.last)$("dtroot").value=d.last.root||"";
  $("dtc").disabled=!s.win;$("dtcnote").textContent=s.win?"":"(Windows 에서만 가능)";if(!s.win)$("dtc").checked=false;
  $("dtres").style.display=s.total?"":"none";if(!s.total)return;
  const srcs=Object.entries(s.src).map(([k,v])=>`${esc(k)} ${v.toLocaleString()}`).join(" · ");
  $("dtsum").innerHTML=`<b>${esc(s.root)}</b> · 사진/동영상 ${s.total.toLocaleString()}개 — 촬영 날짜를 찾은 출처: ${srcs}`;
  if(dtf==="gap9"&&!s.gap9){dtf="diff";dtg="all"}
  if(dtf==="fy"&&!s.fy)dtf="diff";
  if(dtf==="tz"&&!s.tz)dtf="diff";
  if(dtf==="mkj"&&!s.nojson)dtf="diff";
  const chip=(k,l,n)=>`<button class="chip ${dtf===k?"on":""}" onclick="dtFil('${k}')">${l} ${n.toLocaleString()}</button>`;
  $("dtchips").innerHTML=chip("diff","촬영일과 다름",s.diff)+(s.gap9?chip("gap9","⏱ 9시간 어긋남 (시간대 오류 의심)",s.gap9):"")+(s.fy?chip("fy","📁 폴더 기준",s.fy):"")+(s.tz?chip("tz","🌏 시차(해외)",s.tz):"")+(s.nojson?chip("mkj","📝 json 없는 사진",s.nojson):"")+chip("ok","이미 맞음",s.ok)+chip("none","촬영일을 못 찾음",s.none)+chip("all","전체",s.total);
  $("dtwhy").innerHTML=dtf==="none"&&s.none?`<b>못 찾은 이유</b> (많은 순): ${s.why.map(([k,v])=>`${esc(k)} <b>${v.toLocaleString()}</b>`).join(" / ")}<br>
    <b>확장자별</b>: ${s.ext.map(([k,v])=>`${esc(k)} <b>${v.toLocaleString()}</b>`).join(" · ")}
    <a class="btn sm" href="/api/date/none.csv" style="margin-left:8px">📄 못 찾은 파일 목록 CSV</a>`:"";
  $("dtgo").textContent=`📅 촬영일과 다른 ${s.diff.toLocaleString()}개 맞추기`;$("dtgo").disabled=!s.diff;
  await dtRows()}
function dtFil(k){dtf=k;dtp=0;loadDate(false)}
async function dtRows(){
  if(dtf==="gap9")return dtRowsG9();
  if(dtf==="fy")return dtRowsFY();
  if(dtf==="tz")return dtRowsTZ();
  if(dtf==="mkj")return dtRowsMKJ();
  $("dtg9").style.display="none";
  const n=OPT.ui_plan_page||40,d=await j(`/api/date/rows?f=${dtf}&p=${dtp}&n=${n}`),tot=Math.max(1,Math.ceil(d.total/n));
  const gap=r=>{if(r.t==null||r.m==null)return"";const h=(r.m-r.t)/3600;if(Math.abs(h)<0.01)return"";
    const a=Math.abs(h),s=a>=1?(Math.abs(a-Math.round(a))<0.02?Math.round(a)+"시간":a.toFixed(1)+"시간"):Math.round(a*60)+"분";
    return `<div class="sub" style="font-size:11px">수정일이 촬영보다 <b class="bad">${s} ${h<0?"이름":"늦음"}</b></div>`};
  $("dtlist").innerHTML=`<div class="dtr dth dtrp"><div>사진</div><div>파일</div><div>촬영 날짜 (출처)</div><div>파일 만든 날짜</div><div>파일 수정 날짜</div></div>`+
   (d.rows.length?d.rows.map(r=>`<div class="dtr dtrp">${dtThumb(r.p)}<div class="nm" title="${esc(r.p)}">${esc(base(r.p))}<div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
     <button class="btn sm" onclick="dtReveal(this)" data-p="${esc(r.p)}">📂 폴더에서 보기</button></div>
     <div>${r.t==null?'<span class="sub">찾지 못함</span><div class="sub" style="font-size:11px">'+esc(r.why)+'</div>':dts(r.t)+' <span class="badge">'+esc(r.s)+'</span>'}${gap(r)}</div>
     <div class="${r.dc?"bad":""}">${dts(r.c)}</div><div class="${r.dm?"bad":""}">${dts(r.m)}</div></div>`).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다.</div>`);
  $("dtpg").innerHTML=d.total>n?`<button class="btn sm" onclick="dtPg(-1)" ${dtp?"":"disabled"}>◀ 이전</button> <b>${dtp+1}</b> / ${tot} <button class="btn sm" onclick="dtPg(1)" ${dtp<tot-1?"":"disabled"}>다음 ▶</button>`:""}
function dtPg(d){dtp=Math.max(0,dtp+d);dtRows()}
async function dtApply(){
  if(!dtSum||!dtSum.diff)return;
  const m=$("dtm").checked,c=$("dtc").checked;if(!m&&!c)return toast("바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const ok=await ask("촬영 날짜로 파일 날짜를 맞출까요?",
   `<ul><li>대상: 촬영일과 다른 파일 <b>${dtSum.diff.toLocaleString()}</b>개</li><li>바꿀 날짜: ${[m?"파일 수정 날짜":"",c?"파일 만든 날짜":""].filter(Boolean).join(", ")}</li>
    <li>촬영 날짜를 못 찾은 파일 ${dtSum.none.toLocaleString()}개는 건드리지 않습니다.</li></ul>
    <div class="sub">사진 내용은 바뀌지 않으며, [작업기록·복원]에서 원래 날짜로 되돌릴 수 있습니다.</div>`,"맞추기");
  if(!ok)return;
  const r=await post("/api/date/apply",{m,c});if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}


const DT_VID=/\.(mp4|mov|m4v|3gp|avi|mkv|mpg|mpeg|wmv)$/i;
function dtThumb(p){return `<div class="ipt" data-p="${esc(p)}" onclick="dtOpen(this)" title="클릭하면 크게 보기"><img loading="lazy" src="/api/date/thumb?p=${q(p)}" alt=""></div>`}
async function dtReveal(el){const r=await post("/api/date/reveal",{p:el.dataset.p});if(!r.ok)toast(r.error||"열지 못했습니다.")}
function dtOpen(el){
  const p=el.dataset.p;if(typeof ipClose==="function")ipClose();
  if(DT_VID.test(p)){dtReveal({dataset:{p}});return}
  const o=document.createElement("div");o.className="iplb";
  o.innerHTML=`<img class="iplbm" src="/api/date/raw?p=${q(p)}" alt=""><div class="ipmsg" style="display:none"></div><div class="ipbar"><span>${esc(base(p))}</span>
    <button class="btn sm" data-a="rev">📂 폴더에서 보기</button><button class="btn sm" data-a="x">닫기 ✕ (Esc)</button></div>`;
  o.addEventListener("click",e=>{if(e.target===o||e.target.dataset.a==="x")o.remove()});
  o.querySelector('[data-a="rev"]').onclick=()=>dtReveal({dataset:{p}});
  const m=o.querySelector(".iplbm"),msg=o.querySelector(".ipmsg");
  m.addEventListener("error",()=>{msg.style.display="";msg.innerHTML="이 형식은 브라우저에서 바로 볼 수 없습니다.<br><b>📂 폴더에서 보기</b>로 사진 앱에서 열어 보세요.";m.style.display="none"});
  document.body.appendChild(o)}

/* ---------- 9시간 어긋남: 어느 쪽이 맞는지 가려서 결정 ---------- */
const DTG9N={all:"전체",json:"json 추천",file:"파일 날짜 추천",human:"직접 확인 필요",done:"결정함"};
function dtQ(){const a=$("dtq0"),b=$("dtq1");return `&q0=${a?a.value:22}&q1=${b?b.value:7}`}
function dtMC(){return {m:$("dtm").checked,c:$("dtc").checked,fixjson:dtFixJ}}
async function dtRowsG9(){
  const n=Math.min(OPT.ui_plan_page||40,30),d=await j(`/api/date/gap9?g=${dtg}&p=${dtp}&n=${n}${dtQ()}`),c=d.counts,tot=Math.max(1,Math.ceil(d.total/n));dtG9=d;{const sig=JSON.stringify(c);if(sig!==dtIdsSig){dtIds={};dtIdsSig=sig}}
  const q0=$("dtq0")?$("dtq0").value:d.q0,q1=$("dtq1")?$("dtq1").value:d.q1;
  const g9=$("dtg9");g9.style.display="";
  g9.innerHTML=`<div class="sub" style="line-height:1.8;margin-bottom:8px"><b>⏱ 9시간 어긋남</b> — 촬영 날짜(구글 기록)와 파일 수정 날짜가 정확히 9시간 어긋난 사진입니다 (구글 Takeout 이 시간대를 UTC 로 본 경우).
    <b>어느 쪽이 맞는지는 사진마다 다릅니다.</b> <b>국내(GPS)로 확인된 사진은 json·수정일 중 낮인 쪽을 자동으로 결정 대상으로 잡고, 해외 사진만 사람이 선택</b>합니다 (위치는 [🔍 사진 분석]에서 확인 — 사진 GPS, 없으면 같은 날 다른 사진의 GPS). 아래 세 가지를 점수로 합쳐 추천하고, 애매하면 <b>직접 확인 필요</b>로 남깁니다.<br>
    ① 사진 속 하늘(낮)·어두움과 불빛(밤) ② 그 달의 일출·일몰 ③ 사람이 잘 찍지 않는 시간(아래 입력). 폴더 연도가 있으면 <b>1차로 폴더 연도</b>와 맞는 쪽을 고르고, 연도가 같고 날짜가 다르면 <b>파일 수정 날짜</b>를 따르며, 같은 날일 때만 위 점수(시간)를 참고합니다. 실내 사진은 낮밤을 알 수 없어 시간대만으로 판단합니다. 추천은 참고용이니 [추천대로 한꺼번에 처리]는 미리보기를 확인한 뒤 적용하세요.</div>
   <div class="tool" style="margin:0 0 8px"><button class="btn needs-idle" onclick="dtG9Scan()">🔍 사진 분석 (낮/밤·촬영 장소 확인) <b>${c.analyzed.toLocaleString()}</b>/${c.total.toLocaleString()}</button>
    ${d.geo?`<span class="sub" title="위치 확인: 사진 GPS 또는 같은 날 다른 사진의 GPS">📍 국내 <b>${d.geo.kr.toLocaleString()}</b> · 🌏 해외(·섞임) <b>${d.geo.abroad.toLocaleString()}</b> · 위치 모름 <b>${d.geo.unk.toLocaleString()}</b></span>`:""}<span class="sub">잘 안 찍는 시간</span><input class="inp" id="dtq0" type="number" min="0" max="24" value="${q0}" style="min-width:0;width:60px" onchange="dtRows()"><span class="sub">시 ~</span><input class="inp" id="dtq1" type="number" min="0" max="24" value="${q1}" style="min-width:0;width:60px" onchange="dtRows()"><span class="sub">시</span>
    <span class="grow"></span><button class="btn primary needs-idle" onclick="dtG9Auto()">🤖 추천대로 한꺼번에 처리 (먼저 미리보기)</button></div>
   <div class="tool" style="margin:0 0 8px"><label class="oc"><input type="checkbox" id="dtfixj" ${dtFixJ?"checked":""} onchange="dtFixJ=this.checked"> '파일 날짜가 맞음 → 그대로 둠'을 누를 때 구글 json 의 촬영시각도 파일 날짜로 고치기 (원래 json 은 takeout_json_backup 폴더에 복사해 둠)</label>
    ${d.nfix?`<button class="btn sm needs-idle" onclick="dtG9Unfix()">↩ json 시각 고친 ${d.nfix.toLocaleString()}개 되돌리기</button>`:""}</div>
   <div class="tool" style="margin:0">${["all","json","file","human","done"].map(k=>`<button class="chip ${dtg===k?"on":""}" onclick="dtG9F('${k}')">${DTG9N[k]} <b>${(k==="all"?c.total:c[k]).toLocaleString()}</b></button>`).join("")}</div></div>
   <div id="dtselbar" class="tool" style="margin:8px 0 0;padding:8px 10px;border:1px solid var(--line);border-radius:10px;flex-wrap:wrap"></div>`;
  $("dtlist").innerHTML=`<div class="dtr dth dtrp"><div>사진</div><div>파일</div><div>촬영 날짜(구글 기록) · 시간대</div><div>파일 수정 날짜 · 시간대</div><div>사진 판정 · 추천 · 결정</div></div>`+
   (d.rows.length?d.rows.map(r=>{const jd=r.j,pk={json:"json 시각",file:"파일 날짜",human:"직접 확인 필요"}[jd.pick];
     const ib=jd.img==="낮"?"☀ 낮":jd.img==="밤"?"🌙 밤":"❔ 모름";
     return `<div class="dtr dtrp"><div>${dtThumb(r.p)}</div><div class="nm" title="${esc(r.p)}">${esc(base(r.p))}<div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
      <button class="btn sm" onclick="dtReveal(this)" data-p="${esc(r.p)}">📂 폴더에서 보기</button></div>
      <div><b>${dts(r.t)}</b> <span class="badge">${esc(r.s)}</span><div class="sub" style="font-size:11px">${esc(jd.pj)}</div></div>
      <div><b>${dts(r.m)}</b><div class="sub" style="font-size:11px">${esc(jd.pf)}</div></div>
      <div><div class="sub" style="font-size:11px"><b>${ib}</b> ${esc(jd.imgwhy)}</div>
       <div class="sub" style="font-size:11px">${jd.geo?(jd.geo.kind==="kr"?"📍 <b>국내</b>":"🌏 <b class='bad'>"+(jd.geo.kind==="abroad"?"해외":"국내·해외 섞임")+"</b>")+" · "+esc(jd.geo.why):"📍 위치 모름 (분석 전이거나 GPS 없음)"}</div>
       <div class="sub" style="margin:2px 0 6px">추천: <b class="${jd.pick==="human"?"":"ok"}">${pk}</b> <span style="font-size:11px">· ${esc(jd.rule||"")}</span></div>
       ${r.dec?`<div class="sub"><b>${r.dec==="file"?"파일 날짜가 맞다고 결정함":"결정함"}</b> <button class="btn sm needs-idle" onclick="dtG9One(this,'clear')" data-p="${esc(r.p)}">결정 취소</button></div>`
        :`<div class="ipde" style="margin-bottom:6px"><label class="oc"><input type="checkbox" class="dtsel" data-k="json" data-p="${esc(r.p)}" onchange="dtSelOne(this)"> json 선택</label> <label class="oc"><input type="checkbox" class="dtsel" data-k="file" data-p="${esc(r.p)}" onchange="dtSelOne(this)"> 파일 선택</label></div>
         <div class="ipde"><button class="btn sm primary needs-idle" onclick="dtG9One(this,'json')" data-p="${esc(r.p)}" title="촬영 날짜(구글 기록)가 맞다 → 파일 날짜를 ${dts(r.t)} 로 바꿉니다">촬영 날짜가 맞음 → 파일 날짜를 이걸로 바꿈</button>
         <button class="btn sm needs-idle" onclick="dtG9One(this,'file')" data-p="${esc(r.p)}" title="파일 수정 날짜가 맞다 → 파일 날짜는 그대로 두고 결정합니다 (위 체크가 켜져 있으면 json 촬영시각도 파일 날짜로 고침)">파일 날짜가 맞음 → 그대로 둠</button></div>`}</div></div>`}).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다.</div>`);
  $("dtpg").innerHTML=d.total>n?`<button class="btn sm" onclick="dtPg(-1)" ${dtp?"":"disabled"}>◀ 이전</button> <b>${dtp+1}</b> / ${tot} <button class="btn sm" onclick="dtPg(1)" ${dtp<tot-1?"":"disabled"}>다음 ▶</button>`:"";dtSelSync();dtGetIds().then(dtSelBar).catch(()=>{})}
function dtG9F(k){dtg=k;dtp=0;dtRows()}
async function dtG9Scan(){const r=await post("/api/date/gap9-scan",{});if(!r.ok)return toast(r.error||"시작하지 못했습니다.");if(r.msg){toast(r.msg);return}pollJob()}
async function dtG9One(el,pick){
  const o=dtMC(),r=await post("/api/date/gap9-decide",{items:[{p:el.dataset.p,pick}],m:o.m,c:o.c,fixjson:o.fixjson});
  if(!r.ok)return toast(r.error||"결정하지 못했습니다.");
  if(pick==="json"&&r.failed)toast("파일 날짜를 바꾸지 못했습니다. 작업기록을 확인하세요.");
  delete dtSel[el.dataset.p];loadDate(false)}
async function dtG9Auto(){
  const o=dtMC(),d=await j(`/api/date/gap9?g=all&p=0&n=1${dtQ()}`),c=d.counts,nj=c.json,nf=c.file;
  if(!nj&&!nf)return toast("자동으로 가를 수 있는 사진이 없습니다. (사진 분석을 먼저 해 보세요)");
  if(nj&&!o.m&&!o.c)return toast("위쪽에서 바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const un=c.total-c.analyzed;
  const ok=await ask("추천대로 한꺼번에 처리할까요?",
   `<ul><li>json 시각이 맞다고 보는 사진 <b>${nj.toLocaleString()}</b>개 → 파일 날짜를 촬영 날짜로 <b>바꿉니다</b> (${[o.m?"파일 수정 날짜":"",o.c?"파일 만든 날짜":""].filter(Boolean).join(", ")})</li>
    <li>파일 날짜가 맞다고 보는 사진 <b>${nf.toLocaleString()}</b>개 → 파일은 그대로 두고, ${o.fixjson?"구글 json 의 촬영시각을 파일 날짜로 <b>고칩니다</b> (json 이 없는 사진은 결정만 기록)":"결정만 기록합니다"}</li>
    <li>직접 확인 필요로 남는 사진 <b>${c.human.toLocaleString()}</b>개는 건드리지 않습니다</li>
    ${un?`<li class="bad">사진 분석을 하지 않은 사진 ${un.toLocaleString()}개는 시간대만으로 판단한 결과입니다. 분석 후 적용하면 더 정확합니다.</li>`:""}</ul>
    <div class="sub">바꾼 날짜는 [작업기록·복원]에서 되돌릴 수 있습니다. 결정 후에도 줄마다 [결정 취소]를 쓸 수 있는 건 '파일 날짜가 맞음'으로 결정한 사진뿐입니다.</div>`,"적용");
  if(!ok)return;
  const r=await post("/api/date/gap9-auto",{m:o.m,c:o.c,fixjson:o.fixjson,q0:+($("dtq0")||{value:22}).value,q1:+($("dtq1")||{value:7}).value});
  if(!r.ok)toast(r.error||"시작하지 못했습니다.");pollJob()}
async function dtG9Unfix(){
  const ok=await ask("고친 json 촬영시각을 되돌릴까요?","백업해 둔 원래 json 으로 모두 되돌립니다. 되돌린 사진은 다시 [9시간 어긋남]에 나타납니다.","되돌리기");
  if(!ok)return;const r=await post("/api/date/gap9-unfix",{});toast(r.ok?`json ${r.restored}개 되돌림`+(r.failed?` · 실패 ${r.failed}개`:""):"되돌리지 못했습니다.");loadDate(false)}

/* ---------- 폴더 기준: 1차 폴더 연도 · 2차 수정일 ---------- */
async function dtRowsFY(){
  const n=Math.min(OPT.ui_plan_page||40,30),d=await j(`/api/date/fy?p=${dtp}&n=${n}`),c=d.counts,tot=Math.max(1,Math.ceil(d.total/n));
  const g9=$("dtg9");g9.style.display="";
  g9.innerHTML=`<div class="sub" style="line-height:1.8;margin-bottom:8px"><b>📁 폴더 기준</b> — 구글은 촬영 연도 폴더(예: 2004년의 사진)에 사진을 넣으므로 <b>1차는 폴더 연도</b>, <b>2차는 사진 수정일</b>로 정합니다.
    json·EXIF 날짜의 연도가 폴더와 다르거나 촬영일을 못 찾은 사진이 여기 모입니다.<br>
    · 수정일의 연도가 폴더와 같으면 → <b>수정일을 그대로 믿습니다</b> (파일은 안 바꿈, 체크하면 구글 json 시각을 수정일로 고침)<br>
    · 수정일 연도도 다르면 → <b>폴더 연도 1월 1일 12:00</b> 으로 파일 날짜를 정합니다. 이 사진들은 [촬영일과 다른 파일 맞추기]에서 빠집니다.</div>
   <div class="tool" style="margin:0 0 8px"><label class="oc"><input type="checkbox" id="dtfixj" ${dtFixJ?"checked":""} onchange="dtFixJ=this.checked"> 수정일을 믿을 때 구글 json 촬영시각도 수정일로 고치기 (원래 json 은 백업)</label><span class="grow"></span>
    <button class="btn primary needs-idle" onclick="dtFyAll()">📁 제안대로 모두 적용 (수정일 유지 ${c.keep.toLocaleString()} · 폴더 연도로 ${c.folder.toLocaleString()})</button></div>
   <div class="tool" style="margin:0 0 8px"><span class="sub"><b>폴더 연도가 아니라 사진 날짜가 맞다면</b> 맞는 연도 폴더로 옮길 수도 있습니다 (① 촬영 ② 수정 ③ 파일 만든 날짜 중 먼저 있는 날짜의 연도).</span>
    <label class="oc"><input type="checkbox" id="dtmvc" ${dtMvCreate?"checked":""} onchange="dtMvCreate=this.checked"> 연도 폴더가 없으면 새로 만들기</label><span class="grow"></span>
    <button class="btn needs-idle" onclick="dtFyMoveAll()">📦 연도가 다른 사진 모두 맞는 연도 폴더로 이동 (${c.move.toLocaleString()}개)</button></div>`;
  $("dtlist").innerHTML=`<div class="dtr dth dtrp"><div>사진</div><div>파일 · 폴더</div><div>촬영 날짜(json·EXIF)</div><div>파일 수정 날짜</div><div>제안</div></div>`+
   (d.rows.length?d.rows.map(r=>`<div class="dtr dtrp"><div>${dtThumb(r.p)}</div><div class="nm" title="${esc(r.p)}">${esc(base(r.p))}<div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
      <button class="btn sm" onclick="dtReveal(this)" data-p="${esc(r.p)}">📂 폴더에서 보기</button></div>
      <div>${r.t==null?'<span class="sub">찾지 못함</span>':`<span class="bad">${dts(r.t)}</span> <span class="badge">${esc(r.s)}</span>`}<div class="sub" style="font-size:11px">폴더 연도 <b>${r.fy}</b>년</div></div>
      <div class="${new Date(r.m*1000).getFullYear()===r.fy?"":"bad"}">${dts(r.m)}</div>
      <div><div class="sub" style="margin-bottom:6px"><b>${esc(r.pr.text)}</b></div>
       <button class="btn sm primary needs-idle" onclick="dtFyOne(this)" data-p="${esc(r.p)}">제안대로 결정</button>
       ${r.mv?`<button class="btn sm needs-idle" onclick="dtFyMove(this)" data-p="${esc(r.p)}" title="${esc(r.mv.basis)} 날짜의 연도 기준">📦 ${r.mv.y}년 폴더로 이동</button>`:""}</div></div>`).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다.</div>`);
  $("dtpg").innerHTML=d.total>n?`<button class="btn sm" onclick="dtPg(-1)" ${dtp?"":"disabled"}>◀ 이전</button> <b>${dtp+1}</b> / ${tot} <button class="btn sm" onclick="dtPg(1)" ${dtp<tot-1?"":"disabled"}>다음 ▶</button>`:""}
async function dtFyOne(el){
  const o=dtMC(),r=await post("/api/date/fy-apply",{items:[el.dataset.p],m:o.m,c:o.c,fixjson:o.fixjson});
  if(!r.ok)return toast(r.error||"결정하지 못했습니다.");loadDate(false)}
async function dtFyAll(){
  const o=dtMC(),d=await j("/api/date/fy?p=0&n=1"),c=d.counts;if(!c.total)return;
  if(c.folder&&!o.m&&!o.c)return toast("위쪽에서 바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const ok=await ask("폴더 기준 제안대로 모두 적용할까요?",
   `<ul><li>수정일의 연도가 폴더와 같은 사진 <b>${c.keep.toLocaleString()}</b>개 → 파일 날짜는 그대로 두고, ${o.fixjson?"구글 json 촬영시각을 수정일로 <b>고칩니다</b> (json 이 없으면 결정만)":"결정만 기록합니다"}</li>
    <li>수정일 연도도 다른 사진 <b>${c.folder.toLocaleString()}</b>개 → 파일 날짜를 <b>폴더 연도 1월 1일 12:00</b> 로 바꿉니다 (${[o.m?"파일 수정 날짜":"",o.c?"파일 만든 날짜":""].filter(Boolean).join(", ")})</li></ul>
    <div class="sub">바꾼 파일 날짜는 [작업기록·복원]에서, json 은 [↩ json 시각 되돌리기]로 되돌릴 수 있습니다.</div>`,"적용");
  if(!ok)return;const r=await post("/api/date/fy-apply",{all:true,m:o.m,c:o.c,fixjson:o.fixjson});
  if(!r.ok)toast(r.error||"시작하지 못했습니다.");if(r.applied!==undefined)loadDate(false);else pollJob()}

/* ---------- 시차(해외): 파일은 현지 시각, json 은 한국 시각 ---------- */
async function dtRowsTZ(){
  const n=Math.min(OPT.ui_plan_page||40,30),d=await j(`/api/date/tz?p=${dtp}&n=${n}`),tot=Math.max(1,Math.ceil(d.total/n));
  const g9=$("dtg9");g9.style.display="";
  g9.innerHTML=`<div class="sub" style="line-height:1.8;margin-bottom:8px"><b>🌏 시차(해외)</b> — 촬영 날짜(json, 한국 시각)와 파일 수정 날짜가 1~14시간(9시간 제외) 딱 떨어지게 어긋난 사진입니다.
    해외에서 찍은 사진은 <b>파일 날짜가 그 나라의 현지 시각</b>이고 json 은 같은 순간을 한국 시각으로 적어 둬서 시차만큼 다릅니다. 파일이 틀린 것이 아니므로 [촬영일과 다른 파일 맞추기]에서 빠집니다.<br>
    기본은 <b>현지 시각 유지</b>(파일 날짜 그대로, "그날 저녁 사진"으로 보임)입니다. 한국 시각으로 통일하고 싶은 사진만 줄마다 [한국 시각으로 맞춤]을 누르세요.</div>
   <div class="tool" style="margin:0 0 8px"><span class="grow"></span><button class="btn primary needs-idle" onclick="dtTzAll()">🌏 모두 현지 시각 유지로 결정 (${d.total.toLocaleString()}개)</button></div>`;
  $("dtlist").innerHTML=`<div class="dtr dth dtrp"><div>사진</div><div>파일</div><div>촬영 날짜(json · 한국 시각)</div><div>파일 수정 날짜 (현지 시각으로 보임)</div><div>처리</div></div>`+
   (d.rows.length?d.rows.map(r=>`<div class="dtr dtrp"><div>${dtThumb(r.p)}</div><div class="nm" title="${esc(r.p)}">${esc(base(r.p))}<div class="sub" style="font-size:11px">${esc(dir(r.p))}</div>
      <button class="btn sm" onclick="dtReveal(this)" data-p="${esc(r.p)}">📂 폴더에서 보기</button></div>
      <div>${dts(r.t)} <span class="badge">${esc(r.s)}</span></div>
      <div><b>${dts(r.m)}</b><div class="sub" style="font-size:11px">${esc(r.tz)} 현지 시각으로 보임 (${r.d<0?"-":"+"}${Math.abs(r.d)/3600}시간)</div></div>
      <div><button class="btn sm primary needs-idle" onclick="dtTzOne(this,'keep')" data-p="${esc(r.p)}">현지 시각 유지 결정</button>
       <button class="btn sm needs-idle" onclick="dtTzOne(this,'kst')" data-p="${esc(r.p)}" title="파일 날짜를 촬영 날짜(한국 시각 ${dts(r.t)})로 바꿉니다">한국 시각으로 맞춤</button></div></div>`).join(""):`<div class="empty" style="padding:24px">해당하는 파일이 없습니다.</div>`);
  $("dtpg").innerHTML=d.total>n?`<button class="btn sm" onclick="dtPg(-1)" ${dtp?"":"disabled"}>◀ 이전</button> <b>${dtp+1}</b> / ${tot} <button class="btn sm" onclick="dtPg(1)" ${dtp<tot-1?"":"disabled"}>다음 ▶</button>`:""}
async function dtTzOne(el,mode){
  const o=dtMC(),r=await post("/api/date/tz-apply",{items:[el.dataset.p],mode,m:o.m,c:o.c});
  if(!r.ok)return toast(r.error||"결정하지 못했습니다.");loadDate(false)}
async function dtTzAll(){
  const d=await j("/api/date/tz?p=0&n=1");if(!d.total)return;
  const ok=await ask("모두 현지 시각 유지로 결정할까요?",`시차로 보이는 사진 <b>${d.total.toLocaleString()}</b>개를 <b>파일 날짜 그대로</b> 두고 결정합니다. 파일은 바뀌지 않습니다.`,"결정");
  if(!ok)return;const r=await post("/api/date/tz-apply",{all:true,mode:"keep"});
  if(!r.ok)return toast(r.error||"결정하지 못했습니다.");loadDate(false)}
async function dtFyMove(el){
  const r=await post("/api/date/fy-move",{items:[el.dataset.p],create:dtMvCreate});
  if(!r.ok)return toast(r.error||"옮기지 못했습니다.");
  if(r.failed)toast("옮기지 못했습니다. 작업기록을 확인하세요.");else if(!r.moved&&r.msgs&&r.msgs.length)toast(r.msgs[0]);
  loadDate(false)}
async function dtFyMoveAll(){
  const d=await j("/api/date/fy?p=0&n=1"),c=d.counts;if(!c.move)return toast("옮길 사진이 없습니다.");
  const ok=await ask("맞는 연도 폴더로 이동할까요?",
   `<ul><li>날짜의 연도가 폴더 연도와 다른 사진 <b>${c.move.toLocaleString()}</b>개(와 짝 json)를 <b>① 촬영 ② 수정 ③ 파일 만든 날짜</b> 중 먼저 있는 날짜의 연도 폴더로 옮깁니다.</li>
    <li>${dtMvCreate?"그 연도 폴더가 없으면 새로 만듭니다.":"그 연도 폴더가 없으면 건너뜁니다."} 이름이 겹치면 번호를 붙이고, 같은 파일이면 건너뜁니다.</li></ul>
    <div class="sub">[작업기록·복원]에서 되돌릴 수 있습니다. 먼저 몇 줄만 옮겨 보고 확인한 뒤 전체를 옮기는 것을 권합니다.</div>`,"이동");
  if(!ok)return;const r=await post("/api/date/fy-move",{all:true,create:dtMvCreate});
  if(!r.ok)toast(r.error||"시작하지 못했습니다.");if(r.moved!==undefined)loadDate(false);else pollJob()}

/* ---------- 9시간 어긋남: 선택 처리 (줄마다 · 현재 화면 · 분류 전체) ---------- */
function dtScopeKey(){return dtg+"|"+dtQ()}
async function dtGetIds(){const k=dtScopeKey();if(!dtIds[k]){const d=await j(`/api/date/gap9-ids?g=${dtg}${dtQ()}`);dtIds[k]=d.paths}return dtIds[k]}
function dtSelRows(){return (dtG9.rows||[]).filter(r=>!r.dec)}
function dtSelCounts(){let a=0,b=0;for(const k in dtSel){if(dtSel[k]==="json")a++;else b++}return[a,b]}
function dtSelBar(){
  const bar=$("dtselbar");if(!bar)return;
  const rows=dtSelRows(),ids=dtIds[dtScopeKey()]||null,[nj,nf]=dtSelCounts();
  const pg=k=>rows.length>0&&rows.every(r=>dtSel[r.p]===k),all=k=>!!ids&&ids.length>0&&ids.every(p=>dtSel[p]===k);
  const sc=DTG9N[dtg]||"전체",n=ids?ids.length:(dtG9.total||0),off=dtg==="done";
  const b=(k,lab,fn,on)=>`<button class="btn sm ${on?"primary":""} needs-idle" ${off?"disabled":""} onclick="${fn}('${k}')">${lab}</button>`;
  bar.innerHTML=off?`<span class="sub">결정한 사진은 선택 대상이 아닙니다. (결정 취소는 줄마다)</span>`:
   `<span class="sub"><b>선택</b> — 분류: <b>${esc(sc)}</b> (${n.toLocaleString()}개)</span>
    <span class="sub">json:</span>${b("json",pg("json")?"현재 화면 해제":"현재 화면 모두 선택","dtSelPage",pg("json"))}${b("json",all("json")?"전체 해제":"전체 선택","dtSelAll",all("json"))}
    <span class="sub">파일:</span>${b("file",pg("file")?"현재 화면 해제":"현재 화면 모두 선택","dtSelPage",pg("file"))}${b("file",all("file")?"전체 해제":"전체 선택","dtSelAll",all("file"))}
    <span class="grow"></span><span class="sub">선택됨 json <b>${nj.toLocaleString()}</b> · 파일 <b>${nf.toLocaleString()}</b></span>
    <button class="btn sm needs-idle" onclick="dtSelClear()" ${nj+nf?"":"disabled"}>선택 모두 해제</button>
    <button class="btn sm primary needs-idle" onclick="dtSelApply()" ${nj+nf?"":"disabled"}>✔ 선택한 것 적용</button>`}
function dtSelSync(){document.querySelectorAll(".dtsel").forEach(e=>{e.checked=dtSel[e.dataset.p]===e.dataset.k});dtSelBar()}
function dtSelSet(paths,k){const every=paths.length>0&&paths.every(p=>dtSel[p]===k);paths.forEach(p=>{if(every)delete dtSel[p];else dtSel[p]=k});dtSelSync()}
function dtSelOne(el){const p=el.dataset.p,k=el.dataset.k;if(el.checked)dtSel[p]=k;else if(dtSel[p]===k)delete dtSel[p];dtSelSync()}
function dtSelPage(k){dtSelSet(dtSelRows().map(r=>r.p),k)}
async function dtSelAll(k){dtSelSet(await dtGetIds(),k)}
function dtSelClear(){dtSel={};dtSelSync()}
async function dtSelApply(){
  const o=dtMC(),J=[],F=[];for(const p in dtSel)(dtSel[p]==="json"?J:F).push(p);
  if(!J.length&&!F.length)return toast("먼저 사진을 선택하세요.");
  if(J.length&&!o.m&&!o.c)return toast("위쪽에서 바꿀 날짜(파일 수정·파일 만든 날짜)를 하나 이상 선택하세요.");
  const ok=await ask("선택한 사진을 결정할까요?",
   `<ul><li><b>json 선택 ${J.length.toLocaleString()}개</b> → 파일 날짜를 촬영 날짜로 <b>바꿉니다</b> (${[o.m?"파일 수정 날짜":"",o.c?"파일 만든 날짜":""].filter(Boolean).join(", ")||"-"})</li>
    <li><b>파일 선택 ${F.length.toLocaleString()}개</b> → 파일은 그대로 두고, ${o.fixjson?"구글 json 의 촬영시각을 파일 날짜로 <b>고칩니다</b> (json 이 없으면 결정만 기록)":"결정만 기록합니다"}</li></ul>
    <div class="sub">바꾼 파일 날짜는 [작업기록·복원]에서, 고친 json 은 [↩ json 시각 되돌리기]로 되돌릴 수 있습니다.</div>`,"적용");
  if(!ok)return;
  const r=await post("/api/date/gap9-sel",{json:J,file:F,m:o.m,c:o.c,fixjson:o.fixjson});
  if(!r.ok)return toast(r.error||"처리하지 못했습니다.");
  dtSel={};dtIds={};if(r.started)pollJob();else{if(r.failed)toast("일부 사진의 파일 날짜를 바꾸지 못했습니다. 작업기록을 확인하세요.");loadDate(false)}}
