"""人民币大写的双向转换。以整数分为接口。"""
import re
DIGITS='零壹贰叁肆伍陆柒捌玖'
UNITS=('','拾','佰','仟')
GROUPS=('','万','亿','万亿')
LIMIT=10**18

def section(n):
    text=''
    zero=False
    for i in range(3,-1,-1):
        digit=n//(10**i)%10
        if digit:
            if zero:text+='零'
            text+=DIGITS[digit]+UNITS[i]
            zero=False
        elif text:zero=True
    return text

def upper(cents):
    if type(cents)!=int or not 0<=cents<LIMIT:
        raise ValueError('金额超出可核对范围')
    whole,fraction=divmod(cents,100)
    j,f=divmod(fraction,10)
    text=''
    gap=False
    for i in range(3,-1,-1):
        n=whole//(10000**i)%10000
        if n:
            if text and (gap or n<1000):text+='零'
            text+=section(n)+GROUPS[i]
            gap=False
        elif text:gap=True
    text='人民币'+(text or '零')+'元'
    if j:text+=DIGITS[j]+'角'
    elif whole and f:text+='零'
    if f:text+=DIGITS[f]+'分'
    if not fraction:text+='整'
    return text

def read_section(s):
    value,digit=0,0
    for ch in s:
        if ch in DIGITS:digit=DIGITS.index(ch)
        else:
            value+=digit*10**UNITS.index(ch)
            digit=0
    return value+digit

def read_group(s):
    if '万' in s:
        left,right=s.split('万')
        return read_section(left)*10000+read_section(right)
    return read_section(s)

def parse_upper(raw):
    if not isinstance(raw,str):raise ValueError('大写缺失')
    s=re.sub(r'\s','',raw).replace('圆','元').replace('正','整')
    s=s.removeprefix('人民币')
    m=re.fullmatch(r'([零壹贰叁肆伍陆柒捌玖拾佰仟万亿]+)元(?:整|(?:([壹贰叁肆伍陆柒捌玖])角)?零?(?:([壹贰叁肆伍陆柒捌玖])分)?整?)',s)
    if not m:raise ValueError('大写格式无法识别')
    integer,j,f=m.groups()
    trillions=0
    if '万亿' in integer:
        top,integer=integer.split('万亿')
        trillions=read_section(top)*10**12
    if '亿' in integer:
        before,after=integer.split('亿')
        value=read_group(before)*100000000+read_group(after)
    else:value=read_group(integer)
    cents=(value+trillions)*100+DIGITS.index(j or '零')*10+DIGITS.index(f or '零')
    canonical=upper(cents).removeprefix('人民币')
    if s!=canonical and not (j and not f and s==canonical+'整'):
        raise ValueError('大写格式或补零错误')
    return cents


