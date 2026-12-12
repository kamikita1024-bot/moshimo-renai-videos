import yaml, glob, subprocess, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from build import clean_sub
D='/var/lib/mecab/dic/open-jtalk/naist-jdic'; M='/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice'
out={}
ALL='--all' in sys.argv
for f in [a.rstrip('/') + '/台本データ.yaml' for a in sys.argv[1:] if a!='--all']:
    y=yaml.safe_load(open(f)); n=os.path.basename(os.path.dirname(f)).split('_')[0]
    for b in y['beats']:
        if 't' not in b: continue
        txt=b.get('yomi') or b['t']
        for k,v in y.get('yomi',{}).items(): txt=txt.replace(k,v)
        txt=clean_sub(txt).replace('…','、')
        open('/tmp/y.txt','w').write(txt)
        subprocess.run(['open_jtalk','-x',D,'-m',M,'-ow','/tmp/y.wav','-ot','/tmp/y.tr','/tmp/y.txt'],capture_output=True)
        sec=open('/tmp/y.tr').read().split('[Output label]')[0].splitlines()[1:]
        if ALL: print(n, b['t'], '→', ''.join(l.split(',')[9] for l in sec if len(l.split(','))>9).replace('’',''))
        for l in sec:
            c=l.split(',')
            if len(c)<10: continue
            w,pos,sub,pr=c[0],c[1],c[2],c[9]
            if re.search(r'[一-龠0-9０-９A-Za-z]',w) and (sub in ('固有名詞','数') or pr=='*' or pos=='フィラー' or re.fullmatch(r'[A-Za-z0-9]+',w) or (len(w)==1 and re.fullmatch(r'[一-龠]',w) and pos=='名詞')):
                out.setdefault(n,set()).add(f'{w}→{pr}')
for n,s in out.items(): print(n, ' / '.join(sorted(s)))
