/* ---------- 사진뷰어: 얼굴 분류(이름 없는 묶음 · 묶음 관리) + 키워드 목록 ---------- */
async function vwFaceSection(){
  const el=$("vfsec");if(!el)return;
  const st=VW.st||{},fc=st.caps&&st.caps.faces;
  if(!fc||!st.faces){
    el.innerHTML=`<div class="card" style="margin-top:16px"><h3>🧑 얼굴 분류로 사람 만들기</h3><div class="sub" style="line-height:1.8">
     json 이 없거나 이름이 붙지 않은 사진의 얼굴도 PC 안에서 분석해 <b>사람별로 묶고</b>, 묶음마다 이름을 한 번만 붙이면 됩니다.<br>
     ${fc?'아직 분석하지 않았습니다.':'먼저 <code>py -m pip install opencv-python</code> 을 설치하세요.'} <button class="btn primary" onclick="vwSetup(true)">⚙ 얼굴 분류 설정 열기</button></div></div>`;return}
  const r=await vapi("face/clusters",{min:2});
  const cl=r.clusters||[];
  el.innerHTML=`<div class="vcrumb2" style="margin-top:22px">🧑 이름 없는 얼굴 묶음 ${cl.length.toLocaleString()}개 <span class="sub">— 많이 나온 순서 · 눌러서 이름을 붙이세요 (한 명이 여러 묶음으로 나뉘면 같은 이름을 붙이면 합쳐집니다)${r.small?` · 얼굴 1장짜리 ${r.small.toLocaleString()}개는 숨김`:""}</span></div>`+
    (cl.length?'<div class="vcards">'+cl.slice(0,200).map(x=>vCard(0,true,"이름 붙이기",`얼굴 ${x.n}개 · 사진 ${x.photos}장`,`vwCluster(${x.cid})`,"",x.face)).join("")+"</div>"+(cl.length>200?`<div class="sub" style="margin:8px">앞의 200개만 표시했습니다. 이름을 붙이면 목록이 줄어듭니다.</div>`:"")
     :'<div class="empty">이름을 붙일 묶음이 없습니다.</div>');
}
function vwCluster(cid){VW.cluster=cid;VW.view="people";VW.F={};vwReload()}
async function vwPersonFaces(name){
  const r=await vapi("face/clusters",{name});
  if(!r.clusters.length){toast("이 이름은 구글 json 에서 온 사람이라 얼굴 묶음이 없습니다.");return}
  vwCluster(r.clusters[0].cid);
}
async function vwClusterPage(){
  const cid=VW.cluster;
  $("vwbody").innerHTML='<div id="vcp"></div><div id="vwgrid" class="vg fcg"></div><div id="vwsent"></div>';
  VW.gen++;VW.items=[];VW.done=false;VW.busy=false;VW.lastKey=null;VW.fixed=null;VW.selFilter=null;
  if(VW.io)VW.io.disconnect();
  VW.io=new IntersectionObserver(es=>{if(es[0].isIntersecting)vwClusterMore()},{rootMargin:"700px"});
  $("vwgrid").style.setProperty("--vt","130px");
  await vwClusterMore(true);
}
async function vwClusterMore(first){
  if(VW.busy||VW.done)return;VW.busy=true;const g=VW.gen,cid=VW.cluster;
  const r=await vapi("face/faces",{cid,offset:VW.items.length,limit:120});
  if(g!==VW.gen)return;
  if(first){
    $("vcp").innerHTML=`<div class="card" style="margin-bottom:10px"><div class="vcrumb2" style="margin:0 0 8px"><button class="btn sm" onclick="vwView('people')">← 사람 목록</button>
      🧑 얼굴 ${r.total.toLocaleString()}개</div>
      <div class="tool"><input class="inp" id="vcname" placeholder="이 사람의 이름" value="${esc(r.name||"")}" onkeydown="if(event.key==='Enter')vwClusterName()">
       <button class="btn primary" onclick="vwClusterName()">이름 저장</button>
       <button class="btn" onclick="vwClusterHide()" title="모르는 사람·사람이 아닌 얼굴이면 목록에서 숨깁니다">🙈 이 묶음 숨기기</button></div>
      <div class="sub" style="margin-top:8px">얼굴을 누르면 그 사진이 열립니다. 다른 사람이 섞여 있으면 얼굴 위의 <b>✕</b> 로 뺄 수 있습니다. 이미 있는 이름을 쓰면 그 사람과 합쳐집니다.</div></div>`;
  }
  const start=VW.items.length;VW.items.push(...r.items);
  $("vwgrid").insertAdjacentHTML("beforeend",r.items.map((it,k)=>
    `<div class="vt fct" data-id="${it.id}" onclick="vlOpen(${start+k})"><img loading="lazy" src="${VB}/vface?id=${it.fid}&s=200" onerror="this.remove()"><button class="vfx" title="이 사람이 아님 — 빼기" onclick="event.stopPropagation();vwFaceRemove(${it.fid},this)">✕</button></div>`).join(""));
  VW.done=VW.items.length>=r.total;VW.busy=false;
  if(typeof vwSelMark==="function"){vwSelMark();vwSelBar()}
  const s=$("vwsent");if(s&&!VW.done){VW.io.disconnect();VW.io.observe(s)}
}
async function vwClusterName(){
  const n=$("vcname").value.trim();
  const r=await post("/api/v/face/name",{cid:VW.cluster,name:n});
  if(!r.ok){toast(r.error||"저장하지 못했습니다.");return}
  toast(n?(r.merged?`'${n}' 와(과) 같은 이름의 묶음 ${r.merged}개를 합쳤습니다.`:`'${n}' 이름을 저장했습니다.`):"이름을 지웠습니다.");
  await vwStatus();VW.cluster=r.cid;vwSuggest();
  if(n){VW.cluster=null;VW.F={person:n};VW.view="people"}
  vwReload();
}
async function vwClusterHide(){
  if(!await ask("묶음 숨기기","모르는 사람이거나 사람이 아닌 얼굴이면 목록에서 숨깁니다. (사진은 그대로)","숨기기"))return;
  await post("/api/v/face/hide",{cid:VW.cluster,hidden:true});VW.cluster=null;await vwStatus();vwReload();
}
async function vwFaceRemove(fid,btn){
  const r=await post("/api/v/face/remove",{fid});
  if(r.ok){const t=btn.closest(".vt");if(t){t.style.opacity=".25";t.style.pointerEvents="none"}toast("이 사람에서 뺐습니다.")}
}

