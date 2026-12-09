IRE=False
NUC=[]
RBW=[]
import json,re,sys,pyphen
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d=json.load(open(ROOT+'/public/words.json'))['lists']
words={}
for l,ws in d.items():
    for e in ws:
        if re.fullmatch('[a-z]+',e[0]) : words.setdefault(e[0],e[1])
hy=pyphen.Pyphen(lang='en_US')
DIPH=['eɪ','aɪ','ɔɪ','aʊ','oʊ','əʊ','eə','ɪə','ʊə']
V='iɪeɛæaɑɒɔoʊuʌəɚɝɜ'
def nuclei(ipa):
    s=ipa.strip('/').replace('ː','').replace('(','').replace(')','')
    out=[];i=0;stress=False
    while i<len(s):
        if s[i] in 'ˈˌ': stress=True;i+=1;continue
        if s[i:i+2] in DIPH[:6]: out.append((s[i:i+2],stress,s[i+2:i+3]));stress=False;i+=2
        elif s[i] in V: out.append((s[i],stress,s[i+1:i+2]));stress=False;i+=1
        else: i+=1
    return out
def nsyl(ipa):
    s=ipa.strip('/').replace('ː','').replace('(','').replace(')','')
    n=0;i=0
    while i<len(s):
        if s[i:i+2] in DIPH[:6]: n+=1;i+=2
        elif s[i] in V: n+=1;i+=1
        elif s[i] in 'ln' and i+1<len(s) and s[i+1]=='̩': n+=1;i+=2
        else: i+=1
    return n
ONS={'bl','br','cl','cr','dr','fl','fr','gl','gr','pl','pr','sc','sk','sl','sm','sn','sp','st','sw','tr','tw','ch','sh','th','ph','wh','qu','str','spr','scr','spl','thr','chr','sch','shr','squ','kn','wr'}
DIG={'ch','sh','th','ph','ck','ng','gh','wh','qu'}
def groups(w):
    # return list of (start,end) vowel runs
    g=[];i=0
    isv=lambda k:(w[k] in 'aeiou') or (w[k]=='y' and k>0 and not (k+1<len(w) and w[k+1] in 'aeiou'))
    while i<len(w):
        if isv(i):
            j=i
            while j<len(w) and isv(j): j+=1
            if w[i-1:i+1]=='qu' and j-i>1: i+=1
            g.append([i,j]); i=j
        else: i+=1
    return g
def split_at(w,g,pb):
    cuts=[]
    for (a,b),(c,e) in zip(g,g[1:]):
        cl=w[b:c]; n=len(cl)
        cand=[p for p in RBW if b<=p<=c] or [p for p in pb if b<=p<=c]
        if cand: cuts.append(cand[0]); continue
        if n==0: cuts.append(b)
        elif n==1:
            k=len(cuts)
            lax = NUC and len(NUC)==len(g) and NUC[k][0] in 'ɪɛæʌɑɒ' and NUC[k][1] and NUC[k][2]!='r' and NUC[k][2] not in V and b-a==1
            cuts.append(c if (cl=='x' or lax) else b)
        elif cl in DIG: cuts.append(b if cl not in('ck','ng') else c)
        elif n==2:
            cuts.append(b+1 if cl not in ONS or cl[0]==cl[1] else b)
            if cl in ONS and cl[0]!=cl[1] and cl in('st','sp','sc','sk','sm','sn','sl','sw'): cuts[-1]=b+1
        else:
            k=b+1
            for t in (3,2):
                if cl[-t:] in ONS and n-t>=1: k=c-t;break
            if cl[:2] in DIG and k<b+2: k=b+2
            cuts.append(k)
    return cuts
