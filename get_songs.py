"""Reads the playlists (by link, no sign-in) and writes songs.js. Run: python get_songs.py
With a YouTube Data API key in YT_KEY it also reads the descriptions and writes lyrics.js, for searching by lyrics."""
import json,os,re,time,urllib.request,pathlib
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
    for wait in (5,15,40,0):  # now and then YouTube sends a page without the list, or an error
        try: h=get(f'https://www.youtube.com/playlist?list={p}&hl=en'); m=re.search(r'var ytInitialData = (\{.*?\});</script>',h,re.S)
        except OSError as e: m=None; print('  ',k,type(e).__name__)
        if m and any(True for _ in songs(json.loads(m[1]))): break
        print('  no list for',k,'- trying again in',wait); time.sleep(wait)
    else: raise SystemExit(f'YouTube did not send playlist {k}. Kept the old list.')
    data=json.loads(m[1])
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
c=re.search('CHARS="(.*)"',f.with_name('chars.js').read_text(encoding='utf-8'))[1]; SIMPLE=dict(zip(c[::2],c[1::2]))
SOUND={}  # character -> pinyin without tones, 'le/yue' when it has two
for line in f.with_name('pinyin.txt').read_text(encoding='utf-8').splitlines():
    p,cs=line.split(' ')
    for c in cs: SOUND[c]=SOUND[c]+'/'+p if c in SOUND else p
for r in rows: r.append(' '.join(SOUND[c] for c in (SIMPLE.get(x,x) for x in r[1]) if c in SOUND))
old=f.read_text(encoding='utf-8').count('\n') if f.exists() else 0
if len(rows)<old*.9: raise SystemExit(f'Only read {len(rows)} songs, had {old}. Kept the old list.')
f.write_text('const SONGS='+json.dumps(rows,ensure_ascii=False).replace('], [','],\n[')+';\n',encoding='utf-8',newline='\n')
print('total',len(out),'no length',sum(not s[3] for s in out.values()))

# Lyrics search. Only unordered word pairs are saved, so the lyrics themselves can't be read from the public files.
def index(text):
    text=re.sub(r'https?://\S+',' ',text).lower().replace('\u2019',"'").replace("'",'')
    text=''.join(SIMPLE.get(c,c) for c in text)
    han=re.findall(r'[\u3400-\u9fff]+',text)
    words=re.findall(r'(?<![^\W\d_])[a-z]+(?![^\W\d_])',re.sub(r'[\u3400-\u9fff]',' ',text))  # skips pinyin with tone marks
    return ' '.join(sorted({h[i:i+2] for h in han for i in range(len(h)-1)}|set(words)))
def lyrics(ids,key):
    found={}
    for i in range(0,len(ids),50):
        u='https://www.googleapis.com/youtube/v3/videos?part=snippet&maxResults=50&id='+','.join(ids[i:i+50])
        r=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'X-Goog-Api-Key':key}),timeout=30).read())
        for v in r['items']:
            t=index(v['snippet']['description'])
            if len(t)>40: found[v['id']]=t  # shorter ones only repeat the title
    return found
if __name__=='__main__' and os.environ.get('YT_KEY'):
    try: L=lyrics([r[2] for r in rows],os.environ['YT_KEY'].strip())
    except Exception as e: print('::warning::Lyrics not updated, kept the old ones:',getattr(e,'code',''),type(e).__name__)
    else:
        f.with_name('lyrics.js').write_text('const LYRICS='+json.dumps(L,ensure_ascii=False).replace('", "','",\n"')+';\n',encoding='utf-8',newline='\n')
        print('lyrics for',len(L),'of',len(rows),'songs')
