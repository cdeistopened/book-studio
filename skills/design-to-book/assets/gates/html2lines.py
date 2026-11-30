import sys,re,html
t=open(sys.argv[1],encoding='utf8').read()
t=re.sub(r'(?is)<(script|style|head)[^>]*>.*?</\1>','',t)
t=re.sub(r'(?i)<br\s*/?>',' ',t)
t=re.sub(r'(?i)</?(p|h[1-6]|li|div|section|blockquote|tr|td|th|figcaption|dt|dd|ol|ul|table|figure|aside)\b[^>]*>','\n',t)
t=re.sub(r'<[^>]+>','',t); t=html.unescape(t)
for l in t.split('\n'):
    l=' '.join(l.split())
    if l: print(l)