/* ----- ⚙ 색인 화면의 얼굴 분류 / 키워드 목록 ----- */
function vwFaceSetup(st){
  const el=$("vwface");if(!el)return;const c=st.caps||{},n=x=>(x||0).toLocaleString();
  el.innerHTML=`<div class="sub" style="margin-bottom:8px">사진 속 얼굴을 PC 안에서 찾아 같은 사람끼리 묶습니다. 묶음에 이름을 붙이면 [👤 사람]과 검색에 바로 나오고, 구글 json 의 이름과 같으면 한 사람으로 합쳐집니다.
   이름·얼굴 정보는 색인 DB 에만 저장되며 사진 파일과 json 은 바뀌지 않습니다. 사진이 밖으로 나가지 않습니다.
   수만 장이면 몇 시간 걸릴 수 있고, 중간에 멈췄다 이어서 할 수 있습니다. 처음에 작은 모델 2개(약 40MB)를 내려받습니다.
   ${c.faces?'<span class="badge b-ok">opencv 사용 가능</span>':'<span class="badge b-no">미설치</span> 설치: <code>py -m pip install opencv-python</code> (4.8 이상)'}
   · 분석한 사진 ${n(st.fscanned)}장 · 얼굴 ${n(st.faces)}개 · 이름 붙은 사람 ${n(st.fnamed)}명 · 이름 없는 묶음 ${n(st.funnamed)}개</div>
  <div class="tool" style="margin:6px 0"><button class="btn needs-idle" onclick="vwFaceStart()" ${c.faces?"":"disabled"}>▶ 얼굴 분류 시작/이어하기</button>
   <button class="btn" onclick="vwFaceStop()" ${c.faces?"":"disabled"}>⏸ 멈추기</button>
   <button class="btn needs-idle" onclick="vwFaceRegroup()" ${c.faces&&st.faces?"":"disabled"} title="환경설정의 닮음 기준을 바꾼 뒤 누르면 이름 없는 묶음에 반영됩니다">🔗 비슷한 얼굴 다시 합치기</button>
   <button class="btn danger needs-idle" onclick="vwFaceReset()" ${st.faces?"":"disabled"}>🗑 얼굴 분류 전부 지우기</button></div>
  <div class="sub">마지막 분류: ${vwRun(st,"face")}  ·  다시 묶기: ${vwRun(st,"regroup")}</div>`;
}
async function vwFaceStart(){const r=await post("/api/v/face/start");toast(r.ok?"얼굴 분류를 시작했습니다. 위쪽 진행 바를 확인하세요.":(r.error||"시작하지 못했습니다."))}
async function vwFaceStop(){await post("/api/v/face/stop");toast("현재 사진까지만 처리하고 멈춥니다.")}
async function vwFaceRegroup(){const r=await post("/api/v/face/regroup");toast(r.ok?"합치는 중입니다.":(r.error||"시작하지 못했습니다."))}
async function vwFaceReset(){
  if(!await ask("얼굴 분류 전부 지우기","분석한 얼굴 정보와 <b>사람마다 붙인 이름이 모두 사라집니다</b>. (사진·json·구글 json 의 사람 이름은 그대로) 다시 분석하면 이름을 처음부터 붙여야 합니다.","전부 지우기",true))return;
  await post("/api/v/face/reset",{confirm:"yes"});await vwStatus();vwSetupRender();vwReload();toast("지웠습니다.")}

