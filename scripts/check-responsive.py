"""Responsive and functional browser smoke check (ChromeDriver, standard library)."""
import functools, http.server, json, shutil, socket, subprocess, tempfile, threading, time, urllib.request
from pathlib import Path
from contextlib import closing
def port():
    with closing(socket.socket()) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]
def request(url, payload=None, method=None):
    req=urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method=method)
    with urllib.request.urlopen(req,timeout=35) as r:
        return json.load(r).get('value')
def wait(fn,seconds=12):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            v=fn()
            if v:return v
        except (OSError,ValueError):pass
        time.sleep(.2)
    raise AssertionError('Browser condition timed out')
driver=shutil.which('chromedriver')
chrome=shutil.which('google-chrome') or shutil.which('chromium')
if not driver or not chrome:
    print('::warning::Chrome/ChromeDriver unavailable; browser tests skipped')
    raise SystemExit(0)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(Path('zainab').resolve())))
threading.Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(port())
proc=subprocess.Popen([driver,'--port='+base.rsplit(':',1)[1]],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
session=None
try:
    wait(lambda:request(base+'/status'))
    result=request(base+'/session',{'capabilities':{'alwaysMatch':{'browserName':'chrome','pageLoadStrategy':'eager','goog:chromeOptions':{'binary':chrome,'args':['--headless=new','--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required','--disable-background-networking']}}}})
    session=base+'/session/'+result['sessionId']
    def js(script,*args):
        return request(session+'/execute/sync',{'script':script,'args':list(args)})
    def viewport(w,h):
        request(session+'/goog/cdp/execute',{'cmd':'Emulation.setDeviceMetricsOverride','params':{'width':w,'height':h,'deviceScaleFactor':1,'mobile':False}})
    request(session+'/timeouts',{'pageLoad':30000,'script':20000})
    for w,h in [(320,700),(390,844),(768,1024),(1440,900)]:
        viewport(w,h)
        request(session+'/url',{'url':'http://127.0.0.1:'+str(server.server_port)+'/index.html'})
        wait(lambda:js("return document.body.dataset.release==='2.0.0' && document.querySelector('.hero-portrait img').complete && document.querySelector('.hero-portrait img').naturalWidth>0 && document.querySelector('.about-photo img').naturalWidth>0"))
        dimensions=js("return {width:innerWidth,scroll:document.documentElement.scrollWidth,tracks:document.querySelectorAll('.track').length,hero:document.querySelector('.hero').getBoundingClientRect().height}")
        if dimensions['scroll']>w+1:
            print('Overflow candidates:',js("return Array.from(document.querySelectorAll('body *')).map(e=>({tag:e.tagName,cls:typeof e.className==='string'?e.className:'svg',left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right,width:e.getBoundingClientRect().width})).filter(e=>e.width>0&&(e.right>innerWidth+1||e.left< -1)).slice(0,25)"))
        assert dimensions['width']==w and dimensions['scroll']<=w+1 and dimensions['tracks']==3, (w,dimensions)
        if w<=600:
            js("document.querySelector('.mobile-menu').click()")
            assert js("return document.getElementById('nav').classList.contains('open')")
            js("document.querySelector('.mobile-menu').click()")
        print('Responsive viewport passed:',w,h,dimensions)
    js("document.querySelector('[data-track=dawn] [data-play]').click()")
    wait(lambda:js("return !document.getElementById('audio-dawn').paused && document.getElementById('audio-dawn').currentTime>0"))
    js("const e=document.querySelector('[data-track=dawn] .seek');e.value=5;e.dispatchEvent(new Event('input',{bubbles:true}))")
    wait(lambda:js("return Math.abs(document.getElementById('audio-dawn').currentTime-5)<2"))
    js("document.querySelector('[data-track=dagestan] [data-play]').click()")
    wait(lambda:js("return document.getElementById('audio-dawn').paused && !document.getElementById('audio-dagestan').paused"))
    js("document.querySelector('[data-track=dagestan] [data-play]').click()")
    assert js("return document.getElementById('audio-dagestan').paused")
    js("document.querySelector('[data-track=dawn] .favorite').click()")
    assert js("return document.querySelector('[data-track=dawn] .favorite').getAttribute('aria-pressed')==='true'")
    js("document.querySelector('[data-track=dawn] .more').click()")
    assert js("return !document.getElementById('menu-dawn').hidden")
    js("document.querySelector('[data-catalog]').click()")
    assert js("return document.getElementById('catalog').open")
    js("document.getElementById('catalog').close();document.querySelector('[data-book]').click()")
    assert js("return document.getElementById('booking').open")
    print('Browser checks passed: four widths, audio play/pause, seeking, exclusive playback, favorites, menus, booking.')
finally:
    if session:
        try:request(session,method='DELETE')
        except Exception:pass
    proc.terminate()
    server.shutdown()
