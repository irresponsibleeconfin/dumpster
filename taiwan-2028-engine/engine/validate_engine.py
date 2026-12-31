# -*- coding: utf-8 -*-
"""
validate_engine.py - gates 1 to 7 of the specification, and the replays of past elections

PLAIN-LANGUAGE WALKTHROUGH
  This script asks one question: would the engine have been honest about elections we already know? It uses the engine's
  own code, not a copy of it. It changes nothing in the engine and it makes no forecast for 2028.
   GATE 1. Runs fit_01 to fit_04 again in a temporary folder and compares the four diagnostics files with those on file.
   GATE 2. DISTRICTS. For 2012, 2016, 2020 and 2024 in turn, rebuilds the district rule without that election, lets the
           engine simulate its districts, and checks that nine results in ten fall inside the 90% range. The average level
           is taken as known, because gate 3 tests that.
   GATE 3. SEATS. The same, but now the level has to be predicted from the presidential gap. Does the real number of DPP
           districts fall inside the 90% range?
   GATE 4. ARITHMETIC. 113 seats in every simulated election; the list seats of 2012 to 2024 reproduced exactly.
   GATE 5. RANDOM NUMBERS. The same seed must give identical results. Another seed must give nearly the same ones.
           It also tries ten seeds, to show how often two seeds agree to within the pass mark. The number of simulated
           elections comes from the "draws" cell in inputs/settings_2028.csv, so the gate tests what an edition will use.
   GATE 6. POLLED CHIEF RACES. Read from fit_02, which predicts each cycle from the other three.
   GATE 7. PRESIDENCY. How far the media houses' final polls missed, in units of the error the engine assumes. Report only.
  REPLAYS. 2024 twice: with the polls published by 2 January 2024, and with those published by 31 July 2023. Then the
   presidency alone in 2012, 2016 and 2020, from the final polls. Each replay is run two ways:
     "left out"      every fitted number is rebuilt without the election being replayed. This is the honest test.
     "as specified"  the numbers the engine will use in 2028, which have seen that election. This flatters the engine.
   Gates 4 and 5 use the made-up polls in test_inputs.

RUN:  python validate_engine.py      about two minutes, or five with 800,000 simulated elections. Needs ../data and ../scripts. Writes validation/validation_results.json"""
import datetime as dt, json, math, os, shutil, subprocess, sys, tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import engine_fits as F
import tw2028_engine as E

OUT, DATA = {}, os.path.join(ROOT, "data")
GATE5_MARK = .5          # points. The pass mark of gate 5 for a different seed. It was 0.3 until the ruling of 1 January 2027
R = lambda f: pd.read_csv(os.path.join(DATA, f))
VOTE = {2012: "2012-01-14", 2016: "2016-01-16", 2020: "2020-01-11", 2024: "2024-01-13"}
RULING = {2012: "KMT", 2016: "KMT", 2020: "DPP", 2024: "DPP"}
KMT_NAME = {2012: "馬英九", 2016: "朱立倫", 2020: "韓國瑜", 2024: "侯友宜"}
say = lambda *a: print(*a, flush=True)
txt = lambda d: d.astype(object).where(d.notna(), "").astype(str)
base_settings = lambda: E.Settings(E.read_table(os.path.join(HERE, "inputs", "settings_2028.csv")))
N, SEED = int(base_settings().num("draws")), int(base_settings().num("seed"))       # the same two cells the engine reads


def same(a, b):
    """equal to nine significant digits, so that a different computer does not fail the gate on rounding"""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    return a == b


