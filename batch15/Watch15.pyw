"""Read-only progress for the original sequential Batch 15 worker."""
import sys,json,tkinter as tk
from pathlib import Path
from local_paths import private_root
job=private_root()/Path(sys.argv[1]).name
plan=json.loads((job/'plan.json').read_bytes())['selected']
root=tk.Tk()
root.title('Batch 15  ·  Live progress')
root.configure(bg='#101927')
def label(s,i,j):
 w=tk.Label(root,text=s,bg='#101927',fg='#eef6ff',font=('Segoe UI',10,'bold'),anchor='w')
 w.grid(row=i,column=j,padx=10,pady=4,sticky='w')
 return w
total=label('Encrypted saves',0,0)
total.grid(columnspan=2)
rows=[]
for i,(k,(_,title)) in enumerate(plan.items(),1):
 label(f'{i:02}   {title}',i,0)
 rows.append(label('Pending',i,1))
def update():
 files=[job/'verified'/('sdimg_SAVEDATA'+k) for k in plan]
 complete=(job/'sealed.json').is_file() and (job/'sealed.json').stat().st_size>0
 count=0
 for i,p in enumerate(files):
  if p.is_file() and (complete or (i+1<len(files) and files[i+1].is_file())):
   text,color='✓  Verified','#69efa1'
   count+=1
  elif p.is_file():text,color='Checking…','#60d8ff'
  else:text,color='Pending','#98aabd'
  rows[i].configure(text=text,fg=color)
 total.configure(text=f'{count} / {len(rows)}   encrypted and verified')
 if count<len(rows):root.after(750,update)
update()
root.mainloop()
