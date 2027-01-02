"""Lists the songs that have no lyrics in their YouTube description, and saves them in missing_lyrics.csv.
Also writes songs.csv, every song with Yes or No for lyrics, which Google Sheets reads from the website.
Run: python missing_lyrics.py     It asks for your YouTube Data API key, or reads it from YT_KEY."""
import csv,getpass,json,os,pathlib,re,sys,urllib.error,urllib.request
ENOUGH=80  # letters needed, not counting links and the title, to count as lyrics

def status(title,text):
    lines=[re.sub(r'https?://\S+','',x).strip() for x in text.splitlines()]
    plain=lambda s: re.sub(r'[\W\d_]','',s).lower()
    left=''.join(plain(x) for x in lines if plain(x) not in plain(title))
    return '' if len(left)>=ENOUGH else 'Only a short note' if plain(text) else 'Empty'

def descriptions(ids,key):
    out={}
    for i in range(0,len(ids),50):  # YouTube answers for 50 videos at a time
        url='https://www.googleapis.com/youtube/v3/videos?part=snippet&maxResults=50&id='+','.join(ids[i:i+50])
        with urllib.request.urlopen(urllib.request.Request(url,headers={'X-Goog-Api-Key':key}),timeout=30) as r:
            for v in json.load(r)['items']: out[v['id']]=v['snippet']['description']
    return out

def save_list(folder,songs,missing):
    no_lyrics={m[3] for m in missing}
    with open(folder/'songs.csv','w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n'); w.writerow(['Number','Title','YouTube','Lyrics'])
        for no,title,vid,*_ in songs:
            link='https://youtu.be/'+vid
            w.writerow([no,title,link,'No' if link in no_lyrics else 'Yes'])

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    here=pathlib.Path(__file__).parent
    songs=json.loads(re.search(r'\[.*\]',(here/'songs.js').read_text(encoding='utf-8'),re.S)[0])
    key=(os.environ.get('YT_KEY') or getpass.getpass('YouTube Data API key (it stays hidden): ')).strip()
    try: text=descriptions([s[2] for s in songs],key)
    except urllib.error.HTTPError as e:
        sys.exit(f'YouTube said no ({e.code}). Check that the key is right and that YouTube Data API v3 is enabled.')
    missing=[]
    for no,title,vid,*_ in songs:
        why=status(no+title,text[vid]) if vid in text else 'Video not found'
        if why: missing.append([no,title,why,'https://youtu.be/'+vid,f'https://studio.youtube.com/video/{vid}/edit'])
    with open(here/'missing_lyrics.csv','w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows([['Number','Title','Description','Watch','Edit in Studio'],*missing])
    save_list(here,songs,missing)
    print(f'## {len(missing)} of {len(songs)} songs have no lyrics\n\n| Number | Title | Description | |\n|---|---|---|---|')
    for no,title,why,_,edit in missing: print(f"| {no} | {title.replace('|','/')} | {why} | [Edit]({edit}) |")

if __name__=='__main__': main()
