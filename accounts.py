"""Local account identities, password verification and project-level access control."""
import hashlib,hmac,re,secrets,time
from base import need,one,uid,Problem,stamp

def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS accounts(
      identity TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('reviewer','auditor')),
      salt BLOB NOT NULL, digest BLOB NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS ownership(
      project INTEGER PRIMARY KEY REFERENCES project(id), owner TEXT NOT NULL,
      assigned TEXT);
    INSERT OR IGNORE INTO ownership SELECT id,'reviewer','auditor' FROM project;
    CREATE INDEX IF NOT EXISTS owner_projects ON ownership(owner,assigned);
    PRAGMA user_version=3;
    """)

def problem(issues):
    if issues:
        ex=Problem(next(iter(issues.values())),422)
        ex.fields=issues
        raise ex

def identifier(value):
    return 'user:'+value.strip().lower() if isinstance(value,str) else ''

def digest(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode('utf8'),salt,600000)

def authenticate(db,a,signup):
    identity=identifier(a.get('username'))
    pwd=a.get('password')
    issues={}
    if not re.fullmatch(r'user:[a-z0-9_\-\u4e00-\u9fff]{3,24}',identity):
        issues['username']='请填写 3–24 位汉字、字母、数字、下划线或短横线'
    if not isinstance(pwd,str) or not 8<=len(pwd)<=96 or not pwd.strip():
        issues['password']='请填写 8–96 个字符，不能全为空格'
    if signup:
        if a.get('repeat')!=pwd:issues['repeat']='两次密码不同，请重新确认'
        if a.get('job') not in ('reviewer','auditor'):issues['job']='请选择核价员或复核人'
        if 'username' not in issues and one(db,'SELECT 1 FROM accounts WHERE identity=?',identity):
            issues['username']='账号已存在，请登录或更换账号'
        problem(issues)
        salt=secrets.token_bytes(16)
        db.execute('INSERT INTO accounts VALUES(?,?,?,?,?)',(identity,a['job'],salt,digest(pwd,salt),stamp()))
        return identity
    problem(issues)
    row=one(db,'SELECT salt,digest FROM accounts WHERE identity=?',identity)
    value=digest(pwd,row.get('salt',bytes(16)))
    if not row or not hmac.compare_digest(row['digest'],value):
        raise Problem('账号或密码不正确，请核对后重试',403)
    return identity

def profile(db,identity):
    if identity in ('reviewer','auditor'):return dict(role=identity,username='')
    row=one(db,'SELECT role FROM accounts WHERE identity=?',identity)
    return dict(role=row.get('role','guest'),username=identity[5:] if row else '')

def session(db,identity):
    t=int(time.time());token=uid()
    db.execute('DELETE FROM sessions WHERE expires<=?',(t,))
    db.execute('INSERT INTO sessions VALUES(?,?,?)',(token,identity,t+43200))
    return dict(**profile(db,identity),token=token)

def permission(db,ctx,pid,rev):
    need(type(pid) is int and pid>0 and type(rev) is int and rev>0,'请选择有效的项目与版本')
    acl=one(db,'SELECT * FROM ownership WHERE project=?',pid)
    if ctx['role']=='reviewer':
        allowed=acl.get('owner')==ctx['identity']
    else:
        allowed=acl.get('assigned')==ctx['identity'] and one(db,'SELECT 1 FROM handoff WHERE project=? AND rev>=?',pid,rev)
    need(allowed,'此项目或版本未授权给当前账号，请核对登录身份和送审状态',403)

def recipient(db,pid,requested):
    link=one(db,'SELECT * FROM ownership WHERE project=?',pid)
    dest=link['assigned']
    if dest:
        need(not requested or dest==identifier(requested),'本项目已绑定其他复核人，请刷新后查看',409)
        return dest
    dest=identifier(requested)
    if not one(db,"SELECT 1 FROM accounts WHERE identity=? AND role='auditor'",dest):
        problem({'assignee':'找不到此复核账号，请让复核人先在本机注册，再核对账号'})
    db.execute('UPDATE ownership SET assigned=? WHERE project=?',(dest,pid))
    return dest
