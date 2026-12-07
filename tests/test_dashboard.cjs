// Optional Windows browser integration check. Run against a fresh local database.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const puppeteer = require("puppeteer-core");

async function main() {
  const [python, executablePath, evidencePath] = process.argv.slice(2);
  if (!python || !executablePath) throw new Error("Usage: node tests/test_dashboard.cjs PYTHON CHROMIUM [SCREENSHOT]");
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "systex-browser-"));
  const server = spawn(python, ["-m", "uvicorn", "systex.web:create_app", "--factory", "--host", "127.0.0.1",
    "--port", "0", "--no-access-log"], {windowsHide:true, env:{...process.env, SYSTEX_DATA_DIR:directory}});
  let browser;
  try {
    const origin = await new Promise((resolve,reject) => {
      const limit = setTimeout(()=>reject(new Error("API startup timed out")), 15000);
      server.once("error", reject);
      server.once("exit", code => {clearTimeout(limit);reject(new Error("API exited: "+code));});
      server.stderr.on("data", chunk => {
        const match = chunk.toString().match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/);
        if (match) {clearTimeout(limit);resolve(match[1]);}
      });
    });
    browser = await puppeteer.launch({executablePath,headless:true,args:["--disable-background-networking","--disable-sync"]});
    const page = await browser.newPage(), errors = [], external = [];
    page.setDefaultTimeout(20000);
    page.on("pageerror", e => errors.push(e.message));
    page.on("request", r => {if(new URL(r.url()).origin!==origin) external.push(r.url());});
    await page.setViewport({width:1380,height:980});
    await page.goto(origin, {waitUntil:"networkidle0"});
    async function nav(id) {
      await page.click('nav a[href="#'+id+'"]');
      await page.waitForNetworkIdle({idleTime:120});
    }
    async function waitText(selector, needle) {
      await page.waitForFunction((s,n)=>{
        const el=document.querySelector(s);
        return el && el.getClientRects().length && el.innerText.includes(n);
      },{},selector,needle);
    }
    async function submit(selector, endpoint, result, expectedText) {
      const [response] = await Promise.all([
        page.waitForResponse(r => new URL(r.url()).pathname===endpoint && r.request().method()==="POST"),
        page.click(selector)
      ]);
      assert.equal(response.status(),200,endpoint);
      const item=await response.json();
      await page.waitForFunction(id=>location.hash.endsWith("/"+id),{},item.id);
      await waitText(result,expectedText);
      return item;
    }
    await nav("import");
    await page.select("#example","linux-mismatch.json");
    await submit("#example-form button","/api/examples/linux-mismatch.json","#diagnosis-view","LNX-01");
    await page.click("#diagnosis-view tbody tr:has(.state.fail) button");
    await waitText("#diagnosis-view .evidence","/facts/");
    if(evidencePath) {
      fs.mkdirSync(path.dirname(evidencePath),{recursive:true});
      await page.evaluate(()=>window.scrollTo(0,0));
      await page.screenshot({path:evidencePath,fullPage:true});
    }
    await nav("import");
    await (await page.$("#file")).uploadFile(path.resolve("examples/linux-normal.json"));
    await submit("#upload-form button","/api/diagnose","#diagnosis-view","LNX-01");
    await nav("lab");
    const first=await submit("#lab-form button","/api/lab","#lab-view","계약 위반");
    await page.click("#lab-view tbody tr:first-child button");
    await waitText("#lab-view .evidence","original_input");
    await submit("#lab-view > button","/api/runs/"+first.id+"/replay","#reports-view","재현 일치");
    const links=await page.$$eval("#reports-view .exports a",items=>items.map(a=>a.href));
    assert.equal(links.length,4);
    for(const url of links) {
      const [status,length]=await page.evaluate(async u=>{
        const r=await fetch(u);return [r.status,(await r.arrayBuffer()).byteLength];
      },url);
      assert.equal(status,200);assert(length>20);
    }
    await nav("lab");
    await page.select("#version","v2");
    await submit("#lab-form button","/api/lab","#lab-view","계약 위반");
    await nav("compare");
    await page.select("#before",first.id);
    await page.waitForNetworkIdle({idleTime:120});
    await submit("#compare-form button","/api/compare","#compare-view","계약 위반 증감");
    const evaluationDir=path.resolve("evaluation/inputs");
    const evaluationIds=[];
    for(const filename of fs.readdirSync(evaluationDir).filter(n=>n.endsWith(".json")).sort()) {
      const input=fs.readFileSync(path.join(evaluationDir,filename),"utf8");
      const id=await page.evaluate(async body=>{
        const response=await fetch("/api/diagnose",{method:"POST",headers:{"Content-Type":"application/json"},body});
        if(!response.ok) throw new Error("평가 스냅샷 등록에 실패했습니다.");
        return (await response.json()).id;
      },input);
      evaluationIds.push(id);
    }
    assert.equal(evaluationIds.length,8);
    await nav("models");
    const source=await page.$eval("#model-source",el=>el.value);
    await submit("#model-form button","/api/runs/"+source+"/model/e2b","#model-view","추론 장치");
    assert.equal(await page.$eval("#protocol", e=>e.value),"representative");
    await page.click("#clear-sources");
    for(const id of evaluationIds.slice().reverse()) await page.click('#benchmark-source input[value="'+id+'"]');
    const experiment = await submit("#benchmark-form button[type=submit]","/api/benchmark","#model-view","동일 조건의 실행 결과");
    assert.deepEqual(experiment.config.source_ids,evaluationIds);
    assert.equal(experiment.config.protocol,"representative");
    await waitText("#model-view","자료당 대표 검사 1개");
    await nav("overview");
    await waitText("#overview-facts","최근 모델 비교");
    await nav("models");
    await page.select("#protocol","all_checks");
    assert.equal(await page.$eval("#protocol",e=>e.selectedOptions[0].textContent),"모든 검사 설명");
    await submit("#evaluate","/api/evaluate","#model-view","정탐");
    await nav("overview");
    await waitText("#recent","전후 비교");
    await page.setViewport({width:390,height:844});
    assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
    console.log(JSON.stringify({browser:await browser.version(),checked:["example","file","evidence","trial","replay",
      "html/md/json/csv","revisions","comparison","model","benchmark","evaluation","mobile-width"],errors,external}));
  } finally {
    if(browser) await browser.close();
    if(server.exitCode===null && server.signalCode===null) {
      const stopped=new Promise(resolve=>server.once("exit",resolve));
      server.kill();await stopped;
    }
    // directory was freshly allocated above; no user database is opened by this test.
    fs.rmSync(directory,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
