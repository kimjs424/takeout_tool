/* ---------- 작업기록·복원: 삭제 대기함 검토 · 복원 · 조건별 비우기 ---------- */
const TR={f:{status:"only",kind:"photo",sort:"del_desc"},sel:new Set(),all:false,excl:new Set(),items:[],total:0,size:0,sum:null,busy:false};
const trSel=()=>TR.all?Math.max(0,TR.total-TR.excl.size):TR.sel.size;
const trBody=()=>TR.all?{filter:TR.f,exclude:[...TR.excl]}:{ids:[...TR.sel]};
const trq=o=>Object.entries(o).filter(([k,v])=>v!==""&&v!=null).map(([k,v])=>k+"="+q(v)).join("&");
async function openTrashReview(){
  const b=$("trev");b.style.display="block";b.scrollIntoView({behavior:"smooth",block:"start"});
  await trSummary();if(TR.sum.total)trList(true);
}
function trClose(){$("trev").style.display="none"}
async function trSummary(){TR.sum=await j("/api/trash/summary");trTop()}
function trAfter(s){
  TR.sel=new Set();TR.all=false;TR.excl=new Set();
  trSummary().then(()=>{if(TR.sum.total)trList(true);else $("trlist")&&($("trlist").innerHTML='<div class="empty">삭제 대기함 항목이 없습니다.</div>')});
  if(s.kind==="trash-restore"&&TR.sum&&TR.sum.restore&&!TR.sum.restore.in_order)toast("복원 폴더로 간 파일이 있으면 사진 폴더 확인 순서에 복원 폴더를 추가해야 뷰어·정리에서 보입니다.");
}
function trG(st,kind,known){return TR.sum.groups.filter(g=>(!st||g.status===st)&&(!kind||g.kind===kind)&&(known==null||!!g.known===known)).reduce((a,g)=>({n:a.n+g.n,s:a.s+(g.s||0),f:a.f+(g.f||0)}),{n:0,s:0,f:0})}
function trTop(){
  const S=TR.sum,b=$("trev");
  if(!S.total){
    b.innerHTML=`<div style="display:flex;align-items:center;gap:10px"><h3 style="margin:0">🔍 삭제 대기함 검토 · 복원 · 비우기</h3><span class="sub">(휴지통처럼 잠시 보관 · 영구 삭제 아님)</span><span class="grow"></span><button class="btn sm" onclick="trClose()">닫기</button></div>
     <div class="sub" style="margin:10px 0;line-height:1.8">${S.scanned_at?"삭제 대기함이 비어 있습니다.":`삭제 대기함의 파일마다 <b>원래 위치 · 삭제한 날짜 · 사진 폴더에 같은 파일이 있는지</b>를 확인합니다. 파일을 옮기거나 지우지 않고 읽기만 합니다.<br>
     '폴더에 같은 파일이 없는 것'이 잘못 지웠을 가능성이 있는 파일입니다. 파일 수가 많으면 시간이 걸립니다(진행 바 확인).`}</div>
     <button class="btn primary needs-idle" onclick="trScan()">🔄 ${S.scanned_at?"다시 ":""}검토 시작</button>`;return}
  const dup=trG("dup","photo"),only=trG("only","photo"),pall=trG(null,"photo"),oth=trG(null,"other"),kn=trG(null,null,true),un=trG(null,null,false);
  const jg=k=>{const g=S.jgroups.find(x=>x.jstat===k);return g?{n:g.n,s:g.s||0}:{n:0,s:0}};
  const jl=jg("photo_no_json"),js=jg("same_json"),jd=jg("diff_json"),jo=jg("orphan"),jw=jg("with_photo"),ju=jg("unknown");
  const on=(kind,status,jstat)=>(TR.f.kind||"")===kind&&(TR.f.status||"")===status&&(TR.f.jstat||"")===jstat?"on":"";
  const c=(kind,status,jstat,cls,t,sub)=>`<div class="trc ${cls} ${on(kind,status,jstat)}" onclick="trSet('${kind}','${status}','${jstat}')"><b>${t}</b>${sub}</div>`;
  b.innerHTML=`<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><h3 style="margin:0">🔍 삭제 대기함 검토 · 복원 · 비우기</h3><span class="sub">(휴지통처럼 잠시 보관 · 영구 삭제 아님)</span><span class="sub">마지막 검토 ${esc(S.scanned_at)}</span><span class="grow"></span>
    <button class="btn sm needs-idle" onclick="trScan()">🔄 다시 검토</button><button class="btn sm" onclick="trClose()">닫기</button></div>
   ${(trG(null,"json").n>0&&S.jgroups.some(g=>!g.jstat||g.jstat==="photo_in_lib"))?'<div class="warnbox">json 분류(json이 없어진 사진 / 이미 다른 json이 있는 것 / 사진 없는 json)를 보려면 <b>[🔄 다시 검토]</b>를 한 번 눌러 주세요. (이전 버전에서 검토한 결과입니다)</div>':""}
   ${S.lib?`<div class="sub" style="margin-top:6px">📂 <b>비교한 사진 폴더</b> ${S.lib.roots.length}곳 · 파일 ${S.lib.files.toLocaleString()}개 — ${S.lib.roots.map(esc).join(" · ")} <span class="sub">(여기에 없는 폴더의 사진과는 비교하지 않습니다)</span></div>`:'<div class="warnbox">이 검토 결과는 이전 버전에서 만든 것이라 <b>같은 파일 비교가 정확하지 않을 수 있습니다. [🔄 다시 검토]</b>를 눌러 주세요.</div>'}
   <div class="sub" style="margin-top:8px"><b>사진·동영상</b>이 기준입니다. json 은 사진에 딸린 파일이라 사진과 함께 복원·삭제되고, 아래 json 카드는 사진 없이 따로 판단할 것만 모았습니다.</div>
   <div class="trsum">
    ${c("photo","only","","warn",only.n.toLocaleString()+"개","⚠ 사진·동영상: 폴더에 같은 파일이 없음<br>"+fmt(only.s)+" · 잘못 지웠는지 확인")}
    ${c("photo","dup","","good",dup.n.toLocaleString()+"개","✅ 사진·동영상: 폴더에 같은 파일이 있음 (중복이라 지워진 것)<br>"+fmt(dup.s)+" · 정밀 확인 "+dup.f.toLocaleString()+"/"+dup.n.toLocaleString())}
    ${c("photo","","","",pall.n.toLocaleString()+"개","사진·동영상 전체"+(oth.n?" (기타 파일 "+oth.n.toLocaleString()+"개 별도)":"")+"<br>원위치 아는 것 "+kn.n.toLocaleString()+" · 모르는 것 "+un.n.toLocaleString())}
   </div>
   <div class="trsum">
    ${c("json","","photo_no_json","good",jl.n.toLocaleString()+"개","🧩 사진은 폴더에 있는데 <span class='hl'>json이 하나도 없어진 것</span><br>복원을 권장합니다")}
    ${c("json","","diff_json","warn",jd.n.toLocaleString()+"개","⚠ 사진에 다른 json이 있지만 <span class='hl'>정보가 다름</span><br>(촬영일·위치·사람) 확인 필요")}
    ${c("json","","same_json","",js.n.toLocaleString()+"개","♻ 사진에 <span class='hl'>같은 정보의 json이 이미 있음</span><br>중복 json · 복원 불필요, 비워도 됩니다")}
    ${c("json","","orphan","",jo.n.toLocaleString()+"개","🗑 <span class='hl'>사진이 없는 json</span> (삭제 대기함에도 폴더에도)<br>필요 없는 파일 · 비워도 됩니다")}
    ${c("json","","with_photo","",jw.n.toLocaleString()+"개","🔗 삭제 대기함의 사진과 짝인 json<br>사진과 함께 처리됩니다"+(ju.n?" · 확인 불가 "+ju.n.toLocaleString():""))}
   </div>
   ${trWhy()}
   <div class="tool" style="margin:6px 0">
    <select class="inp" onchange="TR.f.kind=this.value;trList(true)" style="min-width:0"><option value="">종류: 전체</option><option value="photo" ${TR.f.kind==="photo"?"selected":""}>사진·동영상</option><option value="json" ${TR.f.kind==="json"?"selected":""}>json (사진에 딸린 파일)</option><option value="other" ${TR.f.kind==="other"?"selected":""}>기타</option></select>
    <select class="inp" onchange="TR.f.src=this.value;trList(true)" style="min-width:0"><option value="">원위치: 전체</option><option value="known" ${TR.f.src==="known"?"selected":""}>아는 것</option><option value="unknown" ${TR.f.src==="unknown"?"selected":""}>모르는 것</option></select>
    <select class="inp" onchange="TR.f.label=this.value;trList(true)" style="min-width:0"><option value="">작업: 전체</option>${S.labels.filter(l=>l.label).map(l=>`<option value="${esc(l.label)}" ${TR.f.label===l.label?"selected":""}>${esc(l.label)} (${l.n.toLocaleString()})</option>`).join("")}</select>
    <span class="sub">삭제일</span><input class="inp" type="date" id="trfrom" value="${esc(TR.f.from||"")}" onchange="TR.f.from=this.value;trList(true)" style="min-width:0"> ~
    <input class="inp" type="date" id="trto" value="${esc(TR.f.to||"")}" onchange="TR.f.to=this.value;trList(true)" style="min-width:0">
    <button class="btn sm" onclick="trOlder(30)">30일 이전</button><button class="btn sm" onclick="trOlder(7)">7일 이전</button><button class="btn sm" onclick="trDates('','')">기간 해제</button>
    <input class="inp" placeholder="🔍 파일명·경로" value="${esc(TR.f.q||"")}" onkeydown="if(event.key==='Enter'){TR.f.q=this.value;trList(true)}" style="min-width:170px">
    <select class="inp" onchange="TR.f.sort=this.value;trList(true)" style="min-width:0"><option value="del_desc">최근 삭제순</option><option value="del_asc" ${TR.f.sort==="del_asc"?"selected":""}>오래된 삭제순</option><option value="size_desc" ${TR.f.sort==="size_desc"?"selected":""}>큰 파일순</option><option value="name" ${TR.f.sort==="name"?"selected":""}>이름순</option></select></div>
   <div class="trmon"><span class="sub">삭제한 달:</span>${S.months.map(m=>`<button class="chip" onclick="trMonth('${m.m}')">${m.m}<b>${m.n.toLocaleString()}</b></button>`).join("")}</div>
   <div class="trbar" id="trbar"></div><div id="trlist"></div><div id="trmore" style="text-align:center;margin:10px"></div>`;
}
async function trScan(){const r=await post("/api/trash/scan");toast(r.ok?"검토를 시작했습니다. 위쪽 진행 바를 확인하세요.":"다른 작업이 진행 중입니다.")}
const WHY={twin_trash:["🧬","삭제 대기함 안에 같은 파일이 더 있음","모든 사본이 삭제 대기함에 있고 폴더에는 하나도 없음 (한 장만 살리면 됨)"],
  same_name:["📛","원래 자리에 같은 이름의 다른 파일이 있음","편집본 등 내용이 다른 파일로 바뀌었을 수 있음"],
  no_folder:["📂","원래 폴더가 없어짐","폴더가 삭제·이동됨"],
  folder_other:["📁","원래 폴더에 같은 사진이 없음","같은 이름의 파일도 없음"],
  unknown_src:["❓","원위치를 모름","기록·장부가 없음"]};
