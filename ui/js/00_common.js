/* 사진 미리보기 주소: 메뉴가 {{DUPE_BASE}} 에 중복 처리 프로그램 주소를 넣어 줍니다 (비어 있으면 메뉴를 거쳐 받음) */
const EB="{{DUPE_BASE}}";
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt=b=>b>=1073741824?(b/1073741824).toFixed(2)+" GB":b>=1048576?(b/1048576).toFixed(1)+" MB":Math.round(b/1024)+" KB";
const base=p=>String(p).split(/[\\/]/).pop();
const dir=p=>String(p).slice(0,String(p).length-base(p).length);
const q=encodeURIComponent;
const j=u=>fetch(u).then(async r=>{const d=await r.json();if(!r.ok&&d&&d.error){toast(d.error);throw new Error(d.error)}return d});
const post=(u,b)=>fetch(u,{method:"POST",body:JSON.stringify(b||{})}).then(r=>r.json()).then(r=>{if(r&&r.engine_down){toast(r.error);throw new Error("engine_down")}return r});
let toastT;
function toast(t){const e=$("toast");e.textContent=t;e.style.display="block";clearTimeout(toastT);toastT=setTimeout(()=>e.style.display="none",3500)}
function ask(title,html,okText,danger){return new Promise(res=>{
  $("mt").textContent=title;$("mb").innerHTML=html;$("mok").textContent=okText||"확인";
  $("mok").className="btn "+(danger?"danger":"primary");$("modal").classList.add("show");
  const done=v=>{$("modal").classList.remove("show");res(v)};
  $("mok").onclick=()=>done(true);$("mcancel").onclick=()=>done(false)})}
const LB_VID=/\.(mp4|mov|m4v|3gp|avi|mkv|mpg|mpeg|wmv)$/i;
function lbClose(){const v=$("lbv");v.pause();v.removeAttribute("src");v.load();$("lb").classList.remove("show")}
function lbp(el){const p=el.dataset.p,v=LB_VID.test(p),u=EB+"/raw?path="+q(p);
  $("lbi").style.display=v?"none":"";$("lbv").style.display=v?"block":"none";
  if(v){$("lbv").src=u;$("lbv").play().catch(()=>{})}else{$("lbi").src=u}
  $("lb").classList.add("show")}
document.addEventListener("keydown",e=>{if(e.key==="Escape"){lbClose();$("modal").classList.remove("show");$("fb").classList.remove("show")}});
function show(t){
  document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("on",b.dataset.t===t));
  document.querySelectorAll(".panel").forEach(p=>p.classList.toggle("on",p.id==="p-"+t));
  if(t==="vw")vwOpen();
  if(t==="log"){loadLog();loadTrash()}
  if(t==="set")loadSettings();
  if(t==="opt")loadOpts();
  if(t==="mv")loadMove(true);
  if(t==="dt"){loadDate(true);loadIp(true)}
  if(t==="dup")loadIp(true);
  if(t==="ip")loadIp(true);
  if(typeof guideMark==="function")guideMark(t)}
/* 작업 기록에 저장된 옛 이름(삭제대기)을 화면에서만 새 이름으로 보여 줍니다 (저장 값·되돌리기 동작은 그대로) */
function tt(s){return String(s==null?"":s).replace(/삭제대기/g,"삭제 대기함")}
