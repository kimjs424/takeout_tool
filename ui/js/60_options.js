/* ---------- 환경설정 ---------- */
let OPT={dup_loose:7,dup_strict:3,dup_batch:100,dup_scan_limit:100,ui_plan_page:40,ui_dup_page:20,ui_log_step:100},oSch=[],oRun=0;
function applyOpt(){mvDefaults();dtDefaults();PS=OPT.ui_plan_page;GS=OPT.ui_dup_page;lim=OPT.ui_log_step;setTh(thk);
  $("dfb").textContent=OPT.dup_batch>0?`삭제 선택은 현재 목록의 앞 ${OPT.dup_batch}그룹씩 적용됩니다 (🛠 환경설정에서 변경).`:"삭제 선택은 현재 목록 전체에 적용됩니다 (🛠 환경설정에서 변경)."}
async function refreshOpt(){const d=await j("/api/options");oSch=d.schema;OPT=d.values;oRun=d.running_port;applyOpt()}
function oShow(it,v){if(it.type==="bool")return v?"켜짐":"꺼짐";if(it.type==="multi")return v.length?v.join(", "):"(없음)";return v===""?"(비어 있음)":String(v)}
function oHow(it){
  if(it.type==="int")return "변경 가능: "+it.min+" ~ "+it.max+" 사이의 숫자";
  if(it.type==="bool")return "변경 가능: 켜짐 / 꺼짐";
  if(it.type==="multi")return "변경 가능: "+it.options.join(" / ")+" 중 원하는 것만 선택";
  if(it.type==="choice")return "변경 가능: "+it.options.join(" / ")+" 중 하나";
  return "변경 가능: 직접 입력";
}
function oInput(it,v){
  const k=esc(it.key);
  if(it.type==="int")return `<input class="inp" type="number" style="min-width:120px;width:140px" data-k="${k}" min="${it.min}" max="${it.max}" value="${esc(v)}">`;
  if(it.type==="bool")return `<label class="oc"><input type="checkbox" data-k="${k}" ${v?"checked":""}> 사용</label>`;
  if(it.type==="multi")return it.options.map(o=>`<label class="oc"><input type="checkbox" data-k="${k}" data-o="${esc(o)}" ${v.includes(o)?"checked":""}> ${esc(o)}</label>`).join("");
  if(it.type==="choice")return `<select class="inp grow" data-k="${k}">${it.options.map(o=>`<option value="${esc(o)}" ${o===v?"selected":""}>${esc(tt(o))}</option>`).join("")}</select>`;
  return `<input class="inp grow" data-k="${k}" value="${esc(v)}">`;
}
function oEls(k){return [...$("olist").querySelectorAll('[data-k="'+k+'"]')]}
function oSet(it,v){oEls(it.key).forEach(e=>{
  if(it.type==="multi")e.checked=v.includes(e.dataset.o);else if(it.type==="bool")e.checked=!!v;else e.value=v})}
function renderOpts(){
  let g="",h="";
  oSch.forEach(it=>{
    if(it.group!==g){if(g)h+="</div>";g=it.group;h+=`<div class="card"><h3>${esc(g)}</h3>`}
    const v=OPT[it.key];
    h+=`<div class="orow"><div class="ol">${esc(it.label)} ${it.restart?'<span class="badge b-ho">재시작 필요</span>':""}</div>
     <div class="od">${esc(it.desc)}</div>
     <div class="oi">${oInput(it,v)}<button class="btn sm" onclick="oDef('${it.key}')">기본값으로</button></div>
     <div class="om">기본값: <b>${esc(oShow(it,it.default))}</b> · ${esc(oHow(it))}</div>
     <div class="oe" id="oe-${esc(it.key)}"></div></div>`;
  });
  $("olist").innerHTML=h?h+"</div>":"";
}
async function loadOpts(){await refreshOpt();renderOpts();$("omsg").textContent=""}
function oDef(k){const it=oSch.find(x=>x.key===k);oSet(it,it.default)}
function oCollect(){const out={};oSch.forEach(it=>{const els=oEls(it.key);
  out[it.key]=it.type==="multi"?els.filter(e=>e.checked).map(e=>e.dataset.o):it.type==="bool"?els[0].checked:els[0].value});return out}
async function oSave(){
  const r=await post("/api/options",{values:oCollect()});
  oSch.forEach(it=>{const e=$("oe-"+it.key);if(e)e.textContent=(r.errors&&r.errors[it.key])||""});
  const m=$("omsg");
  if(r.ok){await refreshOpt();renderPlan();renderDup();renderLog();
    m.style.color="var(--green)";m.textContent="저장했습니다."+(r.restart?" (포트는 프로그램을 다시 켜면 적용됩니다)":"");toast("설정을 저장했습니다.")}
  else{m.style.color="var(--red)";m.textContent=r.error||"잘못된 값이 있어 저장하지 않았습니다. 빨간 글씨를 확인하세요."}
}
async function oResetAll(){
  const ok=await ask("모든 환경설정을 기본값으로 되돌릴까요?",'<div class="sub">사진 폴더와 확인 순서([⚙ 폴더설정])는 바뀌지 않습니다.</div>',"기본값으로");
  if(!ok)return;const r=await post("/api/options/reset",{});
  if(!r.ok)return toast(r.error||"되돌리지 못했습니다.");
  await loadOpts();renderPlan();renderDup();renderLog();toast("기본값으로 되돌렸습니다.")}

