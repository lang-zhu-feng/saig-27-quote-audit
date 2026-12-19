'use strict'
const labels={plan:'点位计划',prices:'单价表',quote:'待核报价'}
const roles={plan:'设计师',prices:'采购',quote:'送审方'}
const B=(id,label,kind='ghost')=>'<button class="'+kind+'" id="'+id+'">'+E(label)+'</button>'
const price=v=>v!=null?'¥ '+E(v):'待核'
let deleted=null,doc,heads,meta,active='quote',current={},pending={},historyList=[],view='data',editing=false
const fileLabels=()=>Object.keys(labels).map(k=>'<button data-kind="'+k+'" class="'+(active===k?'':'ghost')+'">'+labels[k]+' · '+(pending[k]?.count??doc[k].length)+'</button>').join('')
function selectVersion(r){
 originals=null;manualNote='';deleted=null;doc=structuredClone(r.doc);current=r;pending={};editing=false;errorsById={};fileErrors={};indexErrors()
}
async function fresh(large,challenge=false){
 let a=await api('sample',{large,challenge})
 originals=null;manualNote='';deleted=null;heads=a.heads;meta=a.meta;doc=a.doc;current={};pending={};editing=false;active='quote'
}
async function retrieve(id,rev){selectVersion(await api('load',{id,rev}))}
async function refreshList(){historyList=(await api('list')).items}
const ident=()=>({id:current.id,rev:current.rev})
function title(){
 if(view==='inbox'||view==='history')return '<div class="heading"><small>仅本机 · '+names[who]+'</small><h1>'+(view==='inbox'?'复核消息':'项目与版本')+'</h1></div>'
 const extra=qa?B('small','双点示例')+B('large','五点示例')+B('challenge','试查 5 处错漏'):''
 const caption=current.id?'项目 #'+current.id+'　/　V'+current.rev+'　·　'+state():guest()?'免登录试算 · 不保存记录':'本机工作区　/　按未税单价核算'
 return '<div class="spread heading"><div><div class="eyebrow">'+caption+(editing?'　·　有未保存输入':'')+'</div><h1>'+E(doc.name||'新建物料报价')+'</h1></div>'+(!isAudit()?'<div class="row">'+(current.id||qa?B('blank','＋ 新建项目',''):'')+extra+'</div>':'')+'</div>'
}
function wrap(body){
 $('#main').oninput=null;$('#main').innerHTML=title()+stages()+body
 bindFlow();bindDirectory()
 click('#blank',()=>{if(!leave())return;newSheet();render('data');$('#name').focus()})
 click('#challenge',async()=>{if(!leave())return;await fresh(true,true);render('data');$('#save').focus();say('已载入虚构错单。点保存原件并核算，开始查错。')})
 for(const k of ['small','large'])click('#'+k,async()=>{if(!leave())return;await fresh(k==='large');render('data')})
}
function leave(){return !(editing||Object.keys(pending).length)||confirm('放弃尚未保存的编辑和文件选择？已存版本将保留。')}
function nav(v){
 if(['history','inbox','data'].includes(v))return render(v)
 if(!current.result||editing||Object.keys(pending).length){say('请先保存原件并核算。',true);return render('data')}
 render(v)
}
function render(v=view){
 view=v
 tabs(guest()?{data:'资料录入'}:{...(!isAudit()&&editable()?{data:'资料录入'}:{}),...(current.id||qa?{audit:'核算明细',diff:'差异处理'}:{}),history:'版本记录',inbox:'消息'},v,nav)
 badge()
 if(v==='inbox')mailbox()
 if(v==='data')dataView()
 if(v==='audit')summary()
 if(v==='diff')difference()
 if(v==='history')historyView()
}
function form(id,label,v){return field(id,label,v,'text','autocomplete="off"')}
function watch(id,fn){$('#'+id).oninput=e=>{fn(e.target.value);editing=true}}
function showMoney(){
 const n=doc.meta
 return '<div class="meta">'+Object.keys(meta).map(k=>form('meta-'+k,meta[k],n[k])).join('')+'</div>'
}
function downloads(){
 return '<div class="row">'+B('empty','空白模板','tiny ghost')+''+(current.id?B('csv','导出已存版','tiny ghost'):'')+'</div>'
}
function fileStatus(k){
 if(!pending[k])return doc[k].length+' 行'
 return pending[k].count+' 行 · '+(Object.keys(mapProblems(k)).length?'待映射':'已映射')
}
function dataView(){
 const k=active,fields=Object.keys(heads[k]),selected=pending[k]
 const cols=fields.map(f=>heads[k][f])
 const editor=table(['原行',...cols,'操作'],doc[k].map((r,i)=>[
   '<small>'+E(r._row)+'</small>',
   ...fields.map(f=>'<input class="cell c-'+f+'" aria-label="'+E(heads[k][f])+' 第'+E(r._row)+'行" data-f="'+f+'" data-i="'+i+'" value="'+E(r[f])+'" maxlength="160">'),
   '<button class="tiny ghost danger" data-del="'+i+'">删除</button>'
 ]))
 wrap('<div class="stack"><section class="box"><div class="bar">'+form('name','项目名称',doc.name)+form('agreed','约定税率（%）',doc.agreed)+'<div class="row">'+B('check','预览复算')+(guest()?'':B('save',current.id?'另存新版并核算':'保存原件并核算',''))+'</div></div>'+(current.id?'<div class="note">'+form('manualNote','修订说明（随版本保存）',manualNote)+'</div>':'')+'<p class="fine">只在本机处理　·　单价为元 / 计价单位，6 表示 6%。行金额四舍五入到分，未税合计乘约定税率后再舍入到分。</p></section>'+
 '<section class="box"><div class="spread"><h2>导入与列映射</h2><small>CSV · UTF-8 或 GB18030 · 每表最多 500 行</small></div><div class="tri spaced">'+Object.keys(labels).map((f,i)=>{
   const item=pending[f]||doc.sources?.[f]
   return '<div class="upload"><div class="spread"><h3><span>0'+(i+1)+'</span>'+labels[f]+'</h3><small>'+roles[f]+'</small></div><p class="fine wrap">'+E(item?.filename||(doc[f].length?'表内数据':'尚未选择文件'))+'　<span class="mapCount" id="count-'+f+'">'+fileStatus(f)+'</span></p><div class="row"><label class="choose">选择文件<input aria-label="选择'+labels[f]+'" id="file-'+f+'" type="file" accept=".csv"></label>'+ (fileErrors[f]?'<button class="tiny ghost" data-clear="'+f+'">撤销失败选择</button>':'')+(pending[f]?'<button class="tiny ghost" data-unset="'+f+'">撤销选择</button>':'')+'</div></div>'
 }).join('')+'</div></section>'+
 '<section class="box stack"><div class="spread"><div class="row">'+fileLabels()+'</div>'+downloads()+'</div>'+
 (selected?mappingView(k,selected):((k==='quote'?showMoney():'')+editor+'<div class="spread">'+'<div class="row">'+B('add','＋ 新增一行')+(deleted&&deleted.kind===k?B('undo','撤销删行'):'')+'</div><small>安装位置选填，可写场馆、楼层与区域。宽高支持 mm、cm、m。按件计价可同时留空宽高。分批报价使用不同明细号。</small></div>'))+
 (doc.sources?.[k]?'<details><summary>导入凭证</summary><p class="wrap">SHA-256　'+E(doc.sources[k].hash)+'</p>'+B('original','下载原始凭证（JSON）')+'</details>':'')+
 '</section><div id="pre"></div></div>')
 if($('#manualNote'))watch('manualNote',v=>manualNote=v)
 watch('name',v=>doc.name=v);watch('agreed',v=>doc.agreed=v)
 if(k==='quote'&&!selected)for(const f in meta)watch('meta-'+f,v=>doc.meta[f]=v)
 all('[data-kind]').forEach(b=>b.onclick=()=>{active=b.dataset.kind;dataView();$('[data-kind="'+active+'"]').focus({preventScroll:true})})
 all('[data-del]').forEach(b=>b.onclick=()=>{const i=+b.dataset.del;doc.rowMax??={};doc.rowMax[k]=Math.max(doc.rowMax[k]||1,...doc[k].map(r=>r._row));deleted={kind:k,i,row:doc[k].splice(i,1)[0]};editing=true;dataView();$('#undo').focus();say('已移除一行，保存前可撤销。')})
 click('#undo',()=>{doc[k].splice(deleted.i,0,deleted.row);deleted=null;editing=true;dataView();say('已恢复原行。')})
 all('[data-clear]').forEach(b=>b.onclick=()=>{const f=b.dataset.clear;delete fileErrors[f];delete errorsById['file-'+f];dataView()})
 all('[data-unset]').forEach(b=>b.onclick=()=>{delete pending[b.dataset.unset];delete fileErrors[b.dataset.unset];delete errorsById['file-'+b.dataset.unset];dataView()})
 all('.cell').forEach(x=>x.oninput=()=>{doc[k][+x.dataset.i][x.dataset.f]=x.value;editing=true})
 all('[data-map]').forEach(x=>x.onchange=()=>{selected.mapping[x.dataset.map]=+x.value;editing=true;$('#count-'+k).textContent=fileStatus(k);annotateMap(k)})
 click('#add',()=>{if(doc[k].length>=500)throw Error('每表最多 500 行');delete errorsById['file-'+k];doc[k].push({_row:Math.max(doc.rowMax?.[k]||1,...doc[k].map(r=>r._row))+1,...Object.fromEntries(fields.map(f=>[f,'']))});editing=true;dataView();all('.cell').at(-fields.length)?.focus()})
 for(const f in labels)$('#file-'+f).onchange=async e=>{
   const file=e.target.files[0];if(!file)return
   try{
    e.target.value=''
    if(file.size>1048576)throw Error('每张表不超过 1 MB')
    let binary='';for(const n of new Uint8Array(await file.arrayBuffer()))binary+=String.fromCharCode(n)
    const raw=btoa(binary),a=await api('preview',{kind:f,raw})
    delete fileErrors[f];delete errorsById['file-'+f]
    pending[f]={...a,raw,filename:file.name};active=f;dataView()
    if(Object.keys(mapProblems(f)).length)firstError()
    say('已读入 '+file.name+'，请核对列名。')
   }catch(e){fileErrors[f]=file.name+' · '+labels[f]+' · '+e.message;dataView();firstError()}
 }
 click('#empty',async()=>blobSave((await api('template',{kind:k,empty:true})).text,labels[k]+'-模板.csv','text/csv;charset=utf-8'))
 click('#original',async()=>blobSave(JSON.stringify(await api('source',{...ident(),kind:k}),null,2),labels[k]+'-原始凭证.json','application/json'))
 click('#csv',()=>download(k))
 const invalidate=()=>{if($('#pre'))$('#pre').replaceChildren();$('.eyebrow').textContent='有未保存的修改 · 请重新核算'}
 $('#main').oninput=invalidate
 markSheet(k)
 for(const el of all('main .scroll')){el.tabIndex=0;el.setAttribute('aria-label','数据表，左右滑动查看各列')}
 const send=async op=>{
   const files=Object.fromEntries(Object.entries(pending).map(([f,x])=>[f,{raw:x.raw,filename:x.filename,mapping:x.mapping}]))
   if(!validateForm())return
   let a
   try{a=await api(op,{...ident(),doc,files,note:manualNote.trim()||'核价员提交'})}
   catch(err){
     if(err.fields)displayIssues(err.fields)
     if(!err.status||err.status>=500){
        $('#pre').innerHTML='<section class="box stack"><h2>连接中断，输入已保留</h2><p>请确认服务已开启。保存时中断请先到版本记录核对写入情况。</p>'+B('retryOp','重试')+'</section>'
        click('#retryOp',()=>send(op))
        $('#retryOp').focus()
     }
     if(err.status===409){
       $('#pre').innerHTML='<section class="box stack"><h2>版本已变化，输入仍保留在本页</h2><p>请先记录手工修改，载入最新版后再核对。</p>'+B('recover','载入最新版')+'</section>'
       click('#recover',async()=>{if(!leave())return;await refreshList();await openVersion(current.id,latest())})
       $('#pre').scrollIntoView()
     }
     throw err
   }
   if(op==='save'){
     selectVersion(a);await refreshList()
     render(!qa&&a.result.findings.length?'diff':'audit');window.scrollTo(0,0)
     if(view==='diff'){$('.issue button')?.focus({preventScroll:true});if($('.issue button')?.getBoundingClientRect().bottom>innerHeight)$('.issue button')?.scrollIntoView({block:'center'});say('原件已保留，请从第一项开始核对。')}
     else say('已保存 V'+a.rev+'，请核对后提交复核。')
   }
   else{$('#pre').innerHTML='<section class="box"><h2>未保存预览</h2>'+metrics(a.result)+'<p>'+a.result.findings.length+' 条待核提示。</p>'+(guest()?'<p>试算不写入历史，保存和送审前请先登录。</p>'+table(['问题','位置','原值','应有值'],a.result.findings.map(x=>[E(x.code),issueOrigin(x),E(x.raw),E(x.expected)])):'<button id="savePreview">保存并查看明细</button>')+'</section>';click('#savePreview',()=>send('save'));$('#pre').scrollIntoView({block:'nearest'})}
 }
 click('#check',()=>send('check'));click('#save',()=>send('save'))
}
function mappingView(k,a){
 const cols={...heads[k],...(k==='quote'?meta:{})}
 return '<p class="light">'+E(a.filename)+' · '+a.encoding+' · '+a.count+' 行。保存时以此文件替换当前表。确认下列映射，缺失列请手动选择。</p><div class="maps">'+Object.entries(cols).map(([f,label])=>'<label>'+label+'<select data-map="'+f+'"><option value="-1">'+(f==='place'?'不导入（选填）':'请选择原列')+'</option>'+a.header.map((h,i)=>'<option value="'+i+'" '+(a.mapping[f]===i?'selected':'')+'>'+E(h)+'</option>').join('')+'</select></label>').join('')+'</div>'+table(['原行',...a.header],a.preview.map(([i,row])=>[i,...row.map(E)]))
}
function metrics(r){
 const w=r.wanted
 return '<div class="strip">'+[['未税合计',price(w?.sub)],['整单税额 · '+E(doc.agreed)+'%',price(w?.tax)],['价税合计',price(w?.total)],['直接问题 / 联动',primary(r)+' / '+(r.findings.length-primary(r))]].map(([k,v])=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>').join('')+'</div>'
}
async function download(k){
 const r=await api('export',{...ident(),kind:k});blobSave(r.text,(labels[k]||(k==='receipt'?'核价草稿':k==='signed'?'已通过复核单':'差异清单'))+'-项目'+current.id+'-V'+current.rev+'.csv','text/csv;charset=utf-8')
}
function comparison(r){
 const w=r.wanted,s=r.submitted,m=doc.meta
 const differs=(v,w)=>!String(v).trim()||Number(v)!==Number(w)
 const td=(v,x)=>'<span class="'+(x?'danger':'')+'">'+E(v??'待核')+'</span>'
 return '<section class="box stack"><div class="spread"><h2>整单税额与大小写</h2><span class="'+(w&&r.parsed===w.total&&!differs(m.total,w.total)?'pill':'flag')+'">大写折算　'+price(r.parsed)+'</span></div>'+
 table(['来源','税率 %','未税额','税额','价税合计','人民币大写'],[
 ['报价原文',E(m.rate),'—',td(m.tax,differs(m.tax,w?.tax)),td(m.total,differs(m.total,w?.total)),td(m.capital,r.parsed!==w?.total)],
 ['报送明细复算',E(s?.rate||'待核'),price(s?.sub),price(s?.tax),price(s?.total),E(s?.capital||'待核')],
 ['设计与价表基准',E(w?.rate||'待核'),price(w?.sub),price(w?.tax),price(w?.total),'<b>'+E(w?.capital||'请先补齐依据')+'</b>']])+
 '<p class="fine">未税行金额按分四舍五入后求和，整单统一计税一次。原文解析接受元与圆、整与正等写法。</p></section>'
}
function summary(){
 const r=current.result
 wrap('<div class="stack">'+flowBox()+metrics(r)+pointDirectory(r)+trail()+
 '<section class="box stack"><div class="spread"><div><h2>计划用量与基准价</h2><small>'+r.points+' 个点位　·　价表 '+E(r.version)+'　·　总面积已含数量</small></div><div class="row">'+B('csv',r.findings.length?'导出送审原文':'导出报价 CSV')+(!r.findings.length?B('receipt','下载核价草稿'):'')+B('toDiff',r.findings.length?'查看差异 · '+r.findings.length:'查看对账')+'</div></div>'+
 table(['三表追溯','计划行','点位 / 安装位置','物料码','材质','宽 × 高','数量','总面积 ㎡','未税单价','行未税额'],r.lines.map((x,i)=>['<button class="ghost tiny" data-proof="'+i+'">核对原行</button>',x.source,E(x.point)+(x.place?'<small class="place">'+E(x.place)+'</small>':''),E(x.sku),E(x.material),x.w?E(x.w+' × '+x.h+' '+x.dim):'—',E(x.qty),E(x.area||'—'),price(x.price)+' / '+E(x.unit),'<b>'+price(x.net)+'</b>']))+'</section>'+comparison(r)+
 '<section class="box stack"><h2>本版报价明细</h2>'+table(['原行','明细号','点位','物料','材质','数量','计价单位','面积 ㎡','报送单价','原未税额','重算未税额'],r.reported.map(x=>[x._row,E(x.line),E(x.point),E(x.sku),E(x.material),E(x.qty),E(x.unit),E(x.area||'—'),E(x.price),E(x.net),E(x.recalc)]))+'</section></div>')
 $('#main').oninput=null
 click('#receipt',()=>download('receipt'))
 click('#toDiff',()=>{render('diff');window.scrollTo(0,0)});click('#csv',()=>download('quote'))
}
function verdict(r){
 const w=r.wanted,s=r.submitted,count=r.findings.filter(x=>x.kind!=='联动').length
 const state=!w?'基准不完整，请先查计划与价表':r.findings.length?'待处理 '+count+' 条　·　联动 '+(r.findings.length-count)+' 条':'三表核对一致'
 return '<section class="verdict '+(r.findings.length?'warn':'')+'"><div><small>三表核算　 /　 V'+current.rev+'</small><h2>'+state+'</h2>'+(w?'<div>'+price(w.sub)+' × '+E(w.rate)+'% = '+price(w.tax)+' 税额　·　'+E(w.capital)+'</div>':'')+'</div><div><small>送审明细含税复算</small><b>'+price(s?.total)+'</b></div><div><small>送审原文大写解析</small><b>'+price(r.parsed)+'</b></div></section>'
}
function locate(x){
 active=x.source==='meta'?'quote':x.source||'quote'
 render('data')
 let focus
 if(x.source==='meta')focus=$('#meta-'+x.field)
 else if(x.row!=null){
  let i=doc[active].findIndex(q=>q._row===x.row)
  if(i<0)i=0
  focus=$('[data-i="'+i+'"][data-f="'+(x.field||'point')+'"]')
 }
 focus=focus||$('#add')
 focus?.focus({preventScroll:true})
 focus?.scrollIntoView({block:'center',inline:'center'})
 focus?.closest('tr')?.classList.add('focusRow')
 say(x.code+' · '+x.where+'，修改后保存为新版本。')
}
function issueList(r){
 const entries=r.findings.map((x,i)=>({x,i}))
 function group(rows){return rows.map(({x,i})=>{
   const refs=Object.entries(x.trace||{}).map(([k,ns])=>labels[k]+' '+ns.join('、')+' 行').join(' · ')
   const field=['漏料','整点缺失'].includes(x.code)?'报价情况':(x.source==='meta'?meta:heads[x.source])?.[x.field]
   return '<article class="issue"><div><small>'+issueOrigin(x)+'</small><h3>'+E(x.code)+'</h3><b class="place">'+E(x.where.split(' · 第')[0])+' '+E(x.place)+'</b><small class="refs">'+E(refs)+'</small></div><div><small>'+E(field||'原值')+'　→　核对值</small><span class="from">'+E(x.raw)+'</span>　→　<b>'+E(x.expected)+'</b><small>'+E(x.hint||x.basis)+(x.delta?'　·　差额 '+E(x.delta):'')+'</small></div><div class="row">'+(refs?'<button class="tiny ghost" data-trace="'+i+'">核对来源</button>':'')+(editable()&&x.source?'<button class="tiny ghost" data-locate="'+i+'">定位原表</button>':'')+(editable()&&x.code==='缺价'?'<button class="tiny" data-supply="'+i+'">补充单价</button>':'')+(editable()&&x.action&&x.trace?'<button class="tiny" data-correct="'+i+'">'+E(x.action)+'</button>':'')+'</div></article>'
 }).join('')}
 const links=entries.filter(o=>o.x.kind==='联动')
 return group(entries.filter(o=>o.x.kind!=='联动'))+(links.length?'<details class="follow" '+(!primary(r)?'open':'')+'><summary>查看联动差异 · '+links.length+' 条</summary>'+group(links)+'</details>':'')
}
function difference(){
 const r=current.result,issues=r.findings
 wrap('<div class="stack">'+flowBox()+verdict(r)+'<section class="box stack"><div class="spread"><div><h2>'+(!issues.length?'本版核对一致':'差异与定位 · '+issues.length+' 条提示')+'</h2><p class="fine">差额为原值减应有值。联动项只用于追溯，不重复计为独立错漏。</p></div>'+B('diffcsv','导出差异')+'</div>'+
 (issues.length?issueList(r):'<div class="row"><p>核价草稿供内部核查，请按版本确认复核状态。</p>'+B('receipt','下载核价草稿')+B('finalQuote','下载修正报价')+'</div>')+'</section>'+
 (editable()&&issues.length?'<section class="box stack"><h2>修订方式</h2><p>可回到资料录入逐行修改。自动修复将按计划重新生成明细号，合并同规格分批行并替换报价和原汇总。旧版仍可回查。</p>'+
 (r.wanted?'<div class="bar">'+form('reason','修订说明','按已核对的计划、未税价表及约定税率修正')+B('edit','逐行修改')+B('repair','确认修复并另存新版','')+'</div>':'<p class="flag">基准不完整，无法自动确认。</p>'+B('edit','修改基准'))+'</section>':'')+trail()+comparison(r)+'</div>')
 click('#receipt',()=>download('receipt'));click('#finalQuote',()=>download('quote'))
 all('[data-locate]').forEach(b=>b.onclick=()=>locate(issues[+b.dataset.locate]))
 for(const b of all('[data-supply]'))click('[data-supply="'+b.dataset.supply+'"]',()=>{
   const item=issues[+b.dataset.supply]
   const source=doc.plan.find(x=>x._row===item.row)
   const candidates=doc.prices.filter(x=>x.sku===source.sku&&x.material===source.material)
   active='prices';render('data')
   if(candidates.length){
     const i=doc.prices.indexOf(candidates[0])
     const input=$('[data-i="'+i+'"][data-f="'+(candidates[0].unit===source.unit?'price':'unit')+'"]')
     input.focus();input.scrollIntoView({block:'center'});input.closest('tr').classList.add('focusRow')
     say('已有相近定价，请核对版本、单位与价格，必要时另增一行。')
   }else{
     $('#add').click()
     Object.assign(doc.prices.at(-1),{sku:source.sku,material:source.material,unit:source.unit,version:current.result.version.includes('、')?'':current.result.version})
     dataView();all('.c-price').at(-1).focus();say('已带入计划物料，请核实单价及价表版本并另存。')
   }
 })
 for(const b of all('[data-correct]'))click('[data-correct="'+b.dataset.correct+'"]',async()=>{
   const ordinal=+b.dataset.correct,x=issues[ordinal]
   if(qa?!confirm('确认修订此项？'):!await confirmEdit(x))return
   const out=await api('correct',{...ident(),ordinal,confirm:true})
   selectVersion(out);await refreshList();render('diff');scrollTo(0,0)
   say(x.code+'已处理，原件保留在版本记录。')
 })
 click('#edit',()=>{active='quote';render('data');window.scrollTo(0,0)});click('#diffcsv',()=>download('diff'))
 click('#repair',async()=>{if(!confirm('确认用设计计划与价格表重建报价？原版保留。'))return
   const a=await api('repair',{...ident(),confirm:true,note:take('reason')});selectVersion(a);await refreshList();render('diff');window.scrollTo(0,0);say('已另存并重新核对。原始报价可以在版本记录中查看。')})
}
function historyView(){
 wrap('<section class="box stack"><div class="spread"><label class="choose">校验已通过复核单<input type="file" id="verify" accept=".csv"></label><span class="danger" id="verifyResult"></span></div><div class="spread"><div><h2>本机版本记录</h2><p>打开旧版可查当时的原文与核算依据。继续修订请从最新版开始。</p></div>'+B('update','刷新版本')+'</div>'+
 (historyList.length?table(['项目','版本','保存时间 · 武汉','操作','备注','交接','查看'],historyList.map(x=>[E(x.name)+' #'+x.id,'V'+x.rev+(x.rev===x.latest?' · 最新':''),E(x.at.replace('T',' ').slice(0,19)),E(x.op),E(x.note),E(x.state),'<button class="tiny ghost" data-open="'+x.id+'" data-rev="'+x.rev+'">打开</button>'])):'<p>暂无版本，先保存一份核算结果。</p>')+'</section>')
 click('#update',async()=>{await refreshList();render('history')})
 all('[data-open]').forEach(b=>b.onclick=async()=>{if(leave()){await retrieve(+b.dataset.open,+b.dataset.rev);render('audit')}})
}
boot(async()=>{
 const schema=await api('schema');heads=schema.heads;meta=schema.meta;qa=!!schema.qa
 if(typeof isAudit==='undefined')throw Error('请手动重启本题旧版服务，再刷新网页。')
 $('#status').innerHTML='<span class="pill">'+(guest()?'本机试算':names[who]+(account?' · '+E(account):' · 原凭据'))+'</span>'
 if(qa&&!guest()&&!isAudit())await fresh(false)
 else newSheet()
 if(guest())return render('data')
 await refreshList();inbox=await api('inbox')
 if(!isAudit()&&historyList.length&&(account||qa))await retrieve(historyList[0].id,historyList[0].rev)
 render(isAudit()?'inbox':current.result?'audit':'data')
 setInterval(poll,2500)
}).catch(e=>{$('#main').innerHTML='<section class="box"><h2>工作台暂时无法载入</h2><p>'+E(e.message)+'</p>'+B('retry','重新连接')+'</section>';click('#retry',()=>location.reload())})

