import json, sys
from pathlib import Path
sys.path.insert(0, "v2"); sys.path.insert(0, ".")
import collect
cfg = json.load(open("config.json"))
import tempfile, shutil
tmp = Path(tempfile.mkdtemp()); shutil.copy("state/history.json", tmp / "history.json")
d = collect.build(cfg, tmp, force=True)
Path("debug").mkdir(exist_ok=True)
Path("debug/data.json").write_text(json.dumps(d, ensure_ascii=False, indent=1))
print("ok", d["indices"]["EGX30"], len(d["news_en"]), len(d["news_ar"]), d["gold_local"], d["cbe"], d["fx"], d["metals"], d["upcoming"])
