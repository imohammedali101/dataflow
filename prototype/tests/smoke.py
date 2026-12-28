import sys,json; sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
c=db(); k=c.cursor(); k.execute("DELETE FROM users WHERE name IN('smoke','nobody')"); u,t=mkuser(k,'smoke'); k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',1,'*',1)",(u,)); _,t2=mkuser(k,'nobody'); k.execute('UPDATE policy_rev SET rev=rev+1')
r=Raw(t); print([x['name'] for x in r.send('tools/list',{}).json()['result']['tools']])
for s in ('How long must batch records be kept?','চুক্তির কাজ কবে শেষ করতে হবে?','budget Khulna spent','ছুটি নীতি'):
    y=r.tool('search',query=s,limit=3); print('\n##',s,round(r.ms),'ms',y.get('error','')); [print('  -',e['title'],'v',e['version'],e['text_source'],json.dumps(e['where'],ensure_ascii=False)[:110],'|',e['text'][:110].replace('\n',' / ')) for e in y.get('results',[])]
e=r.tool('search',query='batch records six years',limit=1)['results'][0]
print('\nquote',r.tool('verify_quote',evidence_id=e['evidence_id'],quote=e['text'][:40])); print('list',[d['title'] for d in r.tool('list_documents')['documents']][:20])
n=Raw(t2); print('no grants:',n.tool('search',query='batch records six years'),n.tool('fetch',evidence_id=e['evidence_id']),n.tool('fetch',evidence_id='a'*26))
