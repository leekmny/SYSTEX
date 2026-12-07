"use strict";
const $ = (id) => document.getElementById(id);
const pages = {
  overview: ["연구 현황", "설정 진단과 교육용 시험의 실행 기록을 확인합니다."],
  import: ["자료 가져오기", "제공한 자료에서 설정값과 근거 위치를 읽습니다."],
  diagnosis: ["설정 진단", "규칙을 선택하면 판정에 쓰인 스냅샷 필드를 볼 수 있습니다."],
  lab: ["교육용 Fuzz Lab", "메모리 안의 가상 파서와 정책 모델을 시험합니다. 실제 OS 권한은 검사하지 않습니다."],
  compare: ["변경 전후 비교", "두 스냅샷 또는 두 시험 버전의 관측값을 대조합니다."],
  models: ["모델 비교", "규칙 판정, 모델 설명의 근거, 실행 비용을 각각 확인합니다."],
  reports: ["실행 보고서", "선택한 실행의 판정, 원본 근거와 재현 기록을 내보냅니다."]
};
const states = {completed:"완료", running:"실행 중", fail:"기준 불일치", pass:"일치", unknown:"판정 보류",
  not_applicable:"적용 제외", not_run:"미실행", error:"오류", cancelled:"중지됨", timeout:"시간 초과",
  interrupted:"중단됨", unverified:"근거 미확인", budget_exhausted:"예산 소진"};
