# -*- coding: utf-8 -*-
"""
Taiwan, January 2028: president and Legislative Yuan Monte Carlo -- v6 engine

PLAIN-LANGUAGE WALKTHROUGH
  You never need to open this file. Everything you may want to change is in the "inputs" folder and opens in Excel.
  Double-click "Run Taiwan 2028.bat" to run it.

  The engine plays the election as many times as the "draws" cell says (1,200,000). In every one it does the following.
   0. SETTINGS. It draws its own value for every uncertain setting in settings_2028.csv. A penalty of +1.9 with an
      uncertainty of 1.5 is therefore 1.2 in one election and 3.0 in the next. That is how doubt about the settings
      reaches the results.
   1. WHERE THE RACE STANDS. It picks the KMT nominee by your odds, takes each media house's latest poll naming that
      person, subtracts the house's known lean and averages. Big samples, steady houses and fresh polls count for more.
      This gives S, the KMT-DPP gap on separate tickets, and T, the TPP candidate's share of those who chose.
   2. DRIFT. S moves by about 2.6 points for every month left, in either direction. T moves too.
   3. FROM THE LAST POLLS TO THE VOTE. Adds the penalty against the ruling party and the usual final error.
   4. 藍白合. The same election is then played under all three states: joint ticket, separate tickets, and no TPP ticket
      without a deal. Your odds weight them afterwards. Playing all three on the same random draws means that a
      difference between them comes from the state and nothing else.
   5. THE DISTRICT LEVEL. S sets the average district margin. A joint ticket's own margin is never used here.
   6. EACH DISTRICT starts from its 2024 margin and lean, gains or loses with a sitting member, and gets a county error
      and its own error. A negative margin is a DPP win.
   7. SPLIT FIELDS. Where the TPP and the KMT both stood in 2024, a joint ticket gives the KMT part of the TPP's vote.
   8. THE PARTY LIST. The KMT-DPP list gap follows S. The TPP's share comes from list polls. Parties at 5% or more share
      34 seats by largest remainder.
   9. OTHER SEATS. 金門, 連江 and the six indigenous seats.
  10. THE COUNT. 113 seats, who controls them, and who won the presidency: the pair.

  SHADOW RUNS repeat everything with one edit each, on the same random draws. Each step has its own stream of random
  numbers, so an edit to one step cannot disturb another.
  WHAT IT WILL NOT DO. It prints no forecast for a named district. It stops, and says what is missing, if you have not
  given it what an edition needs. While run_label says TEST, every page is stamped as a test.

RUN:  python tw2028_engine.py [--inputs FOLDER] [--results FOLDER]      about half a minute
"""
import argparse, datetime as dt, hashlib, io, json, math, os, re, sys

import numpy as np
import pandas as pd

VERSION = "6.0.1"          # 6.0.1, 1 January 2027: 1,200,000 simulated elections, less memory. Same formulas and same figures as 6.0.0
HERE = os.path.dirname(os.path.abspath(__file__))
MONTH = 30.44                                             # days in a month, as in the fits
STATES = [("joint", "Joint ticket", "odds_joint_ticket"), ("separate", "Separate tickets", "odds_separate_tickets"),
          ("noticket", "No TPP ticket, no deal", "odds_no_tpp_ticket")]
PRESIDENTS = ["DPP", "KMT or joint ticket", "TPP"]
CONTROL = ["DPP has 57", "KMT alone has 57", "KMT and TPP together, neither alone", "Nobody without independents"]
BANDS = [(0, .1), (.1, .3), (.3, .7), (.7, .9), (.9, 1.0001)]
# One stream of random numbers per step. Add new names at the END only: the position fixes the stream.
SLICE = 100_000          # large tables are worked through in slices of this many simulated elections, to save memory
STEPS = ["nominee", "house_spread", "joint_a", "joint_b", "noticket_a", "noticket_b", "drift_size", "drift", "drift_tpp_size",
         "drift_tpp", "penalty", "poll_to_vote", "keep_low", "keep_high", "level_numbers", "level_error", "district_numbers",
         "county", "own", "stands_again", "rival_gain", "list_gap", "list_correction", "list_poll_error", "tpp_start",
         "tpp_list_drift", "tpp_list_kept", "others_share", "other_clears", "other_size", "islands", "indigenous",
         "indigenous_side", "tpp_contests"]


# ---------------------------------------------------------------------------------------------------- reading the inputs
class NotReady(Exception):
    """raised with a list of plain sentences saying what is missing"""


def read_table(path):
    """Reads a CSV however Excel saved it. Tries UTF-8 first, then the Chinese and Western Windows code pages."""
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp950", "gb18030", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    first = text.split("\n", 1)[0]
    sep = ";" if first.count(";") > first.count(",") else ("\t" if first.count("\t") > first.count(",") else ",")
    d = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, sep=sep)
    d.columns = [c.strip() for c in d.columns]
    return d


def number(x):
    s = str(x).strip().replace("\u2212", "-").replace(",", "").replace("%", "").lstrip("+")
    if s == "" or s.lower() in ("nan", "none"):
        return None
    try:
        return float(s)
    except ValueError:
        raise NotReady([f'I expected a number but found "{x}".'])


def date(x):
    """2027-03-13, 2027/3/13 or 13/3/2027 (Excel's Hong Kong and Thai order: the day comes first)"""
    s = str(x).strip().split(" ")[0]
    if s == "" or s.lower() in ("nan", "none"):
        return None
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)
    if m:
        return dt.date(int(m[3]), int(m[2]), int(m[1]))
    raise NotReady([f'I could not read "{x}" as a date. Please type it as 2027-03-13.'])


class Settings:
    """settings_2028.csv in memory: a value and an uncertainty for every name"""
    def __init__(self, table):
        self.value, self.spread = {}, {}
        for r in table.itertuples(index=False):
            name = r.name.strip()
            if name and not name.startswith("#"):
                self.value[name], self.spread[name] = r.value.strip(), r.uncertainty.strip()

    def edited(self, edits):
        new = object.__new__(Settings)
        new.value, new.spread = dict(self.value), dict(self.spread)
        for k, v in (edits or {}).items():
            if k.endswith("(uncertainty)"):
                new.spread[k[:-13].strip()] = str(v)
            else:
                assert k in new.value, k
                new.value[k] = str(v)
        return new

    def text(self, k):
        if k not in self.value:
            raise NotReady([f'settings_2028.csv has no line called "{k}".'])
        return self.value[k]

    def num(self, k, default=None):
        v = number(self.text(k))
        if v is None and default is None:
            raise NotReady([f'The line "{k}" in settings_2028.csv has no value.'])
        return default if v is None else v

    def sd(self, k):
        return number(self.spread.get(k, "")) or 0.0

    def seen(self, k):
        """a setting recorded as several past campaigns: returned so that their typical size equals the value"""
        v = self.num(k)
        s = [number(x) for x in self.spread.get(k, "").split("|") if x.strip()]
        return np.array([v]) if len(s) < 2 else np.array(s) * v / math.sqrt(np.mean(np.square(s)))

    def span(self, k):
        a, b = self.spread[k].split(" to ")
        return number(a), number(b)

    def nominees(self):
        o = {k.split(":", 1)[1].strip(): number(v) for k, v in self.value.items() if k.startswith("nominee:")}
        return {k: v for k, v in o.items() if v}


