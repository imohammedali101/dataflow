"""Fill an empty test copy with the 1,000 generated files (collection bulk) and, if asked, 80 others (collection sealed). Vectors calculated before are reused; pass 'new' to calculate them again."""
from kgt import *
def wait():
    for _ in range(240):
        if running(): return
        time.sleep(.5)
wait(); [kg('collection',c) for c in('bulk','sealed','pictures')]; t=time.time()
if 'new' not in sys.argv: print(sh('docker','run','--rm','--network','none','--user','0','-v',P+'_data:/data','-v','rfprobe_store:/store:ro','kg-core:dev','python','-c',"import apsw,time\nc=apsw.Connection('/data/kg.db'); c.set_busy_timeout(60000); c.execute(\"ATTACH 'file:/store/vecs_seed.db?immutable=1' AS s\") if 0 else None\ns=apsw.Connection('file:/store/vecs_seed.db?immutable=1',flags=apsw.SQLITE_OPEN_READONLY|apsw.SQLITE_OPEN_URI); R=s.execute('SELECT * FROM vecs').fetchall(); c.execute('BEGIN IMMEDIATE'); c.executemany('INSERT OR IGNORE INTO vecs VALUES(?,?,?)',[(a,b,v if len(v)==388 else v+__import__('zlib').crc32(v).to_bytes(4,'little')) for a,b,v in R]); c.execute('COMMIT'); print(len(R),'vectors reused')"))
print(take('/store/bulk1000','bulk','D:/test/bulk1000')); 
if 'sealed' in sys.argv: print(take('/store/bench205','sealed','D:/test/sealed'))
print(take('/store/charts','pictures','D:/test/charts'))
print('settled after',settle(),'s, in all',round(time.time()-t),'s'); [(kg('delete',h),kg('purge',h)) for h, in sql("SELECT handle FROM docs WHERE title='_key.json'")]; print(kg('status')); print(kg('problems'))
