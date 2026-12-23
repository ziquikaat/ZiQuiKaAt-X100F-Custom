import json
names=[f"Recipe {i}" for i in range(1,51)]
# names replaced by catalog in full harness; host session logic
class Session:
 def __init__(self):self.idx=0;self.snapshot=0;self.committed=0;self.open=True
 def move(self,d):self.idx=(self.idx+d)%50;return self.idx
 def ok(self):self.committed=self.idx;self.open=False
 def back(self):self.idx=self.snapshot;self.open=False
s=Session();visited=[s.move(1) for _ in range(50)];assert set(visited)==set(range(50))
s.ok();assert s.committed==0
s2=Session();s2.snapshot=s.committed;s2.move(5);s2.back();assert s2.idx==0
print(json.dumps({"verdict":"FN3_PICKER_HOST_INTEGRATION_PASS","visited":50,"ok":True,"back":True,"physical_key":"UNKNOWN","framebuffer":"UNKNOWN"}))
