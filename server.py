"""蜂鸟核价台。只处理本机输入，项目版本不可变。"""
import sys, io, csv, base64, hashlib, json, re
from base import run,role,need,Problem,one,rows,stamp,pack,text
from engine import HEAD,META,audit,correct
from samples import sample,export,csv_text

import handoff as flow
import accounts,os
ROLES=flow.LABELS
OPEN=[('?view=audit','auditor')] if '--audit' in sys.argv else [('', 'reviewer')]
READ={'list','load','sample','preview','check','export','source','template','inbox','verify','trace'}

def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS project(id INTEGER PRIMARY KEY,name TEXT NOT NULL,latest INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS batch(project INTEGER REFERENCES project(id),rev INTEGER,op TEXT,at TEXT,note TEXT,doc TEXT,result TEXT,PRIMARY KEY(project,rev));
    CREATE TABLE IF NOT EXISTS uploaded(id INTEGER PRIMARY KEY,kind TEXT,filename TEXT,hash TEXT,mapping TEXT,body BLOB);
    CREATE TABLE IF NOT EXISTS rawlines(project INTEGER,rev INTEGER,kind TEXT,rowno INTEGER,body TEXT,PRIMARY KEY(project,rev,kind,rowno));
    CREATE TABLE IF NOT EXISTS pricebook(project INTEGER,rev INTEGER,version TEXT,body TEXT,PRIMARY KEY(project,rev));
    CREATE TABLE IF NOT EXISTS calculated(project INTEGER,rev INTEGER,body TEXT,PRIMARY KEY(project,rev));
    """)
    flow.init_flow(db)

def fields(k):
    need(k in HEAD,'请选择数据表')
    return {**HEAD[k],**(META if k=='quote' else {})}

def csv_read(content):
    try:raw=base64.b64decode(content,validate=True)
    except Exception:raise Problem('不能读取文件')
    need(0<len(raw)<=1024*1024,'文件须为非空、1 MB 以内的 CSV')
    need(b'\0' not in raw,'请使用文本 CSV，勿导入 Excel 二进制文件')
    try:s=raw.decode('utf-8-sig');enc='UTF-8'
    except UnicodeDecodeError:
        try:s=raw.decode('gb18030');enc='GB18030'
        except UnicodeDecodeError:raise Problem('请另存 UTF-8 或 GB18030 格式')
    try:
        reader=csv.reader(io.StringIO(s,newline=''),strict=True)
        header=[c.strip() for c in next(reader)]
        need(0<len(header)<=50 and all(header) and len(set(header))==len(header),'表头为空、重名或列数过多')
        data=[];problems=[]
        for row in reader:
            if not any(c.strip() for c in row):continue
            if len(row)!=len(header):problems.append(f'第 {reader.line_num} 行有 {len(row)} 列，应有 {len(header)} 列，请核对分隔符')
            for col,value in zip(header,row):
                if len(value)>160 or '\n' in value or '\r' in value:
                    problems.append(f'第 {reader.line_num} 行 · {col} 限 160 字且不能跨行')
            data.append([reader.line_num,row]);need(len(data)<=500,'每表最多 500 行')
        need(not problems,'。'.join(problems))
        need(data,'没有可导入的明细')
    except (csv.Error,StopIteration):raise Problem('CSV 格式错误，请核对引号和分隔符')
    return raw,header,data,enc

def mapped(k,file):
    raw,header,data,enc=csv_read(file['raw'])
    mapping=file['mapping']
    if k=='plan' and isinstance(mapping,dict):mapping.setdefault('place',-1)
    need(isinstance(mapping,dict) and set(fields(k))==set(mapping),'列映射不全')
    indexes=[mapping[x] for x in fields(k) if x!='place' or mapping[x]!=-1]
    need(all(type(i)==int and 0<=i<len(header) for i in indexes) and len(set(indexes))==len(indexes),'每列只能映射一次，请检查空值或重复列')
    out=[];meta={};meta_rows={};conflicts=[]
    for no,cells in data:
        row={x:cells[mapping[x]] if mapping[x]>=0 else '' for x in HEAD[k]}
        row['_row']=no;out.append(row)
        if k=='quote':
            for x in META:
                v=cells[mapping[x]]
                if v.strip():
                    if x in meta and v!=meta[x]:
                        conflicts.append(f"第 {no} 行 · {META[x]} 与第 {meta_rows.get(x,2)} 行冲突，请只保留首个汇总值")
                        continue
                    meta[x]=v
                    meta_rows.setdefault(x,no)
    need(not conflicts,'。'.join(conflicts))
    if k=='quote':file['metaRows']=meta_rows
    return out,{x:meta.get(x,'') for x in META},raw

def from_request(a):
    doc=a.get('doc')
    need(isinstance(doc,dict) and isinstance(a.get('files',{}),dict),'请填写项目资料并导入三张表')
    files={};errors={}
    for k,file in a.get('files',{}).items():
        fields(k)
        need(isinstance(file,dict),'请重新选择 CSV')
        try:
            filename=text(file.get('filename',''),150)
            items,meta,raw=mapped(k,file)
            doc[k]=items
            if k=='quote':doc.update(meta=meta,metaRows=file['metaRows'])
            files[k]=(file,raw)
        except Problem as ex:
            errors['file-'+k]=str(file.get('filename',''))[:150]+' · '+flow.TABLES[k]+' · '+ex.msg
    for k in HEAD:
        if not doc.get(k):errors.setdefault('file-'+k,flow.TABLES[k]+'为空，请导入 CSV 或新增一行')
    try:validate(doc)
    except Problem as ex:
        if not getattr(ex,'fields',{}):raise
        errors.update(ex.fields)
    accounts.problem(errors)
    return doc,files

def validate(doc):
    need(isinstance(doc,dict),'应提交完整核价资料')
    issues={}
    if not isinstance(doc.get('name'),str) or not 1<=len(doc['name'].strip())<=72:issues['name']='请填写 1–72 字项目名称'
    if not isinstance(doc.get('agreed'),str) or not re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,4})?',doc['agreed'].strip()) or float(doc['agreed'])>100:issues['agreed']='税率填 0–100，最多 4 位小数，不填 %'
    accounts.problem(issues)
    clean=dict(name=text(doc.get('name'),72),agreed=text(doc.get('agreed'),16),meta={})
    for k in HEAD:
        rs=doc.get(k);need(isinstance(rs,list) and len(rs)<=500,'每表最多 500 行')
        clean[k]=[]
        for i,r in enumerate(rs):
            need(isinstance(r,dict))
            row={x:text(r.get(x,''),160,True) for x in HEAD[k]}
            no=r.get('_row',i+2)
            need(type(no)==int and 1<=no<=2000000,'原始行号无效')
            row['_row']=no
            clean[k].append(row)
        need(len({r['_row'] for r in clean[k]})==len(clean[k]),'行号重复，请重新导入')
    for k in META:
        v=doc['meta'][k]
        need(isinstance(v,str) and len(v)<=160)
        clean['meta'][k]=v
    need(isinstance(doc.get('metaRows',{}),dict),'汇总来源无效')
    clean['metaRows']={k:n for k,n in doc.get('metaRows',{}).items() if k in META and type(n)==int and n>0}
    return clean

def get_version(db,a):
    need(all(type(a.get(k)) is int and a[k]>0 for k in ('id','rev')),'请指定有效版本')
    row=one(db,'SELECT * FROM batch WHERE project=? AND rev=?',a['id'],a['rev'])
    need(row,'找不到指定版本',404)
    return json.loads(row['doc']),json.loads(row['result'])

def save(db,a,doc,op,note,files,owner):
    doc=validate(doc)
    old=None
    pid=a.get('id')
    if pid:
        row=one(db,'SELECT latest FROM project WHERE id=?',pid)
        need(row and row['latest']==a.get('rev'),'当前版本已变化，请打开最新版本',409)
        need(flow.state(db,pid,a['rev']).get('state')!='待复核','本版正由复核人核对，待通过或退回后可另存新版',409)
        old,_=get_version(db,a)
        if 'quote' not in files:doc['metaRows']=old.get('metaRows',{})
        doc['sources']=old.get('sources',{})
        rev=row['latest']+1
        db.execute('UPDATE project SET latest=?,name=? WHERE id=?',(rev,doc['name'],pid))
    else:
        pid=db.execute('INSERT INTO project(name,latest) VALUES(?,1)',(doc['name'],)).lastrowid
        doc['sources']={};rev=1
        db.execute('INSERT INTO ownership VALUES(?,?,?)',(pid,owner,'auditor' if owner=='reviewer' else None))
    for k,(f,raw) in files.items():
        digest=hashlib.sha256(raw).hexdigest()
        sid=db.execute('INSERT INTO uploaded(kind,filename,hash,mapping,body) VALUES(?,?,?,?,?)',(k,text(f['filename'],150),digest,pack(f['mapping']),raw)).lastrowid
        doc['sources'][k]=dict(id=sid,hash=digest,filename=f['filename'],rev=rev)
    if 'quote' in files:doc['metaRows']=files['quote'][0]['metaRows']
    elif not old:doc['metaRows']={}
    if op=='确认修复':
        doc['rebuilt']=True;doc['metaRows']={}
    elif old and old.get('rebuilt') and 'quote' not in files:doc['rebuilt']=True
    doc['rowMax']={kind:max([r['_row'] for r in doc[kind]]+[1 if not old or kind in files else old.get('rowMax',{}).get(kind,max([1]+[r['_row'] for r in old[kind]]))]) for kind in HEAD}
    result=audit(doc)
    if op=='确认修复':need(not result['findings'],'修订仍有差异')
    db.execute('INSERT INTO batch VALUES(?,?,?,?,?,?,?)',(pid,rev,op,stamp(),note,pack(doc),pack(result)))
    for k in HEAD:
        db.executemany('INSERT INTO rawlines VALUES(?,?,?,?,?)',[(pid,rev,k,r['_row'],pack(r)) for r in doc[k]])
    db.execute('INSERT INTO pricebook VALUES(?,?,?,?)',(pid,rev,result['version'],pack(doc['prices'])))
    db.execute('INSERT INTO calculated VALUES(?,?,?)',(pid,rev,pack(result['lines'])))
    db.execute('INSERT INTO changes VALUES(?,?,?)',(pid,rev,pack(flow.diff(old,doc,files,op))))
    flow.event(db,pid,rev,flow.EDITOR,op,note)
    return dict(id=pid,rev=rev,doc=doc,result=result,**flow.info(db,pid,rev))

def api(db,action,a,ctx):
    if ctx['role']=='guest' and action in ('preview','check','template','schema') and not a.get('id'):
        who='guest'
    else:who=role(ctx,'reviewer','auditor')
    identity=ctx.get('identity',who)
    if action in ('load','source','trace','export','correct','repair','submit','decide') or (action=='save' and a.get('id')):
        accounts.permission(db,ctx,a.get('id'),a.get('rev'))
    if who=='auditor':
        need(action in {'list','load','inbox','opened','decide','trace','export','verify','schema'},'复核人仅能查阅送审资料、复核和导出',403)
        
    if action=='schema':return dict(heads=HEAD,meta=META,qa=os.getenv('SAIG_QA')=='1')
    if action=='inbox':return flow.mailbox(db,identity)
    if action=='opened':
        cur=db.execute('UPDATE activity SET opened=COALESCE(opened,?) WHERE id=? AND recipient=?',(stamp(),a['message'],identity))
        need(cur.rowcount,'无此消息',403)
        return flow.mailbox(db,identity)
    if action in ('submit','decide'):return flow.transition(db,action,a,ctx,*get_version(db,a))
    if action=='trace':
        doc,_=get_version(db,a)
        originals={}
        for kind in HEAD:
            source=doc.get('sources',{}).get(kind,{})
            v=source.get('rev',1)
            original,_=get_version(db,dict(id=a['id'],rev=v))
            originals[kind]=dict(rows=original[kind],rev=v,name=source.get('filename','首次录入'),meta=original['meta'] if kind=='quote' else {})
            if source.get('id'):
                file=one(db,'SELECT mapping,body FROM uploaded WHERE id=?',source['id'])
                contents=dict(mapping=json.loads(file['mapping']),raw=base64.b64encode(file['body']))
                data,meta,_=mapped(kind,contents)
                headers=csv_read(contents['raw'])[1]
                originals[kind].update(rows=data,meta=meta,columns={k:headers[idx] for k,idx in contents['mapping'].items() if idx>=0})
        return originals
    if action=='verify':
        try:raw=base64.b64decode(a['raw'],validate=True)
        except Exception:raise Problem('请选择本机已通过的复核单 CSV')
        need(0<len(raw)<=6000000,'复核单大小异常')
        try:
            first=next(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
            ref=dict(id=int(first['项目编号']),rev=int(first['版本'].removeprefix('V')),kind='signed')
        except (ValueError,StopIteration,KeyError,csv.Error,AttributeError):raise Problem('无法识别，请选择已通过的复核单原文件')
        approved=api(db,'export',ref,ctx)['text'].encode()
        need(approved==raw,'文件与留存版不一致，请使用未经编辑的已通过复核单重新校验')
        return dict(id=ref['id'],rev=ref['rev'],hash=hashlib.sha256(raw).hexdigest())
    if action=='sample':
        need(os.getenv('SAIG_QA')=='1','请从工作台录入三表',404)
        doc=sample(a.get('large') is True or a.get('challenge') is True)
        if a.get('challenge') is True:
            doc['quote'][2]['unit']='件'
            doc['quote'][3].update(price='60',net='180.00')
            doc['quote'].pop(4)
            doc['quote'].append(dict(doc['quote'][1],_row=8))
            doc['meta']['capital']='人民币玖佰壹拾捌元玖角'
            doc['name']='五点位 · 送审练习'
        return dict(doc=doc,heads=HEAD,meta=META)
    if action=='list':
        return dict(items=flow.versions(db,identity))
    if action=='load':
        doc,result=get_version(db,a)
        return dict(doc=doc,result=result,id=a['id'],rev=a['rev'],**flow.info(db,a['id'],a['rev']))
    if action=='check':
        doc,_=from_request(a)
        return dict(result=audit(validate(doc)))
    if action=='preview':
        _,head,rs,enc=csv_read(a['raw'])
        keys=fields(a['kind'])
        mapping={k:head.index(label) if label in head else -1 for k,label in keys.items()}
        return dict(header=head,preview=rs[:3],count=len(rs),encoding=enc,mapping=mapping)
    if action=='template':
        k=a['kind'];fields(k)
        return dict(text=export({k:[]},k,True))
    if action=='source':
        doc,_=get_version(db,a)
        source=doc['sources'][a['kind']]
        row=one(db,'SELECT * FROM uploaded WHERE id=?',source['id'])
        return dict(hash=row['hash'],filename=row['filename'],mapping=json.loads(row['mapping']),raw=base64.b64encode(row['body']).decode())
    if action=='export':
        doc,res=get_version(db,a);k=a['kind']
        if k in ('receipt','signed'):
            w=res['wanted']
            need(w and not res['findings'],'请先完成差异核对，再导出复核单')
            status=flow.state(db,a['id'],a['rev'])
            approved=k=='signed'
            if approved:need(status.get('state')=='已通过','仅复核通过的指定版本可下载正式复核单',403)
            detail=[[a[f] for f in ['source','point','sku','material','w','h','dim','qty','area','unit','price','net']] for a in res['lines']]
            header=['项目','版本','价表','计划行','点位','物料','材质','宽','高','尺寸单位','数量','面积㎡','单位','未税单价','行金额','未税合计','税率%','整单税额','含税合计','人民币大写']
            header+=['项目编号','复核状态','复核时间','复核意见','单价表行','报价行']
            detailed=any(x.get('place') for x in res['lines'])
            if detailed:header+=['安装位置']
            body=[]
            for i,row in enumerate(detail):
                line=res['lines'][i]
                receipt=[a['id'],'已通过' if approved else '核价草稿',status.get('decided') if approved else '',status.get('decision') if approved else '',line.get('priceRow',''),' / '.join(map(str,line.get('quoteRows',[])))]
                if detailed:receipt.append(line.get('place',''))
                body.append([doc['name'],'V'+str(a['rev']),res['version']]+row+([w[f] for f in ['sub','rate','tax','total','capital']] if i==0 else ['']*5)+receipt)
            return dict(text=csv_text(header,body))
        if k=='diff':
            return dict(text=csv_text(['类别','问题','位置','原值','应有值','差额','依据','核对行','字段','文件','安装位置','填写口径'],[[v[h] for h in ['kind','code','where','raw','expected','delta','basis']]+[' · '.join(flow.TABLES[k]+' '+','.join(map(str,ns)) for k,ns in v.get('trace',{}).items()),fields('quote' if v.get('source')=='meta' else v.get('source','quote')).get(v.get('field'),''),doc.get('sources',{}).get('quote' if v.get('source')=='meta' else v.get('source'),{}).get('filename','手工录入'),v.get('place',''),v.get('hint','')] for v in res['findings']]))
        fields(k)
        return dict(text=export(doc,k))
    if action=='save':
        doc,files=from_request(a)
        return save(db,a,doc,'导入原件' if files else '手工修订',text(a.get('note',''),140,True),files,identity)
    if action=='correct':
        doc,res=get_version(db,a)
        need(a.get('confirm') is True,'请先确认所选修改')
        reason=correct(doc,a.get('ordinal'),res)
        return save(db,a,doc,'逐项修订',reason[:140],{},identity)
    if action=='repair':
        doc,res=get_version(db,a)
        need(res['wanted'] and res['findings'] and a.get('confirm') is True,'请先补齐有效基准，并确认修复')
        doc['quote']=res['fixed']
        doc['meta']={k:res['wanted'][k] for k in META}
        return save(db,a,doc,'确认修复',text(a.get('note',''),140),{},identity)
    raise Problem('无此操作',404)

if __name__=='__main__':run(sys.modules[__name__])