POLL_COLUMNS = ["house", "sponsor_class", "mode", "field_end", "published", "n", "ballot", "kmt_nominee", "dpp_pct", "kmt_pct",
                "tpp_pct", "other_pct", "undecided_pct", "real_ticket"]
LIST_COLUMNS = ["house", "sponsor_class", "mode", "field_end", "published", "n", "dpp_pct", "kmt_pct", "tpp_pct", "others_pct",
                "undecided_pct"]


def clean_polls(t, needed, as_of, notes, what):
    """keeps what section 6 of the specification admits: media-funded, not automated, dated on or before the forecast"""
    miss = [c for c in needed if c not in t.columns]
    if miss:
        raise NotReady([f"{what} is missing the column(s): {', '.join(miss)}."])
    t = t[t.house.str.strip() != ""].copy()
    rows = []
    for r in t.to_dict("records"):
        tag = f"{r['house'].strip()} {r['field_end'] or r['published']}"
        d = date(r["field_end"]) or date(r["published"])
        if d is None:
            notes.append(f"{what}: {tag} has no date, so it was left out.")
        elif d > as_of or (date(r["published"]) or d) > as_of:
            notes.append(f"{what}: {tag} is dated after the forecast date, so it was left out.")
        elif r["sponsor_class"].strip().lower() != "media":
            notes.append(f"{what}: {tag} was not paid for by a news organisation, so it was left out.")
        elif r["mode"].strip().lower() in ("ivr", "automated"):
            notes.append(f"{what}: {tag} used automated calls, so it was left out.")
        else:
            q = {k: number(r[k]) for k in needed if k.endswith("_pct") or k == "n"}
            q.update(house=r["house"].strip(), date=d)
            for k in ("ballot", "kmt_nominee", "real_ticket"):
                if k in needed:
                    q[k] = r[k].strip()
            rows.append(q)
    out = pd.DataFrame(rows, columns=[c for c in needed if c.endswith("_pct") or c in ("n", "ballot", "kmt_nominee", "real_ticket")] +
                       ["house", "date"])
    for c in out.columns:
        if c.endswith("_pct") or c == "n":
            out[c] = pd.to_numeric(out[c]).astype(float)
    return out


class Board:
    """everything one run needs: settings, polls, list polls, the district map and the house records"""
    def __init__(self, settings, polls, lists, seats, houses, notes=None):
        self.settings, self.notes = settings, notes if notes is not None else []
        self.as_of = date(settings.text("forecast_date")) or dt.date.today()
        self.vote = date(settings.text("vote_date"))
        if self.vote is None or self.vote < self.as_of:
            raise NotReady(["vote_date must be filled in and must not be earlier than forecast_date."])
        self.months = (self.vote - self.as_of).days / MONTH
        self.polls = clean_polls(polls, POLL_COLUMNS, self.as_of, self.notes, "presidential_polls_2028.csv")
        self.lists = clean_polls(lists, LIST_COLUMNS, self.as_of, self.notes, "list_polls_2028.csv")
        bad = sorted(set(self.polls.ballot) - {"three-way", "two-way", "joint ticket"})
        if bad:
            raise NotReady([f'The ballot column accepts three-way, two-way or joint ticket. I found: {", ".join(bad)}.'])
        self.lean = {r.house.strip(): number(r.lean_used) or 0.0 for r in houses.itertuples()}
        self.record = {r.house.strip(): number(r.own_record) for r in houses.itertuples()}
        for h in sorted(set(self.polls.house) - set(self.lean)):
            self.notes.append(f"{h} is not in house_record_2028.csv, so no lean was taken off. If you expected one, check the spelling.")
        for k in sorted(set(self.polls.kmt_nominee) - set(settings.nominees())):
            self.notes.append(f"Polls naming {k} were not used, because {k} has no odds in settings_2028.csv.")
        self.load_map(seats)

    def load_map(self, m):
        f = m[m.margin_2024.str.strip().ne("") & ~m.county.isin(["金門縣", "連江縣"])].reset_index(drop=True)
        col = lambda c: np.array([number(x) if number(x) is not None else np.nan for x in f[c]], float)
        self.k = len(f)
        self.margin, self.leaning = col("margin_2024"), col("lean_2024")
        self.sitting = np.nan_to_num(col("sitting_side"))                       # +1 blue member, -1 DPP member, 0 empty
        self.held = np.where(self.sitting != 0, self.sitting, np.where(self.margin < 0, -1, 1))
        self.known_inc = col("INC_2028")                                        # blank until nominations close
        self.rival = np.nan_to_num(col("tpp_rival_share_2024"))
        self.overlap = col("blue_white_overlap_2028")
        self.district_poll = col("district_poll_gap")
        self.party = f.nongreen_party_2028.str.strip().to_numpy()
        self.independent = (f.independent_member.str.strip() == "1").to_numpy()
        self.tpp_ran = np.array([(number(x) or 0) > 0 for x in f.tpp_candidate_share_2024])
        self.counties, self.county = np.unique(f.county.to_numpy(), return_inverse=True)
        self.islands = int(m.county.isin(["金門縣", "連江縣"]).sum())
        assert self.k + self.islands == 73, "the map must hold 73 districts"


def load_board(folder, notes):
    names = ["settings_2028.csv", "presidential_polls_2028.csv", "list_polls_2028.csv", "ly_baseline_2028.csv", "house_record_2028.csv"]
    gone = [n for n in names if not os.path.exists(os.path.join(folder, n))]
    if gone:
        raise NotReady([f"I could not find {n} in the inputs folder." for n in gone])
    t = [read_table(os.path.join(folder, n)) for n in names]
    s = Settings(t[0])
    problems = readiness(s)
    if problems:
        raise NotReady(problems)
    return Board(s, *t[1:], notes=notes)


def readiness(s):
    """what an edition needs from you before it can run"""
    p = []
    if not s.nominees():
        p.append('No odds for the KMT nominee. Fill in the value column of the "nominee:" lines in settings_2028.csv.')
    if sum(number(s.value[k]) or 0 for _, _, k in STATES) <= 0:
        p.append("No odds for the three 藍白合 states in settings_2028.csv.")
    if s.text("run_label").upper() != "TEST" and s.text("odds_are_mine").lower() != "yes":
        p.append("The three 藍白合 odds are still the test values. Set your own, then type yes on the line odds_are_mine.")
    return p


