import sys,json,glob,os
sys.path.insert(0,sys.argv[1]+'/scripts')
import storico,prezzi
for slug,g in(('pokemon',6),('yugioh',3)):
    a=storico.carica(slug); n=0
    validi=set(a['ids'].tolist())
    for f in sorted(glob.glob(f'{sys.argv[2]}/{g}_*.json')):
        d=json.load(open(f,encoding='utf8')); L=[x for x in d['priceGuides'] if x['idProduct'] in validi]
        giorno=int(d['createdAt'][:10].replace('-',''))
        if giorno in a['giorni'].tolist(): continue
        v=[prezzi.prezzi_cm(x) for x in L]
        a=storico.aggiungi(a,giorno,[x['idProduct'] for x in L],{'l':[storico.cent(x[0]) for x in v],'t':[storico.cent(x[1]) for x in v]}); n+=1
    a=storico.sfoltisci(a); storico.salva(slug,a); print(slug,n,'giorni aggiunti',len(a['giorni']),a['giorni'][:4],a['giorni'][-3:],os.path.getsize(storico.ARCHIVIO/f'{slug}.npz')//1024,'KB')
