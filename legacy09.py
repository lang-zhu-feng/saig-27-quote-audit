"""Upgrade an isolated legacy-shaped fixture. Never open the normal data directory."""
import json,os,secrets,sqlite3,tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent,prefix='.tmp-27-') as temp:
    os.environ['SAIG_DATA']=temp
    import accounts,base,server,samples,engine
    db=base.connect()
    try:
        server.init(db)
        db.execute('CREATE TABLE sessions(token TEXT PRIMARY KEY,role TEXT NOT NULL,expires INTEGER NOT NULL)')
        doc=samples.sample()
        result=engine.audit(doc)
        for x in result['lines']:x.pop('place',None)
        old=base.pack(doc)
        db.execute("INSERT INTO project VALUES(1,'旧版单据',1)")
        db.execute('INSERT INTO batch VALUES(?,?,?,?,?,?,?)',(1,1,'手工修订',base.stamp(),'',old,base.pack(result)))
        db.execute('PRAGMA user_version=2')
        accounts.setup(db)
        accounts.setup(db)
        oldteam={'role':'reviewer','identity':'reviewer'}
        assert server.api(db,'load',dict(id=1,rev=1),oldteam)['result']['wanted']['total']=='620.10'
        for job in ('reviewer','auditor'):
            password=secrets.token_urlsafe(20)
            ident=accounts.authenticate(db,dict(username=job,password=password,repeat=password,job=job),True)
            ctx={'role':job,'identity':ident}
            assert not server.api(db,'list',{},ctx)['items']
            try:server.api(db,'load',dict(id=1,rev=1),ctx)
            except base.Problem as ex:assert ex.code==403
            else:raise AssertionError('unexpected access')
        updated=server.api(db,'save',dict(id=1,rev=1,doc=doc),oldteam)
        assert updated['rev']==2 and updated['result']['findings']==[]
        assert db.execute('SELECT doc FROM batch WHERE rev=1').fetchone()[0]==old
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        db.commit()
        print('PASS | v2 synthetic SQLite -> v3 twice | original V1 intact | V2 620.10 | new editor and auditor denied | integrity ok')
    finally:db.close()