# ---------------------------------------------------------------------------------------------------- random numbers
class Draws:
    """Every random number of every step, one stream per step. Asking twice gives the same numbers, which is what lets the
    shadow runs share the headline's draws."""
    def __init__(self, n, seed):
        self.n, self.seed, self.keep = n, seed, {}

    def _rng(self, step):
        return np.random.default_rng(np.random.SeedSequence(self.seed, spawn_key=(STEPS.index(step),)))

    def _get(self, key, make):
        if key not in self.keep:
            self.keep[key] = make()
        return self.keep[key]

    def normal(self, step, k=None):
        shape = self.n if k is None else (self.n, k)
        return self._get((step, "n", k), lambda: self._rng(step).standard_normal(shape, dtype=np.float32 if k and k > 9 else float))

    def uniform(self, step, k=None):
        shape = self.n if k is None else (self.n, k)
        return self._get((step, "u", k), lambda: self._rng(step).random(shape, dtype=np.float32 if k and k > 9 else float))

    def student(self, step, df, k=None):
        """t-distribution rescaled so that its typical error is exactly 1 (the trap in section 5 of the specification).
        With one or two degrees of freedom that error is infinite, so there the scale makes two draws in three fall
        inside 1, and nothing goes beyond 3."""
        def make():
            r, shape = self._rng(step), self.n if k is None else (self.n, k)
            t, wide = r.standard_normal(shape), shape if step != "level_numbers" else (self.n, 1)
            for i in range(0, self.n, SLICE):                     # in slices, to save memory. The numbers are the same
                j = min(i + SLICE, self.n)
                t[i:j] /= np.sqrt(r.chisquare(df, j - i if k is None else (j - i, wide[1])) / df)
            if df > 2:
                t *= math.sqrt((df - 2) / df)
                return t.astype(np.float32) if k and k > 9 else t
            return np.clip(t / (1.3213 if df == 2 else 1.8367), -3, 3)
        return self._get((step, "t", df, k), make)

    def pick(self, step, values):
        """one of the listed values, each equally likely"""
        return values[np.minimum((self.uniform(step) * len(values)).astype(int), len(values) - 1)]


# ---------------------------------------------------------------------------------------------------- step 1
def latest(p, kinds):
    """each house's latest poll of these kinds; on the same day a three-way question beats a two-way one"""
    q = p[p.ballot.isin(kinds) & ((p.ballot != "joint ticket") | (p.real_ticket.str.lower() == "yes"))]
    q = q.assign(rank=q.ballot.map({"three-way": 2, "two-way": 1, "joint ticket": 0})).sort_values(["date", "rank"])
    return q.groupby("house", sort=False).tail(1).reset_index(drop=True)


def cap_weights(w, cap):
    w = w / w.sum()
    fixed = np.zeros(len(w), bool)
    while (w > cap + 1e-12).any():
        fixed |= w > cap
        w = np.where(fixed, cap, w * (1 - cap * fixed.sum()) / w[~fixed].sum())
    return w


def weights(board, s, q):
    """one row of weights for each value the spread between houses can take"""
    g, b = q.dpp_pct.to_numpy(float), q.kmt_pct.to_numpy(float)
    n = q.n.to_numpy(float)
    samp = np.where(np.isnan(n), s.num("sampling_error"), 100 * np.sqrt(np.maximum((g + b) / 100 - ((b - g) / 100) ** 2, 0) / np.where(np.isnan(n), 1, n)))
    age = np.array([(board.as_of - d).days / MONTH for d in q.date])
    own = np.array([board.record.get(h) if board.record.get(h) is not None else np.nan for h in q.house], float)
    out = []
    for v in s.seen("house_spread"):
        spread = np.where(np.isnan(own), v, (v + own) / 2)
        w = 1 / (samp ** 2 + spread ** 2 + s.num("poll_fading") ** 2 * age)
        out.append(cap_weights(w, s.num("largest_house_weight") / 100) if len(q) >= s.num("largest_house_weight_from") else w / w.sum())
    return np.array(out)


def standing(board, s, dr, nominee, a_n, b_n, a_j, b_j):
    """today's gap and TPP share with this nominee, one value for each simulated election"""
    p = board.polls[board.polls.kmt_nominee == nominee]
    q = latest(p, ["three-way", "two-way", "joint ticket"])
    if not len(q):
        raise NotReady([f"You give {nominee} odds as KMT nominee, but no admissible poll names that person. Add a poll or set the odds to zero."])
    which = dr.pick("house_spread", np.arange(len(s.seen("house_spread"))))
    three = latest(p[p.tpp_pct.notna()], ["three-way"])            # a poll that does not print the TPP's share says nothing about it
    if len(three):
        tot = three[["dpp_pct", "kmt_pct", "tpp_pct", "other_pct"]].fillna(0).sum(axis=1)
        T = (weights(board, s, three) @ (100 * three.tpp_pct / tot).to_numpy(float))[which]
    else:
        sup = number(s.text("tpp_party_support"))
        if sup is None:
            raise NotReady([f"No three-way poll names {nominee}, so I need the TPP's party support (tpp_party_support in settings_2028.csv)."])
        T = np.clip(sup + s.sd("tpp_party_support") * dr.normal("tpp_start"), 0, 70)
    lean = np.array([board.lean.get(h, 0.0) for h in q.house]) * s.num("use_house_leans")
    gap = (q.kmt_pct - q.dpp_pct).to_numpy(float)
    if s.num("share_out_undecided"):
        gap = 100 * gap / q[["dpp_pct", "kmt_pct", "tpp_pct", "other_pct"]].fillna(0).sum(axis=1).to_numpy(float)
    W = weights(board, s, q)
    S = np.zeros(dr.n)
    for i, kind in enumerate(q.ballot):
        g = gap[i] - lean[i]
        if kind == "two-way":                                     # step 4 run backwards: the TPP had no candidate
            g = g * (100 - T + (a_n + b_n) * T) / 100 - (a_n - b_n) * T
        elif kind == "joint ticket":
            g = g * (100 - T + (a_j + b_j) * T) / 100 - (a_j - b_j) * T
        S += W[which, i] * g
    real = latest(p, ["joint ticket"])
    M = None
    if len(real) >= s.num("joint_polls_needed"):
        rl = np.array([board.lean.get(h, 0.0) for h in real.house]) * s.num("use_house_leans")
        M = (weights(board, s, real) @ ((real.kmt_pct - real.dpp_pct).to_numpy(float) - rl))[which]
    used = q.assign(nominee=nominee, gap_printed=(q.kmt_pct - q.dpp_pct), lean=lean, weight_pct=100 * W.mean(axis=0))
    return S, T, M, used, len(real)


# ---------------------------------------------------------------------------------------------------- steps 0 to 4
def share(dr, step, s, name, low=0.0, high=1.0):
    return np.clip(s.num(name) + s.sd(name) * dr.normal(step), low, high)


