/* ---------- 안내: 처음 쓰는 분 단계 · 화면별 3줄 설명 · 용어 도움말 ---------- */
const GUIDE=[["set","사진 폴더 등록","폴더설정"],["json","json 정리","사진·json 정리"],["dup","중복 정리","중복관리"],["dt","촬영 날짜 맞추기","날짜 정보 보완"],["mv","연도별 폴더 이동","폴더 이동"],["vw","사진 보기","사진뷰어"]];
const NUM=["①","②","③","④","⑤","⑥"];
const GK="tk_guide_done",GMEM={};   /* 브라우저 저장소를 쓸 수 없으면(비공개 창 등) 이번 접속 동안만 기억 */
function gLs(k,d){try{const v=localStorage.getItem(k);return v==null?(k in GMEM?GMEM[k]:d):v}catch(e){return k in GMEM?GMEM[k]:d}}
function gLsSet(k,v){GMEM[k]=v;try{localStorage.setItem(k,v)}catch(e){}}
function guideDoneList(){try{return JSON.parse(gLs(GK,"[]"))}catch(e){return[]}}
let GCUR="json";
function guideBuild(){const dn=guideDoneList();
  $("guidelist").innerHTML=GUIDE.map((g,i)=>`<li data-t="${g[0]}" class="${dn.includes(g[0])?"done":""}">${NUM[i]} <a onclick="show('${g[0]}')">${g[1]}</a> <span class="sub">[${g[2]}]</span> <label class="oc gck"><input type="checkbox" ${dn.includes(g[0])?"checked":""} onchange="guideToggle('${g[0]}',this.checked)"> 끝냈어요</label></li>`).join("");
  guideMark(GCUR)}
function guideToggle(t,on){const d=guideDoneList().filter(x=>x!==t);if(on)d.push(t);gLsSet(GK,JSON.stringify(d));guideBuild()}
function guideMark(t){
  GCUR=t;const i=GUIDE.findIndex(g=>g[0]===t),n=guideDoneList().filter(x=>GUIDE.some(g=>g[0]===x)).length;
  document.querySelectorAll("#guidelist li").forEach((li,k)=>li.classList.toggle("now",k===i));
  $("guidesum").textContent="🔰 처음 쓰는 분 안내 — "+(i>=0?`지금 화면: ${NUM[i]} ${GUIDE[i][1]}`:"이 순서로 따라 하세요")+` · 끝낸 단계 ${n}/${GUIDE.length}`}
/* 화면마다 맨 위 3줄: 이 화면이 하는 일 / 언제 쓰나 / 되돌릴 수 있나 */
const HINT3={
 vw:["사람·폴더·장소·날짜별로 사진을 찾아 봅니다.","정리를 마친 뒤 사진을 확인하거나 찾고 싶을 때 씁니다.","보기만 하는 화면입니다. 삭제 대기함으로 보낸 사진은 [작업기록·복원]에서 되돌릴 수 있습니다."],
 json:["구글 Takeout 사진과 json 을 짝 맞추고, 짝이 없는 json 등을 정리합니다.","사진 폴더를 등록한 직후, 가장 먼저 씁니다.","옮기거나 지운 파일은 [작업기록·복원]에서 되돌릴 수 있습니다 (지운 것은 삭제 대기함으로 갑니다)."],
 dup:["같은 사진이 여러 장일 때 찾아서 한 장만 남기도록 도와줍니다. 아이폰·카톡 사진의 중복은 이 화면 아래쪽에서 정리합니다.","사진·json 정리를 마친 뒤 씁니다.","삭제는 삭제 대기함으로 옮기는 것이라 [작업기록·복원]에서 되돌릴 수 있습니다."],
 log:["이 프로그램이 바꾼 모든 내용을 보여 주고, 되돌리고, 삭제 대기함을 관리합니다.","실수했거나 무엇이 바뀌었는지 확인하고 싶을 때 씁니다.","여기가 되돌리는 곳입니다. 단, 삭제 대기함에서 '영구 삭제'를 하면 되돌릴 수 없습니다."],
 mv:["한 폴더의 사진(과 json)을 다른 폴더로 옮깁니다. 연도별로 짝을 맞춰 옮길 수 있습니다.","사진이 연도별 폴더로 나뉘어 있지 않을 때 씁니다.","옮긴 내용은 [작업기록·복원]에서 되돌릴 수 있습니다."],
 dt:["촬영 날짜를 찾아 탐색기에 보이는 파일 날짜(수정·파일 만든 날짜)를 맞춥니다.","사진을 복사해서 날짜가 복사한 날로 바뀌었을 때 씁니다.","사진 내용은 바뀌지 않고, 바꾼 날짜는 [작업기록·복원]에서 원래대로 되돌릴 수 있습니다."],
 ip:["아이폰 원본·구글 포토를 거친 사진·카톡 저장본이 어디서 왔는지 검사해 구별합니다. 같은 사진 묶음은 [중복관리], 촬영일은 [날짜 정보 보완] 화면에서 정리합니다.","사진의 출처가 여러 곳에서 섞여 있을 때 씁니다.","이 화면에서는 아무것도 옮기거나 지우지 않습니다. 중복 삭제는 [중복관리]에서 하며, 삭제 대기함으로 가서 [작업기록·복원]에서 되돌릴 수 있습니다."],
 set:["사진 폴더를 등록하고, 여러 폴더의 확인 순서를 정합니다.","처음 쓸 때 가장 먼저, 그리고 사진 폴더가 바뀔 때 씁니다.","사진 파일은 바뀌지 않고 설정만 저장됩니다. 언제든 다시 바꿀 수 있습니다."],
 opt:["프로그램의 설정값을 한곳에서 관리합니다.","동작 방식을 바꾸고 싶을 때만 씁니다.","[전체 기본값으로] 버튼으로 되돌릴 수 있고, 사진은 바뀌지 않습니다."]};
