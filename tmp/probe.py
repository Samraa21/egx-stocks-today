import sys
sys.path.insert(0, "v2")
import audit
for d in sys.argv[1:]:
    print("=====", d); print(audit.report(d, audit.run_day(d)))
