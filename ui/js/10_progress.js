/* ---------- 진행 상태 ---------- */
const JK=[["json","json 처리 프로그램"],["dupe","중복 처리 프로그램"],["viewer","뷰어 처리 프로그램"],["iphone","아이폰 처리 프로그램"],["menu","작업기록·복원"]],JST={};
function jbox(k){let b=$("job-"+k);if(b)return b;
  b=document.createElement("div");b.className="job";b.id="job-"+k;
  b.innerHTML='<div class="jt"><span id="jl-'+k+'"></span><span id="jr-'+k+'"></span></div><div class="bar"><div class="fill" id="jfill-'+k+'"></div></div>';
  $("jobs").appendChild(b);return b}
function renderEng(en,all){
  $("eng").innerHTML='<span class="sub" title="각 기능을 실제로 처리하는 프로그램이 켜져 있는지 보여 줍니다. ● 켜짐 · ○ 꺼짐(↻ 시작으로 켜기)">처리 프로그램 (켜져 있는지 표시)</span> '+Object.entries(en||{}).map(([k,e])=>{const bz=!!(e.up&&all&&all[k]&&all[k].running);
    return `<span class="eng ${e.up?"":"down"}" ${bz?'style="background:#fff3c4;color:#7a4b00"':""} title="포트 ${e.port}${e.restarts?" · 자동 재시작 "+e.restarts+"회":""}${bz?" · 작업 중":""}">${e.up?(bz?"⏳":"●"):"○"} ${esc(e.label)}${bz?" · 작업 중":""}${e.up?"":` <button class="btn sm" onclick="engRestart('${k}')">↻ 시작</button>`}</span>`}).join("")}
async function engRestart(k){const r=await post("/api/engines/restart",{name:k});toast(r.ok?"처리 프로그램을 시작했습니다.":(r.error||"시작하지 못했습니다."));pollJob()}
async function pollJob(){
  let all;try{all=await j("/api/jobs")}catch(e){return}
  renderEng(all.engines,all);const run={};
  for(const [k,nm] of JK){
    const s=all[k];const st=JST[k]||(JST[k]={wasRun:false,hideT:null,seenSeq:null});
    if(!s){run[k]=false;st.wasRun=false;st.seenSeq=null;const o=$("job-"+k);if(o)o.className="job";continue}
    run[k]=s.running;
    if(st.seenSeq===null)st.seenSeq=s.seq;  // 첫 조회: 예전에 끝난 작업을 새 작업으로 착각하지 않도록
    const box=jbox(k);
    if(s.running){
      st.wasRun=true;st.seenSeq=s.seq;clearTimeout(st.hideT);
      const ind=s.indeterminate||!s.total;
      box.className="job show"+(ind?" indet":"");
      const pct=s.total?Math.min(100,Math.round(s.done/s.total*100)):0;
      $("jfill-"+k).style.width=pct+"%";
      $("jl-"+k).textContent="⏳ ["+nm+"] "+(s.phase||"작업 중")+(ind?"":"   "+s.done.toLocaleString()+" / "+s.total.toLocaleString());
      let r=ind?"잠시만 기다려 주세요":pct+"%";
      if(!ind&&s.done>0){const el=s.now-s.started,eta=Math.round(el*(s.total-s.done)/s.done);
        if(eta>=5)r+="  ·  남은 시간 약 "+(eta>=60?Math.round(eta/60)+"분":eta+"초")}
      if(s.fail)r+="  ·  실패 "+s.fail;
      $("jr-"+k).textContent=r;
    }else if(st.wasRun||s.seq!==st.seenSeq){  // 조회 사이에 끝난 짧은 작업도 완료 처리
      st.wasRun=false;st.seenSeq=s.seq;box.className="job show "+(s.error?"err":"done");
      $("jl-"+k).textContent="["+nm+"] "+(s.error?"⚠ 오류: "+s.error:"✔ "+(s.msg||"완료"));$("jr-"+k).textContent="";
      st.hideT=setTimeout(()=>box.className="job",9000);afterJob(s);
    }
  }
  if(typeof vwJob==="function")vwJob(all.viewer||null);
  ["json","dupe","viewer","iphone","menu"].forEach(k=>document.body.classList.toggle("busy-"+k,!!run[k]));
  document.body.classList.toggle("busy-any",!!(run.json||run.dupe||run.viewer||run.iphone||run.menu));
}
function afterJob(s){
  if(String(s.kind).startsWith("viewer-")){vwAfterJob(s);return}
  if(String(s.kind).startsWith("ip-")){loadIp(false);loadLog();loadTrash();return}
  loadTrash();
  if(s.kind==="plan")loadPlan(false);
  else if(s.kind==="apply")loadPlan(true);
  else if(s.kind==="dupes-scan")loadGroups(false);
  else if(s.kind==="dupes-apply"||s.kind==="dupes-more")loadGroups(true);
  else if(s.kind==="move-plan"||s.kind==="move")loadMove(false);
  else if(s.kind==="date-plan"||s.kind==="date"||s.kind==="date-gap9"||s.kind==="date-gap9-auto"||s.kind==="date-fy"||s.kind==="date-fy-move"||s.kind==="date-mkjson")loadDate(false);
  else if(String(s.kind).startsWith("trash-")){loadLog();loadTrash();if($("trev").style.display==="block")trAfter(s)}
  else if(s.kind==="rebuild"){loadLog();loadTrash();toast(s.msg||"기록을 복구했습니다.")}
  else if(s.kind==="restore"||s.kind==="purge"){loadLog();toast("완료되었습니다. 사진·json 정리 탭에서 '다시 스캔'을 누르면 목록이 갱신됩니다.")}
  if(s.kind==="apply"||s.kind==="dupes-apply"||s.kind==="move"||s.kind==="date"||s.kind==="date-mkjson")loadLog();
  if(s.kind==="move")toast("이동했습니다. 사진·json 정리·중복관리 목록은 '다시 스캔/검사'를 해야 최신이 됩니다.");
}
setInterval(pollJob,700);

