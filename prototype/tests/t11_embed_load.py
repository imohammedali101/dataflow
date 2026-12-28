"""Keeps the passage side of the embedding front-end busy with 8 passages per request, as RAGFlow does. Stores nothing. args: seconds"""
import sys,time,json; sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
k=db().cursor(); T=[r[0] for r in q(k,"SELECT search_text FROM chunks ORDER BY CHAR_LENGTH(search_text) DESC LIMIT 400")]; end=time.time()+float(sys.argv[1]); n=i=0
while time.time()<end: r=httpx.post('http://embedgw:80/v1/embeddings' if len(sys.argv)<3 else sys.argv[2],json=dict(model='kg-embed',input=T[i:i+8]),timeout=300); assert r.status_code==200,r.text; n+=8; i=(i+8)%392
print('passages',n)
