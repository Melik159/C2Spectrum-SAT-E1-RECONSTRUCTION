from pathlib import Path
import subprocess,json,re,xml.etree.ElementTree as E,unicodedata,collections
from zipfile import ZipFile
r=Path.cwd();out=r/'.private/r6/guide-review';checks={};cmds={}
def flat(x):
 if isinstance(x,list):return ''.join(flat(a) for a in x)
 if not isinstance(x,dict):return ''
 t=x.get('t');c=x.get('c')
 if t=='Str':return c
 if t in ('Space','SoftBreak','LineBreak'):return ' '
 if t in ('Code','CodeBlock'):return c[1]+('\n' if t=='CodeBlock' else '')
 if t=='Link':return flat(c[1])
 if t=='Header':return flat(c[2])+'\n'
 if t in ('Para','Plain'):return flat(c)+'\n'
 return flat(c)
def tokens(s):
 s=unicodedata.normalize('NFKC',s).lower().replace('\u00ad','')
 s=re.sub(r'(?<=\w)[-\u2010\u2011\uee55]\s*(?=\w)','',s)
 return collections.Counter(re.findall(r'[^\W\d_]{3,}',s))
ns={'x':'http://www.w3.org/1999/xhtml'}
for lang in ['FR','EN']:
 md=(r/f'USER_GUIDE_{lang}.md').read_text();ast=json.loads(subprocess.check_output(['pandoc',f'USER_GUIDE_{lang}.md','-t','json']))
 reference=flat(ast['blocks']);want=tokens(reference)
 commands=set(re.findall(r'`(\./start_gui\.sh[^`\n]*|\.\\Start-C2Spectrum\.ps1[^`\n]*)`',md))
 blocks=re.findall(r'```(bash|powershell)\n(.*?)```',md,re.S)
 for shell,body in blocks:
  if shell=='bash':subprocess.run(['bash','-n'],input=body,text=True,check=True)
  for line in body.splitlines():
   if line.startswith(('./start_gui.sh','.\\Start-C2Spectrum.ps1')):commands.add(line)
 cmds[lang]=sorted(commands)
 for kind in ['tex','odt']:
  root=E.parse(out/f'{kind}_{lang}.xml').getroot();pages=root.findall('.//x:page',ns);overflow=[];header=[]
  for n,page in enumerate(pages,1):
   for w in page.findall('.//x:word',ns):
    if float(w.get('xMin'))<0 or float(w.get('yMin'))<0 or float(w.get('xMax'))>float(page.get('width')) or float(w.get('yMax'))>float(page.get('height')):overflow.append(n)
  text=(out/f'{kind}_{lang}.txt').read_text();got=tokens(text)
  compact=re.sub(r'\s+',' ',text)
  missing_commands=[c for c in commands if c not in compact]
  missing=want-got
  checks[kind+'_'+lang]={'pages':len(pages),'out_of_page_words':len(overflow),'missing_commands':missing_commands,'missing_prose_tokens':dict(missing)}
 assert len(re.findall(r'^## ',md,re.M))==12
 assert all(c in md for c in ['setup','doctor','verify','test','start','background','stop','voice','simulate'])
assert cmds['FR']==cmds['EN']
report={'command_parity':'PASS','distinct_launcher_commands':len(cmds['FR']),'commands':cmds['FR'],'documents':checks}
(out/'content_checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
