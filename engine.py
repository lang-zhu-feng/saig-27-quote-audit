"""未税物料核算、点位和报价的独立对账。"""
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from collections import defaultdict
from money import parse_upper, upper, LIMIT
from base import need, Problem
import re, copy

HEAD={
 'plan':dict(point='点位号',sku='物料码',material='材质',w='宽',h='高',dim='尺寸单位',qty='数量',unit='计价单位'),
 'prices':dict(sku='物料码',material='材质',unit='计价单位',price='未税单价',version='价表版本'),
}
HEAD['quote']=dict(line='明细号',**HEAD['plan'],price='报送单价',net='行未税额')
HEAD['plan']['place']='安装位置'
META=dict(rate='报送税率%',tax='原税额',total='原含税合计',capital='原大写')
UNITS={'㎡':'㎡','平米':'㎡','平方米':'㎡','m²':'㎡','m2':'㎡','块':'块','件':'件','套':'套','张':'张','个':'个','台':'台','面':'面'}
LENGTH={'m':1000,'cm':10,'mm':1,'米':1000,'厘米':10,'毫米':1}
def val(s,maximum=10**10,scale=2,zero=True):
    s=str(s).strip()
    if not re.fullmatch(r'\d{1,16}'+(rf'(?:\.\d{{1,{scale}}})?' if scale else ''),s):raise ValueError('需为非负数且小数位不超限')
    v=D(s)
    if v>maximum or (not zero and not v):raise ValueError('数值超出范围')
    return v

def money(v):return f'{v:.2f}' if v is not None else '待核'
def plain(v):return format(v.normalize(),'f') if v is not None else ''
def rounded(v):return v.quantize(D('0.01'),rounding=ROUND_HALF_UP)
def baseunit(s):return UNITS.get(s,s)
def dimensions(r):
    if not r['w'] and not r['h'] and baseunit(r['unit'])!='㎡':
        if r['dim'] and r['dim'] not in LENGTH:raise ValueError('尺寸单位异常')
        return ('','')
    factor=LENGTH.get(r['dim'])
    if not factor:raise ValueError('尺寸单位必须是 mm、cm 或 m')
    return tuple(val(r[x],1000000,4,False)*factor for x in ('w','h'))

def key(r):
    return (r['point'],r['sku'],r['material'],*dimensions(r))
def calc(r,price):
    n=val(r['qty'],1000000,0,False)
    w,h=dimensions(r)
    area=w*h*n/1000000 if w else None
    amount=price*(area if baseunit(r['unit'])=='㎡' else n)
    if amount>=10**16:raise ValueError('金额超出上限')
    return plain(area),rounded(amount)
def total(sub,rate):
    if sub is None or rate is None:return None
    tax=rounded(sub*rate/100)
    gross=sub+tax
    need(gross<10**16,'合计超出可核对范围')
    return dict(sub=money(sub),tax=money(tax),total=money(gross),rate=plain(rate),capital=upper(int(gross*100)))

def audit(doc):
  with localcontext() as ctx:
    ctx.prec=60
    return _audit(doc)