# ------------------------------------------------------------------------------------------------ gate 1
def gate1():
    tmp = tempfile.mkdtemp()
    try:
        shutil.copytree(DATA, os.path.join(tmp, "data"))
        shutil.copytree(os.path.join(ROOT, "scripts"), os.path.join(tmp, "scripts"))
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        for s in ("fit_01_structural", "fit_02_polls", "fit_03_national_links", "fit_04_drift_and_list"):
            subprocess.run([sys.executable, os.path.join(tmp, "scripts", s + ".py")], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        out = {}
        for f in ("structural", "polls", "national", "drift_list"):
            a, b = (open(os.path.join(p, f"diagnostics_{f}.json"), "rb").read() for p in (DATA, os.path.join(tmp, "data")))
            out[f] = "identical" if a == b else ("same to nine digits" if same(json.loads(a), json.loads(b)) else "DIFFERENT")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dict(files=out, passed="DIFFERENT" not in out.values())


# ------------------------------------------------------------------------------------------------ gates 2 and 3
class PastMap:
    """the districts of a past election in the form the engine's district step expects"""
    def __init__(self, z):
        self.k = len(z)
        self.leaning, self.margin, self.known_inc = z.last_lean.to_numpy(float), z.last_margin.to_numpy(float), z.INC.to_numpy(float)
        self.sitting, self.held, self.district_poll = self.known_inc, np.sign(self.margin), np.full(len(z), np.nan)
        self.counties, self.county = np.unique(z.county.to_numpy(), return_inverse=True)


def district_edits(f):
    names = ("district_lean", "district_margin", "district_incumbent")
    e = {k: v for k, v in zip(names, f["coef"])}
    e.update({f"{k} (uncertainty)": v for k, v in zip(names, f["se"])})
    e.update(corr_lean_margin=f["corr"]["lean_margin"], corr_lean_incumbent=f["corr"]["lean_incumbent"], corr_margin_incumbent=f["corr"]["margin_incumbent"],
             county_share=f["county_share"], own_error=f["own_error"])
    return e


def level_edits(f):
    return {"level_constant": f["constant"], "level_constant (uncertainty)": f["se_constant"], "level_slope": f["slope"], "level_slope (uncertainty)": f["se_slope"], "level_correlation": f["corr"]}


def gates23():
    s0, d, t = base_settings(), F.district_table(), F.level_table()
    dr, rows, seats = E.Draws(N, SEED), [], {}
    for y in F.ELECTIONS:
        z = d[d.year == y]
        m, act = PastMap(z), z.margin.to_numpy(float)
        s = s0.edited({**district_edits(F.districts(y)), "level_constant": act.mean(), "level_constant (uncertainty)": 0, "level_slope": 0, "level_slope (uncertainty)": 0, "level_error": 0})
        x, _ = E.district_margins(m, s, dr, np.zeros(N))
        lo, hi = np.quantile(x, [.05, .95], axis=0)
        rows.append(pd.DataFrame(dict(year=y, inside=(act >= lo) & (act <= hi), z=(act - x.mean(axis=0)) / x.std(axis=0), p=(x < 0).mean(axis=0), won=act < 0)))
        s = s0.edited({**district_edits(F.districts(y)), **level_edits(F.level(y))})
        x, _ = E.district_margins(m, s, dr, np.full(N, float(t.president[y])))
        c = (x < 0).sum(axis=1)
        lo, mid, hi = (int(v) for v in np.quantile(c, [.05, .5, .95], method="inverted_cdf"))
        lo2, hi2 = np.quantile(x, [.05, .95], axis=0)
        seats[y] = dict(districts=int(len(z)), actual=int((act < 0).sum()), middle=mid, low=lo, high=hi, inside=bool(lo <= (act < 0).sum() <= hi), coverage_with_level_predicted=float(100 * ((act >= lo2) & (act <= hi2)).mean()))
        for k in [k for k in dr.keep if k[0] in ("own", "county", "stands_again")]:
            dr.keep.pop(k)                                       # the number of districts changes from year to year
    q = pd.concat(rows)
    bands = [dict(band=f"{100 * a:.0f} to {min(100, 100 * b):.0f}%", districts=int(((q.p >= a) & (q.p < b)).sum()), expected=float(q.p[(q.p >= a) & (q.p < b)].sum()), actual=int(q.won[(q.p >= a) & (q.p < b)].sum())) for a, b in E.BANDS]
    g2 = dict(n=len(q), coverage=float(100 * q.inside.mean()), size=F.rms(q.z), by_year={int(y): dict(coverage=float(100 * g.inside.mean()), size=F.rms(g.z)) for y, g in q.groupby("year")}, bands=bands, winners_right=float(100 * ((q.p > .5) == q.won).mean()))
    g2["passed"] = 85 <= g2["coverage"] <= 95 and .85 <= g2["size"] <= 1.15
    n_in = sum(v["inside"] for v in seats.values())
    return g2, dict(by_year=seats, inside=n_in, passed=n_in >= 3)


# ------------------------------------------------------------------------------------------------ gates 4 and 5
def numbers(r):
    """every probability in one column of the headline"""
    return {**{f"president: {p}": v for p, v in zip(E.PRESIDENTS, r["president"])}, **{f"control: {c}": v for c, v in zip(E.CONTROL, r["control"])}, "TPP clears 5%": r["tpp_clears_5"],
            **{f"pair: {p} / {c}": r["pair"][i][j] for i, p in enumerate(E.PRESIDENTS) for j, c in enumerate(E.CONTROL)}}


def gates45():
    pl, c = R("party_list.csv"), R("seat_rule_check.csv")
    ok = {}
    for y in F.ELECTIONS:
        q = pl[pl.year == y].reset_index(drop=True)
        got = dict(zip(q.party, E.largest_remainder(q.share.to_numpy(float)[None, :], 34, 5.0)[0]))
        want = c[(c.year == y)].set_index("party").list_by_rule.to_dict()
        ok[y] = bool(all(got.get(p, 0) == v for p, v in want.items()) and sum(got.values()) == 34)
    board = E.load_board(os.path.join(HERE, "test_inputs"), [])
    a = E.run_all(board, N, SEED)                                 # raises an error if any simulated election does not add up to 113
    b = E.run_all(board, N, SEED)
    strip = lambda r: json.dumps({k: v for k, v in r.items() if k != "used"}, sort_keys=True)
    g4 = dict(list_seats_exact=ok, runs_checked=1 + len(a["shadows"]), elections_checked=(1 + len(a["shadows"])) * 3 * N, passed=all(ok.values()))
    heads = {SEED: a["headline"]["states"]}
    for sd in range(SEED + 1, SEED + 10):
        heads[sd] = E.run_all(board, N, sd, shadows=False)["headline"]["states"]
    def gap(x, y, cols):
        return max((100 * abs(numbers(x[k])[m] - numbers(y[k])[m]), k, m) for k in cols for m in numbers(x[k]))
    cols = ("joint", "separate", "noticket", "blend")
    seeds = sorted(heads)
    pairs = [(gap(heads[i], heads[j], ("blend",))[0], gap(heads[i], heads[j], cols)[0]) for n, i in enumerate(seeds) for j in seeds[n + 1:]]
    first = gap(heads[SEED], heads[SEED + 1], ("blend",))
    g5 = dict(draws=N, mark=GATE5_MARK, same_seed_identical=strip(a) == strip(b), largest_gap_blended=first[0], where=first[2], largest_gap_any_column=gap(heads[SEED], heads[SEED + 1], cols)[0], where_any=" / ".join(gap(heads[SEED], heads[SEED + 1], cols)[1:]),
              seed_pairs=len(pairs), pairs_within_blended=float(np.mean([p[0] <= GATE5_MARK for p in pairs])), pairs_within_any=float(np.mean([p[1] <= GATE5_MARK for p in pairs])))
    g5["passed"] = g5["same_seed_identical"] and g5["largest_gap_blended"] <= GATE5_MARK
    return g4, g5


# ------------------------------------------------------------------------------------------------ gates 6 and 7
def gates67():
    t = F.stored("polls")["tier_rules_left_out"]
    g6 = dict(races=t["n"], coverage=t["cover90"], size=t["rms_z"], winners_right=t["winners_right"], passed=t["cover90"] >= 80 and .79 <= t["rms_z"] <= 1.20)
    f, err = F.final_polls(), base_settings().num("poll_to_vote_error")
    rows = {int(y): dict(houses=int(r.houses), average_lead=float(r.lead), result=float(r.result), miss=float(r.miss), in_typical_errors=float(abs(r.miss) / err), left_out_miss=float(r.miss - f.miss.drop(y).mean()), left_out_in_typical_errors=float(abs(r.miss - f.miss.drop(y).mean()) / err)) for y, r in f.iterrows()}
    return g6, dict(by_year=rows, largest=max(v["in_typical_errors"] for v in rows.values()), beyond_two=[y for y, v in rows.items() if v["in_typical_errors"] > 2])


# ------------------------------------------------------------------------------------------------ replays
def left_out(y):
    """every fitted setting rebuilt without election y"""
    pol, drf = F.stored("polls"), F.stored("drift_list")
    others = lambda d: [float(v) for k, v in d.items() if int(k) != y]
    ms, sd = lambda v: F.rms(v), lambda v: float(np.std(v, ddof=1))
    he, dl, dt_, miss = others(pol["president"]["house_effect"]["by_year"]), others(drf["drift"]["line"]["by_campaign"]), others(drf["third_drift"]["root"]["by_campaign"]), [v for k, v in F.final_polls().miss.items() if k != y]
    e = {"house_spread": ms(he), "house_spread (uncertainty)": "|".join(map(str, he)), "drift_lead": ms(dl), "drift_lead (uncertainty)": "|".join(map(str, dl)), "drift_tpp_candidate": ms(dt_), "drift_tpp_candidate (uncertainty)": "|".join(map(str, dt_)),
         "poll_penalty": float(np.mean(miss)), "poll_penalty (uncertainty)": sd(miss) / math.sqrt(len(miss))}
    third = [x for x in pol["third"] if not (x["level"] == "president" and int(x["year"]) == y)]
    lo, hi = [x["kept"] for x in third if x["level"] == "president" and x["polled_share"] < 20], [x["kept"] for x in third if x["polled_share"] >= 25]
    e.update({"third_keeps_low": float(np.mean(lo)), "third_keeps_high": float(np.mean(hi)), "third_keeps_high (uncertainty)": max(.05, sd(hi))})
    if y in F.ELECTIONS:
        g, lp = others(F.list_gap().to_dict()), others(drf["list_gap"]["printed"]["miss_by_election"])
        e.update({**district_edits(F.districts(y)), **level_edits(F.level(y)), "list_gap_shift": float(np.mean(g)), "list_gap_shift (uncertainty)": sd(g), "list_poll_error": ms(lp)})
    return e


def poll_table(y):
    """every presidential poll on file for this campaign, in the engine's own format"""
    p = R("polls_input.csv")
    p = p[(p.level == "president") & (p.year == y)]
    a = pd.DataFrame(dict(house=p.house, sponsor_class=p.sponsor_class, mode=p["mode"], field_end=p.field_end, published=p.published, n=p.n, ballot="three-way", dpp_pct=p.green_pct, kmt_pct=p.blue_pct, tpp_pct=p.other_pct))
    w = R("president_waves_input.csv")
    w = w[(w.cycle == y) & w.ballot.isin(["three-way", "two-way"])]
    b = pd.DataFrame(dict(house=w.house, sponsor_class="media", mode="stated", field_end=w.date, published=np.nan, n=np.nan, ballot=w.ballot, dpp_pct=w.dpp_pct, kmt_pct=w.kmt_pct, tpp_pct=w.third_pct))
    q = pd.concat([b, a], ignore_index=True)
    q["kmt_nominee"], q["other_pct"], q["undecided_pct"], q["real_ticket"] = KMT_NAME[y], np.nan, np.nan, ""
    return txt(q)


def replay_settings(y, as_of, how):
    s = base_settings()
    s.value = {k: v for k, v in s.value.items() if not k.startswith("nominee:")}
    s.value[f"nominee: {KMT_NAME[y]}"], s.spread[f"nominee: {KMT_NAME[y]}"] = "100", ""
    s = s.edited(dict(run_label="REPLAY", forecast_date=as_of, vote_date=VOTE[y], ruling_party=RULING[y], odds_joint_ticket=0, odds_separate_tickets=100, odds_no_tpp_ticket=0))
    return s.edited(left_out(y)) if how == "left out" else s


def map_2024(nominated):
    """the 2020 results on the 2024 map. nominated = candidates known (January 2024) or not (July 2023)"""
    d = R("ly_districts.csv")
    d = d[d.year == 2024].reset_index(drop=True)
    side = np.where(d.prev_holder == "B", 1, -1)
    tpp = (d.nongreen_party == "台灣民眾黨") & nominated
    m = pd.DataFrame(dict(district=d.district, county=d.county, margin_2024=d.prev_margin, lean_2024=d.prev_pres_dpp - d.nat_prev_pres_dpp, sitting_side=side, INC_2028=d.INC if nominated else np.nan, blue_white_overlap_2028=np.nan,
                          tpp_rival_share_2024=np.nan, district_poll_gap=np.nan, nongreen_party_2028=np.where(tpp, "TPP", "KMT"), independent_member=np.where((d.district == "苗栗縣1") & nominated, "1", ""), tpp_candidate_share_2024=np.nan))
    return txt(m)


HAPPENED = dict(president="DPP", control=E.CONTROL[2], margin=-6.56, DPP=51, KMT=52, TPP=8, Others=2)


def replay_2024(as_of, nominated, how):
    s = replay_settings(2024, as_of, how)
    lp = R("list_polls_input.csv")
    lp = lp[(lp.year == 2024)]
    lists = txt(pd.DataFrame(dict(house=lp.house, sponsor_class=lp.sponsor_class, mode=lp["mode"], field_end=lp.field_end, published=np.nan, n=lp.n, dpp_pct=lp["民主進步黨"], kmt_pct=lp["中國國民黨"], tpp_pct=lp["台灣民眾黨"],
                                  others_pct=lp[["時代力量", "台灣基進"]].sum(axis=1, min_count=1), undecided_pct=lp.undecided_pct)))
    houses = txt(F.houses(before=2024))
    board = E.Board(s, poll_table(2024), lists, map_2024(nominated), houses, [])
    r = E.run_all(board, N, SEED, shadows=False)
    np_ = E.summarise(board, E.simulate(board, E.Draws(N, SEED), dict(no_polls=1)))["states"]["separate"]
    h = r["headline"]["states"]["separate"]
    i, j = E.PRESIDENTS.index(HAPPENED["president"]), E.CONTROL.index(HAPPENED["control"])
    q = lambda v, x: dict(middle=v[2], low90=v[0], high90=v[4], low50=v[1], high50=v[3], happened=x, inside90=bool(v[0] <= x <= v[4]), inside50=bool(v[1] <= x <= v[3]))
    return dict(months=board.months, polls=[dict(house=u.house, date=str(u.date), gap=float(u.gap_printed), lean=float(u.lean), weight=float(u.weight_pct)) for u in r["used"].itertuples()], lead_today=r["headline"]["lead_today"], tpp_today=r["headline"]["tpp_today"],
                list_polls=r["headline"]["avg_list_tpp"] is not None, president=dict(zip(E.PRESIDENTS, h["president"])), control=dict(zip(E.CONTROL, h["control"])), pair=h["pair"], pair_that_happened=h["pair"][i][j],
                rank_of_pair=int(1 + (np.array(h["pair"]) > h["pair"][i][j]).sum()), margin=q(h["margin"], HAPPENED["margin"]), seats={p: q(h["seats"][p], HAPPENED[p]) for p in ("DPP", "KMT", "TPP", "Others")}, tpp_clears_5=h["tpp_clears_5"],
                no_polls=dict(president=dict(zip(E.PRESIDENTS, np_["president"])), pair_that_happened=np_["pair"][i][j]))


def replay_president(y, how):
    """steps 1 to 4 only, from the final polls: the last day on which polls could be published"""
    as_of = str(dt.date.fromisoformat(VOTE[y]) - dt.timedelta(days=11))
    s = replay_settings(y, as_of, how)
    p = poll_table(y)
    blank = map_2024(True)
    none = pd.DataFrame(columns=E.LIST_COLUMNS).astype(str)
    board = E.Board(s, p, none, blank, pd.DataFrame(columns=["house", "lean_used", "own_record"]), [])
    r = E.presidency(board, s, E.Draws(N, SEED))
    n = R("president_national.csv").set_index("year").loc[y]
    act = float(n.kmt_share - n.dpp_share)
    v = E.quantiles(r["S"])
    w = np.bincount(r["winner"]["separate"], minlength=3) / N
    return dict(as_of=as_of, houses=len(r["used"]), lead_today=float(r["lead_today"].mean()), winner="KMT" if act > 0 else "DPP", probability_of_winner=float(w[1] if act > 0 else w[0]), margin=dict(middle=v[2], low90=v[0], high90=v[4], low50=v[1], high50=v[3], happened=act, inside90=bool(v[0] <= act <= v[4]), inside50=bool(v[1] <= act <= v[3])),
                third=dict(polled=float(r["T_today"].mean()), middle=float(np.median(r["T_vote"])), happened=float(n.third_share)))


def main():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    word = lambda x: "PASS" if x else "FAIL"
    say("Gate 1: reproducing the fits ..."); OUT["gate1"] = gate1(); say("  ", word(OUT["gate1"]["passed"]), OUT["gate1"]["files"])
    say("Gates 2 and 3: districts, each election left out ..."); OUT["gate2"], OUT["gate3"] = gates23(); g = OUT["gate2"]
    say("  ", word(g["passed"]), f"gate 2: 90% range covers {g['coverage']:.1f}% of {g['n']} districts, size of standardised misses {g['size']:.2f}", {y: (round(v["coverage"]), round(v["size"], 2)) for y, v in g["by_year"].items()})
    say("  ", word(OUT["gate3"]["passed"]), f"gate 3: {OUT['gate3']['inside']} of 4 inside", {y: f"{v['actual']} against {v['low']}-{v['high']}" for y, v in OUT["gate3"]["by_year"].items()})
    say("Gates 4 and 5: arithmetic and random numbers, on made-up polls ..."); OUT["gate4"], OUT["gate5"] = gates45(); g = OUT["gate5"]
    say("  ", word(OUT["gate4"]["passed"]), "gate 4: list seats exact", OUT["gate4"]["list_seats_exact"], f"; {OUT['gate4']['elections_checked']:,} simulated elections add up to 113")
    say("  ", word(g["passed"]), f"gate 5, {g['draws']:,} simulated elections: same seed identical {g['same_seed_identical']}; seed {SEED + 1} against seed {SEED}, largest gap {g['largest_gap_blended']:.2f} points in the blended column ({g['where']}), {g['largest_gap_any_column']:.2f} in any column ({g['where_any']})")
    say(f"      ten seeds, {g['seed_pairs']} pairs: {100 * g['pairs_within_blended']:.0f}% agree to {g['mark']} points in the blended column, {100 * g['pairs_within_any']:.0f}% in every column")
    OUT["gate6"], OUT["gate7"] = gates67(); g = OUT["gate6"]
    say("Gate 6:", word(g["passed"]), f"{g['races']} polled chief races, coverage {g['coverage']:.0f}%, size {g['size']:.2f}, right winner in {g['winners_right']}")
    say("Gate 7: report only.", {y: f"{v['miss']:+.1f} = {v['in_typical_errors']:.1f} typical errors" for y, v in OUT["gate7"]["by_year"].items()}, "beyond two:", OUT["gate7"]["beyond_two"] or "none")
    say("\nReplays of 2024 (separate tickets 100%)"); OUT["replay_2024"] = {}
    for name, as_of, nom in (("polls to 2 January 2024", "2024-01-02", True), ("polls to 31 July 2023", "2023-07-31", False)):
        for how in ("left out", "as specified"):
            r = OUT["replay_2024"][f"{name} | {how}"] = replay_2024(as_of, nom, how); m = r["margin"]
            say(f"  {name}, {how}: lead today {r['lead_today']:+.1f}, TPP candidate {r['tpp_today']:.0f}%; DPP {100 * r['president']['DPP']:.0f}%, KMT {100 * r['president']['KMT or joint ticket']:.0f}%, TPP {100 * r['president']['TPP']:.0f}%; margin {m['middle']:+.1f} ({m['low90']:+.0f} to {m['high90']:+.0f}), happened {m['happened']}")
            say("     seats", {p: f"{v['middle']} ({v['low90']}-{v['high90']}), was {v['happened']}{'' if v['inside90'] else ' OUTSIDE'}" for p, v in r["seats"].items()}, f"| pair that happened {100 * r['pair_that_happened']:.0f}% (rank {r['rank_of_pair']} of 12), with no polls {100 * r['no_polls']['pair_that_happened']:.0f}%")
            for p, row in zip(E.PRESIDENTS, r["pair"]):
                say(f"       {p:<22}" + "".join(f"{100 * x:>8.1f}" for x in row))
    say("\nPresidency alone, from the final polls"); OUT["replay_president"] = {}
    for y in (2012, 2016, 2020):
        for how in ("left out", "as specified"):
            r = OUT["replay_president"][f"{y} | {how}"] = replay_president(y, how); m = r["margin"]
            say(f"  {y}, {how}: {r['houses']} houses, lead today {r['lead_today']:+.1f}; {r['winner']} given {100 * r['probability_of_winner']:.0f}%; margin {m['middle']:+.1f} ({m['low90']:+.1f} to {m['high90']:+.1f}), happened {m['happened']:+.1f} {'inside' if m['inside90'] else 'OUTSIDE'}; third ticket {r['third']['middle']:.1f}, happened {r['third']['happened']:.1f}")
    must = [f"gate{i}" for i in range(1, 6)]
    OUT["gates_1_to_5_passed"] = all(OUT[g]["passed"] for g in must)
    os.makedirs(os.path.join(HERE, "validation"), exist_ok=True)
    json.dump(OUT, open(os.path.join(HERE, "validation", "validation_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    say("\nGates 1 to 5:", "all passed." if OUT["gates_1_to_5_passed"] else "NOT all passed: " + ", ".join(g for g in must if not OUT[g]["passed"]))
    return 0 if OUT["gates_1_to_5_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
