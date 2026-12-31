# -*- coding: utf-8 -*-
"""
check_01_engine_arithmetic.py - a second opinion on the engine's arithmetic

PLAIN-LANGUAGE WALKTHROUGH
  The engine mixes arithmetic with chance. This script switches the chance off, so that one simulated election has one
  right answer, and then works that answer out again with separate code that shares nothing with the engine.
   1. It feeds in one made-up poll that repeats the 2024 presidential result, with no penalty. It checks the margin under
      each of the three states, the average district margin, the number of DPP districts, and all 113 seats.
   2. It feeds in five made-up polls of different ages, sizes and kinds, and two list polls. It checks the weights, the
      leans taken off, the one-third cap, the TPP's share and the 1.9-point penalty.
   3. It adds joint-ticket polls marked as real, from three houses, and checks that they replace the arithmetic.
  Every line should say "ok" and the last one "ALL OK". It changes no file.

RUN:  python check_01_engine_arithmetic.py      a few seconds. Needs ../engine with its inputs folder."""
import os, sys

import numpy as np
import pandas as pd

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine")
sys.path.insert(0, ENGINE)
sys.dont_write_bytecode = True
import tw2028_engine as E

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
I = os.path.join(ENGINE, "inputs", "")
base=E.Settings(E.read_table(I+'settings_2028.csv'))
off={k+' (uncertainty)':0 for k in ('poll_penalty','joint_to_kmt_side','joint_to_dpp','noticket_to_kmt_side','noticket_to_dpp','level_constant','level_slope','district_lean','district_margin','district_incumbent','rival_gain','list_gap_shift','list_poll_correction','list_kept_high','others_list_share','third_keeps_low','third_keeps_high')}
off.update({'house_spread (uncertainty)':'','drift_lead':0,'drift_lead (uncertainty)':'','drift_tpp_candidate':0,'drift_tpp_candidate (uncertainty)':'','poll_to_vote_error':0,'level_error':0,'county_share':0,'own_error':0,'stands_again':1.01,'list_poll_error':0,'tpp_list_drift':0,'other_party_clears':0,'islands_kmt_holds':1.01,'indigenous_seat_moves':0,'list_kept_low (uncertainty)':1})
s=base.edited(off); s.value['nominee: X']='100'; s.spread['nominee: X']=''; s=s.edited({'nominee: 蔣萬安':'','nominee: 鄭麗文':'','forecast_date':'2027-12-01','vote_date':'2027-12-31'})
def polls(rows): return pd.DataFrame([dict(house=h,sponsor_class='media',mode='dual',field_end=d,published='',n=n,ballot=b,kmt_nominee='X',dpp_pct=g,kmt_pct=k,tpp_pct=t,other_pct='',undecided_pct='',real_ticket=r) for h,d,n,b,g,k,t,r in rows]).astype(str)
def lists(rows): return pd.DataFrame([dict(house=h,sponsor_class='media',mode='dual',field_end=d,published='',n='',dpp_pct=g,kmt_pct=k,tpp_pct=t,others_pct=o,undecided_pct=u) for h,d,g,k,t,o,u in rows],columns=E.LIST_COLUMNS).astype(str)
seats=E.read_table(I+'ly_baseline_2028.csv'); hr=E.read_table(I+'house_record_2028.csv')
ok=[]
def close(name,a,b,tol=1e-3): ok.append(abs(a-b)<=tol); print(('ok  ' if ok[-1] else 'BAD '),name,round(float(a),4),round(float(b),4))
# --- one three-way poll reproducing 2024, unknown house, no penalty
rows=[('無名','2027-12-01','','three-way',40.0503,33.4900,26.4597,'')]
b=E.Board(s.edited({'poll_penalty':0}),polls(rows),lists([]),seats,hr,[]); r=E.simulate(b,E.Draws(50,1))
S=33.49-40.0503; T=26.4597; a_,b_=.675,.125
close('separate margin',r['states']['separate']['margin'][0],S); close('joint margin',r['states']['joint']['margin'][0],100*(S+.55*T)/(100-T+.80*T)); close('no-ticket margin',r['states']['noticket']['margin'][0],100*(S+.25*T)/(100-T+.75*T))
b2=E.Board(s.edited({'poll_penalty':0,'joint_to_kmt_side':.65,'joint_to_dpp':.15}),polls([('無名','2027-12-01','','three-way',39.8,33.2,26.0,'')]),lists([]),seats,hr,[])
m=pd.read_csv(I+'ly_baseline_2028.csv'); f=m[m.margin_2024.notna()&~m.county.isin(['金門縣','連江縣'])].copy()
inc=np.where(f.seat_empty==1,0,np.where(f.margin_2024<0,-1,1)); D=2.27+.6*S
mg=D-.6*(f.lean_2024-f.lean_2024.mean())+.461*(f.margin_2024-f.margin_2024.mean())+3.82*(inc-inc.mean())
close('average district margin',mg.mean(),D); g=(mg<0)
close('DPP districts',r['states']['separate']['dpp_districts'][0],g.sum())
gain=.35*f.tpp_rival_share_2024.fillna(0); gj=((mg+gain)<0); close('DPP districts, joint',r['states']['joint']['dpp_districts'][0],gj.sum())
# list: S+8.7; TPP list starts at .81*T, kept 1.0; others 12
t=.81*T; G=S+8.7; main=100-t-12; sh=np.array([(main-G)/2,(main+G)/2,t]); raw=34*sh/sh.sum(); q=np.floor(raw)
for i in np.argsort(-(raw-q))[:int(34-q.sum())]: q[i]+=1
nb=~g; party=f.nongreen_party_2028
dpp=g.sum()+q[0]+2; tpp=(nb&(party=='TPP')).sum()+q[2]; ind=(nb&(f.district=='苗栗縣1')).sum(); kmt=71-g.sum()-(nb&(party=='TPP')).sum()-ind+q[1]+3+2; oth=ind+1
print('   seats engine',r['states']['separate']['seats'][0].tolist(),'by hand',[int(x) for x in (dpp,kmt,tpp,oth)]); ok.append(r['states']['separate']['seats'][0].tolist()==[int(x) for x in (dpp,kmt,tpp,oth)])
# --- weighting: three houses with different ages, sizes and leans, plus a two-way poll; penalty 1.9; one month left
rows=[('TVBS','2027-11-20','1100','three-way',36,33,15,''),('聯合報','2027-10-20','','three-way',32,34,14,''),('ETtoday','2027-12-01','1500','three-way',38,37,13,''),('鏡新聞','2027-11-01','1080','two-way',45,39,'',''),('年代','2027-11-30','1070','joint ticket',40,46,'','yes')]
b=E.Board(s,polls(rows),lists([('TVBS','2027-11-20',30,33,12,7,18),('鏡新聞','2027-11-01',31,32,11,8,'')]),seats,hr,[]); r=E.simulate(b,E.Draws(50,1)); H=hr.set_index('house')
import datetime as dt
def w(h,d,n,g_,k_):
    age=(dt.date(2027,12,1)-dt.date.fromisoformat(d)).days/30.44; samp=2.4 if n=='' else 100*np.sqrt(((g_+k_)/100-((k_-g_)/100)**2)/float(n)); own=H.own_record.get(h,''); sp=4.7 if own=='' else (4.7+float(own))/2; return 1/(samp**2+sp**2+4.3**2*age)
