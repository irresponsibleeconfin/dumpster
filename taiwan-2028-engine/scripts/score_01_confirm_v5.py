# -*- coding: utf-8 -*-
"""score_01_confirm_v5.py - re-scores the v5 forecast on the OFFICIAL 2026 count and compares every figure with the brief.

PLAIN-LANGUAGE WALKTHROUGH
 1. Loads your filed v5 engine unchanged, runs the same 200,000 elections, and reads the certified votes
    (CEC notice of 4 Dec 2026, corrected on 18 Dec 2026 after the Yunlin and Hualien recounts).
 2. For each of the 19 races with a DPP candidate: miss = official margin minus your prior margin. Positive means the
    blue side did better than the board said.
 3. A miss is divided by the total uncertainty the model gave that race (race noise plus the shared shocks) to give a
    "standardised miss". If the model were well calibrated these would average about 1 in size.
 4. The chi-square test asks whether all 19 misses together are bigger than the model allows, taking the shared shocks
    into account. The "multiplier" is how much wider the race noise would have to be to pass.
 5. The best-fit shared miss is the single number that, added to every race, explains the misses best.
 6. The incumbency test fits two numbers: how far incumbents beat the board, and how far open seats moved against the
    party that held them.
 7. Every figure is printed next to the figure in the brief, with the difference."""
import importlib.util, json, os, sys
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = os.path.dirname(HERE)
sp = importlib.util.spec_from_file_location("mc", os.path.join(BASE, "src_v5", "tw2026_mc.py")); mc = importlib.util.module_from_spec(sp); sp.loader.exec_module(mc)
c = pd.read_csv(os.path.join(BASE, "data", "chief_races.csv")); c = c[c.year == 2026].set_index("race")
zh = dict(zip(mc.NAMES, mc.ZH)); C = [j for j, n in enumerate(mc.NAMES) if not mc.NO_GREEN[j]]; nm = [mc.NAMES[j] for j in C]
act = np.array([c.margin[zh[n]] for n in nm]); pri = mc.prior[C]; s = mc.sig[C]; err = act - pri; y = act < 0
inc = np.array([c.INC[zh[n]] for n in nm], float); opn = np.array([c.OPEN[zh[n]] for n in nm], float)
S = mc.south[C].astype(float); N_ = mc.north[C].astype(float); one = np.ones(len(C))
tot = np.sqrt(s**2 + mc.SD_LAMBDA**2 + mc.SD_NAT**2 + S * mc.SD_SOUTH**2 + N_ * mc.SD_NORTH**2); z = (err - mc.MU_LAMBDA) / tot
def V(k=1, lam=True): return np.diag((k*s)**2) + mc.SD_SOUTH**2*np.outer(S, S) + mc.SD_NORTH**2*np.outer(N_, N_) + (mc.SD_LAMBDA**2 + mc.SD_NAT**2)*np.outer(one, one)*lam
d = err - mc.MU_LAMBDA; chi = d @ np.linalg.solve(V(), d); ks = np.arange(1, 3, .01)
k = ks[np.argmin([abs(d @ np.linalg.solve(V(q), d) - 19) for q in ks])]
Vi = np.linalg.inv(V(lam=False)); lam = one @ Vi @ err / (one @ Vi @ one); lse = (one @ Vi @ one) ** -.5
A = np.isin(nm, ["Taipei", "New Taipei", "Taoyuan", "Kaohsiung"]); rms = lambda q: float(np.sqrt(np.mean(np.square(q))))
X = np.column_stack([one, inc, opn]); b, *_ = np.linalg.lstsq(X, err, rcond=None); rr = err - X @ b; se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (rr @ rr) / (len(err) - 3))
m, coin = mc.simulate(); gr = m < 0; g = gr.sum(1); G = int(y.sum()); pat = gr[:, C]; code = pat @ (1 << np.arange(len(C))); vals, cnt = np.unique(code, return_counts=True)
obs = int((y * (1 << np.arange(len(C)))).sum()); top = [nm[i] for i in range(len(C)) if (vals[cnt.argmax()] >> i) & 1]
Pg = pat.mean(0); brier = float(((Pg - y) ** 2).mean())
def LL(mu, sd):
    v = V() - (mc.SD_LAMBDA**2) * np.outer(one, one) + sd**2 * np.outer(one, one); q = act - pri - mu; return -.5 * (q @ np.linalg.solve(v, q) + np.linalg.slogdet(v)[1])