async function vwKeywordSetup(){
  const el=$("vwkw");if(!el)return;const ks=await vapi("ai/keywords");
  el.innerHTML=`<div class="sub" style="margin-bottom:8px">AI 가 사진에 붙이는 키워드입니다 (기본 ${ks.filter(k=>k.builtin).length}개 + 내가 추가). 새 키워드를 추가한 뒤 <b>[🏷 키워드 다시 붙이기]</b>를 누르면 사진을 다시 분석하지 않고 바로 반영됩니다.
   키워드마다 <b>영어 설명문</b>이 필요합니다 (예: 놀이공원 → <code>a photo of an amusement park with rides</code>).</div>
   <div class="vkw">${ks.map(k=>`<span class="chip ${k.custom?"on":""}" title="${esc(k.prompt)}">${esc(k.name)}${k.builtin?"":` <a href="#" onclick="vwKwDel(${ja(k.name)});return false" title="삭제">✕</a>`}</span>`).join("")}</div>
   <div class="tool" style="margin-top:8px"><input class="inp" id="kwn" placeholder="키워드 (예: 테마파크)" style="min-width:150px"><input class="inp" id="kwp" placeholder="영어 설명문 (예: a photo of a theme park)" style="min-width:320px">
   <button class="btn" onclick="vwKwAdd()">＋ 추가</button></div>`;
}
async function vwKwAdd(){
  const r=await post("/api/v/ai/keyword-add",{name:$("kwn").value,prompt:$("kwp").value});
  if(!r.ok){toast(r.error||"추가하지 못했습니다.");return}
  toast("추가했습니다. [키워드 다시 붙이기]를 눌러 반영하세요.");vwKeywordSetup();
}
async function vwKwDel(name){await post("/api/v/ai/keyword-del",{name});vwKeywordSetup()}
