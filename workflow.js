'use strict'
const isAudit=()=>who==='auditor'
const state=()=>current.flow?.state||'未送审'
const latest=()=>historyList.find(x=>x.id===current.id)?.latest||current.rev
const past=()=>current.id&&latest()>current.rev
const editable=()=>!isAudit()&&!past()&&state()!=='待复核'
const primary=r=>r.findings.filter(x=>x.kind!=='联动').length
const names={reviewer:'核价员',auditor:'复核人'}
let inbox={items:[],unread:0},polling=false,originals,manualNote=''
const clockText=s=>E(s?.replace('T',' ').slice(0,19))
function stages(){
 if(!doc||['history','inbox'].includes(view))return ''
 const i=editing||!current.id||Object.keys(pending).length?0:current.result.findings.length?1:state()==='已通过'?3:2
 return '<ol class="progress">'+['录入三表','排查错漏','交接复核','通过归档'].map((s,j)=>'<li class="'+(j===i?'now':j<i?'done':'')+'"><span>'+(j<i?'✓':j+1)+'</span>'+s+'</li>').join('')+'</ol>'
}
function bindFlow(){
 click('#goLatest',async()=>{if(leave())await openVersion(current.id,latest())})
 click('#reload',async()=>{if(leave())await openVersion(current.id,current.rev)})
 click('#fixAgain',()=>{active='quote';render('data');$('#manualNote')?.focus()})
 click('#signed',()=>download('signed'))
 click('#submit',()=>move('submit'))
 click('#approve',()=>move('decide','已通过'))
 click('#return',()=>move('decide','已退回'))
 click('#toQueue',()=>nav('inbox'))
 click('#goDiff',()=>{render('diff');scrollTo(0,0)})
 click('#firstVersion',async()=>{await openVersion(current.id,1);render('diff')})
 click('#prevVersion',()=>openVersion(current.id,current.rev-1))
 all('[data-trace]').forEach(el=>click('[data-trace="'+el.dataset.trace+'"]',()=>traceView(current.result.findings[+el.dataset.trace])))
 all('[data-proof]').forEach(el=>click('[data-proof="'+el.dataset.proof+'"]',()=>{
   const line=current.result.lines[+el.dataset.proof]
   return traceView({code:line.point+' / '+line.sku,trace:{plan:[line.source],prices:line.priceRow?[line.priceRow]:[],quote:line.quoteRows||[]},basis:(line.unit==='㎡'?line.w+' × '+line.h+' '+line.dim+'，共 '+line.qty+' 件，合计 '+line.area+' ㎡':line.qty+' '+line.unit)+' × '+line.price+' 元/'+line.unit+' = '+line.net+' 元（按分四舍五入）'})
 }))
 const file=$('#verify')
 if(file)file.onchange=async()=>{
    const f=file.files[0];file.value=''
    if(!f||!leave())return
    try{
      if(f.size>6000000)throw Error('复核单大小异常')
      const raw=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('无法读取文件'));reader.readAsDataURL(f)})
      const out=await api('verify',{raw})
      await openVersion(out.id,out.rev)
      $('#main').insertAdjacentHTML('afterbegin','<div id="verified" class="light wrap">文件与本机已通过版逐字节一致 · SHA-256　'+E(out.hash)+'</div>')
    }catch(e){$('#verifyResult').textContent=e.message+'。可重新选取文件。'}
 }
}
async function move(action,decision){
 const note=take('flowNote')
 if(decision&&!note){displayIssues({flowNote:'请填写复核依据或退回原因'});throw Error('请填写复核依据或退回原因')}
 const ref=ident()
 let data
 try{data=await api(action,{...ref,decision,note,assignee:$('#assignee')?take('assignee'):undefined})}
 catch(e){if(e.fields)displayIssues(e.fields);throw e}
 if(ref.id===current.id&&ref.rev===current.rev){
   Object.assign(current,data)
   render();scrollTo(0,0)
 }
 await refreshList()
 say('V'+ref.rev+' '+(decision||'已送审')+'，已写入对方的本机消息。')
}
function flowBox(){
 const s=state(),r=current.result
 const verify='<label class="choose">校验复核单<input id="verify" type="file" accept=".csv" aria-label="校验复核单"></label><span class="danger" id="verifyResult"></span>'
 const note='<label class="grow">'+(isAudit()?'复核意见（必填）':'交接说明（选填）')+'<input id="flowNote" maxlength="140" placeholder="'+(isAudit()?'写明核对依据，或标明需修改的表和行':'例如已核实面积、价表与约定税率')+'"></label>'
 let title='',detail='',buttons=''
 if(past()){
    title='历史快照 · V'+current.rev
    detail='只读保留当时的输入、差异与复核结果。'
    buttons=B('goLatest','打开 V'+latest(),'')
 }else if(r.findings.length){
    title=!r.wanted?'请先补齐有效计划和价表':view==='diff'?(primary(r)?'逐项核对，再保存修订':'核对剩余联动提示'):'还有 '+primary(r)+' 项直接差异，'+(r.findings.length-primary(r))+' 项联动提示'
    detail=view==='diff'?'可查看三表原行。每次修订都会重新核算并保存新版。':'先核对原值与依据，处理完全部提示再送审。'
    buttons=view!=='diff'?B('goDiff','逐项排查 →',''):''
 }else if(s==='待复核'){
    title=isAudit()?'请核查三表与金额后签署意见':'已送审 · 等待复核人处理'
    detail=isAudit()?'核价员交接说明　'+E(current.events.find(x=>x.event==='待复核')?.note):'当前版本已锁定，复核结果将送达本机消息。'
    buttons=isAudit()?note+B('return','退回修订','ghost danger')+B('approve','复核通过',''):B('reload','刷新进度')
 }else if(s==='已退回'){
    title='复核退回 · V'+current.rev
    detail=E(current.flow.decision)
    buttons=isAudit()?B('toQueue','回到消息'):B('fixAgain','修订并另存 →','')
 }else if(s==='已通过'){
    title='复核通过 · V'+current.rev
    detail=clockText(current.flow.decided)+'　'+E(current.flow.decision)
 }else if(!isAudit()){
    title='三表一致 · 可以提交复核'
    detail=current.assignee?'核对本版后提交给已绑定复核人。':'请核对复核账号。首次提交后，该账号可查本项目当前版和历史版本。'
    buttons=(current.assignee?'':'<label>复核账号（首次指定）<input id="assignee" maxlength="24" placeholder="填写本机复核人账号"></label>')+note+B('submit','提交复核 →','')
 }
 if(!current.legacy&&current.owner)detail+='<br>核价员 '+E(current.owner)+(current.assignee?'　·　复核人 '+E(current.assignee):'')
 if(s==='已通过')buttons+=B('signed','下载已通过复核单','')+verify
 return '<section class="next"><div><h2>'+title+'</h2><p>'+detail+'</p></div><div class="bar">'+buttons+'</div></section>'
}
function trail(){
 const list=current.events||[],edits=current.changes||[]
 if(!list.length)return ''
 const records=list.map(x=>'<li><b>V'+x.rev+'　'+names[x.actor]+' · '+E(x.event)+'</b><span>'+E(x.note)+'</span><small>'+clockText(x.at)+'</small></li>').join('')
 return '<details class="box log" '+(isAudit()&&edits.length?'open':'')+'><summary>修订与交接记录　'+list.length+' 次'+(edits.length?'　·　本版变更 '+edits.length+' 处':'')+'</summary>'+
 (current.rev>1?'<div class="row spaced">'+B('firstVersion','回查 V1 原始差异','tiny ghost')+(current.rev>2?B('prevVersion','查看上一版','tiny ghost'):'')+'</div>':'')+
 (edits.length?table(['与 V'+(current.rev-1)+' 对比','原值','修订值'],edits.map(row=>row.map(E))):'')+'<ol>'+records+'</ol></details>'
}
async function traceView(item){
 const ref=ident()
 if(!originals){
    const data=await api('trace',ref)
    if(ref.id!==current.id||ref.rev!==current.rev)return
    originals=data
 }
 const t=item.trace||{}
 const panel=$('#proof')
 const lines=[]
 for(const k of Object.keys(labels)){
   const origin=originals[k],fields=heads[k]
   for(const n of t[k]||[]){
     const row=doc[k].find(x=>x._row===n),orig=k==='quote'&&doc.rebuilt?null:origin.rows.find(x=>x._row===n)
     const showMeta=item.source==='meta'&&k==='quote'
     const pairs=Object.entries(showMeta?meta:fields).map(([field,name])=>{
       const a=showMeta?origin.meta[field]:orig?.[field],b=showMeta?doc.meta[field]:row?.[field]
       return [(field===item.field?'<mark>':'')+E(origin.columns?.[field]||name)+(field===item.field?'</mark>':''),E(a??'—'),'<b class="'+(a!==b?'money':'')+'">'+E(b??'—')+'</b>']
     })
     lines.push('<div><h3>'+labels[k]+' · 第 '+n+' 行</h3><small>'+E(origin.name)+'　'+(orig||showMeta?'原件与 V'+current.rev:'本版新增或重建行，原件请回查旧版')+'</small>'+table(['原列','原始值','当前值'],pairs)+'</div>')
   }
 }
 panel.innerHTML='<div class="spread"><h2>'+E(item.code)+'</h2>'+B('dismiss','关闭')+'</div><p>'+E(item.basis)+(item.raw?'　·　'+E(item.raw)+' → '+E(item.expected):'')+'</p><div class="proofGrid">'+lines.join('')+'</div>'
 $('#dismiss').onclick=()=>panel.close()
 panel.showModal();panel.scrollTop=0
}
async function openVersion(id,rev){
 await refreshList();await retrieve(id,rev);render('audit');scrollTo(0,0)
}
function badge(){
 const btn=$('[data-tab=inbox]')
 if(btn){btn.textContent='消息'+(inbox.unread?' '+inbox.unread:'');btn.classList.toggle('new',!!inbox.unread)}
}
async function poll(){
 if(polling)return
 polling=true
 try{
   const data=await api('inbox'),updated=data.seq!==inbox.seq
   inbox=data;badge()
   if(updated){
      await refreshList()
      if(view==='inbox')render('inbox')
      else if(!editing&&!Object.keys(pending).length&&current.id&&['diff','audit'].includes(view)&&data.items.some(x=>x.project===current.id&&x.rev===current.rev&&x.id===data.seq)){
        const ref=ident(),fresh=await api('load',ref)
        if(!editing&&ref.id===current.id&&ref.rev===current.rev&&['diff','audit'].includes(view)){selectVersion(fresh);render()}
      }
      say('收到新消息，点击“消息”查看对应版本。')
   }
   $('#offline')?.remove()
 }catch(e){
   if(!$('#offline'))$('header').insertAdjacentHTML('afterend','<div id="offline" class="light">暂未连接本机服务，请检查启动窗口或重新登录。正在重试…</div>')
 }finally{polling=false}
}
function mailbox(){
 wrap('<section class="box stack"><div class="spread"><h2>本机消息 · '+inbox.unread+' 条未读</h2>'+B('sync','刷新消息')+'</div>'+
 (inbox.items.length?inbox.items.map(x=>'<article class="notice"><div><small>'+names[x.actor]+'　'+clockText(x.at)+' · 武汉</small><h3>'+(!x.opened?'● ':'')+E(x.name)+'　#'+x.project+' / V'+x.rev+'　'+E(x.event)+'</h3><p>'+E(x.note)+'</p></div><button data-msg="'+x.id+'" class="'+(x.opened?'ghost':'')+'">查看版本 →</button></article>').join(''):'<p>'+(isAudit()?'等待核价员提交。收到送审后，可在这里打开三表、比对修订并通过或退回。':'送审后，复核人的处理意见会显示在这里。')+'</p>')+'</section>')
 click('#sync',async()=>{await poll();render('inbox')})
 for(const x of inbox.items)click('[data-msg="'+x.id+'"]',async()=>{
   if(!leave())return
   await openVersion(x.project,x.rev)
   inbox=await api('opened',{message:x.id});badge()
 })
}
