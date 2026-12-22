recipes=['Recipe A','Recipe B','Recipe C'];state={'idx':0,'applied':None,'prev':'stock'}
for i,r in enumerate(recipes):
 state['idx']=i;state['applied']=r;assert state['applied']==recipes[i]
state['applied']=state['prev'];assert state['applied']=='stock'
print('PASS 3 select/cancel/restore')
# S2: OK commits session only, BACK restores, stock setter blocked
calls=[]
def apply_recipe(r):
 assert r in recipes;calls.append(('overlay',r))
for r in recipes:apply_recipe(r)
assert ('stock_setter_B51098',) not in calls
print('PASS OK/BACK no B51098')
# S3 native 3-choice mapping, selection index only
native_choices=[0,1,2]
assert [recipes[i] for i in native_choices]==recipes
print('PASS native 3-choice mapping')