def _audit(doc):
    plan,prices,quote,meta=[doc[k] for k in ('plan','prices','quote','meta')]
    try:rate=val(doc['agreed'],100,4)
    except ValueError:raise Problem('约定税率须为 0 至 100，最多四位小数')
    findings=[];lines=[];fixed=[];used=set()
    target_table='prices';row_number=None
    refs={};origins={};matches_by_key=defaultdict(list);uncertain=set();context={}
    def trace(k):
        item=idx[k]
        return dict(plan=[origins[k]],prices=[refs[(k[1],k[2],item['unit'])]])
    def issue(code,where,original,wanted,basis,kind='差异'):
        try:delta=plain(val(original,10**16,4)-val(wanted,10**16,4))
        except Exception:delta=''
        col={'计价单位不符':'unit','单价偏差':'price','重复明细':'line','数量异常':'qty','数量偏差':'qty','报送单价异常':'price','规格不符':'w','材质不符':'material','行金额不符':'net','税率不符':'rate','价表异常':'price','版本混用':'version','明细号缺失':'line'}.get(code,'point')
        if target_table=='meta' and code!='税率不符':col='capital' if '写' in code else 'tax' if '税额' in code else 'total'
        if code in ('整点缺失','漏料','缺价','计划异常'):col='point'
        action=''
        if code in ('计价单位不符','单价偏差','行金额不符','报送单价异常','规格不符','材质不符'):action='按基准改此行'
        if code=='报送单价异常' and wanted=='有效单价':action=''
        if code in ('数量偏差','数量异常') and len(context.get('quote',[]))==1:action='按计划改数量'
        if code in ('整点缺失','漏料'):action='补齐缺少的物料'
        if code in ('大小写冲突','大写格式错误','大写偏离基准','税率不符','税额不符','合计不符'):action='按基准改此项'
        if code=='重复明细' and any(all(q[c]==r[c] for c in HEAD['quote']) for q in quote[:qi]):action='移除相同重复行'
        links={**context}
        if target_table=='meta':
            links={'quote':[doc.get('metaRows',{}).get(col,quote[0]['_row'] if quote else 2)]}
        elif row_number is not None:links.setdefault(target_table,[row_number])
        findings.append(dict(trace=links,source=target_table,row=row_number,field=col,action=action,code=code,where=where,raw=str(original) or '空',expected=str(wanted) or '空',delta=delta,basis=basis,kind=kind))
    def loc(r):return r['point']+' / '+r['sku']+' · 第 '+str(r['_row'])+' 行'
    idx={};by_item=defaultdict(list);ref={};versions=set();base_ok=True;target=D(0)
    for target_table,label in [('plan','点位计划'),('prices','单价表')]:
        if not doc[target_table]:
            issue('基准不完整',label,'空','至少一行','未提供依据','基准');base_ok=False
    target_table='prices'
    def baseline_errors(row,kind):
        problems={}
        required=('sku','material','version') if kind=='prices' else ('point','sku','material')
        for f in required:
            if not row[f]:problems[f]='请填写'+HEAD[kind][f]
        if baseunit(row['unit']) not in UNITS:problems['unit']='请填 ㎡、块、件、套、张、个、台或面'
        if kind=='prices':
            try:val(row['price'])
            except ValueError:problems['price']='0 至 10000000000 元，最多 2 位小数'
        else:
            try:val(row['qty'],1000000,0,False)
            except ValueError:problems['qty']='1 至 1000000 的整数'
            need_size=baseunit(row['unit'])=='㎡' or row['w'] or row['h']
            if need_size:
                for f in ('w','h'):
                    try:val(row[f],1000000,4,False)
                    except ValueError:problems[f]='正数且不超过 1000000，最多 4 位小数'
            if (need_size or row['dim']) and row['dim'] not in LENGTH:
                problems['dim']='请填 mm、cm 或 m'
        for f,how in problems.items():
            issue('价表异常' if kind=='prices' else '计划异常',
                ('价格第 '+str(row['_row'])+' 行') if kind=='prices' else loc(row),
                row[f],how,HEAD[kind][f]+'填写不符合要求','基准')
            findings[-1]['field']=f
        return problems
    for r in prices:
        row_number=r['_row']
        if baseline_errors(r,'prices'):
            base_ok=False
            continue
        signature=(r['sku'],r['material'],baseunit(r['unit']))
        try:
            if signature in ref:raise ValueError('与第 '+str(refs[signature])+' 行的物料、材质和单位相同，请保留唯一价格')
            versions.add(r['version'])
            ref[signature]=val(r['price']);refs[signature]=row_number
        except ValueError as ex:
            field=next((f for f in HEAD['prices'] if not r[f]),'unit' if signature[2] not in UNITS else 'price')
            issue('价表异常','价格第 '+str(r['_row'])+' 行',r[field],str(ex),ex.args[0],'基准')
            findings[-1]['field']=field
            if signature in refs:findings[-1]['trace']['prices']=[refs[signature],row_number]
            base_ok=False
    row_number=None
    if len(versions)>1:
        row_number=next(r['_row'] for r in prices if r['version']!=prices[0]['version'])
        issue('版本混用','单价表','、'.join(sorted(versions)),'同一价表版本','采购基准','基准');base_ok=False
    target_table='plan'
    for ix,r in enumerate(plan):
        row_number=r['_row']
        if baseline_errors(r,'plan'):
            base_ok=False
            continue
        try:
            k=key(r)
            if not all(k[:3]) or k in idx:raise ValueError('点位、物料、材质和规格组合须完整且唯一')
            unit=baseunit(r['unit'])
            if unit not in UNITS:raise ValueError('计价单位不支持')
            price=ref.get((r['sku'],r['material'],unit))
            if price is None:
                issue('缺价',loc(r),'无有效价','补充定价',r['material']+' / '+unit,'基准')
                base_ok=False;continue
            area,net=calc(r,price)
            item=dict({k:v for k,v in r.items() if k!='place'},line='M%03d'%(ix+1),unit=unit,price=money(price),net=money(net),_row=ix+2)
            fixed.append(item);idx[k]=item;by_item[k[:2]].append(k)
            origins[k]=r['_row']
            lines.append(dict(**item,place=r.get('place',''),area=area,source=r['_row'],priceRow=refs[(k[1],k[2],unit)],quoteRows=matches_by_key[k]))
            target+=net
        except ValueError as ex:
            issue('计划异常',loc(r),str(ex),'检查设计原表','点位基准','基准');base_ok=False
            field=next((f for f in ('point','sku','material','unit','qty') if not r[f]),'point')
            if baseunit(r['unit']) not in UNITS:field='unit'
            elif '尺寸单位' in str(ex):field='dim'
            else:
                for f in ('qty','w','h'):
                    if f!='qty' and not (r['w'] or r['h'] or baseunit(r['unit'])=='㎡'):continue
                    try:val(r[f],1000000,0 if f=='qty' else 4,False)
                    except ValueError:field=f;break
            findings[-1]['field']=field
    wanted=total(target,rate) if base_ok else None
    received=defaultdict(int);seen=set();actual=D(0);actual_ok=bool(quote);reported=[]
    points={r['point'] for r in quote}
    # 仅用未被精确匹配的唯一候选指出疑似抄错项，禁止自动改点位。
    covered=set()
    for q in quote:
        try:covered.add(key(q))
        except ValueError:pass
    candidates={}
    if base_ok:
        for q in quote:
            try:subject=key(q)
            except ValueError:continue
            if subject not in idx:
                choices=[k for k in idx if k not in covered and sum(x!=y for x,y in zip(k,subject))==1]
                if len(choices)==1:candidates[q['_row']]=choices[0]
    target_table='quote'
    for qi,r in enumerate(quote):
        row_number=r['_row']
        location=loc(r);qty=None;net=None;area='';context={};start=len(findings)
        dupe=bool(r['line']) and r['line'] in seen
        if dupe:issue('重复明细',location,r['line'],'删除重复行或更正编号','同一批次明细号须唯一')
        if not r['line']:issue('明细号缺失',location,'','填写编号','分批明细需独立编号')
        seen.add(r['line'])
        try:qty=int(val(r['qty'],1000000,0,False))
        except ValueError:pass
        try:price=val(r['price'])
        except ValueError:
            price=None
        try:k=key(r)
        except ValueError:k=(r['point'],r['sku'],r['material'],None,None)
        observed=k
        if k not in idx:
            matches=by_item.get(k[:2],[])
            same=[m for m in matches if m[2]==k[2]]
            candidate=candidates.get(row_number)
            if candidate and list(candidates.values()).count(candidate)==1 and not matches and k[:2]!=candidate[:2]:
                pos=0 if k[0]!=candidate[0] else 1
                issue('疑似点位号错录' if not pos else '疑似物料码错录',location,k[pos],candidate[pos],'仅一个未匹配计划行相符，请核实后手改')
                findings[-1]['field']='sku' if pos else 'point'
                k=candidate
            elif len(same)==1 or len(matches)==1 or (candidate and candidate[:2]==k[:2] and list(candidates.values()).count(candidate)==1):
                kk=candidate if candidate and candidate[:2]==k[:2] else same[0] if len(same)==1 else matches[0];expected=idx[kk]
                if k[2]!=kk[2]:issue('材质不符',location,k[2],kk[2],'设计计划')
                if k[3:]!=kk[3:] and not (kk[3:]==('','') and not r['w'] and not r['h'] and baseunit(r['unit'])!=expected['unit']):issue('规格不符',location,r['w']+'×'+r['h']+r['dim'],expected['w']+'×'+expected['h']+expected['dim'],'设计计划')
                k=kk
            elif base_ok:issue('计划外明细',location,r['material'],'复核点位与物料码','不存在唯一匹配的计划行')
        if k in idx:
            expected=idx[k];used.add(k)
            matches_by_key[k].append(row_number)
            context=trace(k)
            for problem in findings[start:]:
                problem['trace'].update(context)
                if problem['code']=='重复明细':
                    problem['trace']['quote']=[next(q['_row'] for q in quote[:qi] if q['line']==r['line']),row_number]
                if problem['code']=='规格不符':
                    problem['field']='w'
                    if r['dim'] not in LENGTH:
                        problem['field']='dim'
                    elif observed[3] is None:
                        try:val(r['w'],1000000,4,False)
                        except ValueError:pass
                        else:problem['field']='h'
                    elif observed[3]==k[3]:problem['field']='h'
                    elif observed[4]!=k[4] and r['w'] and r['h'] and any(
                        (D(r['w'])*factor,D(r['h'])*factor)==k[3:] for factor in (1,10,1000)
                    ):problem['field']='dim'
            if dupe or qty is None:uncertain.add(k)
            if not dupe and qty is not None:received[k]+=qty
            if baseunit(r['unit'])!=expected['unit']:
                issue('计价单位不符',location,r['unit'],expected['unit'],'价格表及计划')
            if price is not None and price!=D(expected['price']):issue('单价偏差',location,r['price'],expected['price'],'未税价表 '+next(iter(versions)))
        if price is None:issue('报送单价异常',location,r['price'],idx[k]['price'] if k in idx else '有效单价','报价明细')
        if qty is None:issue('数量异常',location,r['qty'],'正整数','报送数量')
        try:
            if price is None or baseunit(r['unit']) not in UNITS:raise ValueError()
            area,net=calc(r,price);actual+=net
        except ValueError:
            actual_ok=False
            if k not in idx or (qty and price is not None and baseunit(r['unit'])==idx[k]['unit']):
                issue('明细无法复算',location,'字段异常','检查单价、尺寸与单位','报送明细','联动')
        try:line_net=val(r['net'],10**16)
        except ValueError:line_net=None
        if net is not None and line_net!=net:
            issue('行金额不符',location,r['net'],money(net),'报送数量与单价重算','联动' if len(findings)>start else '差异')
            if len(findings)>start+1:findings[-1]['action']=''
        if dupe and findings[start]['action']:
            del findings[start+1:]
        reported.append(dict(**r,area=area,recalc=money(net)))
    for problem in findings:
        if problem['code']=='数量异常':
            ns=problem['trace'].get('plan',[])
            if ns:
                kk=next(k for k in idx if origins[k]==ns[0])
                if len(matches_by_key[kk])==1:
                    problem.update(expected=idx[kk]['qty'],action='按计划改数量')
    missed=set()
    for k,r in idx.items():
        target_table='plan' if k not in used else 'quote'
        context=trace(k)
        if k in used:context['quote']=matches_by_key[k]
        row_number=origins[k] if k not in used else matches_by_key[k][0]
        if k not in used:
            point=r['point']
            if point not in points:
                if point not in missed:
                    related=[x for x in lines if x['point']==point]
                    context={'plan':[x['source'] for x in related],'prices':sorted({x['priceRow'] for x in related})}
                    issue('整点缺失',point,'无报价','补齐 '+str(len(related))+' 行物料','设计点位清单')
                missed.add(point)
            else:issue('漏料',point+' / '+r['sku'],'无明细',r['material']+' × '+r['qty'],'设计点位清单')
        elif k not in uncertain and received[k]!=int(r['qty']):
            for problem in findings:
                if problem['code']=='行金额不符' and problem['row'] in matches_by_key[k]:
                    problem.update(kind='联动',action='')
            issue('数量偏差',k[0]+' / '+k[1],received[k],r['qty'],'按同规格独立明细号汇总')
    def parse(field,limit=10**16,scale=2):
        try:return val(meta[field],limit,scale)
        except ValueError:return None
    target_table='meta';row_number=None;context={}
    oldrate=parse('rate',100,4)
    if oldrate!=rate:issue('税率不符','报价表头',meta['rate'],plain(rate),'约定税率 %')
    submitted=total(actual if actual_ok else None,oldrate)
    if wanted:
        for field,code in [('tax','税额不符'),('total','合计不符')]:
            if parse(field)!=D(wanted[field]):
                linked=oldrate!=rate or (submitted and parse(field)==D(submitted[field]))
                if field=='total' and parse('tax') is not None and parse('total')==D(wanted['sub'])+parse('tax'):linked=True
                issue(code,'报价表头',meta[field],wanted[field],'计划与约定税率重算','联动' if linked else '差异')
    if submitted:
        for field,code in [('tax','报送税额复算差异'),('total','报送合计复算差异')]:
            if parse(field)!=D(submitted[field]) and (not wanted or submitted[field]!=wanted[field]):
                issue(code,'报价表头',meta[field],submitted[field],'按报送行重算，连锁差额仅供核查','联动')
    parsed=None
    try:
        cents=parse_upper(meta['capital']);parsed=money(D(cents)/100)
        if parse('total')!=D(parsed):
            correct_capital=wanted and parsed==wanted['total']
            issue('大小写冲突','报价表头',meta['capital'],wanted['capital'] if wanted else money(parse('total')),'原大写解析为 '+parsed+'，小写为 '+meta['total'],'联动' if correct_capital else '差异')
            if correct_capital:findings[-1]['action']=''
        elif wanted and parsed!=wanted['total']:issue('大写偏离基准','报价表头',meta['capital'],wanted['capital'],'原大小写相符，仍偏离基准','联动')
    except ValueError:issue('大写格式错误','报价表头',meta['capital'],wanted['capital'] if wanted else '规范中文金额','无法可靠解析')
    if not base_ok:
        for problem in findings:
            if problem['code']=='缺价':
                if not prices:problem['kind']='联动'
                line=next(p for p in plan if p['_row']==problem['row'])
                nearby=[p['_row'] for p in prices if p['sku']==line['sku']]
                if nearby:problem['trace']['prices']=nearby
                if any(p['code']=='价表异常' and p['row'] in nearby for p in findings):problem['kind']='联动'
    if not wanted:
        for finding in findings:finding['action']=''
    # Optional room/zone is a human installation reference, never device geolocation.
    for problem in findings:
        planrows=problem['trace'].get('plan',[])
        problem['place']='、'.join(dict.fromkeys(p.get('place','') for p in plan if p['_row'] in planrows and p.get('place')))
        field=problem['field']
        problem['hint']={'unit':'㎡、块、件、套、张、个、台或面','qty':'1 至 1000000 的整数',
             'w':'正数，最多 4 位小数，宽高使用同一单位','h':'正数，最多 4 位小数，宽高使用同一单位',
             'price':'元 / 计价单位，非负数，最多 2 位小数','net':'元，按分四舍五入',
             'dim':'mm、cm 或 m','rate':'0 至 100，最多 4 位小数，不填 %',
             'tax':'元，整单计税后四舍五入到分','total':'元，未税合计加整单税额',
             'capital':'人民币大写，整元须写整或正','line':'同表内唯一的明细号',
             'version':'同一版次且不能为空'}.get(field,problem['basis'])
    return dict(wanted=wanted,submitted=submitted,findings=findings,parsed=parsed,lines=lines,reported=reported,fixed=fixed if wanted else [],version='、'.join(sorted(versions)),points=len({r['point'] for r in plan}))

