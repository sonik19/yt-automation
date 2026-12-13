"""Slow one rushed beat of a voice segment (the CLAUDE.md audio edit): atempo on the beat, +0.2 s of silence at each
clause-break pause (below -45 dB, cut mid-pause, rejected if >0.12 s past the next word), alignment shifted to match.
The first take is kept in voice/take1/ and always used as the source, so re-running starts over. Override the cuts
with CUTS=t1,t2 (seconds in the take). usage: slow_beat.py build/NAME/voice sNN BEAT_START BEAT_END [tempo]"""
import json,re,subprocess,sys,shutil,os
d,sid,a,e=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]); tempo=float(sys.argv[5]) if len(sys.argv)>5 else 0.9
mp3,js=f'{d}/{sid}.mp3',f'{d}/{sid}.json'
os.makedirs(f'{d}/take1',exist_ok=True)
for f in (mp3,js):
    t=f'{d}/take1/'+os.path.basename(f)
    if not os.path.exists(t): shutil.copy(f,t)
src=f'{d}/take1/{sid}.mp3'; info=json.load(open(f'{d}/take1/{sid}.json'))
al=info['alignment']; ch=al['characters']; cs=al['character_start_times_seconds']; ce=al['character_end_times_seconds']
dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src],capture_output=True,text=True).stdout)
out=subprocess.run(['ffmpeg','-hide_banner','-i',src,'-af','silencedetect=n=-45dB:d=0.1','-f','null','-'],capture_output=True,text=True).stderr
pauses=list(zip([float(x) for x in re.findall(r'silence_start: ([\d.]+)',out)],[float(x) for x in re.findall(r'silence_end: ([\d.]+)',out)]))
def level(t):
    return any(x<=t<=y for x,y in pauses)
def snap(t):
    best=min(pauses,key=lambda p:abs((p[0]+p[1])/2-t)) if pauses else None
    if best and abs((best[0]+best[1])/2-t)<0.35: return (best[0]+best[1])/2
    return t
if a>0: a=snap(a)
if e<dur-0.05: e=snap(e)
cuts=[]
for x,y in pauses:
    m=(x+y)/2
    if not (a+0.05<m<e-0.3): continue
    # last char ending before m, next char starting after
    i=max([k for k in range(len(ch)) if cs[k]<=m+0.15 and ch[k].isalnum()] or [0])
    j=min([k for k in range(i+1,len(ch)) if ch[k].isalnum()] or [len(ch)-1])
    between=''.join(ch[i:j+1])
    if any(c in between for c in ',.:;?!'):
        if m>cs[j]+0.12: print('reject',round(m,2),repr(between)); continue
        cuts.append(m)
if os.environ.get('CUTS'): cuts=[float(x) for x in os.environ['CUTS'].split(',')]
ded=[]
for c in sorted(cuts):
    if not ded or c-ded[-1]>0.3: ded.append(c)
cuts=ded
print('cuts',[round(c,2) for c in cuts],'beat edges quiet:',level(a) or a==0,level(e) or abs(e-dur)<0.05)
pts=[a]+cuts+[e]; GAP=0.2
parts=[];filt=[];n=0
def add(f): 
    global n; filt.append(f+f'[p{n}]'); n+=1
if a>0: add(f'[0:a]atrim=0:{a},asetpts=PTS-STARTPTS')
for k in range(len(pts)-1):
    add(f'[0:a]atrim={pts[k]}:{pts[k+1]},asetpts=PTS-STARTPTS,atempo={tempo}')
    if k<len(pts)-2: add(f'aevalsrc=0:d={GAP}:s=44100:c=mono')
if e<dur-0.01: add(f'[0:a]atrim={e},asetpts=PTS-STARTPTS')
fc=';'.join(filt)+';'+''.join(f'[p{i}]' for i in range(n))+f'concat=n={n}:v=0:a=1[o]'
subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-i',src,'-filter_complex',fc,'-map','[o]','-ac','1','-b:a','192k',mp3],check=True)
def f(t):
    if t<=a: return t
    off=a
    for k in range(len(pts)-1):
        p0,p1=pts[k],pts[k+1]
        if t<=p1: return off+(t-p0)/tempo
        off+= (p1-p0)/tempo + GAP*(k<len(pts)-2)
    return off+(t-e)
al2=dict(al); al2['character_start_times_seconds']=[f(t) for t in cs]; al2['character_end_times_seconds']=[f(t) for t in ce]
grow=f(dur)-dur
new=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',mp3],capture_output=True,text=True).stdout)
note=(info.get('note','')+' ' if info.get('note') else '')+f'audio edit: beat {a:.2f}-{e:.2f}s atempo {tempo}, +{GAP}s at clause breaks {[round(c,2) for c in cuts]} (take1 in voice/take1/)'
json.dump({'text':info['text'],'alignment':al2,'note':note},open(js,'w'))
print(f'{sid}: {dur:.2f}s -> {new:.2f}s (expected +{grow:.2f}, got +{new-dur:.2f})')