function trWhy(){
  const S=TR.sum;if(!S.whys||!S.whys.some(w=>w.why))return "";
  return `<div class="sub" style="margin:10px 0 4px"><b>⚠ 폴더에 같은 파일이 없는 사진의 이유</b> <span class="sub">(눌러서 보기 · 완전 동일로 지웠다면 같은 파일이 폴더에 남아 있어야 합니다)</span></div>
   <div class="trmon">${Object.keys(WHY).map(k=>{const w=S.whys.find(x=>x.why===k);if(!w)return "";
    return `<button class="chip ${TR.f.why===k?"on":""}" title="${esc(WHY[k][2])}" onclick="trWhySet('${k}')">${WHY[k][0]} ${WHY[k][1]}<b>${w.n.toLocaleString()}</b>${k==="twin_trash"&&w.g?` <span class="sub">(${w.g.toLocaleString()}그룹)</span>`:""}</button>`}).join("")}
    ${TR.f.why==="twin_trash"?'<button class="btn sm primary needs-idle" onclick="trRestoreOne()">↩ 같은 파일은 그룹마다 1장만 복원</button>':""}</div>`;
}
function trWhySet(k){if(TR.f.why===k)delete TR.f.why;else{TR.f.why=k;TR.f.status="only";TR.f.kind="photo";delete TR.f.jstat}trTop();trList(true)}
async function trRestoreOne(){
  const body={filter:Object.assign({},TR.f),one_per_group:true},p=await post("/api/trash/preview",body);
  if(!await ask("그룹마다 1장만 복원",`삭제 대기함 안에 같은 파일이 여러 장인 그룹에서 <b>한 장씩만</b> 되살립니다.<br>되살릴 사진 <b>${p.photos.toLocaleString()}장</b> (짝 json 포함 ${p.count.toLocaleString()}개)<br>원래 위치를 아는 것은 그 자리로, 아니면 복원 폴더로 갑니다. 나머지 사본은 삭제 대기함에 남아 있습니다.`,"복원"))return;
  const r=await post("/api/trash/restore",body);toast(r.ok?"복원을 시작했습니다. 위쪽 진행 바를 확인하세요.":"다른 작업이 진행 중입니다.");
}
function trSet(kind,status,jstat){
  for(const k of ["kind","status","jstat","why"])delete TR.f[k];
  if(kind)TR.f.kind=kind;if(status)TR.f.status=status;if(jstat)TR.f.jstat=jstat;trTop();trList(true);
}
function trPick(k,v){if(v)TR.f[k]=v;else delete TR.f[k];trTop();trList(true)}
function trDates(a,b){TR.f.from=a;TR.f.to=b;delete TR.f.older;trTop();trList(true)}
function trMonth(m){const [y,mo]=m.split("-").map(Number),last=new Date(y,mo,0).getDate();trDates(m+"-01",m+"-"+String(last).padStart(2,"0"))}
function trOlder(d){const t=new Date(Date.now()-d*86400000),s=t.getFullYear()+"-"+String(t.getMonth()+1).padStart(2,"0")+"-"+String(t.getDate()).padStart(2,"0");trDates("",s)}
async function trList(reset){
  if(reset){TR.items=[];TR.sel=new Set();TR.all=false;TR.excl=new Set()}
  const r=await j("/api/trash/review?"+trq(Object.assign({},TR.f,{offset:TR.items.length,limit:60})));
  TR.total=r.total;TR.size=r.size;TR.items.push(...r.items);trDraw(reset);
}
function trRow(it){
  const on=TR.all?!TR.excl.has(it.id):TR.sel.has(it.id);
  return `<div class="trr"><input type="checkbox" ${on?"checked":""} onchange="trTog(${it.id},this.checked)">
   <div class="th">${it.kind==="photo"?`<img loading="lazy" src="/trash/thumb?id=${it.id}&s=160" onerror="this.remove()">`:""}${it.kind==="json"?"{ }":it.kind==="photo"?"🖼":"📄"}</div>
   <div class="main"><div class="nm">${esc(it.name)} ${it.pair?'<span class="badge">json 함께</span>':""}</div>
    <div class="sp">${it.src?"원위치 "+esc(it.src):"원위치 모름 → 복원 폴더로"}${it.label?" · "+esc(it.label):""}</div>
    ${it.status==="dup"&&it.match?`<div class="sp">같은 파일: ${esc(it.match)}</div>`:""}${it.jnote?`<div class="sp">남은 json과 다른 점: ${esc(it.jnote)}</div>`:""}${it.wnote?`<div class="sp">⚠ ${esc(it.wnote)}</div>`:""}</div>
   <div class="sub" style="text-align:right;white-space:nowrap">${fmt(it.size)}<br>${esc(it.del_day)}</div>
   ${it.kind==="json"?`<span class="badge ${it.jstat==="photo_no_json"?"b-ok":it.jstat==="diff_json"?"b-no":""}">${{photo_no_json:"json 없어짐(복원 권장)",same_json:"같은 json 있음",diff_json:"다른 json 있음",orphan:"사진 없음",with_photo:"사진과 함께",unknown:"확인 불가"}[it.jstat]||"json"}</span>`
    :`<span class="badge ${it.status==="dup"?"b-ok":"b-no"}">${it.status==="dup"?(it.full?"같음(정밀)":"같음"):"폴더에 없음"}</span>`}</div>`;
}
function trDraw(reset){
  const l=$("trlist");if(!l)return;
  l.innerHTML=TR.items.length?TR.items.map(trRow).join(""):'<div class="empty">조건에 맞는 항목이 없습니다.</div>';
  $("trmore").innerHTML=TR.items.length<TR.total?`<button class="btn" onclick="trList(false)">더 보기 (${TR.items.length.toLocaleString()} / ${TR.total.toLocaleString()})</button>`:"";
  trBar();
}
function trTog(id,on){
  if(TR.all){if(on)TR.excl.delete(id);else TR.excl.add(id)}else{if(on)TR.sel.add(id);else TR.sel.delete(id)}
  trBar();
}
function trPage(){TR.items.forEach(it=>TR.all?TR.excl.delete(it.id):TR.sel.add(it.id));trDraw()}
function trAllCond(){TR.all=true;TR.excl=new Set();TR.sel=new Set();trDraw()}
function trNone(){TR.all=false;TR.excl=new Set();TR.sel=new Set();trDraw()}
function trBar(){
  const n=trSel(),b=$("trbar");if(!b)return;
  b.innerHTML=`<b>조건에 맞는 ${TR.total.toLocaleString()}개 (${fmt(TR.size)})</b><span class="grow"></span>
   <button class="btn sm" onclick="trPage()">이 페이지 선택</button><button class="btn sm" onclick="trAllCond()">조건 전체 선택</button><button class="btn sm" onclick="trNone()">선택 해제</button>
   <span style="font-weight:800">선택 ${n.toLocaleString()}개</span>
   <button class="btn primary needs-idle" ${n?"":"disabled"} onclick="trRestore()">↩ 복원</button>
   <button class="btn danger needs-idle" ${n?"":"disabled"} onclick="trPurge()">🗑 영구 삭제</button>
   <button class="btn sm needs-idle" ${TR.f.status==="only"?"disabled":""} onclick="trVerify()" title="'같은 파일이 있음'을 파일 전체 내용으로 다시 확인합니다 (오래 걸림)">🔬 정밀 확인</button>`;
}
async function trRestore(){
  const p=await post("/api/trash/preview",trBody());const rf=TR.sum.restore;
  const ok=await ask("선택한 파일 복원",`<b>${p.count.toLocaleString()}개</b> (${fmt(p.size)})를 삭제 대기함에서 되살립니다.<br>
   · 원래 위치를 아는 <b>${p.known.toLocaleString()}개</b>는 원래 폴더로 (그 자리에 다른 파일이 있으면 복원 폴더로)<br>
   · 모르는 <b>${(p.count-p.known).toLocaleString()}개</b>는 복원 폴더 <code>${esc(rf.path)}\\삭제한날짜\\</code> 로<br>
   · json 짝이 있으면 사진과 <b>함께</b> 복원됩니다 (선택에 포함된 json ${p.json.toLocaleString()}개 포함).<br>모두 작업 기록에 남아 [작업 묶음]에서 되돌릴 수 있습니다.`,"복원");
  if(!ok)return;
  const r=await post("/api/trash/restore",trBody());toast(r.ok?"복원을 시작했습니다. 위쪽 진행 바를 확인하세요.":"다른 작업이 진행 중입니다.");
  if(!rf.in_order&&await ask("복원 폴더 추가",`복원 폴더 <code>${esc(rf.name)}</code> 가 사진 폴더 <b>확인 순서</b>에 없으면 뷰어와 정리 도구에서 보이지 않습니다. 지금 추가할까요?<br><span class="sub">(복원이 끝난 뒤에 적용해도 됩니다)</span>`,"추가")){
    await new Promise(r=>setTimeout(r,1500));const x=await post("/api/trash/restore-folder");toast(x.ok?"복원 폴더를 확인 순서에 추가했습니다.":(x.error||"추가하지 못했습니다. 작업이 끝난 뒤 다시 시도하세요."));
  }
}
async function trPurge(){
  const p=await post("/api/trash/preview",Object.assign({purge:true},trBody()));
  const danger=p.only>0;
  const ok=await ask("선택한 파일 영구 삭제",`<b>${p.count.toLocaleString()}개</b> (${fmt(p.size)}) · 삭제일 ${esc(p.d0)} ~ ${esc(p.d1)}<br>
   · 사진·동영상 ${p.photos.toLocaleString()}개 + json ${p.json.toLocaleString()}개${p.pairs?` (사진의 짝 json ${p.pairs.toLocaleString()}개 자동 포함)`:""}${p.orphan?` · 사진 없는 json ${p.orphan.toLocaleString()}개`:""}<br>
   · 폴더에 같은 파일이 있는 사진·동영상 ${p.dup.toLocaleString()}개 (정밀 확인 ${p.dupfull.toLocaleString()}개)<br>
   ${danger?`<span style="color:#c0392b"><b>⚠ 폴더에 같은 파일이 없는 ${p.only.toLocaleString()}개가 포함되어 있습니다. 이 파일들은 영구히 사라집니다.</b></span><br>`:""}
   <b>비운 뒤에는 복원할 수 없습니다.</b> 실행 직전에 작업 기록·설정을 자동 백업합니다.`,"다음",true);
  if(!ok)return;
  const t=prompt("확인을 위해 비우기 라고 입력하세요");if(t!=="비우기"){toast("취소했습니다.");return}
  const r=await post("/api/trash/purge2",Object.assign({confirm:"비우기"},trBody()));toast(r.ok?"영구 삭제를 시작했습니다. 위쪽 진행 바를 확인하세요.":(r.error||"시작하지 못했습니다."));
}
async function trVerify(){
  const r=await post("/api/trash/verify",TR.all||TR.sel.size?trBody():{filter:Object.assign({},TR.f,{status:"dup"})});
  toast(r.ok?`정밀 확인을 시작했습니다 (${r.count.toLocaleString()}개). 위쪽 진행 바를 확인하세요.`:"확인할 항목이 없거나 다른 작업이 진행 중입니다.");
}
