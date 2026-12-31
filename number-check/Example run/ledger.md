# ledger.md - source ledger, example run with three deliberate mistakes

| ID | Claim / figure | Value | Unit | Period | Series ID | Basis | Vintage | Coverage | Source | Tier | Published | URL | Used in |
|----|----------------|-------|------|--------|-----------|-------|---------|----------|--------|------|-----------|-----|---------|
| L1 | US CPI inflation, latest | 3.7 | % | 2026-11 | FRED:CPIAUCNS pc1 | on a year earlier, NSA | latest (monthly) |  | BLS, through FRED | 1 | 2026-12-10 | https://fred.stlouisfed.org/series/CPIAUCNS | s1 |
| L2 | US CPI inflation, September | 3.7 | % | 2026-09 | FRED:CPIAUCNS pc1 | on a year earlier, NSA | latest |  | BLS, through FRED | 1 | 2026-10-14 | https://fred.stlouisfed.org/series/CPIAUCNS | s1 |
| L3 | US unemployment rate | 4.0 | % | 2026-11 | FRED:UNRATE | SA | latest (monthly) |  | BLS, through FRED | 1 | 2026-12-04 | https://fred.stlouisfed.org/series/UNRATE | s1 |
| L4 | US real GDP growth, third quarter | 4.3 | % | 2026-Q3 | FRED:A191RL1Q225SBEA | on the quarter, annualised, SA | latest |  | BEA, through FRED | 1 | 2026-11-25 | https://fred.stlouisfed.org/series/A191RL1Q225SBEA | s1 |
| L5 | US real GDP growth, first quarter | 2.1 | % | 2026-Q1 | FRED:A191RL1Q225SBEA | on the quarter, annualised, SA | latest |  | BEA, through FRED | 1 | 2026-06-25 | https://fred.stlouisfed.org/series/A191RL1Q225SBEA | s1 |
| L7 | Federal funds target range, upper limit | 4.25 | % | 2026-12-30 | FRED:DFEDTARU | upper limit of the range | latest (daily) |  | Federal Reserve, through FRED | 1 | 2026-12-30 | https://fred.stlouisfed.org/series/DFEDTARU | s1 |
| L8 | US CPI inflation, June 2022 | 9.1 | % | 2022-06 | FRED:CPIAUCNS pc1 | on a year earlier, NSA | latest | high since 1970-01 (monthly) | BLS, through FRED | 1 | 2022-07-13 | https://fred.stlouisfed.org/series/CPIAUCNS | s1 |
| L9 | US real GDP growth, first quarter of 2022 | -1.0 | % | 2022-Q1 | FRED:A191RL1Q225SBEA | on the quarter, annualised, SA | latest |  | BEA, through FRED | 1 | 2026-09-30 | https://fred.stlouisfed.org/series/A191RL1Q225SBEA | s1 |

## Derived figures

| ID | What it is | Formula | Value | Unit | Dates | Used in |
|----|------------|---------|-------|------|-------|---------|
| K1 | Policy rate less inflation | L7 - L1 | 0.55 | pp | latest daily rate against the latest monthly inflation | s1 |
| K2 | Third-quarter GDP growth without annualising | deannualise(L4) | 1.1 | % |  | s1 |
| K3 | GDP growth, third quarter less first | diff(L4, L5) | 2.2 | pp |  | s1 |