def presidency(board, s, dr):
    """steps 0 to 4. Everything here is one number per simulated election"""
    n, m = dr.n, board.months
    a_j = share(dr, "joint_a", s, "joint_to_kmt_side")
    b_j = np.minimum(share(dr, "joint_b", s, "joint_to_dpp"), 1 - a_j)
    a_n = share(dr, "noticket_a", s, "noticket_to_kmt_side")
    b_n = np.minimum(share(dr, "noticket_b", s, "noticket_to_dpp"), 1 - a_n)
    odds = s.nominees()
    cum = np.cumsum(list(odds.values())) / sum(odds.values())
    who = np.minimum(np.searchsorted(cum, dr.uniform("nominee"), side="right"), len(odds) - 1)
    S0, T0, M0, used, n_real = np.zeros(n), np.zeros(n), np.full(n, np.nan), [], 0
    for i, name in enumerate(odds):
        si, ti, mi, ui, nr = standing(board, s, dr, name, a_n, b_n, a_j, b_j)
        pick = who == i
        S0[pick], T0[pick] = si[pick], ti[pick]
        if mi is not None:
            M0[pick] = mi[pick]
        used.append(ui)
        n_real = max(n_real, nr)
    forced = number(s.text("override_lead_today"))
    if forced is not None:
        S0 = np.full(n, forced)
    # step 2: drift
    move = s.num("drift_centre") * m + dr.pick("drift_size", s.seen("drift_lead")) * m * dr.normal("drift")
    S1 = S0 + move
    T1 = np.clip(T0 + dr.pick("drift_tpp_size", s.seen("drift_tpp_candidate")) * math.sqrt(m) * dr.normal("drift_tpp"), 0, 70)
    # step 3: from the final polls to the vote
    side = 1 if s.text("ruling_party").upper() == "DPP" else -1
    last = side * (s.num("poll_penalty") + s.sd("poll_penalty") * dr.student("penalty", 3)) + s.num("poll_to_vote_error") * dr.student("poll_to_vote", 5)
    S2 = S1 + last
    if s.num("no_polls"):
        S2, M0 = s.num("no_poll_error") * dr.normal("drift"), np.full(n, np.nan)
    lo = np.clip(s.num("third_keeps_low") + s.sd("third_keeps_low") * dr.student("keep_low", 2), 0, 1)      # three elections
    hi = share(dr, "keep_high", s, "third_keeps_high")
    t0, t1 = s.num("third_low_mark"), s.num("third_high_mark")
    T2 = T1 * (lo + (hi - lo) * np.clip((T1 - t0) / (t1 - t0), 0, 1))
    lim = 98 - T2
    S_sep = np.clip(S2, -lim, lim)                                # no main party can fall below 1% of the vote
    # step 4: the three states
    def joined(a, b):
        S = np.clip(S2, -(98 - T1), 98 - T1)
        return 100 * (S + (a - b) * T1) / (100 - T1 + (a + b) * T1)
    J = np.where(np.isnan(M0), joined(a_j, b_j), np.clip(M0 + move + last, -96, 96))
    N = joined(a_n, b_n)
    dpp, kmt = (100 - T2 - S_sep) / 2, (100 - T2 + S_sep) / 2
    winner = dict(separate=np.argmax(np.column_stack([dpp, kmt, T2]), axis=1), joint=(J > 0).astype(int), noticket=(N > 0).astype(int))
    return dict(S=S_sep, move=move, T_today=T0, lead_today=S0, margin=dict(separate=S_sep, joint=J, noticket=N), winner=winner, T_vote=T2,
                nominee=who, used=pd.concat(used), real_joint_polls=n_real)


# ---------------------------------------------------------------------------------------------------- steps 5 to 7
def district_margins(board, s, dr, S):
    """steps 5 and 6: the blue side's margin in every district, one row per simulated election"""
    k = board.k
    z = dr.student("level_numbers", 4, 2)
    r = s.num("level_correlation")
    c0 = s.num("level_constant") + s.sd("level_constant") * z[:, 0]
    c1 = s.num("level_slope") + s.sd("level_slope") * (r * z[:, 0] + math.sqrt(1 - r * r) * z[:, 1])
    level = c0 + c1 * S + s.num("level_error") * dr.normal("level_error")
    names = ["district_lean", "district_margin", "district_incumbent"]
    R = np.array([[1, s.num("corr_lean_margin"), s.num("corr_lean_incumbent")], [s.num("corr_lean_margin"), 1, s.num("corr_margin_incumbent")],
                  [s.num("corr_lean_incumbent"), s.num("corr_margin_incumbent"), 1]])
    B = dr.normal("district_numbers", 3) @ np.linalg.cholesky(R).T * np.array([s.sd(x) for x in names]) + np.array([s.num(x) for x in names])
    stand = dr.uniform("stands_again", k) < s.num("stands_again")
    known = ~np.isnan(board.known_inc)
    fixed, sitting = np.nan_to_num(board.known_inc).astype(np.float32), board.sitting.astype(np.float32)
    x1, x2 = (board.leaning - board.leaning.mean()).astype(np.float32), (board.margin - board.margin.mean()).astype(np.float32)
    B, level = B.astype(np.float32), level.astype(np.float32)
    county, own = dr.normal("county", len(board.counties)), dr.student("own", int(s.num("own_error_shape")), k)
    w, have = s.num("district_poll_weight"), ~np.isnan(board.district_poll)
    mid = np.empty((dr.n, k), np.float32)
    for i in range(0, dr.n, SLICE):                               # in slices, to save memory
        q = slice(i, i + SLICE)
        inc = np.where(known, fixed, sitting * stand[q])
        m = B[q, :1] * x1
        m += level[q, None]
        m += B[q, 1:2] * x2
        m += (inc - inc.mean(axis=1, keepdims=True)) * B[q, 2:3]
        if w:                                                     # shadow run 4: a poll and the rule are about equally good
            f = w / (1 + w)
            m[:, have] = (1 - f) * m[:, have] + f * (board.district_poll[have] + s.num("district_poll_shift"))
        if s.num("open_seat_penalty"):                            # shadow run 5
            m -= s.num("open_seat_penalty") * (board.held * (inc == 0)).astype(np.float32)
        m += (s.num("county_share") * county[q])[:, board.county].astype(np.float32, copy=False)
        m += (s.num("own_error") * own[q]).astype(np.float32, copy=False)
        mid[q] = m
    member = np.where(known, board.known_inc == 1, (board.sitting == 1) & stand)
    return mid, member


def districts(board, s, dr, S):
    """step 7 added: for each 藍白合 state, who wins each district"""
    mid, member = district_margins(board, s, dr, S)
    gain = np.clip(s.num("rival_gain") + s.sd("rival_gain") * dr.normal("rival_gain"), 0, .7)
    typical = board.rival[board.rival > 0].mean() if (board.rival > 0).any() else 18.5
    said = ~np.isnan(board.overlap)
    base, out = mid < 0, {}
    for key, _, _ in STATES:
        after = np.where(said, np.where(board.overlap == 1, np.maximum(board.rival, typical), 0), 0 if key == "joint" else board.rival)
        change = board.rival - after                              # TPP votes that come free for the main blue candidate
        cols = np.flatnonzero(change)
        g = base
        if len(cols):
            g = base.copy()
            g[:, cols] = mid[:, cols] + gain[:, None] * change[cols] < 0
        want = number(s.text("tpp_contests_districts"))
        if key == "separate" and want is not None:                # shadow run 7: extra TPP candidates, places picked at random
            free = np.flatnonzero(~board.tpp_ran)
            extra = int(want - board.tpp_ran.sum() - board.islands)
            if extra > 0:
                u = dr.uniform("tpp_contests", len(free))
                hit = u <= np.partition(u, extra - 1, axis=1)[:, extra - 1:extra]
                g = g.copy()
                for i in range(0, dr.n, SLICE):                   # in slices, to save memory
                    part = slice(i, i + SLICE)
                    g[part][:, free] = mid[part][:, free] - hit[part] * (gain[part] * typical)[:, None] < 0
        out[key] = g
    return out, member


