"""自拟的独立原始输入。无客户数据。"""
import csv, io, re
from engine import HEAD,META

PLAN=[
 ['A01','BG','雪弗板','2000','1500','mm','2','㎡'],
 ['B02','SI','亚克力','40','60','cm','3','块'],
 ['C03','FL','涤纶布','80','180','cm','2','面'],
 ['D04','PN','喷绘布','3','1','m','1','㎡'],
 ['E05','TB','木质折叠桌','','','','1','张'],
 ['A01','FL','涤纶布','80','180','cm','1','面']
]
PRICES=[
 ['BG','雪弗板','㎡','80.00','V12'],
 ['SI','亚克力','块','35.00','V12'],
 ['FL','涤纶布','面','30.00','V12'],
 ['PN','喷绘布','㎡','50.00','V12'],
 ['TB','木质折叠桌','张','40.00','V12']
]
QUOTE=[
 ['M001','A01','BG','雪弗板','2','1.5','m','2','㎡','80','480.00'],
 ['M002','B02','SI','亚克力','400','600','mm','3','块','35','105.00'],
 ['M003','C03','FL','涤纶布','800','1800','mm','2','面','30','60.00'],
 ['M004','D04','PN','喷绘布','3000','1000','mm','1','㎡','50','150.00'],
 ['M005','E05','TB','木质折叠桌','','','','1','张','40','40.00'],
 ['M006','A01','FL','涤纶布','800','1800','mm','1','面','30','30.00']
]
def sample(large=False):
    n=6 if large else 2
    meta=['6','51.90','916.90','人民币玖佰壹拾陆元玖角'] if large else ['6','35.10','620.10','人民币陆佰贰拾元壹角']
    d=dict(name='冬日市集 · 五点位' if large else '冬日市集 · 双点位',agreed='6',meta=dict(zip(META,meta)))
    for k,items in zip(HEAD,[PLAN,PRICES,QUOTE]):
        d[k]=[dict(zip(HEAD[k],line),_row=i+2) for i,line in enumerate(items[:n])]
    return d
def safe_cell(x):
    v=str(x)
    if re.fullmatch(r'-[0-9]+(?:\.[0-9]+)?',v):return v
    if v.lstrip().startswith(('=','+','-','@','＝','＋','－','＠')) or v.startswith(('\t','\n','\r')):v="'"+v
    return v
def csv_text(headers,data):
    out=io.StringIO(newline='')
    writer=csv.writer(out,quoting=csv.QUOTE_ALL)
    for row in [headers,*data]:writer.writerow([safe_cell(x) for x in row])
    return '\ufeff'+out.getvalue()
def export(doc,k,empty=False):
    fields=HEAD[k]
    header=list(fields.values())
    if k=='quote':header+=list(META.values())
    body=[]
    if not empty:
        for i,r in enumerate(doc[k]):
            row=[r.get(x,'') for x in fields]
            if k=='quote':row+=[doc['meta'][x] if i==0 else '' for x in META]
            body.append(row)
    return csv_text(header,body)
if __name__=='__main__':
    from pathlib import Path
    path=Path('样表')
    path.mkdir(exist_ok=True)
    for k,label in zip(HEAD,['点位计划','单价表','待核报价']):
        for mode,large in [('示例',False),('多点',True),('模板',False)]:
            (path/(mode+label+'.csv')).write_bytes(export(sample(large),k,mode=='模板').encode())

