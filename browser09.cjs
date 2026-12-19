'use strict'
const path=require('node:path'),fs=require('node:fs'),cp=require('node:child_process'),os=require('node:os'),assert=require('node:assert/strict'),net=require('node:net')
const {chromium}=require('playwright')
const python=process.env.PYTHON_EXE||'python'
const port=Number(process.env.TEST_PORT||28127),base='http://127.0.0.1:'+port+'/'
const tag='09-'+new Date().toISOString().replace(/\D/g,'').slice(0,17)
const sandbox=fs.mkdtempSync(path.join(__dirname,'.tmp-27-')),out=path.join(__dirname,'验证',tag),shots=path.join(__dirname,'截图',tag)
const env={...process.env,PORT:String(port),SAIG_DATA:sandbox,SAIG_NO_OPEN:'1',PYTHONUTF8:'1',PYTHONDONTWRITEBYTECODE:'1',TMP:sandbox,TEMP:sandbox}
delete env.SAIG_START_CHECK;delete env.SAIG_QA
fs.mkdirSync(out,{recursive:true});fs.mkdirSync(shots,{recursive:true})
let server,browser
const release=path.join(sandbox,'release')
fs.mkdirSync(release)
for(const f of 'accounts.py base.py server.py launch.py samples.py money.py engine.py handoff.py index.html style.css forms.js workflow.js app.js core.js 启动.cmd 复核入口.cmd'.split(' '))fs.copyFileSync(path.join(__dirname,f),path.join(release,f))
const pass=require('node:crypto').randomBytes(16).toString('hex')
const demoFiles={plan:'展陈点位计划',prices:'物料单价表',quote:'展陈报价单'}
async function open(width=1280,theme='light',audit=false){
 const c=await browser.newContext({viewport:{width,height:width===1280?720:860},colorScheme:theme,acceptDownloads:true})
 const p=await c.newPage()
 p.setDefaultTimeout(10000);p.on('pageerror',e=>{console.error(e.message);errors.push(e.message)})
 p.on('dialog',d=>d.accept())
 await p.goto(base+(audit?'?view=audit':''));await p.waitForSelector('#toggle')
 return p
}
async function register(p,username,audit=false,bad=false){
 await p.click('#toggle')
 if(bad){
    await p.fill('#username','a');await p.fill('#password','ab');await p.click('#enterAccount')
    await p.waitForSelector('.fieldError')
    assert.equal(await p.locator('.fieldError').count(),3)
    assert.equal(await p.evaluate(()=>document.activeElement.id),'username')
 }
 await p.fill('#username',username);await p.fill('#password',pass);await p.fill('#repeat',pass)
 await p.selectOption('#job',audit?'auditor':'reviewer')
 await p.click('#enterAccount');await p.waitForSelector(audit?'#sync':'#save')
}
async function relogin(p,name,wait='#save'){
 await p.click('#logout');await p.waitForSelector('#username')
 await p.fill('#username',name);await p.fill('#password',pass)
 await p.click('#enterAccount');await p.waitForSelector(wait)
}
async function ingest(p,k,f=demoFiles[k]){
 await p.setInputFiles('#file-'+k,path.join(__dirname,'样表',f+'.csv'))
 await p.waitForSelector('[data-unset="'+k+'"]')
}
async function begin(){
 await start()
 browser=await chromium.launch({channel:'msedge',headless:true,env,args:['--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows']})
}
const errors=[],log=[],sleep=ms=>new Promise(r=>setTimeout(r,ms))
const record=msg=>{log.push(msg);console.log(msg)}
async function start(){
 await new Promise((ok,bad)=>{const s=net.createServer();s.on('error',bad);s.listen(port,'127.0.0.1',()=>s.close(ok))})
 server=cp.spawn(python,['-B','-u','server.py'],{cwd:release,env,windowsHide:true,stdio:['ignore','inherit','inherit']})
 for(let i=0;i<100;i++){
    if(server.exitCode!==null)throw Error('服务提前结束')
    try{if((await (await fetch(base+'capabilities')).json()).workflow===3)return}catch{}
    await sleep(120)
 }
 throw Error('启动超时')
}
async function stop(){
 if(!server||server.exitCode!==null||server.signalCode!==null)return
 const terminated=new Promise(ok=>server.once('exit',ok));server.kill();await terminated
}
async function api(p,task,data={},want=200){
 const res=await p.evaluate(async({task,data})=>{
  const r=await fetch('/api/'+task,{method:'POST',headers:{'Content-Type':'application/json','X-Session':token()},body:JSON.stringify(data)})
  return {status:r.status,body:await r.json()}
 },{task,data})
 assert.equal(res.status,want,task+': '+res.status+' '+(res.body.error||''));return res.body
}
async function shot(p,title,full=true){
 await p.evaluate(()=>{$('#toast').hidden=true;scrollTo(0,0)})
 await p.waitForTimeout(120)
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),title+' 横向溢出')
 await p.screenshot({path:path.join(shots,title+'.png'),fullPage:full})
}
async function download(p,sel,name){
 const future=p.waitForEvent('download');await p.click(sel);await (await future).saveAs(path.join(out,name))
}
async function readMsg(p,rev,event){
 await p.waitForFunction(({rev,event})=>inbox.items.some(m=>m.rev===rev&&m.event===event&&!m.opened),{rev,event})
 await p.click('[data-tab=inbox]')
 await p.locator('.notice').filter({hasText:'V'+rev+'　'+event}).locator('button').click()
 await p.waitForFunction(({rev,event})=>view==='audit'&&current.rev===rev&&state()===event&&inbox.items.some(m=>m.rev===rev&&m.event===event&&m.opened),{rev,event})
}
async function finish(){
 if(browser)await browser.close()
 await stop()
 if(path.dirname(sandbox)===__dirname&&path.basename(sandbox).startsWith('.tmp-27-'))fs.rmSync(sandbox,{recursive:true,force:true,maxRetries:4})
}
module.exports={begin,finish,register,relogin,open,shot,ingest,download,readMsg,api,base,out,shots,env,log,errors,sandbox,sleep,record,start,stop,python,release,port,tag,getBrowser:()=>browser}