# ---------------------------------------------------------------------------------------------------- step 8
def largest_remainder(shares, seats, threshold):
    """shares: one row per election, one column per party. Reproduces the list seats of 2012 to 2024 exactly (gate 4)"""
    ok = np.where(shares >= threshold, shares, 0.0)
    raw = seats * ok / ok.sum(axis=1, keepdims=True)
    whole = np.floor(raw + 1e-12)
    left = (seats - whole.sum(axis=1)).astype(int)
    rank = np.argsort(np.argsort(-(raw - whole), axis=1, kind="stable"), axis=1, kind="stable")
    return (whole + (rank < left[:, None])).astype(np.int16)


def party_list(board, s, dr, S, move, T_today):
    """list seats for the DPP, KMT, TPP and one other party, for a TPP share multiplied by 1 or by the joint-ticket factor"""
    q = board.lists.sort_values("date").groupby("house", sort=False).tail(1).reset_index(drop=True)
    G = S + s.num("list_gap_shift") + s.sd("list_gap_shift") * dr.student("list_gap", 3)
    avg_gap = avg_tpp = None
    if len(q):
        w = weights(board, s, q)[0] if len(s.seen("house_spread")) == 1 else weights(board, s, q).mean(axis=0)
        avg_gap = float(w @ (q.kmt_pct - q.dpp_pct).to_numpy(float))
        named = q[["dpp_pct", "kmt_pct", "tpp_pct", "others_pct"]].fillna(0).sum(axis=1)
        den = np.where(q.undecided_pct.notna(), 100 - q.undecided_pct.astype(float), named)
        avg_tpp = float(w @ (100 * q.tpp_pct.to_numpy(float) / den))
        if not s.num("no_polls"):
            P = avg_gap + move + s.num("list_poll_correction") + s.sd("list_poll_correction") * dr.student("list_correction", 2) \
                + s.num("list_poll_error") * dr.normal("list_poll_error")
            f = s.num("list_poll_weight") / 100
            G = (1 - f) * G + f * P
        start = np.full(dr.n, avg_tpp)
    elif number(s.text("tpp_party_support")) is not None:
        start = s.num("tpp_party_support") + s.sd("tpp_party_support") * dr.normal("tpp_start")
    else:                                                         # neither: scale down the presidential share
        start = s.num("tpp_list_over_candidate") * T_today + s.sd("tpp_list_over_candidate") * dr.normal("tpp_start")
    t = np.clip(start + s.num("tpp_list_drift") * math.sqrt(board.months) * dr.normal("tpp_list_drift"), 0, 60)
    z = dr.normal("tpp_list_kept")
    kept = np.where(t >= s.num("list_kept_mark"), s.num("list_kept_high") + s.sd("list_kept_high") * z,
                    s.num("list_kept_low") * np.exp(math.log(s.sd("list_kept_low")) * z))
    tpp = np.clip(t * np.clip(kept, 0, 1.6), 0, 60)
    lo, hi = s.span("other_party_size")
    big = np.where(dr.uniform("other_clears") < s.num("other_party_clears"), lo + (hi - lo) * dr.uniform("other_size"), 0)
    others = np.maximum(np.clip(s.num("others_list_share") + s.sd("others_list_share") * dr.normal("others_share"), 1, 35), big)
    out = {}
    for key, _, _ in STATES:
        x = tpp * (s.num("joint_list_factor") if key == "joint" else 1)
        main = 100 - x - others
        g = np.clip(G, -(main - 12), main - 12)                   # neither main party falls below 6%
        out[key] = (largest_remainder(np.column_stack([(main - g) / 2, (main + g) / 2, x, big]), int(s.num("list_seats")), s.num("list_threshold")), x)
    return out, avg_gap, avg_tpp


# ---------------------------------------------------------------------------------------------------- the whole election
def simulate(board, dr, edits=None):
    """steps 0 to 10 for one run; edits is what a shadow run changes"""
    s = board.settings.edited(edits)
    p = presidency(board, s, dr)
    won, member = districts(board, s, dr, p["S"])
    lists, avg_gap, avg_tpp = party_list(board, s, dr, p["S"], p["move"], p["T_today"])
    n = dr.n
    isl = (dr.uniform("islands", 2) < s.num("islands_kmt_holds")).sum(axis=1) + (board.islands - 2)
    moves = dr.uniform("indigenous") < s.num("indigenous_seat_moves")
    step = np.where(moves, np.where(dr.uniform("indigenous_side") < .5, 1, -1), 0)
    out = dict(states={}, used=p["used"], lead_today=float(p["lead_today"].mean()), tpp_today=float(p["T_today"].mean()), avg_list_gap=avg_gap,
               avg_list_tpp=avg_tpp, real_joint_polls=p["real_joint_polls"])
    for key, label, _ in STATES:
        g, (ls, x) = won[key], lists[key]
        ind = (~g[:, board.independent] & member[:, board.independent]).sum(axis=1)
        tpp_d = (~g[:, board.party == "TPP"]).sum(axis=1)
        dpp_d = g.sum(axis=1)
        kmt_d = board.k - dpp_d - tpp_d - ind
        dpp = dpp_d + ls[:, 0] + s.num("indigenous_dpp") + step
        kmt = kmt_d + ls[:, 1] + s.num("indigenous_kmt") - step + isl
        tpp = tpp_d + ls[:, 2]
        oth = ind + ls[:, 3] + s.num("indigenous_other") + board.islands - isl
        seats = np.column_stack([dpp, kmt, tpp, oth]).astype(np.int16)
        if not (seats.sum(axis=1) == 113).all():
            raise RuntimeError("the seats do not add up to 113")
        ctrl = np.where(dpp >= 57, 0, np.where(kmt >= 57, 1, np.where(kmt + tpp >= 57, 2, 3)))
        out["states"][key] = dict(label=label, winner=p["winner"][key], margin=p["margin"][key], seats=seats, control=ctrl, tpp_share=x,
                                  district_p=g.mean(axis=0), dpp_districts=dpp_d)
    return out


def quantiles(v, w=None, q=(.05, .25, .5, .75, .95)):
    if w is None:
        return [float(x) for x in np.quantile(v, q)]
    o = np.argsort(v, kind="stable")
    c = np.cumsum(w[o]) / w.sum()
    return [float(v[o][min(np.searchsorted(c, x), len(v) - 1)]) for x in q]