const sources = {synthetic_fixture:"합성 자료",user_snapshot:"사용자 제공 자료",educational_model:"교육용 모델",mixed:"혼합 자료"};
const kinds = {diagnosis:"설정 진단",lab:"번들 시험",model:"모델 해석",benchmark:"모델 비교",compare:"전후 비교",evaluation:"규칙 평가",replay:"재현"};
const paths = {diagnosis:"diagnosis",lab:"lab",compare:"compare",model:"models",benchmark:"models",evaluation:"models",replay:"reports"};
const protocols = {representative:"자료당 대표 검사 1개", all_checks:"모든 검사 설명"};
let records = [], statusInfo = {}, samples = [], generation = 0, timer, lastRoute;
let firstSourceList = true;

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined && value !== null) node.textContent = String(value);
  if (className) node.className = className;
  return node;
}
function notice(message) {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}
const show = (value) => value === null || value === undefined ? "미측정" : String(value);
const size = (value) => value == null ? "미측정" : (value / 1048576).toFixed(1) + " MiB";
const second = (value) => value == null ? "미측정" : Number(value).toFixed(3) + "초";
const date = (value) => value ? new Date(value).toLocaleString("ko-KR", {hour12:false}) : "미상";
const badge = (value) => element("span", states[value] || show(value), "state " + (Object.hasOwn(states,value) ? value : ""));
const type = (r) => sources[r.source_kind] || r.source_kind || "미상";
const heading = (text) => element("h2",text);
const empty = (text) => element("p",text,"empty");
function link(text, url) {
  const a = element("a", text, "button");
  a.href = url;
  return a;
}
function action(text, fn) {
  const b = element("button", text);
  b.type = "button";
  b.addEventListener("click", () => busy(b, fn));
  return b;
}
function table(headers, rows) {
  const wrap = element("div", null, "table-wrap"), t = element("table"), head = t.createTHead().insertRow(), body = t.createTBody();
  for (const title of headers) { const th = element("th", title); th.scope = "col"; head.append(th); }
  for (const row of rows) {
    const tr = body.insertRow();
    for (const item of row) {
      const td = tr.insertCell();
      if (item instanceof Node) td.append(item);
      else td.textContent = show(item);
    }
  }
  wrap.append(t);
  return wrap;
}
function metrics(rows) {
  const div = element("div",null,"metrics");
  for (const [label,value] of rows) {
    const cell = element("div",null,"metric");
    cell.append(element("span",label),element("strong",show(value)));
    div.append(cell);
  }
  return div;
}
function facts(rows) {
  const dl=element("dl",null,"facts");
  for (const [k,v] of rows) dl.append(element("dt",k),element("dd",show(v)));
  return dl;
}
function raw(title, value) {
  const d = element("details");
  d.append(element("summary",title));
  d.addEventListener("toggle", () => {
    if (d.open && !d.querySelector("pre")) d.append(element("pre",JSON.stringify(value,null,2)));
  });
  return d;
}
function options(id, list, placeholder, preferred) {
  const s = $(id), prev = preferred || s.value;
  s.replaceChildren();
  for (const [value,title] of list) s.add(new Option(title,value));
  if (!list.length) s.add(new Option(placeholder,""));
  if (list.some(([value]) => value === prev)) s.value=prev;
}
function choice(r) {
  return [r.id, [date(r.created_at), r.label, type(r), r.id.slice(0,6)].join(" / ")];
}
function selectedSources() {
  return Array.from($("benchmark-source").querySelectorAll("input:checked"), input=>input.value);
}
function updateSourceControls() {
  const count=selectedSources().length;
  $("source-count").textContent=count+"개 선택 / 최대 32개";
  $("clear-sources").disabled=!count;
  $("start-benchmark").disabled=!count;
  for(const input of $("benchmark-source").querySelectorAll("input")) input.disabled=count>=32 && !input.checked;
}
function benchmarkSources(recentFirst) {
  const list=$("benchmark-source");
  const chron=recentFirst.slice().reverse().sort((a,b)=>a.created_at.localeCompare(b.created_at));
  const order=chron.map(r=>r.id).join(",");
  if(list.dataset.order===order) return;
  const selected=new Set(selectedSources());
  if(firstSourceList && recentFirst.length) {
    selected.add(recentFirst[0].id);
    firstSourceList=false;
  }
  const fragment=document.createDocumentFragment();
  if(!chron.length) fragment.append(empty("먼저 설정 자료를 진단하세요."));
  for(const record of chron) {
    const label=element("label");
    const input=element("input");
    input.type="checkbox";
    input.value=record.id;
    input.checked=selected.has(record.id);
    label.append(input,element("span",choice(record)[1]));
    fragment.append(label);
  }
  list.replaceChildren(fragment);
  list.dataset.order=order;
  updateSourceControls();
}
function route() {
  const [page,id] = location.hash.slice(1).split("/");
  return {page:Object.hasOwn(pages,page) ? page : "overview",id:id || ""};
}
function locationFor(record) {
  return "#" + (paths[record.kind] || "reports") + "/" + encodeURIComponent(record.id);
}
async function api(path, opts) {
  const response = await fetch("/api/" + path, {cache:"no-store", ...opts});
  let data;
  try { data = await response.json(); }
  catch { throw new Error("서버 응답을 읽을 수 없습니다. 실행 상태를 확인하세요."); }
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "요청 형식을 확인하세요 (" + response.status + ").");
  return data;
}
const post = (path, data) => api(path, {method:"POST", headers:{"Content-Type":"application/json"},body:data===undefined ? undefined : JSON.stringify(data)});
async function busy(button, fn) {
  button.disabled=true;
  try { notice(""); await fn(); }
  catch (e) { notice(e.message || "요청을 처리하지 못했습니다."); }
  finally { button.disabled=false; }
}
function form(id, fn) {
  $(id).addEventListener("submit", e => {e.preventDefault(); busy(e.submitter || $(id).querySelector("button"), fn);});
}
async function openRun(record) {
  const dest = locationFor(record);
  if (location.hash === dest) await refresh();
  else location.hash = dest;
}
function drawOverview(recentModel) {
  const info = statusInfo;
  const model=recentModel?.config?.model || info.selected_model;
  const stats=[["최근 조회 기록",records.length+"건"],["앱 메모리",size(info.app_rss_bytes)]];
  if(recentModel?.kind==="benchmark") {
    const arms=recentModel.payload?.arms || [];
    const stateLabel = name => {
      const arm=arms.find(a=>a.model===name);
      return arm ? (states[arm.status] || arm.status) : (recentModel.status==="running" ? "대기" : "기록 없음");
    };
    const devices=new Set(arms.flatMap(a=>(a.records||[]).map(row=>row.analysis?.inference_device).filter(Boolean)));
    stats.push(["최근 모델 비교","E2B "+stateLabel("e2b")+" / E4B "+stateLabel("e4b")],
      ["비교 추론 장치",devices.size ? [...devices].join(", ") : "확인된 장치 없음"]);
  } else {
    const device=recentModel?.payload?.inference_device || info.inference_device;
    stats.push(["최근 선택 모델",model ? "Gemma 4 "+model.toUpperCase() : "AI 없음"],
      ["최근 추론 장치",device || (recentModel?.status==="running"?"확인 중":"미실행")]);
  }
  $("overview-facts").replaceChildren(...metrics(stats).children);
  const list = records.slice(0,12);
  $("recent").replaceChildren(list.length ? table(["실행","출처","상태","시작 시각","결과"],list.map(r=>
    [r.label,type(r),badge(r.status),date(r.created_at),link("열기",locationFor(r))])) : empty("아직 실행 기록이 없습니다. 스냅샷이나 교육용 시험을 선택하세요."));
}
function exportLinks(r) {
  const group = element("div",null,"exports");
  for (const [fmt,title] of [["html","HTML"],["md","Markdown"],["json","JSON"],["csv","CSV"]]) {
    const a = link(title, "/api/runs/"+encodeURIComponent(r.id)+"/report/"+fmt);
    a.download = "systex-"+r.id+"."+fmt;
    group.append(a);
  }
  return group;
}
function runHeader(r) {
  const header=element("div",null,"result-head");
  header.append(heading(r.label),badge(r.status));
  return [header, element("p",[type(r),kinds[r.kind]||r.kind,date(r.created_at),r.runtime_os+" "+r.architecture].join(" / "),"scope")];
}
function chart(summary) {
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 100 1"); svg.setAttribute("preserveAspectRatio","none");
  svg.setAttribute("class","distribution");svg.setAttribute("role","img");
  svg.setAttribute("aria-label",Object.entries(summary).map(([k,v])=>states[k]+" "+v+"건").join(", "));
  let start=0; const total=Object.values(summary).reduce((v,a)=>v+a,0);
  for (const [key,n] of Object.entries(summary)) {
    if (!n || !Object.hasOwn(states,key)) continue;
    const width=100*n/total, rect=document.createElementNS(svg.namespaceURI,"rect");
    for(const [k,v] of Object.entries({x:start,y:0,width,height:1,class:"slice-"+key})) rect.setAttribute(k,v);
    start+=width;svg.append(rect);
  }
  return svg;
}
function checks(p,box) {
  const workspace=element("div",null,"check-workspace");
  const ev=element("aside",null,"evidence");
  ev.hidden=true; ev.tabIndex=-1; ev.setAttribute("aria-label","선택한 근거");
  const rows=(p.results||[]).map(row=>{
    const b = action("근거 "+row.evidence_ids.length+"개",()=>{
      for(const other of workspace.querySelectorAll("button[aria-pressed]")) other.setAttribute("aria-pressed","false");
      b.setAttribute("aria-pressed","true");
      ev.replaceChildren(element("h3",row.check_id+" / "+(row.title||row.label)),element("p",row.reason || "교육용 모델에서 기록한 입력과 관측값입니다."));
      if(row.condition) ev.append(facts([["판정 조건",row.condition],["기준",row.baseline_source],["가정",row.assumption],["적용 버전",row.applicable_versions.join(", ")]]));
      for(const id of row.evidence_ids) {
        const item = p.evidence[id];
        ev.append(element("h3",id+"  "+(item.pointer || "시험 사례 "+item.case)),element("pre",JSON.stringify(item,null,2)));
      }
      ev.hidden=false;workspace.classList.add("has-evidence");ev.focus();
    });
    b.setAttribute("aria-label",row.check_id+" "+(row.title||row.label)+" 근거 "+row.evidence_ids.length+"개");
    b.setAttribute("aria-pressed","false");
    return [row.check_id,row.title||row.label,badge(row.status),b];
  });
  workspace.append(table(["검사 ID","검사 항목","판정","원본 근거"],rows),ev);
  box.append(heading("검사별 판정"),workspace);
}
function replayButton(r) {
  return action("저장 입력 재현",async()=>openRun(await post("runs/"+r.id+"/replay")));
}
function benchmarkResult(box,r) {
  const p=r.payload || {}, arms=p.arms || [];
  const protocol=p.protocol || r.config.protocol || "all_checks";
  box.append(heading(r.status==="running" ? "비교 실험 진행" : "동일 조건의 실행 결과"),
    facts([["설명 범위",protocols[protocol] || protocol],["선택한 스냅샷",(r.config.source_ids || []).length+"개"]]));
  if(!arms.length) {
    box.append(empty(r.status==="running" ? "첫 작업 기록을 기다리고 있습니다." : "저장된 모델별 결과가 없습니다."));
    return;
  }
  box.append(table(["모델","상태","완료 작업 / 전체","규칙 진단","시험 수","유효 설명 / 시도","근거 일치 / 유효 설명","누적 시간"],
    arms.map(a=>[a.model==="none"?"AI 없음":a.model.toUpperCase(),badge(a.status),
      a.completed_tasks+" / "+show(p.tasks_per_arm),a.rules_completed,a.tests_executed,
      a.attempts ? a.valid_responses+" / "+a.attempts : "미측정",
      a.valid_responses ? a.exact_evidence+" / "+a.valid_responses : "미측정",second(a.elapsed_seconds)])));
  for(const a of arms) {
    const latest=a.records?.at(-1);
    if(a.reason) box.append(element("p",a.model.toUpperCase()+" / "+a.reason));
    if(a.status==="running" && latest?.analysis) {
      const rows=latest.analysis.annotations?.length || 0;
      const valid=latest.analysis.metrics?.valid_responses || 0;
      const planned=latest.analysis_check_ids?.length;
      box.append(element("p",a.model.toUpperCase()+" 현재 자료 / 시작한 검사 "+rows+"개 / 유효한 응답 "+valid+"개"+(planned ? " / 대상 검사 "+planned+"개" : "")));
    }
  }
}
function drawResult(box,r,page) {
  box.replaceChildren(...runHeader(r));
  const p=r.payload || {};
  if (r.status==="running") {
    box.append(element("p",p.executed!==undefined ? "완료된 시험 "+p.executed+"건 / 예산 "+r.config.cases+"건" : "작업을 실행하고 있습니다."));
    if(r.kind==="lab") {
      const stop=action(r.stop_requested ? "중지 요청됨" : "시험 중지",async()=>{await post("runs/"+r.id+"/stop");await refresh();});
      stop.disabled=!!r.stop_requested;box.append(stop);
    }
  } else if(page==="reports") {
    box.append(exportLinks(r), facts([["실행 ID",r.id],["종료 시각",date(r.finished_at)],["출력 SHA-256",r.output_sha256]]));
  }
  if(p.reason) box.append(element("p",p.reason));
  if(r.kind==="diagnosis" && p.snapshot) {
    const snap=p.snapshot;
    const ordered=Object.fromEntries(["pass","fail","unknown","not_applicable","not_run"].map(k=>[k,p.summary[k]]));
    box.append(facts([["스냅샷",snap.snapshot_id],["프로필",snap.os_family+" / "+show(snap.os_version)+" / "+snap.architecture],
      ["자료 생성 시각",date(snap.created_at)],["가져온 시각",date(snap.imported_at)]]), chart(ordered),
      metrics(Object.entries(ordered).map(([k,v])=>[states[k],v+"건"])));
    checks(p,box);
  }
  if(r.kind==="lab" && p.engine_version) {
    box.append(metrics([["실행 사례",p.executed],["유효 입력",p.valid],["정상 거부",p.expected_rejections],["계약 위반",p.violations],["위반 그룹",p.unique_findings]]),
      facts([["대상",p.target_id+" / "+p.target_version],["예산",p.budget.cases+"건, "+p.budget.seconds+"초"],["시드",p.seed],
        ["경과 시간",second(p.elapsed_seconds)],["작업자 최대 메모리",size(p.peak_rss_bytes)],["입력열 SHA-256",p.input_corpus_sha256]]));
    checks(p,box);
    for(const f of p.findings||[]) box.append(raw("위반 그룹 "+f.evidence_id+" / "+f.occurrences+"회 / 재현 "+f.reproduction.reproduced+"회",f));
  }
  if(r.kind==="replay") box.append(metrics([["재실행",p.attempted],["재현 일치",p.reproduced]]));
  if(r.kind==="compare" && typeof p.comparable==="boolean") {
    box.append(heading(p.comparable ? "비교 결과" : "비교 범위 밖"));
    if(p.before && p.after) box.append(table(["항목","이전","이후"],Object.keys(p.before).map(k=>[k,p.before[k],p.after[k]])));
    if(p.changes) box.append(metrics([["비교 가능",p.compared],["변경 항목",p.changes.length],["제외",p.excluded.length]]),
      table(["검사","이전","이후"],p.changes.map(row=>[row.title,badge(row.before_status),badge(row.after_status)])));
    if(p.violation_delta!=null) box.append(facts([["계약 위반 증감",p.violation_delta+"건"]]));
  }
  if(r.kind==="benchmark") benchmarkResult(box,r);
  if(r.kind==="model" && p.metrics) {
    box.append(metrics([["추론 장치",p.inference_device||"미실행"],["로드",second(p.metrics.load_seconds)],["추론",second(p.metrics.inference_seconds)],["모델 최대 메모리",size(p.metrics.model_peak_rss_bytes)]]));
    for(const item of p.annotations||[]) {
      if(item.answer) box.append(element("h3",item.answer.check_id),element("p",item.answer.explanation),
        facts([["인용한 근거",item.answer.evidence_ids.join(", ")],["근거 확인",item.review.citations_verified?"확인":"미확인"],["불확실성",item.answer.uncertainty]]));
    }
  }
  if(r.kind==="evaluation" && p.case_count) box.append(metrics([["평가 사례",p.case_count],["정탐",p.true_positive],["오탐",p.false_positive],["누락",p.false_negative],
    ["판정 보류",p.unknown],["근거 일치",p.evidence_matches+" / "+p.evidence_denominator]]));
  if(r.status!=="running"){
    const partial = r.kind==="lab" && ["cancelled","timeout","interrupted"].includes(r.status) && p.engine_version && p.findings?.length;
    if((r.status==="completed" && ["lab","diagnosis"].includes(r.kind)) || partial) box.append(replayButton(r));
    if(page!=="reports") box.append(link("보고서 열기","#reports/"+r.id));
    box.append(raw("전체 실행 기록",r));
  }
}

