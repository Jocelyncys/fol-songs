"""Reads the playlists (by link, no sign-in) and writes songs.js. Run: python get_songs.py"""
import json,re,urllib.request,pathlib
PL={'w':'PLpIb6ZLhJvgF6Krgbk9EfT3bLWMxxLBFg','c':'PLpIb6ZLhJvgHG3iqsknYuVmAzK59OQeRv',
    'n':'PLpIb6ZLhJvgFleF-kuR2xhl1FEStFBCE8','m':'PLpIb6ZLhJvgFBbSCmFu_e_9i6Agk5qTvC'}
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140.0 Safari/537.36','Accept-Language':'en','Content-Type':'application/json'}
def get(u,d=None): return urllib.request.urlopen(urllib.request.Request(u,d and json.dumps(d).encode(),H),timeout=30).read().decode()
def walk(o):
    if isinstance(o,dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o,list):
        for v in o: yield from walk(v)
def songs(data):
    for o in walk(data):
        if 'playlistVideoRenderer' in o:
            r=o['playlistVideoRenderer']; yield r['videoId'],r['title']['runs'][0]['text'],r.get('lengthText',{}).get('simpleText','')
        elif 'lockupViewModel' in o:
            r=o['lockupViewModel']
            t=[x['text'] for x in walk(r.get('contentImage',{})) if isinstance(x.get('text'),str) and re.fullmatch(r'[\d:]+',x['text'])]
            yield r['contentId'],r['metadata']['lockupMetadataViewModel']['title']['content'],(t or [''])[0]
def token(data):
    return [o['continuationCommand']['token'] for o in walk(data) if 'token' in o.get('continuationCommand',{})]
out={}
for k,p in PL.items():
    h=get(f'https://www.youtube.com/playlist?list={p}&hl=en')
    data=json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>',h,re.S)[1])
    ver=re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"',h)[1]
    vis=re.search(r'"visitorData":"([^"]+)"',h)
    client={'clientName':'WEB','clientVersion':ver,'hl':'en',**({'visitorData':json.loads('"'+vis[1]+'"')} if vis else {})}
    got=[s for s in songs(data) if re.match(r'\d{3}',s[1].strip()) or k in 'nm']; seen={s[0] for s in got}
    while True:
        # A page can hold several "more" links, and only one is the playlist's. Later pages also mix in suggested videos, which have no number.
        for t in token(data):
            more=json.loads(get('https://www.youtube.com/youtubei/v1/browse?prettyPrint=false',{'context':{'client':client},'continuation':t}))
            n=[s for s in songs(more) if s[0] not in seen and re.match(r'\d{3}',s[1].strip())]
            print('  page',k,len(n),'new of',sum(1 for _ in songs(more)),list(more)[:8])
            if n: break
        else: break
        got+=n; seen|={s[0] for s in n}; data=more
    print(k,len(got),got[:2],got[-2:])
    for v,t,d in got:
        no,name=re.match(r'(\d{3})?\s*(.*)',t.strip(),re.S).groups()
        out.setdefault(v,[no or '',name,v,d,''])[4]+=k
f=pathlib.Path(__file__).with_name('songs.js')
rows=sorted(out.values(),key=lambda s:-int(s[0] or -1))
old=f.read_text(encoding='utf-8').count('\n') if f.exists() else 0
if len(rows)<old*.9: raise SystemExit(f'Only read {len(rows)} songs, had {old}. Kept the old list.')
f.write_text('const SONGS='+json.dumps(rows,ensure_ascii=False).replace('], [','],\n[')+';\n',encoding='utf-8',newline='\n')
print('total',len(out),'no length',sum(not s[3] for s in out.values()))
