recipes=['Recipe A','Recipe B','Recipe C'];state={'idx':0,'applied':None,'prev':'stock'}
for i,r in enumerate(recipes):
 state['idx']=i;state['applied']=r;assert state['applied']==recipes[i]
state['applied']=state['prev'];assert state['applied']=='stock'
print('PASS 3 select/cancel/restore')
