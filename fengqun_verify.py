import urllib.request
try:
    html=urllib.request.urlopen("http://127.0.0.1:8787/",timeout=5).read().decode("utf-8","ignore")
    print("STATUS 200 len",len(html))
    print("茶叶",html.count("茶叶"),"蜂蜜积分",html.count("蜂蜜积分"),"蜂群积分",html.count("蜂群积分"),"蜂群互联",html.count("蜂群互联"))
except Exception as e:
    print("NOT_RUNNING",e)
