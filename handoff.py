"""按不可变版本交接。本机两个岗位各持独立凭据。"""
import json,accounts
from base import one,rows,need,role,stamp,text,pack
from engine import HEAD,META,audit

EDITOR='reviewer'
AUDITOR='auditor'
TABLES={'plan':'点位计划','prices':'单价表','quote':'待核报价','meta':'报价汇总'}
LABELS={'reviewer':'核价员','auditor':'复核人'}

def init_flow(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS handoff(
          project INTEGER, rev INTEGER, state TEXT NOT NULL, sent TEXT NOT NULL,
          decision TEXT, decided TEXT, PRIMARY KEY(project,rev),
          FOREIGN KEY(project,rev) REFERENCES batch(project,rev));
        CREATE TABLE IF NOT EXISTS activity(
          id INTEGER PRIMARY KEY,project INTEGER,rev INTEGER,actor TEXT NOT NULL,
          event TEXT NOT NULL,note TEXT NOT NULL,at TEXT NOT NULL,recipient TEXT,opened TEXT,
          FOREIGN KEY(project,rev) REFERENCES batch(project,rev));
        CREATE INDEX IF NOT EXISTS inbox ON activity(recipient,id);
        CREATE TABLE IF NOT EXISTS changes(
          project INTEGER,rev INTEGER,body TEXT NOT NULL,PRIMARY KEY(project,rev),
          FOREIGN KEY(project,rev) REFERENCES batch(project,rev));
        PRAGMA user_version=2;
    """)

def diff(old,new,files,op):
    if not old:return []
    changes=[]
    def compare(title,a,b):
        if a!=b:changes.append([title,a,b])
    compare('项目名称',old['name'],new['name'])
    compare('约定税率 %',old['agreed'],new['agreed'])
    for key,label in META.items():compare('报价汇总 · '+label,old['meta'][key],new['meta'][key])
    for kind,cols in HEAD.items():
        if kind in files:
            compare(TABLES[kind]+' · 原件 SHA-256',old.get('sources',{}).get(kind,{}).get('hash','手填'),new['sources'][kind]['hash'])
        before,after=({r['_row']:r for r in d[kind]} for d in (old,new))
        for n in sorted(before.keys()|after.keys()):
            title=f'{TABLES[kind]} 第 {n} 行'
            if n not in before or n not in after:
                row=before.get(n) or after[n]
                detail=' / '.join(row[f] for f in cols if row.get(f))
                compare(title,detail if n in before else '新增',detail if n in after else '已删除')
            else:
                for key,label in cols.items():compare(title+' · '+label,before[n].get(key,''),after[n].get(key,''))
    return changes

def event(db,pid,rev,actor,action,note,recipient=None):
    db.execute('INSERT INTO activity(project,rev,actor,event,note,at,recipient) VALUES(?,?,?,?,?,?,?)',
               (pid,rev,actor,action,note,stamp(),recipient))

def state(db,pid,rev):
    return one(db,'SELECT * FROM handoff WHERE project=? AND rev=?',pid,rev)

def visible(db,pid,rev):
    need(one(db,'SELECT 1 FROM handoff WHERE project=? AND rev>=?',pid,rev),'仅能查看已交接项目截至送审版的记录',403)

def versions(db,who):
    return rows(db,"""WITH allowed AS (
      SELECT b.project id,b.rev,b.op,b.at,b.note,json_extract(b.doc,'$.name') name,
        COALESCE(h.state,'未送审') state,b.rowid seq
      FROM batch b LEFT JOIN handoff h USING(project,rev) JOIN ownership o ON o.project=b.project
      WHERE o.owner=? OR (o.assigned=? AND EXISTS(SELECT 1 FROM handoff s WHERE s.project=b.project AND s.rev>=b.rev)))
      SELECT *,max(rev) OVER(PARTITION BY id) latest FROM allowed ORDER BY seq DESC""",who,who)

def info(db,pid,rev):
    link=one(db,'SELECT owner,assigned FROM ownership WHERE project=?',pid)
    return dict(owner=link['owner'].removeprefix('user:'),assignee=(link['assigned'] or '').removeprefix('user:'),legacy=link['owner']=='reviewer',flow=state(db,pid,rev),
        changes=json.loads(one(db,'SELECT body FROM changes WHERE project=? AND rev=?',pid,rev).get('body','[]')),
        events=rows(db,'SELECT rev,actor,event,note,at FROM activity WHERE project=? AND rev<=? ORDER BY id DESC',pid,rev))

def mailbox(db,who):
    items=rows(db,"""SELECT a.id,a.project,a.rev,a.event,a.at,a.actor,a.note,a.opened,
        json_extract(b.doc,'$.name') name FROM activity a JOIN batch b USING(project,rev)
        WHERE recipient=? ORDER BY opened IS NULL DESC,a.id DESC LIMIT 100""",who)
    return dict(items=items,unread=one(db,'SELECT count(*) n FROM activity WHERE recipient=? AND opened IS NULL',who)['n'],
                seq=one(db,'SELECT max(id) seq FROM activity WHERE recipient=?',who)['seq'])

def transition(db,action,a,ctx,doc,result):
    who=role(ctx,EDITOR if action=='submit' else AUDITOR)
    pid,rev=a['id'],a['rev']
    need(one(db,'SELECT latest FROM project WHERE id=?',pid).get('latest')==rev,'已另存新版，请刷新后重新核对',409)
    current=state(db,pid,rev)
    if action=='submit':
        need(not current,'该版已送审，退回后须另存新版再提交',409)
        checked=audit(doc)
        need(checked['wanted'] and not checked['findings'] and not result['findings'] and checked['wanted']==result['wanted'],
             '当前仍有差异或旧版口径发生变化，请另存并核对后提交')
        note=text(a.get('note',''),140,True) or '已核对三表，申请复核'
        recipient=accounts.recipient(db,pid,a.get('assignee'))
        db.execute('INSERT INTO handoff(project,rev,state,sent) VALUES(?,?,?,?)',(pid,rev,'待复核',stamp()))
        event(db,pid,rev,who,'待复核',note,recipient)
    else:
        need(current.get('state')=='待复核','本版本已处理或尚未送审，请刷新',409)
        status=a.get('decision')
        need(status in ('已通过','已退回'),'请选择通过或退回')
        note=text(a.get('note',''),140,True)
        need(note,'请填写复核依据或退回原因')
        if status=='已通过':
            fresh=audit(doc)
            need(not fresh['findings'] and fresh['wanted']==result['wanted'],'复算不一致，请退回核价员')
        db.execute('UPDATE handoff SET state=?,decision=?,decided=? WHERE project=? AND rev=?',(status,note,stamp(),pid,rev))
        event(db,pid,rev,who,status,note,one(db,'SELECT owner FROM ownership WHERE project=?',pid)['owner'])
    return info(db,pid,rev)
