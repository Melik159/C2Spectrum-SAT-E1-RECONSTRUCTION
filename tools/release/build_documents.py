"""Compile the included document sources with approved local brand assets."""
import argparse,os,shutil,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=R/'.private/r6/docbuild');p.add_argument('--kind',choices=['ARTICLE','USER_GUIDE','all'],default='all');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
 for command in (('xelatex',) if a.kind=='USER_GUIDE' else ('xelatex','bibtex')):
  if not shutil.which(command):raise SystemExit('Missing / absent: '+command+'; see DOCUMENT_BUILD.md')
 env=dict(os.environ,TEXINPUTS=str(R/'article/r4/assets')+'//:',BIBINPUTS=str(R)+':',SOURCE_DATE_EPOCH='1795737600')
 for kind in (('ARTICLE','USER_GUIDE') if a.kind=='all' else (a.kind,)):
  env['SOURCE_DATE_EPOCH']='1795824000' if kind=='USER_GUIDE' else '1795737600'
  for lang in ('EN','FR'):
   name=kind+'_'+lang
   for step in range(3):
    with (out/f'{name}_pass{step+1}.log').open('w') as log:subprocess.run(['xelatex','-interaction=nonstopmode','-halt-on-error','-output-directory',str(out),name+'.tex'],cwd=R,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    if kind=='ARTICLE' and step==0:
     with (out/(name+'_bib.log')).open('w') as log:subprocess.run(['bibtex',name],cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
   shutil.copyfile(out/(name+'.pdf'),R/(name+'.pdf'))
   print(name+'.pdf',flush=True)
if __name__=='__main__':main()
