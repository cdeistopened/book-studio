import re,subprocess,sys,unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',s)
    for a,b in [('’',"'"),('‘',"'"),('“','"'),('”','"'),('—','-'),('–','-')]: s=s.replace(a,b)
    return re.sub(r'[^a-z]','',s.lower())
def pdf_stream(pdf):
    n=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
    parts=[]
    for p in range(1,n+1):
        t=subprocess.run(['pdftotext','-f',str(p),'-l',str(p),pdf,'-'],capture_output=True,text=True).stdout
        lines=[l for l in t.split('\n')]
        # strip page furniture: leading/trailing lines that are bare folios or all-caps heads
        def furniture(l):
            s=l.strip()
            if not s: return True
            if re.fullmatch(r'[ivxlcdm]+|\d+',s,re.I): return True
            letters=[c for c in s if c.isalpha()]
            if letters and len(s)<60 and all(c.isupper() for c in letters): return True
            return False
        while lines and furniture(lines[0]): lines.pop(0)
        while lines and furniture(lines[-1]): lines.pop()
        parts.append('\n'.join(lines))
    raw='\n'.join(parts)
    raw=re.sub(r'-\s*\n\s*','',raw)          # rejoin hyphenated line breaks
    return norm(raw)
def blocks(md):
    txt=open(md,encoding='utf8').read()
    txt=re.sub(r'\[([^\]]+)\]\{\.nh\}',r'\1',txt)
    txt=re.sub(r'\[\^[^\]]+\]:?','',txt)      # footnote refs+defs markers
    txt=re.sub(r'[*_>#＊]','',txt)
    return [' '.join(b.split()) for b in re.split(r'\n\s*\n',txt) if len(norm(b))>=150]
pdf,md=sys.argv[1],sys.argv[2]
stream=pdf_stream(pdf); bad=[]
for b in blocks(md):
    n=norm(b)
    if n not in stream:
        lo,hi=0,len(n)
        while lo<hi:
            mid=(lo+hi+1)//2
            if n[:mid] in stream: lo=mid
            else: hi=mid-1
        bad.append((b[:65],lo,len(n)))
import os
name=os.path.basename(os.path.abspath(os.path.join(pdf,'..','..'))) or pdf
print(f"{name}: {len(blocks(md))} blocks, {len(bad)} incomplete")
for t,got,tot in bad: print(f"   !! lost {tot-got}/{tot} chars after {got} — {t!r}")
if bad:
    sys.exit(1)