async function refresh() {
  clearTimeout(timer);
  const current=++generation, {page,id}=route();
  for(const el of document.querySelectorAll("[data-page]")) el.hidden=el.dataset.page!==page;
  for(const a of document.querySelectorAll("nav a")) {
    if(a.hash==="#"+page) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  $("page-title").textContent=pages[page][0]; $("page-intro").textContent=pages[page][1];
  document.title=pages[page][0]+" | SYSTEX";
  if(location.hash!==lastRoute) {
    lastRoute=location.hash;
    const box=$((page==="models"?"model":page)+"-view");
    if(box) box.replaceChildren(empty("실행 기록을 불러오는 중입니다."));
  }
  try {
    const [runtime,runs,fixtures]=await Promise.all([api("status"),api("runs"),samples.length ? samples : api("examples")]);
    if(current!==generation) return;
    statusInfo=runtime;records=runs;samples=fixtures;
    $("runtime").textContent=runtime.runtime_os+" / "+runtime.architecture;
    const full=runs.filter(r=>r.status==="completed");
    const eligible=full.filter(r=>r.kind==="lab"||r.kind==="diagnosis");
    const diagnosed=eligible.filter(r=>r.kind==="diagnosis");
    const verifiedKinds=["benchmark","model","evaluation"];
    const lists={diagnosis:runs.filter(r=>r.kind==="diagnosis"),lab:runs.filter(r=>r.kind==="lab"),
      compare:runs.filter(r=>r.kind==="compare"), models:runs.filter(r=>verifiedKinds.includes(r.kind)),reports:runs};
    options("example",fixtures.map(s=>[s,s]),"등록된 예제가 없습니다.");
    options("before",eligible.map(choice),"먼저 두 실행을 완료하세요.");
    const afterList=eligible.filter(r=>r.kind===eligible.find(a=>a.id===$("before").value)?.kind && r.id!==$("before").value);
    options("after",afterList.map(choice),"같은 종류의 두 번째 기록이 필요합니다.");
    options("model-source",eligible.map(choice),"먼저 진단이나 시험을 실행하세요.");
    if(page==="models") {
      // General history is paged. Include older diagnoses when assembling a comparison.
      const available=diagnosed.slice();
      let offset=runs.length, lastCount=runs.length, pageSize=200;
      const seen=new Set(runs.map(r=>r.id));
      while(lastCount===pageSize) {
        const older=await api("runs?offset="+offset+"&limit="+pageSize);
        if(current!==generation) return;
        for(const r of older) {
          if(!seen.has(r.id) && r.status==="completed" && r.kind==="diagnosis") available.push(r);
          seen.add(r.id);
        }
        offset+=older.length;
        lastCount=older.length;
      }
      benchmarkSources(available);
    }
    options("diagnosis-picker",lists.diagnosis.map(choice),"진단 기록 없음",page==="diagnosis"&&id || lists.diagnosis[0]?.id);
    options("lab-picker",lists.lab.map(choice),"시험 기록 없음",page==="lab"&&id || lists.lab[0]?.id);
    options("model-picker",lists.models.map(choice),"모델 실행 기록 없음",page==="models"&&id || lists.models[0]?.id);
    options("report-picker",runs.map(choice),"실행 기록 없음",page==="reports"&&id || runs[0]?.id);
    $("model-form").querySelector("button").disabled=!eligible.length;
    $("compare-form").querySelector("button").disabled=!afterList.length;
    if(page==="overview") {
      const latest=runs.find(r=>r.kind==="model" || r.kind==="benchmark");
      const recentModel=latest ? await api("runs/"+encodeURIComponent(latest.id)) : null;
      if(current!==generation) return;
      drawOverview(recentModel);
    }
    if(lists[page]) {
      const box=$((page==="models"?"model":page)+"-view");
      const selected=id || lists[page][0]?.id;
      if(!selected) box.replaceChildren(empty("이 화면에 표시할 실행 기록이 없습니다."));
      else {
        const run=await api("runs/"+encodeURIComponent(selected));
        if(current!==generation) return;
        const expected=paths[run.kind];
        if(page!=="reports" && page!==expected) {location.hash=locationFor(run);return;}
        drawResult(box,run,page);
        if(run.status==="running") timer=setTimeout(refresh,run.kind==="benchmark" ? 3000 : 650);
      }
    }
    if(page==="overview" && runs.some(r=>r.status==="running")) timer=setTimeout(refresh,1500);
  } catch(e) {
    if(current===generation) notice(e.message || "실행 기록을 가져올 수 없습니다.");
  }
}

form("upload-form",async()=>{
  const f=$("file").files[0];
  if(!f || f.size===0 || f.size>65536) throw new Error("1~65,536바이트의 JSON 파일을 선택하세요.");
  await openRun(await api("diagnose",{method:"POST",headers:{"Content-Type":"application/json"},body:await f.arrayBuffer()}));
});
form("example-form",async()=>openRun(await post("examples/"+encodeURIComponent($("example").value))));
form("lab-form",async()=>openRun(await post("lab",{target:$("target").value,version:$("version").value,
  seed:Number($("seed").value),cases:Number($("cases").value),seconds:Number($("seconds").value)})));
form("compare-form",async()=>openRun(await post("compare",{before:$("before").value,after:$("after").value})));
form("model-form",async()=>openRun(await post("runs/"+$("model-source").value+"/model/"+$("model").value)));
form("benchmark-form",async()=>{
  const ids=selectedSources();
  if(!ids.length || ids.length>32) throw new Error("진단 자료를 1~32개 선택하세요.");
  await openRun(await post("benchmark",{ids,mode:$("mode").value,protocol:$("protocol").value,
    seconds:Number($("benchmark-seconds").value)}));
});
$("benchmark-source").addEventListener("change",updateSourceControls);
$("clear-sources").addEventListener("click",()=>{
  for(const input of $("benchmark-source").querySelectorAll("input:checked")) input.checked=false;
  updateSourceControls();
});
$("evaluate").addEventListener("click",()=>busy($("evaluate"),async()=>openRun(await post("evaluate"))));
for(const [id,page] of [["diagnosis-picker","diagnosis"],["lab-picker","lab"],["model-picker","models"],["report-picker","reports"]])
  $(id).addEventListener("change",()=>{if($(id).value) location.hash="#"+page+"/"+$(id).value;});
$("before").addEventListener("change",refresh);
$("refresh").addEventListener("click",()=>{notice("");refresh();});
window.addEventListener("hashchange",()=>{notice("");refresh();});
refresh();