def summarise(board, run):
    """probabilities, ranges and the pair table: each state by itself, then blended with your odds"""
    s = board.settings
    odds = np.array([number(s.value[k]) or 0.0 for _, _, k in STATES])
    odds = odds / odds.sum()
    res = dict(odds={k: float(o) for (k, _, _), o in zip(STATES, odds)}, lead_today=run["lead_today"], tpp_today=run["tpp_today"],
               avg_list_gap=run["avg_list_gap"], avg_list_tpp=run["avg_list_tpp"], real_joint_polls=run["real_joint_polls"], states={})
    parts = []
    for (key, label, _), o in zip(STATES, odds):
        r = run["states"][key]
        pair = np.histogram2d(r["winner"], r["control"], bins=[np.arange(4) - .5, np.arange(5) - .5])[0] / len(r["winner"])
        hist = np.stack([np.bincount(r["seats"][:, j], minlength=114) for j in range(4)]) / len(r["winner"])
        both = np.bincount(r["seats"][:, 1] + r["seats"][:, 2], minlength=114) / len(r["winner"])
        bands = [(int(((r["district_p"] >= a) & (r["district_p"] < b)).sum()), float(r["district_p"][(r["district_p"] >= a) & (r["district_p"] < b)].sum())) for a, b in BANDS]
        res["states"][key] = pack(label, pair, hist, both, r["margin"], None, float((r["tpp_share"] >= s.num("list_threshold")).mean()), bands, quantiles(r["tpp_share"]))
        parts.append((o, pair, hist, both, r))
    live = [x for x in parts if x[0] > 0]
    v, w = np.concatenate([x[4]["margin"] for x in live]), np.concatenate([np.full(len(x[4]["margin"]), x[0]) for x in live])
    dp = sum(o * r["district_p"] for o, _, _, _, r in parts)
    bands = [(int(((dp >= a) & (dp < b)).sum()), float(dp[(dp >= a) & (dp < b)].sum())) for a, b in BANDS]
    tv = np.concatenate([x[4]["tpp_share"] for x in live])
    res["states"]["blend"] = pack("Blended with your odds", sum(o * p for o, p, _, _, _ in parts), sum(o * h for o, _, h, _, _ in parts), sum(o * b for o, _, _, b, _ in parts), v, w,
                                  float(sum(o * (r["tpp_share"] >= s.num("list_threshold")).mean() for o, _, _, _, r in parts)), bands, quantiles(tv, w))
    return res


def pack(label, pair, hist, both, margin, w, p5, bands, tshare):
    def rng(h):
        c = np.cumsum(h)
        return [int(np.searchsorted(c, q - 1e-12)) for q in (.05, .25, .5, .75, .95)]
    return dict(label=label, pair=pair.tolist(), president=pair.sum(axis=1).tolist(), control=pair.sum(axis=0).tolist(), margin=quantiles(margin, w),
                seats={p: rng(h) for p, h in zip(("DPP", "KMT", "TPP", "Others"), hist)}, blue_white=rng(both), mean_seats=[float((h * np.arange(114)).sum()) for h in hist],
                seat_distribution=hist.tolist(), tpp_clears_5=p5, tpp_list_share=tshare, district_bands=bands)


# ---------------------------------------------------------------------------------------------------- shadow runs
def shadow_list(s):
    """section 7 of the specification. The size of each edit is a line in settings_2028.csv"""
    v = lambda k: s.num(k)
    ab = lambda d: dict(joint_to_kmt_side=(v("joint_to_kmt_side") + v("joint_to_dpp") + d) / 2, joint_to_dpp=(v("joint_to_kmt_side") + v("joint_to_dpp") - d) / 2)
    return [("1", f"Leads shrink towards the DPP by {abs(v('shadow_1_drift_centre')):.1f} points a month, half the average early move", dict(drift_centre=v("shadow_1_drift_centre"))),
            ("2a", "No poll penalty against the ruling party", {"poll_penalty": 0, "poll_penalty (uncertainty)": 0}),
            ("2b", f"Poll penalty of {v('shadow_2_penalty'):+.0f}, the local-election size", dict(poll_penalty=v("shadow_2_penalty"))),
            ("3", "No correction for house leans", dict(use_house_leans=0)),
            ("4", "District polls admitted at half weight", dict(district_poll_weight=v("shadow_4_weight"))),
            ("5", f"Open seats move {v('shadow_5_open_seat'):.1f} points against the party that held them", dict(open_seat_penalty=v("shadow_5_open_seat"))),
            ("6", f"TPP list share times {v('shadow_6_list_factor'):.1f} under a joint ticket", dict(joint_list_factor=v("shadow_6_list_factor"))),
            ("7", f"TPP contests {v('shadow_7_tpp_contests'):.0f} districts on separate tickets", dict(tpp_contests_districts=v("shadow_7_tpp_contests"))),
            ("8a", f"Joint ticket: a minus b at {v('shadow_8_low'):.1f}", ab(v("shadow_8_low"))),
            ("8b", f"Joint ticket: a minus b at {v('shadow_8_high'):.1f}", ab(v("shadow_8_high"))),
            ("9", f"No polls at all: a tie with a typical error of {v('no_poll_error'):.0f}", dict(no_polls=1)),
            ("10", "Undecided voters shared out in proportion", dict(share_out_undecided=1, poll_penalty=v("shadow_10_penalty"), poll_to_vote_error=v("shadow_10_error")))]


def run_all(board, n=None, seed=None, shadows=True, say=lambda t: None):
    s = board.settings
    dr = Draws(int(n or s.num("draws")), int(seed if seed is not None else s.num("seed")))
    say("  headline ...")
    first = simulate(board, dr)
    res = dict(headline=summarise(board, first), used=first["used"], shadows=[], months=board.months, draws=dr.n, seed=dr.seed)
    if number(s.text("override_lead_today")) is not None:
        res["without_override"] = summarise(board, simulate(board, dr, dict(override_lead_today="")))
    if shadows:
        for key, label, edits in shadow_list(s):
            say(f"  shadow run {key} ...")
            r = summarise(board, simulate(board, dr, edits))
            if key == "9":
                res["no_polls"] = r
            res["shadows"].append(dict(key=key, label=label, **{k: r["states"][k] for k in ("joint", "separate", "noticket", "blend")}))
    return res


# ---------------------------------------------------------------------------------------------------- pages
def pct(x):
    return "under 1%" if 0 < x < .01 else ("over 99%" if 1 > x > .99 else f"{100 * x:.0f}%")


def table(head, rows, first=36, other=17):
    line = lambda r: f"  {str(r[0]):<{first}}" + "".join(f"{str(c):>{other}}" for c in r[1:])
    return [line(head), "  " + "-" * (first + other * (len(head) - 1))] + [line(r) for r in rows]


