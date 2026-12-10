import re
f='/home/user/edge-dictation/oven-floor/oven-floor-platform.html'
t=open(f).read()
def sub(pat,new,flags=re.S):
    global t
    t2,n=re.subn(pat,lambda m:new,t,count=1,flags=flags); assert n==1,pat[:60]; t=t2
# 3D section
sub(r'<section aria-labelledby="h-3d">.*?</section>', open('sec3d2.html').read().strip())
# styles: drop every old .v3d rule, add the new ones
head_end=t.index('</style>')
head=t[:head_end]; rest=t[head_end:]
lines=[l for l in head.split('\n') if not (l.startswith('.v3d') or l.startswith('@media (max-width:760px){.v3d'))]
head='\n'.join(lines)
head=head.replace('/* drawing classes */', open('viewer2.css').read()+'\n/* drawing classes */',1)
t=head+rest
# scripts: parts data + new engine
a=t.index('<script>\n(function(){\n  var stage='); b=t.index('</script>',a)
t=t[:a]+'<script>\n'+open('/home/user/edge-dictation/oven-floor/parts.js').read()+'\n</script>\n<script>\n'+open('viewer2.js').read()+t[b:]
open(f,'w').write(t)
print(len(t), t.count('<script'))
