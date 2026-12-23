import json, os
from . import HERE, Assembly2

r = Assembly2()
r.xml()
json.dump(r.joints_doc(), default=lambda o: o.tolist(), fp=open(os.path.join(HERE, "joints.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
print("joints.json yazildi; bag hatalari:", {k: f"{v:.1e}" for k, v in r.coupling_err.items()})
