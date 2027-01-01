import py_compile, urllib.request
py_compile.compile('prismos-recovery/server.py', doraise=True)
app=open('prismos-recovery/frontend/js/app.js',encoding='utf-8').read()
api=open('prismos-recovery/frontend/js/api.js',encoding='utf-8').read()
css=open('prismos-recovery/frontend/styles.css',encoding='utf-8').read()
print('checkinBtnHtml inserts:', app.count('${checkinBtnHtml()}'))
print('bindCheckinBtn calls:', app.count('bindCheckinBtn();'))
print('pollFeedNew interval:', 'pollFeedNew(); }, 45000' in app)
print('loadHealthStats in ticker:', 'loadTicker(); loadHealthStats();' in app)
print('api checkin export:', api.count('export const checkin'))
print('css btn-checkin:', '.btn-checkin' in css)
try:
    print('home status:', urllib.request.urlopen('http://127.0.0.1:8787/',timeout=5).status)
    js=urllib.request.urlopen('http://127.0.0.1:8787/js/app.js',timeout=5).read().decode('utf-8','ignore')
    print('served app.js has poll:', 'pollFeedNew' in js, len(js))
except Exception as e:
    print('home fetch:', e)
