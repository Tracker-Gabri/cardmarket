import sys,time,os,urllib.request,urllib.error
from datetime import date,timedelta
out=sys.argv[1];giorni=[];d=date(2024,2,8)
while d<=date(2026,12,24): giorni.append(d);d+=timedelta(7)
time.sleep(660);ok=0;bad=[]  # pausa dopo il 429
for d in reversed(giorni):
    if any(os.path.exists(f'{out}/{d+timedelta(k)}.7z') for k in(0,1)): continue
    for x in(d,d+timedelta(1)):
        try:
            b=urllib.request.urlopen(urllib.request.Request(f'https://tcgcsv.com/archive/tcgplayer/prices-{x}.ppmd.7z',headers={'User-Agent':'CartePrezzi/1.0'}),timeout=120).read()
            assert b[:2]==b'7z'; open(f'{out}/{x}.7z','wb').write(b);ok+=1;time.sleep(8);break
        except urllib.error.HTTPError as e:
            bad.append((str(x),e.code))
            if e.code==429:
                if sum(c==429 for _,c in bad)>2: print('troppi 429, mi fermo',ok,bad);sys.exit(1)
                time.sleep(900);break
            time.sleep(8)
        except Exception as e: bad.append((str(x),str(e)));time.sleep(30)
print(ok,'ok',bad)