def block(r, keys=("joint", "separate", "noticket", "blend")):
    """the headline block: each state by itself, then blended"""
    st, out = r["states"], []
    head = {"joint": "Joint ticket", "separate": "Separate", "noticket": "No TPP ticket", "blend": "BLENDED"}
    odds = {**{k: pct(v) for k, v in r["odds"].items()}, "blend": ""}
    out += table([""] + [head[k] for k in keys], [["your odds of this state"] + [odds[k] for k in keys]])
    out += ["", "  WHO WINS THE PRESIDENCY"] + table([""] + [head[k] for k in keys], [[p] + [pct(st[k]["president"][i]) for k in keys] for i, p in enumerate(PRESIDENTS)])[2:]
    out += ["  Blue side's lead over the DPP, points", "    middle outcome" + " " * 20 + "".join(f"{st[k]['margin'][2]:>+17.0f}" for k in keys),
            "    half of outcomes between" + " " * 10 + "".join(f"{st[k]['margin'][1]:>+10.0f} to {st[k]['margin'][3]:>+3.0f}" for k in keys),
            "    nine in ten between" + " " * 15 + "".join(f"{st[k]['margin'][0]:>+10.0f} to {st[k]['margin'][4]:>+3.0f}" for k in keys)]
    out += ["", "  WHO CONTROLS THE LEGISLATIVE YUAN (57 of 113)"] + table([""] + [head[k] for k in keys], [[c] + [pct(st[k]["control"][i]) for k in keys] for i, c in enumerate(CONTROL)])[2:]
    out += ["", "  SEATS: middle (nine in ten between)"]
    out += table([""] + [head[k] for k in keys], [[p] + [f"{st[k]['seats'][p][2]} ({st[k]['seats'][p][0]}-{st[k]['seats'][p][4]})" for k in keys] for p in ("DPP", "KMT", "TPP", "Others")] +
                 [["KMT and TPP together"] + [f"{st[k]['blue_white'][2]} ({st[k]['blue_white'][0]}-{st[k]['blue_white'][4]})" for k in keys]])[2:]
    out += table([""] + [head[k] for k in keys], [["TPP clears 5% on the list"] + [pct(st[k]["tpp_clears_5"]) for k in keys]])[2:]
    out += ["", "  THE PAIR"]
    for k in keys:
        out += [f"  {st[k]['label']}"] + table(["president, then control of the LY"] + ["DPP 57", "KMT 57", "KMT+TPP 57", "nobody"], [[p] + [pct(x) for x in st[k]["pair"][i]] for i, p in enumerate(PRESIDENTS)], 34, 13) + [""]
    return out


def page(board, res, stamp, prints, triggers):
    s, h = board.settings, res["headline"]
    out = [stamp, f"TAIWAN 2028: PRESIDENT AND LEGISLATIVE YUAN   run: {s.text('run_label')}   engine v{VERSION}",
           f"Forecast date {board.as_of}. Polling day {board.vote} ({'not announced: assumed' if s.text('vote_date_announced').lower() != 'yes' else 'announced'}). {board.months:.1f} months left. {res['draws']:,} simulated elections, seed {res['seed']}.", ""]
    u = res["used"]
    out += ["WHERE THE RACE STANDS TODAY, on separate tickets", f"  KMT-DPP gap {h['lead_today']:+.1f} (plus = KMT ahead), after house leans. TPP candidate {h['tpp_today']:.0f}% of those who chose."]
    for r in u.itertuples():
        out.append(f"    {r.house} {r.date}, {r.ballot}, {r.nominee}: printed gap {r.gap_printed:+.1f}, house lean {r.lean:+.1f}, weight {r.weight_pct:.0f}%")
    if h["avg_list_tpp"] is not None:
        out.append(f"  Party-list polls: KMT-DPP gap {h['avg_list_gap']:+.1f}, TPP {h['avg_list_tpp']:.0f}% of those who chose.")
    near = board.months < s.num("no_poll_beside_until_months")
    if "without_override" in res:
        out += ["", "=" * 106, f"HEADLINE, WITH YOUR OVERRIDE (lead today set to {s.text('override_lead_today')})", "=" * 106] + block(h)
        out += ["=" * 106, "THE SAME RUN WITHOUT THE OVERRIDE", "=" * 106] + block(res["without_override"])
    else:
        out += ["", "=" * 106, "HEADLINE", "=" * 106] + block(h)
    if not near and "no_polls" in res:
        out += ["=" * 106, f"BESIDE THE HEADLINE: NO POLLS AT ALL (published until {s.num('no_poll_beside_until_months'):.0f} months before the vote)", "=" * 106] + block(res["no_polls"])
    b = h["states"]["blend"]["district_bands"]
    out += ["DISTRICTS, as counts only (71 districts with a DPP-side margin; no named district is forecast)"]
    out += table(["chance that the DPP side wins", "districts", "DPP wins expected"], [[f"{100 * a:.0f} to {min(100, 100 * c):.0f}%", n, f"{e:.1f}"] for (a, c), (n, e) in zip(BANDS, b)], 34, 20)
    if res["shadows"]:
        out += ["", "SHADOW RUNS: the same draws with one edit each. Sensitivities, not forecasts. Blended with your odds."]
        row = lambda k, l, x: [f"{k:<3} {l}"[:92], pct(x["president"][0]), pct(x["president"][1]), pct(x["president"][2]), f"{x['seats']['DPP'][2]}/{x['seats']['KMT'][2]}/{x['seats']['TPP'][2]}", pct(x["control"][0]), pct(x["control"][1]), pct(x["control"][2])]
        out += table(["run", "DPP pres.", "KMT/joint", "TPP pres.", "seats D/K/T", "DPP 57", "KMT 57", "KMT+TPP"], [row("", "HEADLINE", h["states"]["blend"])] + [row(r["key"], r["label"], r["blend"]) for r in res["shadows"]], 94, 12)
    out += ["", "TRIGGERS FOR A NEW EDITION"] + ["  " + t for t in triggers]
    if board.notes:
        out += ["", "NOTES ON THE INPUTS"] + ["  " + t for t in board.notes]
    out += ["", "FINGERPRINTS (SHA-256, first 16 characters). If a file changes, its fingerprint changes."] + [f"  {k:<34} {v}" for k, v in prints.items()] + ["", stamp]
    return "\n".join(out)