def correct(doc,ordinal,stored):
    """重新核对不可变版本，按服务端判据只修所选异常。"""
    result=audit(doc)
    need(result['wanted'] and type(ordinal)==int and 0<=ordinal<len(result['findings']),'请核对基准与差异')
    item=result['findings'][ordinal]
    need(ordinal<len(stored['findings']) and item==stored['findings'][ordinal] and item['action'],'此项请人工定位修改')
    code=item['code'];field=item['field']
    if item['source']=='meta':
        doc['meta'][field]=result['wanted'][field]
    elif code in ('漏料','整点缺失'):
        lines=result['lines'];quote=doc['quote']
        point=next(line['point'] for line in lines if line['source']==item['row'])
        for line in lines:
            if line['source']!=item['row'] and (code!='整点缺失' or line['point']!=point):continue
            no=max([r['_row'] for r in quote]+[doc.get('rowMax',{}).get('quote',1)])+1
            ident='补'+str(no)
            while any(q['line']==ident for q in quote):ident+='补'
            row={key:line[key] for key in HEAD['quote']}
            quote.append(dict(row,_row=no,line=ident))
    else:
        row=next(q for q in doc['quote'] if q['_row']==item['row'])
        if code=='重复明细':doc['quote'].remove(row)
        else:
            if code=='规格不符':
                ref=next(x for x in result['lines'] if x['source']==item['trace']['plan'][0])
                for x in ('w','h','dim'):row[x]=ref[x]
            else:row[field]=item['expected']
            with localcontext() as ctx:
                ctx.prec=60
                try:row['net']=money(calc(row,val(row['price']))[1])
                except ValueError:pass
    return code+' · '+item['where']
