"""新规则的最小反例。只由本题隔离复测启动。"""
from samples import sample
from engine import audit,correct

count=0
def check(change,code,field,action=True):
    global count
    doc=sample()
    change(doc)
    result=audit(doc)
    direct=[f for f in result['findings'] if f['kind']!='联动']
    assert len(direct)==1 and direct[0]['code']==code and direct[0]['field']==field,(code,result['findings'])
    item=direct[0]
    assert bool(item['action'])==action
    if action:
        correct(doc,result['findings'].index(item),result)
        assert not audit(doc)['findings'],doc
    count+=1

check(lambda d:d['quote'][0].update(qty='0'),'数量异常','qty')
check(lambda d:d['quote'][0].update(qty='3'),'数量偏差','qty')
check(lambda d:d['quote'][0].update(net='477'),'行金额不符','net')
check(lambda d:d['quote'][0].update(dim='cm'),'规格不符','dim')
check(lambda d:d['quote'][0].update(point='A10'),'疑似点位号错录','point',False)
check(lambda d:d['quote'][0].update(sku='GB'),'疑似物料码错录','sku',False)
check(lambda d:d['quote'][0].update(material='纸板'),'材质不符','material')
check(lambda d:d['quote'][0].update(price=''),'报送单价异常','price')
check(lambda d:d['prices'][0].update(price=''),'价表异常','price',False)
check(lambda d:d['plan'][0].update(qty='-1'),'计划异常','qty',False)
check(lambda d:d['meta'].update(total='620.11'),'合计不符','total')
check(lambda d:d['meta'].update(rate='7'),'税率不符','rate')
check(lambda d:d['meta'].update(capital='格式错'),'大写格式错误','capital')
check(lambda d:d['quote'][0].update(unit='块'),'计价单位不符','unit')
doc=sample()
doc['quote'][0].update(price='81',net='486')
doc['meta'].update(tax='35.46',total='626.46',capital='人民币陆佰贰拾陆元肆角陆分')
result=audit(doc)
assert [x['code'] for x in result['findings'] if x['kind']!='联动']==['单价偏差']
doc=sample()
doc['quote'].append(dict(doc['quote'][0],line='M003',_row=7,qty='1',net='240.00'))
issue=next(x for x in audit(doc)['findings'] if x['code']=='数量偏差')
assert not issue['action'] and issue['trace']['quote']==[2,7]
doc=sample(True)
doc['quote']=[x for x in doc['quote'] if x['point']!='A01']
result=audit(doc)
assert len([f for f in result['findings'] if f['kind']!='联动'])==1 and result['findings'][0]['trace']['plan']==[2,7]
correct(doc,0,result)
assert audit(doc)['findings']==[]
print('PASS',count,'组单根因及字段定位，报价连锁变化、分批数量和整点多物料补录')