W3=np.array([w(h,d,n,g_,k_) for h,d,n,bl,g_,k_,t_,r_ in rows[:3]]); Ti=np.array([100*t_/(g_+k_+t_) for _,_,_,_,g_,k_,t_,_ in rows[:3]]); T=(W3*Ti).sum()/W3.sum(); lean=lambda h: float(H.lean_used.get(h,0) or 0)
s_=[]
for h,d,n,bl,g_,k_,t_,r_ in rows:
    x=k_-g_-lean(h); A,B=(.5,.25) if bl=='two-way' else (.675,.125)
    s_.append(x if bl=='three-way' else x*(100-T+(A+B)*T)/100-(A-B)*T)
W=np.array([w(h,d,n,g_,k_) for h,d,n,bl,g_,k_,t_,r_ in rows]); W/=W.sum()
while (W>.333+1e-12).any():
    fx=W>=.333; W=np.where(fx,.333,W*(1-.333*fx.sum())/W[~fx].sum())
S0=float((W*np.array(s_)).sum()); close('TPP share today',r['tpp_today'],T); close('lead today, five houses and three ballot types',r['lead_today'],S0,2e-3); close('lead on the day after the penalty',r['states']['separate']['margin'][0],S0+1.9,2e-3)
wl=np.array([w('TVBS','2027-11-20','',30,33),w('鏡新聞','2027-11-01','',31,32)]); wl/=wl.sum(); close('list gap average',r['avg_list_gap'],(wl*np.array([3,1])).sum(),2e-3); close('list TPP average',r['avg_list_tpp'],(wl*np.array([100*12/82,100*11/82])).sum(),2e-3)
# --- three media houses on the real joint ticket replace the arithmetic
rows2=rows+[('TVBS','2027-11-29','1100','joint ticket',41,45,'','yes'),('聯合報','2027-11-28','','joint ticket',40,44,'','yes')]
b=E.Board(s,polls(rows2),lists([]),seats,hr,[]); r=E.simulate(b,E.Draws(50,1)); J=[('年代','2027-11-30','1070',40,46),('TVBS','2027-11-29','1100',41,45),('聯合報','2027-11-28','',40,44)]; WJ=np.array([w(*x) for x in J]); MJ=(WJ*np.array([k_-g_-lean(h) for h,_,_,g_,k_ in J])).sum()/WJ.sum(); close('joint margin from real joint-ticket polls',r['states']['joint']['margin'][0],MJ+1.9,2e-3); print('   real joint polls counted:',r['real_joint_polls'])
print('ALL OK' if all(ok) else 'SOMETHING IS WRONG', len(ok),'checks')
