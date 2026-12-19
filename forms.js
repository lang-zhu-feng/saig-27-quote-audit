'use strict'
let qa=false,account='',legacy=false,errorsById={},fileErrors={},cellErrors=new Map()
const guest=()=>who==='guest'
const tableKey=x=>x.source==='meta'?'quote':x.source
const sourceName=k=>pending[k]?.filename||doc?.sources?.[k]?.filename||'手工录入'
function clearIssue(el){
 if(!el)return
 if(el.id)delete errorsById[el.id]
 el.removeAttribute('aria-invalid')
 const id=el.getAttribute('aria-describedby')
 if(id?.startsWith('error-')){document.getElementById(id)?.remove();el.removeAttribute('aria-describedby')}
}
let serial=0
function hint(el,message){
 if(!el)return
 clearIssue(el)
 const msg=document.createElement('small')
 msg.className='fieldError';msg.id='error-'+(++serial);msg.textContent=message
 el.setAttribute('aria-invalid','true');el.setAttribute('aria-describedby',msg.id)
 const anchor=el.type==='file'?el.closest('.choose'):el
 anchor.after(msg)
 el.addEventListener('input',()=>clearIssue(el),{once:true})
}
function firstError(){
 const el=$('main [aria-invalid=true]')
 if(el){el.focus({preventScroll:true});el.scrollIntoView({block:'center',inline:'center'})}
}
function displayIssues(fields){
 for(const [id,message] of Object.entries(fields))hint(document.getElementById(id),message)
 firstError()
}
function accountScreen(start,register=false,carry={}){
 const input=(id,label,type='text',value='')=>field(id,label,value,type,'autocomplete="'+(id==='username'?'username':register?'new-password':'current-password')+'"')
 const requested=area==='audit'?'auditor':'reviewer'
 const job=carry.job||requested
 $('#main').innerHTML='<section class="access box"><div class="accessInfo"><small>蜂鸟核价台　/　本机工作区</small><h1>物料清单与报价核算</h1><p>导入点位计划、单价表和报价，逐行核查数量、税额与大写金额。</p><p>仅保存在本机。无需填写姓名或联系方式。</p>'+B('quick','免登录试算')+'</div><div class="account"><h2>'+(register?'创建本机账号':'登录本机账号')+'</h2><form id="auth" novalidate>'+
 input('username','账号','text',carry.username||'')+
 (register?'<small>3–24 位汉字、字母、数字、下划线或短横线</small><label>工作岗位<select id="job"><option value="reviewer" '+(job==='reviewer'?'selected':'')+'>核价员 · 录入与修订</option><option value="auditor" '+(job==='auditor'?'selected':'')+'>复核人 · 仅查看指派给我的项目</option></select></label>':'')+
 input('password',register?'密码（8–96 个字符）':'密码','password')+(register?input('repeat','再次输入密码','password'):'')+
 '<div class="row"><button type="submit" id="enterAccount">'+(register?'注册并进入':'登录')+'</button><button id="toggle" type="button" class="ghost">'+(register?'已有账号，去登录':'首次使用，注册账号')+'</button></div><p id="authStatus" class="danger" role="alert"></p></form>'+
 (!register&&legacy?'<details id="legacy"><summary>使用原工作凭据</summary>'+input('code','原本机凭据','password')+B('signin','凭据登录')+'</details>':'')+'</div></section>'
 click('#toggle',()=>accountScreen(start,!register,{username:take('username'),job:$('#job')?.value}))
 click('#quick',async()=>{sessionStorage.setItem(sKey+'quick','1');location.reload()})
 click('#signin',async()=>{try{await enter(take('code'));location.reload()}catch(e){hint($('#code'),e.message);firstError()}})
 $('#auth').onsubmit=async ev=>{
    ev.preventDefault()
    const btn=$('#enterAccount')
    if(btn.disabled)return
    btn.disabled=true
    const values={username:take('username'),job:$('#job')?.value,password:$('#password').value,repeat:$('#repeat')?.value}
    all('[aria-invalid=true]').forEach(clearIssue)
    $('#authStatus').textContent=''
    try{
       const r=await api(register?'register':'login',values)
       sessionStorage.setItem(sKey,r.token);sessionStorage.removeItem(sKey+'quick')
       location.reload()
    }catch(e){
       if(Object.keys(e.fields||{}).length)displayIssues(e.fields)
       else if(e.status===403){hint($('#password'),e.message);firstError()}
       else $('#authStatus').textContent=e.message
    }finally{btn.disabled=false}
 }
}
function newSheet(){
 originals=null;manualNote='';deleted=null;pending={};editing=false;current={};active='plan'
 fileErrors={};errorsById={};cellErrors.clear()
 doc={name:'',agreed:'',plan:[],prices:[],quote:[],meta:Object.fromEntries(Object.keys(meta).map(k=>[k,'']))}
}
function mapProblems(k){
 const item=pending[k]
 if(!item)return {}
 const out={},indices=Object.values(item.mapping)
 for(const [f,v] of Object.entries(item.mapping)){
    if(v<0&&f!=='place')out[f]='请选择对应的原列'
    if(v>=0&&indices.filter(n=>n===v).length>1)out[f]='该原列已重复使用，请改选'
 }
 return out
}
function annotateMap(k){
 const issues=mapProblems(k)
 for(const el of all('[data-map]')){
   clearIssue(el)
   if(issues[el.dataset.map])hint(el,issues[el.dataset.map])
 }
}
function validateForm(){
 const issues={}
 if(!doc.name.trim()||[...doc.name.trim()].length>72)issues.name='请填写 1–72 字项目名称'
 if(!/^[0-9]{1,3}(?:\.[0-9]{1,4})?$/.test(doc.agreed.trim())||Number(doc.agreed)>100)issues.agreed='税率填 0–100，最多 4 位小数，不填 %'
 if([...manualNote.trim()].length>140)issues.manualNote='修订说明最多 140 字'
 let first
 for(const k of Object.keys(labels)){
    if(fileErrors[k])issues['file-'+k]=fileErrors[k]
    else if(!pending[k]&&!doc[k].length)issues['file-'+k]=labels[k]+'为空，请选择 CSV 或在下方新增明细'
    const bad=Object.keys(mapProblems(k))
    if(bad.length){
       first??=k
       if(k!==first)issues['file-'+k]=labels[k]+' · 请核对 '+bad.map(f=>heads[k][f]||meta[f]).join('、')
    }
 }
 if(first)active=first
 errorsById=issues
 if(first||Object.keys(issues).length){
    dataView();firstError();say('请逐项修正标出的字段，输入已保留。',true);return false
 }
 return true
}
function markSheet(k){
 if(pending[k])annotateMap(k)
 const saved={...errorsById}
 for(const f of Object.keys(fileErrors))saved['file-'+f]=fileErrors[f]
 for(const [id,message] of Object.entries(saved))hint(document.getElementById(id),message)
 errorsById=saved
 for(const el of all('.cell,[id^=meta-]')){
   const key=el.dataset.f?k+'-'+doc[k][+el.dataset.i]._row+'-'+el.dataset.f:el.id
   const m=cellErrors.get(key)
   if(m){hint(el,m);el.addEventListener('input',()=>cellErrors.delete(key),{once:true})}
 }
}
function indexErrors(){
 cellErrors.clear()
 for(const x of current.result.findings){
   if(!x.field||x.kind==='联动'&&!x.action||['漏料','整点缺失','缺价'].includes(x.code))continue
   const key=x.source==='meta'?'meta-'+x.field:x.source+'-'+x.row+'-'+x.field
   if(!cellErrors.has(key))cellErrors.set(key,x.code+' · '+x.expected+'。'+(x.hint||x.basis))
 }
}
function issueOrigin(x){
 const k=tableKey(x),row=x.row??x.trace?.[k]?.[0],name=labels[k]
 if(!name)return E(x.where)
 return E(sourceName(k))+' · '+name+(row?' 第 '+row+' 行':'')
}
function pointDirectory(r){
 const plan=doc.plan
 if(!plan.length)return ''
 const items=plan.map((p,i)=>{
   const matched=r.lines.find(x=>x.source===p._row)
   const problems=r.findings.filter(x=>x.trace?.plan?.includes(p._row)&&x.kind!=='联动')
   const quoteRows=matched?.quoteRows||[]
   const tag=problems.length?problems.map(x=>x.code).join('、'):quoteRows.length?'核对一致':'待核'
   return '<article class="station" data-point="'+i+'"><div><b>'+E(p.point)+'　'+E(p.place||'未填安装位置')+'</b><small>'+E(p.sku)+' · '+E(p.material)+'　'+E(sourceName('plan'))+' 第 '+p._row+' 行　报价 '+(quoteRows.length?quoteRows.join('、')+' 行':'未匹配')+'</small></div><div class="row"><span class="'+(problems.length?'flag':'pill')+'">'+E(tag)+'</span><button class="tiny ghost" data-station="'+i+'">查看计划行</button></div></article>'
 }).join('')
 return '<details class="box directory"><summary>按点位找物料　·　'+r.points+' 个点位</summary><label>点位号、安装位置或物料<input id="findPoint" type="search" placeholder="输入楼层、区域、点位号或物料码"></label><p id="found"></p>'+items+'</details>'
}
function bindDirectory(){
 if(!$('#findPoint'))return
 $('#findPoint').oninput=e=>{
    const query=e.target.value.trim().toLowerCase()
    let n=0
    for(const row of all('.station')){
       row.hidden=!row.textContent.toLowerCase().includes(query)
       if(!row.hidden)n++
    }
    $('#found').textContent=n?'匹配 '+n+' 行':'未找到相符点位，请换用区域或物料码'
 }
 for(const b of all('[data-station]'))click('[data-station="'+b.dataset.station+'"]',()=>{
    const p=doc.plan[+b.dataset.station]
    const line=current.result.lines.find(x=>x.source===p._row)
    return traceView({code:p.point+' · '+(p.place||p.material),basis:'点位计划第 '+p._row+' 行',trace:{plan:[p._row],prices:line?.priceRow?[line.priceRow]:[],quote:line?.quoteRows||[]}})
 })
}

function confirmEdit(x){
 const panel=$('#proof')
 panel.classList.add('confirmEdit')
 panel.innerHTML='<h2>'+E(x.action)+'</h2><p>'+issueOrigin(x)+' · '+E(x.code)+'</p><div class="light spaced">'+E(x.raw)+'　→　<b>'+E(x.expected)+'</b></div><p>整单将重新核算并另存新版，原版可回查。</p><div class="row">'+B('cancelEdit','取消')+B('applyEdit','确认并复算','')+'</div>'
 return new Promise(resolve=>{
    panel.onclose=()=>{panel.classList.remove('confirmEdit');panel.onclose=null;resolve(panel.returnValue==='apply')}
    panel.returnValue='';panel.showModal()
    $('#cancelEdit').onclick=()=>panel.close('cancel')
    $('#applyEdit').onclick=()=>panel.close('apply')
 })
}
