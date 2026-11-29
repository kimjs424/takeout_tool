/* ---------- 사진뷰어: 공통 (상태·검색·날짜·사진 격자·색인 화면) ---------- */
const VB="{{VIEWER_BASE}}";
const VW={view:"date",F:{},cluster:null,items:[],total:0,busy:false,done:true,gen:0,st:null,io:null,lastKey:null,ready:false,names:{}};
const VIEWS=[["date","📅 날짜"],["people","👤 사람"],["map","🗺 지도"],["place","📍 장소"],["folder","📁 폴더"],["today","🕰 이 날의 사진"],["fav","⭐ 즐겨찾기"],["check","🧹 점검"]];
const WD="일월화수목금토";
const vq=o=>Object.entries(o).filter(([k,v])=>v!==""&&v!=null&&v!==false).map(([k,v])=>k+"="+q(v)).join("&");
const vapi=(p,o)=>j("/api/v/"+p+"?"+vq(o||{}));
const vth=(id,s)=>VB+"/vthumb?id="+id+"&s="+(s||240);
function ymdLabel(v){const y=Math.floor(v/10000),m=Math.floor(v/100)%100,d=v%100;return y+"년 "+m+"월 "+d+"일 ("+WD[new Date(y,m-1,d).getDay()]+")"}
const ja=s=>JSON.stringify(s).replace(/&/g,"&amp;").replace(/"/g,"&quot;");   // onclick="…" 안에 글자를 안전하게 넣기
function vSortVal(){return $("vwsort").value}

async function vwOpen(){
  if(VW.ready){return}
  VW.ready=true;
  await vwStatus();
  if(!VW.st||!VW.st.total||VW.st.stale||VW.st.index_state!=="done"){vwSetup(true)}
  vwBanner();
  vwReload();vwSuggest();
}
/* ----- 색인 진행·미완료 안내줄 (색인 중이거나 끝까지 못 마쳤을 때 사진뷰어 맨 위에 계속 보임) ----- */
let vwJobSeq=null,vwTick=0;
function vwJob(s){
  VW.job=s&&s.running?s:null;
  if(!VW.ready)return;
  if(VW.job){
    if(vwJobSeq!==s.seq){vwJobSeq=s.seq;if(s.kind!=="viewer-trash"&&$("vwsetup").style.display!=="block")vwSetup(true)}    // 새 작업이 시작되면 색인 화면을 자동으로 열어 줌
    if(++vwTick%7===0)vwStatus().then(vwBanner);
  }
  vwBanner();
}
function vwBanner(){
  const b=$("vwbanner");if(!b)return;const st=VW.st,j=VW.job;let h="";
  if(j&&j.kind==="viewer-trash"){
    const pct=j.total?Math.min(100,Math.round(j.done/j.total*100)):0;
    h=`⏳ <b>${esc(j.phase)}</b> ${j.done.toLocaleString()} / ${j.total.toLocaleString()} (${pct}%)${j.fail?` · 실패 ${j.fail}장`:""}
      <button class="btn sm" onclick="vwTrashStop()">⏹ 중지</button> <span class="sub">— 끝나면 목록이 자동으로 갱신됩니다. 보낸 사진은 [작업기록·복원]에서 되돌릴 수 있습니다.</span>`;
  }else if(j){
    const ind=j.indeterminate||!j.total,pct=j.total?Math.min(100,Math.round(j.done/j.total*100)):0;
    h=`⏳ <b>${esc(j.phase||"작업 중")}</b>${ind?"":` ${j.done.toLocaleString()} / ${j.total.toLocaleString()} (${pct}%)`}${st&&st.total?` · 지금까지 ${st.total.toLocaleString()}장이 보입니다`:""}
      <span class="sub">— 아래 사진은 지금까지 읽은 일부입니다. 끝나면 자동으로 갱신됩니다.</span> <button class="btn sm" onclick="vwSetup(true)">⚙ 색인 화면 열기</button>`;
  }else if(st&&st.total&&st.index_state!=="done"){
    h=`⚠ <b>색인이 끝까지 완료되지 않았습니다</b> <span class="sub">(현재 ${st.total.toLocaleString()}장만 보입니다)</span>
      <button class="btn sm primary needs-idle" onclick="vwIndex(false)">🔄 이어서 색인</button> <button class="btn sm" onclick="vwSetup(true)">⚙ 색인 화면 열기</button>`;
  }
  b.style.display=h?"block":"none";b.innerHTML=h;
}
async function vwStatus(){try{VW.st=await vapi("status")}catch(e){VW.st=null}return VW.st}

/* ----- 화면 나누기: 어떤 보기인지에 따라 목록(사람·폴더·장소 …) 또는 사진 격자를 보여 준다 ----- */
function vwView(k){
  const F=VW.F;
  if(k==="people"){delete F.person;VW.cluster=null} if(k==="folder")delete F.folder; if(k==="place")delete F.place;
  if(k==="today"){delete F.md;delete F.y;delete F.m;delete F.d}
  if(k==="check"){delete F.nodate;delete F.nogeo;delete F.nojson}
  if(k!=="map")delete F.bbox;
  if(k==="fav")F.fav=1; else if(VW.view==="fav")delete F.fav;
  VW.view=k;vwReload();
}
function vwNav(){
  let h=VIEWS.map(([k,n])=>`<button class="chip ${VW.view===k?"on":""}" onclick="vwView('${k}')">${n}</button>`).join("");
  if(VW.st&&VW.st.caps&&VW.st.caps.ai&&VW.st.embedded)h+=`<button class="chip" onclick="vwAi()" title="글로 사진 내용을 찾습니다 (영어 문장 또는 키워드)">🤖 AI로 찾기</button>`;
  $("vwnav").innerHTML=h;
}
function vwIsList(){
  const v=VW.view,F=VW.F;
  return (v==="people"&&!F.person)||(v==="folder"&&!F.folder)||(v==="place"&&!F.place)||(v==="today"&&!F.md)
    ||(v==="check"&&!(F.nodate||F.nogeo||F.nojson||F.kind));
}
async function vwReload(){
  VW.selFilter=null;if(typeof vwSelReset==="function")vwSelReset();     // 목록이 새로 만들어지면 선택은 해제
  vwNav();vwChips();
  if(!VW.st||!VW.st.total){$("vwbody").innerHTML='<div class="empty">아직 색인된 사진이 없습니다. 위의 [⚙ 색인]에서 색인을 만드세요.</div>';return}
  const v=VW.view;
  if(v==="people"&&VW.cluster!=null&&!VW.F.person)return vwClusterPage();
  if(vwIsList()){
    if(v==="people")return vwPeople();
    if(v==="folder")return vwFolders();
    if(v==="place")return vwPlaces();
    if(v==="today")return vwToday();
    return vwCheck();
  }
  if(v==="map")return vwMap();
  $("vwbody").innerHTML='<div id="vwdate"></div><div id="vwgrid" class="vg"></div><div id="vwsent"></div>';
  if(v!=="map")vwDateNav();
  vwGrid();
}
function vwChips(){
  const F=VW.F,L={person:"👤 ",folder:"📁 ",q:"🔍 ",tag:"🏷 "};let h="";
  for(const [k,v] of Object.entries(F)){
    if(["y","m","d","bbox","from","to"].includes(k))continue;
    let t=k==="place"?"📍 "+(VW.names[v]||v):k==="fav"?"⭐ 즐겨찾기":k==="nodate"?"날짜 불확실":k==="nogeo"?"위치 없음":k==="nojson"?"json 없는 사진":
      k==="kind"?(v==="video"?"🎞 동영상":"🖼 사진"):k==="md"?"🕰 "+v.slice(0,2)+"월 "+v.slice(2)+"일":k==="hasgeo"?"📍 위치 있는 사진":(L[k]||"")+v;
    h+=`<button class="chip on" onclick="vwDrop('${k}')">${esc(t)} ✕</button>`;
  }
  if(F.person&&VW.st&&VW.st.faces)h+=`<button class="btn sm" onclick="vwPersonFaces(${ja(F.person)})" title="이 사람으로 묶인 얼굴을 보고, 잘못 들어간 얼굴을 뺍니다">🧑 얼굴 묶음 관리</button>`;
  if(h)h+=`<button class="btn sm" onclick="VW.F={};VW.view=VW.view==='fav'?'date':VW.view;vwReload()">모두 지우기</button>`;
  $("vwfilters").innerHTML=h;
}
function vwDrop(k){delete VW.F[k];if(k==="fav"&&VW.view==="fav")VW.view="date";if(k==="q")$("vwq").value="";vwReload()}
function vwPick(k,v){VW.F[k]=v;vwReload()}
function vwSearch(){
  const v=$("vwq").value.trim();
  if(v)VW.F.q=v;else delete VW.F.q;
  if(v&&["people","folder","place","today","check"].includes(VW.view))VW.view="date";
  vwReload();
}
async function vwSuggest(){   // 검색창 자동완성: 사람 · 지역 · 키워드
  try{
    const [p,pl,t]=await Promise.all([vapi("people"),vapi("places"),vapi("tags")]);
    const set=new Set();p.forEach(x=>set.add(x.person));t.forEach(x=>set.add(x.tag));
    pl.forEach(x=>{if(x.name){set.add(x.name);VW.names[x.pkey]=x.name}});
    let dl=$("vwdl");if(!dl){dl=document.createElement("datalist");dl.id="vwdl";document.body.appendChild(dl);$("vwq").setAttribute("list","vwdl")}
    dl.innerHTML=[...set].slice(0,400).map(x=>`<option value="${esc(x)}">`).join("");
  }catch(e){}
}

/* ----- 날짜 이동줄: 연 → 월 → 일 ----- */
async function vwDateNav(){
  const F=VW.F,ys=await vapi("years",F);let h="";
  const tot=ys.reduce((a,x)=>a+x.n,0);
  h+=`<div class="vwrow"><b>연도</b><button class="chip ${F.y?"":"on"}" onclick="vwYM(null)">전체<b>${tot.toLocaleString()}</b></button>`;
  h+=ys.map(x=>`<button class="chip ${F.y==x.y?"on":""}" onclick="vwYM(${x.y})">${x.y}<b>${x.n.toLocaleString()}</b></button>`).join("")+"</div>";
  const cy=ys.find(x=>x.y==F.y);
  if(cy){
    h+=`<div class="vwrow"><b>${cy.y}년</b><button class="chip ${F.m?"":"on"}" onclick="vwYM(${cy.y},null)">전체</button>`;
    h+=cy.months.slice().sort((a,b)=>a.m-b.m).map(x=>`<button class="chip ${F.m==x.m?"on":""}" onclick="vwYM(${cy.y},${x.m})">${x.m}월<b>${x.n}</b></button>`).join("")+"</div>";
    if(F.m){
      const ds=await vapi("days",F);
      h+=`<div class="vwrow"><b>${F.m}월</b><button class="chip ${F.d?"":"on"}" onclick="vwD(null)">전체</button>`+
        ds.map(x=>`<button class="chip ${F.d==x.d?"on":""}" onclick="vwD(${x.d})">${x.d}일<b>${x.n}</b></button>`).join("")+"</div>";
    }
  }
  const el=$("vwdate");if(el)el.innerHTML=h;
}
function vwYM(y,m){const F=VW.F;delete F.d;if(y==null){delete F.y;delete F.m}else{F.y=y;if(m===undefined||m===null)delete F.m;else F.m=m}vwReload()}
function vwD(d){if(d==null)delete VW.F.d;else VW.F.d=d;vwReload()}

/* ----- 사진 격자 (스크롤하면 이어서 불러옴) ----- */
function vwGrid(){
  VW.selFilter=Object.assign({},VW.F);      // '현재 조건 전체 선택'이 서버에서 같은 조건으로 대상을 계산하도록 기억
  VW.gen++;VW.items=[];VW.total=0;VW.done=false;VW.busy=false;VW.lastKey=null;
  $("vwgrid").innerHTML="";
  $("vwgrid").style.setProperty("--vt",(VW.size||170)+"px");
  if(VW.io)VW.io.disconnect();
  VW.io=new IntersectionObserver(es=>{if(es[0].isIntersecting)vwMore()},{rootMargin:"700px"});
  vwMore();
}
async function vwMore(){
  if(VW.busy||VW.done)return;
  VW.busy=true;const g=VW.gen;
  let r;try{r=await vapi("photos",Object.assign({},VW.F,{sort:vSortVal(),offset:VW.items.length},VW.items.length?{total:VW.total}:{}))}catch(e){VW.busy=false;return}
  if(g!==VW.gen)return;
  VW.total=r.total;const start=VW.items.length;VW.items.push(...r.items);
  vwDraw(r.items,start);
  VW.done=VW.items.length>=VW.total;VW.busy=false;
  vwCount();
  const s=$("vwsent");if(s&&!VW.done){VW.io.disconnect();VW.io.observe(s)}
}
function vwCount(){
  const c=$("vwcrumb");if(!c)return;
  c.textContent=VW.items.length?`${VW.total.toLocaleString()}장`+(VW.done?"":` 중 ${VW.items.length.toLocaleString()}장 표시`):"";
  if(VW.fixed)c.textContent=VW.fixed;
}
function vTile(it,i){
  return `<div class="vt" data-id="${it.id}" onclick="vlOpen(${i})"><b class="vph">${it.kind==="video"?"🎞":"🖼"}</b><img loading="lazy" src="${vth(it.id)}" onerror="this.remove()">`+
    (it.kind==="video"?'<span class="vk">▶</span>':"")+(it.fav?'<span class="vf">★</span>':"")+"</div>";
}
function vwDraw(items,start){
  const g=$("vwgrid");if(!g)return;let h="";const byDay=vSortVal()!=="name"&&!VW.fixed;
  items.forEach((it,k)=>{
    if(byDay&&it.ymd!==VW.lastKey){VW.lastKey=it.ymd;h+=`<div class="vh">${ymdLabel(it.ymd)}</div>`}
    h+=vTile(it,start+k);
  });
  if(!VW.items.length)h='<div class="empty" style="grid-column:1/-1">조건에 맞는 사진이 없습니다.</div>';
  g.insertAdjacentHTML("beforeend",h);
  if(typeof vwSelMark==="function"){vwSelMark();vwSelBar()}
}
async function vwAi(){
  const t=$("vwq").value.trim();if(!t){toast("검색창에 찾을 내용을 입력하세요 (예: 카페, 문서, a red car).");return}
  const r=await vapi("ai/search",{q:t});if(r.error){toast(r.error);return}
  VW.selFilter=null;if(typeof vwSelReset==="function")vwSelReset();
  VW.view="date";VW.F={};vwNav();vwChips();
  $("vwbody").innerHTML='<div id="vwdate"></div><div id="vwgrid" class="vg"></div>';
  VW.gen++;VW.items=r.items;VW.done=true;VW.fixed=`🤖 '${t}' 와(과) 가장 비슷한 사진 ${r.items.length}장`+(r.prompt&&r.prompt!==t?` (찾은 설명: ${r.prompt})`:"");
  $("vwgrid").style.setProperty("--vt",VW.size+"px");vwDraw(r.items,0);vwCount();VW.fixed=null;
}
function vwSize(n){VW.size=n;const g=$("vwgrid");if(g)g.style.setProperty("--vt",n+"px")}

/* ----- 색인·지역 이름·AI 키워드 설정 ----- */
function vwSetup(force){
  const b=$("vwsetup");if(!force&&b.style.display==="block"){b.style.display="none";return}
  b.style.display="block";vwSetupRender();
}
/* ----- 색인별 마지막 실행 (st.runs) ----- */
const RUN_LBL={index:"파일 색인",geocode:"지역 이름",ai:"AI 키워드 분석",retag:"키워드 다시 붙이기",face:"얼굴 분류",regroup:"비슷한 얼굴 다시 묶기"};
function vwAgo(at){const t=new Date(String(at).replace(" ","T"));if(isNaN(t))return"";const m=Math.floor((Date.now()-t)/60000);
  return m<1?"방금":m<60?m+"분 전":m<1440?Math.floor(m/60)+"시간 전":Math.floor(m/1440)+"일 전"}
function vwDur(s){if(s==null)return"";if(s<60)return s+"초";const m=Math.floor(s/60);return m<60?m+"분 "+(s%60)+"초":Math.floor(m/60)+"시간 "+(m%60)+"분"}
function vwRun(st,key){
  const r=(st.runs||{})[key];if(!r)return'<span class="sub">기록 없음</span>';const ago=vwAgo(r.at);
  return `<b>${esc(String(r.at).slice(0,16))}</b>${ago?` <span class="sub">(${ago})</span>`:""}${r.sec!=null?` · ${vwDur(r.sec)}`:""}${r.err?` <span class="badge b-no" title="${esc(r.err)}">오류</span>`:""}`}
function vwRunTable(st){
  return `<table class="vruns"><tr><th>색인</th><th>마지막 실행</th><th>결과</th></tr>`+Object.keys(RUN_LBL).map(k=>{const r=(st.runs||{})[k];
    return `<tr data-k="${k}"><td>${RUN_LBL[k]}</td><td>${vwRun(st,k)}</td><td class="sub">${r?esc(r.err?("오류: "+r.err):(r.msg||"완료")):"-"}</td></tr>`}).join("")+`</table>`}
async function vwSetupRender(){
  const st=await vwStatus();const b=$("vwsetup");if(!st){b.innerHTML='<div class="sub">사진뷰어 처리 프로그램에 연결하지 못했습니다. 화면 위쪽의 [↻ 시작] 으로 켜 주세요.</div>';return}
  const c=st.caps||{},n=x=>(x||0).toLocaleString();
  b.innerHTML=`<h3>🗂 사진 색인</h3>
  <div class="sub" style="margin-bottom:10px">뷰어는 사진을 <b>읽기만</b> 합니다. 폴더의 사진과 구글 json 에서 촬영일·위치·사람 이름을 읽어 색인(takeout_viewer.db)을 만들고, 그 색인으로 빠르게 찾습니다.
   사진이 늘거나 정리(이동·삭제)한 뒤에는 [색인 갱신]을 누르세요 — 바뀐 파일만 다시 읽습니다. (확대 보기의 🗑 로 삭제 대기함에 보낸 사진은 바로 빠지고, [작업기록·복원]에서 되돌린 사진은 색인 갱신 뒤 다시 보입니다)</div>
  <div class="vstats">
   <div><b>${n(st.total)}</b>전체 (사진 ${n(st.photos)} · 동영상 ${n(st.videos)})</div><div><b>${n(st.people)}</b>사람</div>
   <div><b>${n(st.geo)}</b>위치 있는 사진</div><div><b>${n(st.nodate)}</b>날짜 불확실</div><div><b>${n(st.nojson)}</b>json 없는 사진</div><div><b>${n(st.fav)}</b>즐겨찾기</div></div>
  <h3 style="margin-top:16px">🕒 색인별 마지막 실행</h3>${vwRunTable(st)}
  <div class="sub" style="margin:8px 0">마지막 색인: ${vwRun(st,"index")}  ·  대상 폴더: ${esc(st.root||"-")}${st.stale?' <span class="badge b-no">사진 폴더가 바뀌었습니다 → 전체 색인을 다시 하세요</span>':""}</div>
  <div class="tool" style="margin:6px 0"><button class="btn primary needs-idle" onclick="vwIndex(false)">🔄 색인 갱신</button>
   <button class="btn needs-idle" onclick="vwIndex(true)" title="모든 사진을 처음부터 다시 읽습니다">🔁 전체 다시 색인</button>
   <button class="btn needs-idle" onclick="vwCache()">🧹 썸네일 보관함 비우기</button></div>
  <h3 style="margin-top:18px">📍 지역 이름</h3>
  <div class="sub" style="margin-bottom:8px">사진 위치(GPS)로 '부산 Haeundae-gu' 같은 이름을 붙이면 검색창에 지역을 쳐서 찾을 수 있습니다. 이름은 [📍 장소] 화면에서 직접 고칠 수 있습니다(예: '해운대 카페거리').
   ${c.geocode?'<span class="badge b-ok">reverse_geocoder 사용 가능</span>':'<span class="badge b-no">미설치</span> 설치: <code>py -m pip install reverse_geocoder</code> (설치하지 않아도 지도·장소 보기는 동작하고, 이름만 직접 붙이게 됩니다)'}</div>
  <div class="tool" style="margin:6px 0"><button class="btn needs-idle" onclick="vwGeo()" ${c.geocode?"":"disabled"}>📍 지역 이름 붙이기</button></div>
  <div class="sub">마지막 실행: ${vwRun(st,"geocode")}</div>
  <h3 style="margin-top:18px">🤖 AI 키워드 (선택)</h3>
  <div class="sub" style="margin-bottom:8px">카페·문서·자동차·자연·음식·바다 같은 <b>내용 키워드</b>를 사진에 자동으로 붙이고, 글로 사진을 찾습니다. 내 PC 안에서만 동작하며 사진이 밖으로 나가지 않습니다.
   처음에만 모델(약 200~300MB)을 내려받고, 사진 수만 장은 PC 사양에 따라 몇 시간이 걸릴 수 있습니다(중간에 멈췄다 이어서 가능).
   ${c.ai?'<span class="badge b-ok">fastembed 사용 가능</span>':'<span class="badge b-no">미설치</span> 설치: <code>py -m pip install fastembed</code>'}
   · 분석 ${n(st.embedded)} / ${n(st.photos)}장 · 키워드가 붙은 사진 ${n(st.tagged)}장</div>
  <div class="tool" style="margin:6px 0"><button class="btn needs-idle" onclick="vwAiStart()" ${c.ai?"":"disabled"}>▶ AI 분석 시작/이어하기</button>
   <button class="btn" onclick="vwAiStop()" ${c.ai?"":"disabled"}>⏸ 멈추기</button>
   <button class="btn needs-idle" onclick="vwRetag()" ${c.ai&&st.embedded?"":"disabled"} title="🛠 환경설정의 확신도 기준을 바꾼 뒤 누르면 바로 반영됩니다">🏷 키워드 다시 붙이기</button></div>
  <div class="sub">마지막 분석: ${vwRun(st,"ai")}  ·  키워드 다시 붙이기: ${vwRun(st,"retag")}</div>
  <h3 style="margin-top:18px">🧑 얼굴 분류 (선택)</h3><div id="vwface"></div>
  <h3 style="margin-top:18px">🏷 키워드 목록 (선택)</h3><div id="vwkw"></div>
  <div class="sub" style="margin-top:14px">동영상 미리보기: ${c.ffmpeg?'<span class="badge b-ok">ffmpeg 사용 가능</span>':'<span class="badge b-no">ffmpeg 없음</span> 동영상은 아이콘으로 표시됩니다'}  ·  HEIC 사진은 pillow-heif 가 있어야 미리보기가 됩니다.</div>`;
  vwFaceSetup(st);vwKeywordSetup();
}
async function vwIndex(full){
  if(full&&!await ask("전체 다시 색인","모든 사진을 처음부터 다시 읽습니다. 사진 수가 많으면 시간이 걸립니다 (즐겨찾기·장소 이름은 유지됩니다).","다시 색인"))return;
  const r=await post("/api/v/index",{full});toast(r.ok?"색인을 시작했습니다. 위쪽 진행 바를 확인하세요.":(r.error||"시작하지 못했습니다."))}
async function vwGeo(){const r=await post("/api/v/geocode");toast(r.ok?"지역 이름을 붙이는 중입니다.":(r.error||"시작하지 못했습니다."))}
async function vwAiStart(){const r=await post("/api/v/ai/start");toast(r.ok?"AI 분석을 시작했습니다. 위쪽 진행 바를 확인하세요.":(r.error||"시작하지 못했습니다."))}
async function vwAiStop(){await post("/api/v/ai/stop");toast("현재 묶음까지만 처리하고 멈춥니다.")}
async function vwRetag(){const r=await post("/api/v/ai/retag");toast(r.ok?"키워드를 다시 붙입니다.":(r.error||"시작하지 못했습니다."))}
async function vwCache(){const r=await post("/api/v/clear-cache");toast("썸네일 "+r.removed+"장을 지웠습니다. (사진은 그대로)")}
function vwAfterJob(s){
  if(s.kind==="viewer-trash"){if(typeof vwSelReset==="function")vwSelReset();toast(s.error?("삭제 대기함으로 보내는 중 오류: "+s.error):(s.msg||"완료"))}
  vwStatus().then(()=>{vwBanner();if(VW.ready){if($("vwsetup").style.display==="block")vwSetupRender();vwReload();vwSuggest()}});
}