function hintBuild(){
  for(const [k,v] of Object.entries(HINT3)){
    const p=$("p-"+k);if(!p||p.querySelector(":scope>.hint3"))continue;
    const d=document.createElement("div");d.className="hint3";
    d.innerHTML=`<div><b>이 화면이 하는 일</b> · ${esc(v[0])}</div><div><b>언제 쓰나</b> · ${esc(v[1])}</div><div><b>되돌릴 수 있나</b> · ${esc(v[2])}</div>`;
    p.insertBefore(d,p.firstChild)}}
const GLOSS=[
 ["json","구글 Takeout 이 사진마다 따로 붙여 주는 기록 파일입니다. 촬영 날짜·위치·사람 정보가 들어 있습니다."],
 ["EXIF","사진 파일 안에 들어 있는 촬영 정보(촬영 날짜·카메라·GPS)입니다."],
 ["촬영 날짜(구글 기록)","구글 json 에 적힌 촬영 시각입니다."],
 ["촬영일과 다름","찾은 촬영 날짜와 파일 날짜가 다른 사진입니다."],
 ["파일 수정 날짜 · 파일 만든 날짜","탐색기에 보이는 파일 날짜입니다. 사진을 복사하면 복사한 시점으로 바뀝니다."],
 ["9시간 어긋남 (시간대 오류 의심)","구글 기록과 파일 날짜가 정확히 9시간 다른 사진입니다. 구글이 시간대를 UTC 로 본 경우입니다."],
 ["json 없는 사진","구글 json 이 짝으로 없는 사진입니다. 목록에서 구글 형식의 json 을 새로 만들 수 있습니다."],
 ["시차(해외)","해외에서 찍어 1~14시간 어긋난 사진입니다. 파일은 현지 시각, json 은 한국 시각으로 적혀 있습니다."],
 ["폴더 기준","구글은 촬영 연도 폴더에 사진을 넣으므로 폴더 연도를 먼저 믿고 판단하는 방식입니다."],
 ["삭제 대기함","휴지통처럼 잠시 보관하는 곳입니다. 영구 삭제가 아니며 [작업기록·복원]에서 되돌릴 수 있습니다. 거기서 '영구 삭제'를 해야 비로소 사라집니다."],
 ["작업 기록","이 프로그램이 옮기고 바꾸고 지운 내용을 모두 적어 두는 기록입니다. 되돌릴 때 쓰입니다."],
 ["처리 프로그램","화면 위쪽에 켜져 있는지 표시되는, 각 기능을 실제로 처리하는 프로그램입니다. 꺼져 있으면 ↻ 시작을 누르세요."],
 ["결정","사진마다 어느 쪽이 맞는지 정해 두는 것입니다. 목록에 '결정함'으로 표시됩니다."],
  ["추천 · 직접 확인 필요","프로그램이 사진의 낮·밤, 촬영 장소, 그 달의 일출·일몰, 폴더 연도를 보고 어느 쪽이 맞는지 추천합니다. 애매하면 '직접 확인 필요'로 남기니 사진을 보고 결정하세요."],
  ["미리보기","실제로 바꾸기 전에 어떤 일이 일어날지만 보여 주는 단계입니다. 이때는 파일이 바뀌지 않습니다."]];
function helpOpen(){
  let m=$("helpm");if(!m){m=document.createElement("div");m.id="helpm";m.className="helpm";document.body.appendChild(m);
    m.addEventListener("click",e=>{if(e.target===m)helpClose()});document.addEventListener("keydown",e=>{if(e.key==="Escape")helpClose()})}
  m.innerHTML=`<div class="helpc"><div class="helph"><b>❓ 용어 도움말</b><span class="grow"></span><button class="btn sm" onclick="helpGuide()">🔰 처음 쓰는 분 안내 열기</button> <button class="btn sm" onclick="helpClose()">닫기 ✕</button></div>
   <dl class="gl">${GLOSS.map(g=>`<dt>${esc(g[0])}</dt><dd>${esc(g[1])}</dd>`).join("")}</dl></div>`;m.classList.add("show")}
function helpClose(){const m=$("helpm");if(m)m.classList.remove("show")}
function helpGuide(){helpClose();const g=$("guide");if(g){g.open=true;g.scrollIntoView({block:"start"})}}
guideBuild();hintBuild();guideMark("json");