def workbook(board, res, path, stamp):
    """the same results as an Excel file, one sheet per topic"""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.properties import PageSetupProperties
    wb, keys = Workbook(), ["joint", "separate", "noticket", "blend"]
    h = res["headline"]["states"]
    def sheet(name, rows, widths, shape="0.0%"):
        ws = wb.create_sheet(name)
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        for r in [[stamp], []] + rows:
            ws.append(r)
        ws["A1"].font = Font(bold=True, color="C00000" if "TEST" in stamp else "1F3864", name="Arial")
        for row in ws.iter_rows(min_row=3):
            head = row[0].value is not None and str(row[0].value).startswith("#")
            for c in row:
                c.font = Font(name="Arial", size=10, bold=head)
                if head:
                    c.fill = PatternFill("solid", fgColor="EEF3FA")
                    c.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(c.value, float):
                    c.number_format = shape
            if head:
                row[0].value = str(row[0].value)[1:].strip()
        for i, x in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = x
        ws.freeze_panes = "B4"
    lab = [h[k]["label"] for k in keys]
    rows = [["# President"] + lab] + [[p] + [h[k]["president"][i] for k in keys] for i, p in enumerate(PRESIDENTS)] + [[], ["# Control of the Legislative Yuan"] + lab] + \
           [[c] + [h[k]["control"][i] for k in keys] for i, c in enumerate(CONTROL)] + [[], ["# Seats: middle, 90% range, 50% range"] + lab] + \
           [[p] + ["%d  (%d to %d; %d to %d)" % tuple(h[k]["seats"][p][j] for j in (2, 0, 4, 1, 3)) for k in keys] for p in ("DPP", "KMT", "TPP", "Others")] + \
           [["KMT and TPP together"] + ["%d  (%d to %d; %d to %d)" % tuple(h[k]["blue_white"][j] for j in (2, 0, 4, 1, 3)) for k in keys]] + \
           [[], ["# Blue side's lead over the DPP: middle, 90%, 50%"] + lab] + [["points"] + ["%+.0f  (%+.0f to %+.0f; %+.0f to %+.0f)" % tuple(h[k]["margin"][j] for j in (2, 0, 4, 1, 3)) for k in keys]] + \
           [[], ["# TPP on the list"] + lab, ["clears 5%"] + [h[k]["tpp_clears_5"] for k in keys]]
    sheet("Headline", rows, [44, 34, 34, 34, 34])
    rows = []
    for k in keys:
        rows += [[f"# {h[k]['label']}"] + CONTROL] + [[p] + h[k]["pair"][i] for i, p in enumerate(PRESIDENTS)] + [[]]
    sheet("Pair", rows, [34, 18, 18, 24, 24])
    rows = [["# Seats"] + [f"{p}, {h[k]['label']}" for k in keys for p in ("DPP", "KMT", "TPP", "Others")]]
    for n in range(114):
        v = [h[k]["seat_distribution"][j][n] for k in keys for j in range(4)]
        if max(v) >= .00005:
            rows.append([n] + v)
    sheet("Seat distribution", rows, [10] + [15] * 16)
    if res["shadows"]:
        rows = [["# Run", "Edit", "State", "DPP president", "KMT or joint president", "TPP president"] + CONTROL + ["DPP seats", "KMT seats", "TPP seats"]]
        for r in [dict(key="-", label="HEADLINE", **h)] + res["shadows"]:
            rows += [[r["key"], r["label"], r[k]["label"]] + r[k]["president"] + r[k]["control"] + [r[k]["seats"][p][2] for p in ("DPP", "KMT", "TPP")] for k in keys]
        sheet("Shadow runs", rows, [8, 62, 26] + [14] * 10)
    u = res["used"]
    sheet("Polls used", [["# House", "Date", "Ballot", "KMT nominee", "Printed gap, KMT minus DPP", "House lean taken off", "Weight, %"]] +
          [[r.house, str(r.date), r.ballot, r.nominee, float(r.gap_printed), float(r.lean), float(r.weight_pct)] for r in u.itertuples()], [20, 13, 14, 16, 18, 18, 12], "0.0")
    del wb["Sheet"]
    wb.save(path)


# ---------------------------------------------------------------------------------------------------- fingerprints, log, main
def fingerprint(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16] if os.path.exists(path) else "file not found"


def check_triggers(board, res, log):
    """section 7: compares this run with the last edition in the log"""
    s, h = board.settings, res["headline"]
    now = dict(lead=round(h["lead_today"], 2), tpp_list=None if h["avg_list_tpp"] is None else round(h["avg_list_tpp"], 2), joint_polls=h["real_joint_polls"],
               state_odds="|".join(s.value[k] for _, _, k in STATES), nominee_odds="|".join(f"{k}={v:g}" for k, v in s.nominees().items()), nominations=int((~np.isnan(board.known_inc)).sum()))
    if not os.path.exists(log):
        return ["No earlier edition is on file, so there is nothing to compare with yet."], now
    old = read_table(log)
    if not len(old):
        return ["No earlier edition is on file, so there is nothing to compare with yet."], now
    o = old.iloc[-1]
    fired = []
    if abs(now["lead"] - number(o.lead)) >= s.num("trigger_lead"):
        fired.append(f"1. The average lead moved from {number(o.lead):+.1f} to {now['lead']:+.1f}.")
    if number(o.joint_polls) == 0 and now["joint_polls"] > 0:
        fired.append("2. A media-funded poll has asked about the actual joint ticket for the first time.")
    if o.state_odds != now["state_odds"] and any(number(x) in (0, 100) for x in now["state_odds"].split("|")):
        fired.append("3. You have settled one of the 藍白合 states.")
    if o.nominee_odds != now["nominee_odds"]:
        fired.append("3. The KMT nominee odds have changed.")
    a, b, t = number(o.tpp_list), now["tpp_list"], s.num("trigger_tpp_list")
    if a is not None and b is not None and (a < t) != (b < t):
        fired.append(f"4. The TPP's list average crossed {t:.0f}%: {a:.1f} to {b:.1f}.")
    if number(o.nominations) < board.k and now["nominations"] == board.k:
        fired.append("5. Nominations have closed.")
    verdict = "None since the last edition." if not fired else ("One trigger: a numbers-only patch." if len(fired) == 1 else f"{len(fired)} triggers: a full rerun.")
    return [f"Compared with \"{o.label}\" of {o.forecast_date}: {verdict}"] + fired, now


def main():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "inputs"))
    ap.add_argument("--results", default=os.path.join(HERE, "results"))
    a = ap.parse_args()
    notes = []
    try:
        board = load_board(a.inputs, notes)
        test = board.settings.text("run_label").upper() == "TEST"
        stamp = "*** TEST RUN. NOT A FORECAST. ***" if test else f"Edition: {board.settings.text('run_label')}"
        print(stamp, flush=True)
        res = run_all(board, say=lambda t: print(t, flush=True))
    except NotReady as e:
        print("\nNOT READY TO RUN. Nothing was calculated. What is missing:\n")
        for i, t in enumerate(e.args[0], 1):
            print(f"  {i}. {t}")
        print("\nTo see the engine work on made-up polls, double-click \"Test the engine.bat\".")
        return 1
    os.makedirs(a.results, exist_ok=True)
    files = {n: os.path.join(a.inputs, n) for n in ("settings_2028.csv", "presidential_polls_2028.csv", "list_polls_2028.csv", "ly_baseline_2028.csv", "house_record_2028.csv")}
    files["scoring_table_2028.csv"], files["tw2028_engine.py"] = os.path.join(HERE, "scoring_table_2028.csv"), os.path.abspath(__file__)
    prints = {k: fingerprint(v) for k, v in files.items()}
    prints["ALL OF THE ABOVE"] = hashlib.sha256("".join(prints.values()).encode()).hexdigest()[:16]
    log = os.path.join(a.results, "editions_log.csv")
    triggers, now = check_triggers(board, res, log)
    text = page(board, res, stamp, prints, triggers)
    open(os.path.join(a.results, "headline.txt"), "w", encoding="utf-8-sig").write(text)
    json.dump({k: v for k, v in res.items() if k != "used"} | dict(stamp=stamp, forecast_date=str(board.as_of), vote_date=str(board.vote), version=VERSION, fingerprints=prints),
              open(os.path.join(a.results, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        workbook(board, res, os.path.join(a.results, "results_2028.xlsx"), stamp)
    except PermissionError:
        print("\nresults_2028.xlsx is open in Excel, so I could not replace it. Close it and run again.")
    if not test:
        new = not os.path.exists(log)
        with open(log, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
            if new:
                f.write("label,forecast_date,lead,tpp_list,joint_polls,state_odds,nominee_odds,nominations,fingerprint\n")
            f.write(",".join(str("" if x is None else x) for x in (board.settings.text("run_label").replace(",", " "), board.as_of, now["lead"], now["tpp_list"], now["joint_polls"], now["state_odds"], now["nominee_odds"], now["nominations"], prints["ALL OF THE ABOVE"])) + "\n")
    print("\n" + text)
    print(f"\nSaved in {a.results}: headline.txt, results_2028.xlsx, results.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