o = pd.read_csv(os.path.join(BASE, "data", "official_2026_chief.csv")); T = o.votes.sum(); dpp = o[o.party == "民主進步黨"].votes.sum(); kmt = o[o.party == "中國國民黨"].votes.sum()
R = lambda n: act[nm.index(n)]
POLLS = {"Taipei": [6.1, 2.0, -1.7, 7.0], "New Taipei": [-14.9, -8.4, -3.0, -.6, 3.6], "Taoyuan": [11.4, 7.0, 4.1], "Kaohsiung": [-7.0, -20.4, -19.2, 1.5], "Taichung": [-10.7, 10.2, 9.2]}
gap = {r: R(r) - np.mean(v) for r, v in POLLS.items()}
media = [p - R("Taipei") for p in POLLS["Taipei"]] + [p - R("New Taipei") for p in POLLS["New Taipei"]]
rows = [("DPP seats", 10, G), ("P(10 or more), %", 27.3, 100*(g >= 10).mean()), ("Exact pattern, %", .0035, 100*(code == obs).mean()), ("Most likely pattern, %", 3.3, 100*cnt.max()/len(g)),
        ("RMS miss, points", 8.9, rms(err)), ("RMS standardised miss", 1.65, rms(z)), ("Misses beyond 2 sd (of 19)", 6, int((abs(z) > 2).sum())), ("Chi-square, 19 df", 65.6, chi), ("Noise multiplier that passes", 1.85, k),
        ("RMS miss, four media-polled races", 3.5, rms(err[A])), ("Mean sigma, those four", 4.0, s[A].mean()), ("RMS miss, other fifteen", 9.9, rms(err[~A])), ("Mean sigma, other fifteen", 4.9, s[~A].mean()),
        ("Best-fit shared miss", .5, lam), ("Best-fit shared miss, standard error", 1.2, lse),
        ("Incumbents beating their prior (of 7)", 7, int(((err*inc) > 0).sum())), ("Incumbents, mean points above prior", 6.7, (err*inc)[inc != 0].mean()), ("Open seats against the holder (of 12)", 10, int(((err*opn) < 0).sum())), ("Open seats, mean points against the holder", 4.5, (-err*opn)[opn != 0].mean()),
        ("Incumbent coefficient", 7.0, b[1]), ("Incumbent coefficient, standard error", 3.3, se[1]), ("Open-seat coefficient", -4.3, b[2]), ("Open-seat coefficient, standard error", 2.3, se[2]),
        ("Media finals, Taipei + New Taipei, mean miss", -6.3, np.mean(media)), ("中國時報 Taipei", None, 7.0 - R("Taipei")), ("中國時報 New Taipei", None, 3.6 - R("New Taipei")),
        ("Poll gap: Taipei", None, gap["Taipei"]), ("Poll gap: New Taipei", 7.6, gap["New Taipei"]), ("Poll gap: Taoyuan", 3.9, gap["Taoyuan"]), ("Poll gap: Kaohsiung", None, gap["Kaohsiung"]), ("Poll gap: Taichung", None, gap["Taichung"]), ("Poll gap: median of five", 4.2, np.median(list(gap.values()))),
        ("年代 Hsinchu County, undecided allocated pro rata", -12.7, 100*(28.6-36.9)/65.5), ("年代 Hsinchu County, with the third candidate's 1.9 counted", None, 100*(28.6-36.9)/67.4), ("Hsinchu County result", -17.0, R("Hsinchu County")),
        ("Kaohsiung miss", None, err[nm.index("Kaohsiung")]), ("Taoyuan miss", None, err[nm.index("Taoyuan")]),
        ("DPP share of all chief votes, %", 48.04, 100*dpp/T), ("KMT share, %", 46.86, 100*kmt/T), ("Brier, 19 races", .158, brier)]
print(f"{'figure':52s}{'brief':>10s}{'official':>12s}")
for a, q, r in rows: print(f"{a:52s}{'' if q is None else format(q, '>10.4g'):>10s}{r:12.4f}")
print("most likely pattern: green =", top); print("log-likelihood vs board:", {f"{a:+.1f}": round(LL(a, sd) - LL(-.1, 1.5), 2) for a, sd in ((2.1, 2.2), (4.3, .6), (6.4, .6))})
print("total valid votes", T, "DPP", dpp, "KMT", kmt)
t = pd.DataFrame(dict(race=[zh[n] for n in nm], race_en=nm, prior=pri, sigma=s, p_green=(100*Pg).round(1), official_margin=act.round(3), miss=err.round(3), std_miss=z.round(2), green_won=y.astype(int), INC=inc, OPEN=opn, media_polled=A.astype(int)))
t.to_csv(os.path.join(BASE, "data", "v5_scored_official.csv"), index=False, encoding="utf-8-sig"); print(t.sort_values("std_miss", key=abs, ascending=False).to_string(index=False))
json.dump({a.strip(): [q, float(r)] for a, q, r in rows}, open(os.path.join(BASE, "data", "v5_scoring_confirmation.json"), "w"), ensure_ascii=False, indent=1)
