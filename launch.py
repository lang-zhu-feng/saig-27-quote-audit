# 双击启动。只在当前服务和当前目录匹配时复用。
from pathlib import Path
import hashlib,os,sys,webbrowser,http.client,json,runpy
n=27
entry="server.py"
port=int(os.environ.get("PORT",8600+n))
audit='--audit' in sys.argv
pages=[('?view=audit', 'auditor')] if audit else [('', 'reviewer')]

root=Path(__file__).resolve().parent
os.chdir(root)
store=Path(os.environ.get('SAIG_DATA',root/'runtime'))
base='http://127.0.0.1:'+str(port)+'/'
def request(path):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
    try:
        c.request('GET','/'+path)
        r=c.getresponse()
        if r.status!=200:raise ValueError()
        return r.read()
    finally:c.close()
def start():
    headless=bool(os.getenv('SAIG_HEADLESS')) or os.getenv('SAIG_NO_OPEN')=='1'
    try:
        index=request('')
        if index!=(root/'index.html').read_bytes():raise ValueError()
        if entry=='server.py':
            data=json.loads(request('health'))
            version=json.loads(request('capabilities'))
            if version.get('workflow')!=3 or version.get('store')!=hashlib.sha256(str(store.resolve()).encode()).hexdigest():raise ValueError()
            if not data.get('ok') or data.get('project')!=n:raise ValueError()
    except ConnectionRefusedError:
        print(f'正在启动第 {n} 题，服务运行期间请保留此窗口。',flush=True)
        sys.argv=[entry]+([] if headless else ['--open'])+(['--audit'] if audit else [])
        runpy.run_path(str(root/entry),run_name='__main__')
        return
    except Exception:
        sys.exit(f'端口 {port} 已有旧版、不同数据目录或服务无响应。请核对原窗口，保存后手动重启。')
    print(f'第 {n} 题已运行，正在复用 {base}',flush=True)
    for path,role in pages:
        url=base+path
        if not headless and not webbrowser.open_new_tab(url):
            sys.exit('浏览器未打开。请检查系统默认浏览器，再次双击启动。')
    print('已核对入口数量',len(pages))
if __name__=='__main__':start()
