const $=q=>document.querySelector(q),all=q=>Array.from(document.querySelectorAll(q)),E=x=>String(x??'').replace(/[&<>"']/g,i=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[i])),yuan=v=>'¥'+(Number(v)/100).toFixed(2),uid=()=>Array.from(crypto.getRandomValues(new Uint8Array(16))).map(x=>x.toString(16).padStart(2,'0')).join('');
let who='guest',tt;const area=new URLSearchParams(location.search).get('view')||'home',sKey='s'+location.port+area;
const token=()=>sessionStorage.getItem(sKey)||'';
async function api(task,data={}){
 let res,a
 try{res=await fetch('/api/'+task,{method:'POST',headers:{'Content-Type':'application/json','X-Session':token()},body:JSON.stringify(data)});
 a=await res.json()}catch{throw Error('本机连接失败，请确认服务已启动，再重试刚才的操作。')}
 if(!res.ok){const err=Error(a.error||'操作未成功');err.status=res.status;err.fields=a.fields;throw err}return a
}
function say(s,error=false){let b=$('#toast');b.textContent=s;b.hidden=false;b.className=error?'bad':'';clearTimeout(tt);tt=setTimeout(()=>b.hidden=true,4500)}
function click(sel,fn){const b=$(sel);if(!b)return;b.onclick=async e=>{e.preventDefault();b.disabled=true;try{await fn(e)}catch(ex){say(ex.message,true)}finally{b.disabled=false}}}
function field(id,label,value='',type='text',attrs=''){return '<label>'+E(label)+'<input id="'+id+'" type="'+type+'" value="'+E(value)+'" '+attrs+'></label>'}
function take(id){return $('#'+id).value.trim()}
function blobSave(raw,filename,type='text/plain;charset=utf-8'){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([raw],{type}));a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
function table(head,body){return '<div class="scroll"><table><thead><tr>'+head.map(h=>'<th>'+E(h)+'</th>').join('')+'</tr></thead><tbody>'+body.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
function tabs(options,sel,fn){$('#tabs').innerHTML=Object.entries(options).map(([k,v])=>'<button data-tab="'+k+'" class="'+(sel===k?'active':'')+'">'+E(v)+'</button>').join('');all('[data-tab]').forEach(b=>b.onclick=()=>Promise.resolve(fn(b.dataset.tab)).catch(e=>say(e.message,true)))}
async function enter(code){const a=await api('login',{code});sessionStorage.setItem(sKey,a.token);who=a.role}
async function boot(start){
 if(location.hash)history.replaceState(null,'',location.pathname+location.search)
 const self=await api('me')
 who=self.role;account=self.username;legacy=self.legacy
 if(guest()&&!sessionStorage.getItem(sKey+'quick'))return accountScreen(start)
 if(guest()){ $('#logout').hidden=false;$('#logout').textContent='登录 / 注册';click('#logout',()=>{if(leave()){sessionStorage.removeItem(sKey+'quick');location.reload()}})}
 if(who!=='guest'){sessionStorage.removeItem(sKey+'quick');$('#logout').hidden=false;click('#logout',async()=>{if(!leave())return;await api('logout');sessionStorage.removeItem(sKey);sessionStorage.removeItem(sKey+'quick');location.reload()})}
 await start()
}
window.addEventListener('unhandledrejection',e=>say(e.reason?.message||'网络连接异常',true))
