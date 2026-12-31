# -*- coding: utf-8 -*-
"""STEP 1 - rebuild the v5 simulate step and confirm the published headline.
Plain words: this loads your v5 engine exactly as filed (no edits), draws the same 200,000 elections with the same
random seed, and compares the headline with the numbers you published. If any number differs, it says so and stops."""
import importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(os.path.dirname(HERE), "src_v5")
spec = importlib.util.spec_from_file_location("tw2026_mc", os.path.join(SRC, "tw2026_mc.py"))
mc = importlib.util.module_from_spec(spec); spec.loader.exec_module(mc)
m, coin = mc.simulate(); v = mc.summarise(m, coin)
pub = {"dpp_median": 8, "dpp_mean_x": 8.244, "dpp_p5": 5, "dpp_p95": 12, "p8": 63.2, "p_ntp": 56.5, "p_tch": 3.5}
got = {"dpp_median": v["dpp_median"], "dpp_mean_x": round(v["dpp_mean_x"], 3), "dpp_p5": v["dpp_p5"], "dpp_p95": v["dpp_p95"],
       "p8": v["p_ge"]["8"], "p_ntp": v["p_ntp"], "p_tch": v["p_tch"]}
ok = True
for k in pub:
    flag = "OK" if pub[k] == got[k] else "DIFFERS"; ok &= pub[k] == got[k]
    print(f"{k:12s} published {pub[k]:>7} rebuilt {got[k]:>7}  {flag}")
arch = json.load(open(os.path.join(SRC, "tw_mc_v5_results.json"), encoding="utf-8"))["v5"]
diff = [k for k in arch if k not in ("race", "hist", "cond") and arch[k] != v[k]]
r_ok = [tuple(x) for x in arch["race"]] == [tuple(x) for x in v["race"]]
print("archived v5 results file: headline keys differing =", diff, "| all 22 race probabilities identical =", r_ok)
print("P(10 or more) =", v["p_ge"]["10"], "| P(Yunlin green) =", dict((r[0], r[2]) for r in v["race"])["Yunlin"])
sys.exit(0 if ok and not diff and r_ok else 1)
