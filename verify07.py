"""只使用分数和 SQLite 只读查询，从原始 CSV 复算两个下载文件。"""
import csv,sys,sqlite3,hashlib,json,io
from fractions import Fraction as F
from pathlib import Path

def read(path):
    return list(csv.DictReader(io.StringIO(path.read_text('utf-8-sig'))))
def half_up(v):
    return int(v*100+F(1,2))
def cents(v):
    x=F(v)*100
    assert x.denominator==1
    return int(x)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def verify(directory,dbpath):
    sample=Path('样表')
    sources=[sample/('07-展陈'+x+'.csv') for x in ['计划','价表','送审']]
    if directory.name.startswith('09-'):
        sources=[sample/(x+'.csv') for x in ['展陈点位计划','物料单价表','展陈报价单']]
    plan,prices,original=map(read,sources)
    quote=read(directory/'07-修订报价.csv')
    receipt=read(directory/'07-已通过复核单.csv')
    diffs=read(directory/'07-差异.csv')
    expected={'数量偏差':'待核报价 4','行金额不符':'待核报价 2','单价偏差':'待核报价 5','整点缺失':'点位计划 5','大小写冲突':'待核报价 2'}
    roots=[d for d in diffs if d['类别']!='联动']
    assert len(roots)==5 and all(expected[r['问题']] in r['核对行'] for r in roots) and set(expected)=={x['问题'] for x in roots}
    assert len(plan)==len(quote)==len(receipt)==4
    lines=[]
    for p,q,r in zip(plan,quote,receipt):
        rate=next(x for x in prices if (x['物料码'],x['材质'],x['计价单位'].replace('平方米','㎡'))==(p['物料码'],p['材质'],p['计价单位']))
        price=F(rate['未税单价'])
        assert price==F(q['报送单价'])==F(r['未税单价'])
        assert p['点位号']==q['点位号']==r['点位'] and p['物料码']==q['物料码']==r['物料']
        assert p['计价单位']==q['计价单位']==r['单位'] and p['数量']==q['数量']==r['数量']
        if '安装位置' in p:assert p['安装位置']==r['安装位置']
        qty=F(p['数量'])
        if p['计价单位']=='㎡':
            def area(x):return F(x['宽'])*F(x['高'])*qty/({'mm':1000,'cm':100,'m':1}[x['尺寸单位']]**2)
            assert area(p)==area(q)==F(r['面积㎡'])
            qty=area(p)
        amount=half_up(price*qty)
        assert amount==cents(q['行未税额'])==cents(r['行金额'])
        lines.append(amount)
    sub=sum(lines)
    tax=half_up(F(sub,100)*F(75,1000))
    assert lines==[1500,7498,5505,2500] and sub==17003 and tax==1275 and sub+tax==18278
    assert cents(receipt[0]['未税合计'])==sub
    assert F(quote[0]['报送税率%'])==F(receipt[0]['税率%'])==F('7.5')
    assert tax==cents(quote[0]['原税额'])==cents(receipt[0]['整单税额'])
    assert sub+tax==cents(quote[0]['原含税合计'])==cents(receipt[0]['含税合计'])
    assert quote[0]['原大写']==receipt[0]['人民币大写']=='人民币壹佰捌拾贰元柒角捌分'
    assert all(r['版本']=='V7' and r['复核状态']=='已通过' for r in receipt)
    db=sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)
    pid=int(receipt[0]['项目编号'])
    statuses=db.execute('select rev,state from handoff where project=? order by rev',(pid,)).fetchall()
    assert statuses==[(6,'已退回'),(7,'已通过')]
    messages=db.execute('select actor,recipient,rev,event,opened is not null from activity where project=? and recipient is not null order by id',(pid,)).fetchall()
    assert [m[3] for m in messages]==['待复核','已退回','待复核','已通过'] and all(m[-1] for m in messages)
    assert {m[0] for m in messages}=={'auditor','reviewer'} and all(m[0]!=m[1] for m in messages)
    versions=db.execute('select rev,doc,result from batch where project=? order by rev',(pid,)).fetchall()
    assert len(versions)==7
    docs=[json.loads(x[1]) for x in versions]
    assert docs[0]['quote'][1]['qty']=='1' and docs[-1]['quote'][1]['qty']=='2'
    assert docs[0]['meta']['capital']==original[0]['原大写']
    for path,kind in zip(sources,['plan','prices','quote']):
        data=db.execute('select body from uploaded where id=?',(docs[0]['sources'][kind]['id'],)).fetchone()[0]
        assert data==path.read_bytes()
    progress=[len([f for f in json.loads(x[2])['findings'] if f['kind']!='联动']) for x in versions]
    assert progress==[5,4,3,2,1,0,0],progress
    db.close()
    return dict(五项根因=expected,联动数=len(diffs)-len(roots),各版直接问题数=progress,逐行未税分=lines,整单税分=tax,含税分=sub+tax,大写=receipt[0]['人民币大写'],原件与数据库逐字节相同=True,交接记录=statuses,已读消息=messages,文件摘要={p.name:sha(p) for p in [*sources,*directory.glob('07-*.csv')]})
if __name__=='__main__':
    result=verify(Path(sys.argv[1]),Path(sys.argv[2]))
    (Path(sys.argv[1])/'07-独立核对.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    print('PASS Fraction / SQLite / CSV',result['含税分'])
