import subprocess, json, glob, os, re
rows=[]
import sys
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for f in sys.argv[1:]:
    p=json.loads(subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',f],capture_output=True,text=True).stdout)
    v=[s for s in p['streams'] if s['codec_type']=='video'][0]; a=[s for s in p['streams'] if s['codec_type']=='audio']
    ld=subprocess.run(['ffmpeg','-i',f,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    I=re.findall(r'I:\s+(-?[\d.]+) LUFS',ld)[-1]; TP=re.findall(r'Peak:\s+(-?[\d.]+) dBFS',ld)[-1]
    n=os.path.basename(f).split('.')[0].split('_')[0]; q=json.load(open(glob.glob(f'{HERE}/制作/{n}_*/品質チェック.json')[0]))
    kinds={}
    for e in q['qa']:
        for i in e['issues']: k=re.sub(r'\(.*?\)','',re.sub(r'^(\w+?)(が|の|と)','\\2',i)); kinds[k]=kinds.get(k,0)+1
    rows.append(dict(no=n, w=v['width'], h=v['height'], fps=v['r_frame_rate'], codec=v['codec_name'], pix=v['pix_fmt'], dur=round(float(p['format']['duration']),2), audio=(a[0]['codec_name'] if a else 'なし'), lufs=I, peak=TP, size=round(os.path.getsize(f)/1e6,1), errs=len(q['errs']), qa=kinds))
for r in rows: print(r)