HIATUS=['ia','io','iu','eo','ua','uo','ea','ie','ue','ui','oe','oa','ya','yo','ii','eu','ei','ao','ae','oi','ou','au','ai','ee','oo']
def syllabify(w,N,ipa=''):
    global RBW,NUC
    NUC=nuclei(ipa) if ipa else []
    global IRE
    IRE=bool(re.search('aɪ(ɚ|ər|r)',ipa))
    RBW=RB.get(w,[])
    if N<=1: return w
    pb=[m.start()-k for k,m in enumerate(re.finditer('-',hy.inserted(w)))]
    if len(pb)+1==N and all(any(abs(r-p)==0 for p in pb) or not any(abs(r-p)<=1 for p in pb) for r in RBW):
        cuts=pb
    else:
        g=groups(w)
        # silent final e
        def drop_silent(g):
            g=[x[:] for x in g]
            if len(g)>1 and w.endswith('e') and g[-1]==[len(w)-1,len(w)] and w[-2] not in 'aeiou':
                if not (w.endswith('le') and len(w)>2 and w[-3] not in 'aeiou'): g.pop()
            return g
        cands=[]
        g1=drop_silent(g)
        g0=[x[:] for x in g1]
        for idx in range(len(g0)-1,0,-1):
            a,b=g0[idx]
            if w[a:b]=='e' and a>1 and w[a-1] not in 'aeiou' and w[a-2] in 'aeiouyr' or (w[a:b]=='e' and a>2 and w[a-1] not in 'aeiou' and w[a-3] in 'aeiou' and w[a-2:a] in('ng','nc','rs','rg','rc','dg','st','bl','tl','pl','dl','gl','fl','kl','ns','rv','lv')):
                rest=w[b:]
                if b in RBW or (w[a-2:a]=='ir' and b<len(w) and w[b] not in 'aeiou' and IRE) or re.match('(ly|ment|ments|ness|ful|less|s|ty|some|work|man|men|land|house|room|place|time|line|way|ward|wards|fully|lessly|d|r)$',rest):
                    del g0[idx]
        if len(g0)!=len(g1): cands.append(g0)
        cands.append(g1)
        # -ed / -es silent
        for suf in ('ed','es'):
            if w.endswith(suf) and len(g1)>1 and g1[-1]==[len(w)-2,len(w)-1]: cands.append(g1[:-1])
        ok=None
        if True:
            for g2 in cands:
                g3=[x[:] for x in g2]
                # too few: split hiatus runs
                tries=0
                while len(g3)<N and tries<6:
                    tries+=1;done=False
                    for h in HIATUS:
                        for idx,(a,b) in enumerate(g3):
                            run=w[a:b]
                            p=run.find(h)
                            if p>=0 and h[0]=='i' and a+p>0 and w[a+p-1] in 'tscgx' and re.match('i(on|ous|al|an|a|en|ent|ence|um|o)',w[a+p:]) and not w[a+p-1:a+p+3] in('tia','sia') : p=-1
                            if p>=0 and b-a>=2:
                                g3[idx:idx+1]=[[a,a+p+1],[a+p+1,b]];done=True;break
                        if done:break
                    if not done:break
                # too many: medial silent e (consonant e consonant before suffix)
                tries=0
                while len(g3)>N and tries<6:
                    tries+=1;done=False
                    for idx in range(len(g3)-1,0,-1):
                        a,b=g3[idx]
                        if w[a:b]=='e' and (b==len(w) or (idx<len(g3)-1)) and a>0 and w[a-1] not in 'aeiou':
                            del g3[idx];done=True;break
                    if not done:break
                if len(g3)==N: ok=g3;break
        if ok is None: return None
        cuts=split_at(w,ok,pb)
    cuts=sorted(set(c for c in cuts if 0<c<len(w)))
    if len(cuts)+1!=N: return None
    parts=[w[i:j] for i,j in zip([0]+cuts,cuts+[len(w)])]
    if any(not re.search('[aeiouy]',p) for p in parts): return None
    return '·'.join(parts)
MAN={}
for l in open(''+ROOT+'/data/syllables_manual.txt'):
    l=l.strip()
    if l: MAN[l.replace('·','')]=l
RB={}
SAFE={'er','ers','ing','est','able','ish','ist','ism','ize','ful','less','ness','ly','ment','ship','hood','ward','wise','like','some','dom'}
for w,parts in json.load(open(ROOT+'/public/roots.json')).items():
    segs=[p[0] for p in parts]
    if ''.join(segs)!=w: continue
    pos=0;cs=[]
    for k,sg in enumerate(segs[:-1]):
        pos+=len(sg); right=segs[k+1]; left=w[:pos]
        if not re.search('[aeiouy]',sg) or not re.search('[aeiouy]',right): continue
        if right[0] not in 'aeiou' or right in SAFE or (k==0 and len(sg)>=2 and sg in ('un','re','dis','mis','pre','non','over','under','out','in','im','sub','inter','anti','semi','mid','co','de','up','down','fore','self','super','trans','counter')):
            cs.append(pos)
    if cs: RB[w]=cs
if __name__=='__main__':
    out={};fail=[];mono=0
    for w,ipa in words.items():
        N=nsyl(ipa)
        if re.search('(ism|thm|asm)$',w): N-=1
        elif w.endswith('ically'): N+=1
        elif (re.search('[^aeiou]ire$',w) or w.endswith('quire')) and re.search('aɪ(ɚ|ər)',ipa): N-=1
        if w in MAN: 
            assert MAN[w].replace('·','')==w,w
            if '·' in MAN[w]: out[w]=MAN[w]
            else: mono+=1
            continue
        if N<=1: mono+=1;continue
        N-=min(len(re.findall('ire(?![aeiou])',w[:-1]))+len(re.findall('our',w)), len(re.findall('a[ɪʊ](ɚ|ər)',ipa))) if not (re.search('[^aeiou]ire$',w) or w.endswith('quire')) else 0
        s=syllabify(w,N,ipa)
        if s: out[w]=s
        else: fail.append((w,ipa,N))
    print(len(words),'mono',mono,'ok',len(out),'fail',len(fail))
    json.dump(out,open(os.devnull,'w'),ensure_ascii=False)
    def stress(ipa):
        t=ipa.strip('/');k=t.find('ˈ')
        if k<0: return -1
        return len(nuclei('/'+t[:k]+'/'))
    final={}
    for w in sorted(out):
        n=out[w].count('·')+1; st=stress(words[w])
        final[w]=out[w] if not (0<=st<n) else out[w]+'|'+str(st)
    open(ROOT+'/data/syllables.txt','w').write(''.join(f'{v}\n' for v in final.values()))
    json.dump(final,open(ROOT+'/public/syl.json','w'),ensure_ascii=False,separators=(',',':'))
    open(os.devnull,'w').write(''.join(f'{w}\t{ipa}\t{N}\n' for w,ipa,N in fail))
    import random;random.seed(3)
    print(' '.join(out[w] for w in random.sample(list(out),120)))
