#!/usr/bin/env python3
"""W32: Gutenberg-Richter FMD, Mc, b-value, and temporal diagnostics."""
from pathlib import Path
import csv, math, random, statistics
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "outputs" / "catalog_week2.csv"
OUT = ROOT / "outputs"
FIG = ROOT / "figures"
REPORT = ROOT / "reports" / "w03_gr_mc.md"
DELTA = 0.1
BOOTSTRAPS = 2000
SEED = 32026

def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

def load_rows():
    with INPUT.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def build_fmd(values):
    lo = round(min(values)/DELTA)
    hi = round(max(values)/DELTA)
    inc = {k: 0 for k in range(lo, hi+1)}
    for m in values:
        inc[round(m/DELTA)] += 1
    cumulative = {}
    running = 0
    for k in range(hi, lo-1, -1):
        running += inc[k]
        cumulative[k] = running
    return [{"magnitude": k*DELTA, "incremental_count": inc[k],
             "cumulative_count": cumulative[k]} for k in range(lo, hi+1)]

def fit_b(values, mc):
    tail = [m for m in values if m >= mc-1e-9]
    if len(tail) < 2:
        return None
    mean_m = statistics.mean(tail)
    if mean_m <= mc:
        return None
    b = math.log10(1+DELTA/(mean_m-mc))/DELTA
    b_utsu = math.log10(math.e)/(mean_m-mc+DELTA/2)
    return {"n": len(tail), "mean": mean_m, "b": b,
            "b_utsu": b_utsu, "a": math.log10(len(tail))+b*mc}

def gft_curve(values):
    lo, hi = round(min(values)/DELTA), round(max(values)/DELTA)
    out = []
    for k in range(lo, hi):
        mc = round(k*DELTA, 2)
        f = fit_b(values, mc)
        if f is None:
            continue
        err = den = 0.0
        for j in range(k, hi+1):
            mag = round(j*DELTA, 2)
            obs = sum(x >= mag-1e-9 for x in values)
            pred = f["n"] * 10**(-f["b"]*(mag-mc))
            err += abs(obs-pred)
            den += obs
        out.append({"Mc": mc, **f, "GFT_percent": 100*(1-err/den)})
    return out

def maxc_modes(values):
    counts = {}
    for m in values:
        k = round(m/DELTA)
        counts[k] = counts.get(k, 0)+1
    mx = max(counts.values())
    return [k*DELTA for k,v in sorted(counts.items()) if v == mx]

def bootstrap_ci(values, mc):
    tail = [m for m in values if m >= mc-1e-9]
    rng = random.Random(SEED)
    estimates = []
    for _ in range(BOOTSTRAPS):
        sample = [tail[rng.randrange(len(tail))] for _ in tail]
        mean_m = statistics.mean(sample)
        xbar = (mean_m-mc)/DELTA
        if xbar > 0:
            estimates.append(math.log10(1+1/xbar)/DELTA)
    estimates.sort()
    def q(p):
        h=(len(estimates)-1)*p; i=math.floor(h)
        return estimates[i]+(estimates[min(i+1,len(estimates)-1)]-estimates[i])*(h-i)
    return q(.025), q(.975), statistics.stdev(estimates)

def write_csv(path, rows):
    if not rows: return
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def main():
    rows=load_rows()
    primary=[r for r in rows if r.get("selected_magnitude_type")=="mb"
             and r.get("selected_magnitude_author")=="ISC"
             and num(r.get("selected_magnitude")) is not None]
    sensitivity=[r for r in primary if r.get("event_type")!="se"]
    for sample in (primary,sensitivity):
        ids=[r.get("event_id") for r in sample]
        assert len(ids)==len(set(ids)), "Duplicate event IDs in sample"
    mismatches=[r for r in primary if
        (str(r.get("suspected_earthquake_flag","")).lower()=="true") != (r.get("event_type")=="se")]
    pvals=[num(r["selected_magnitude"]) for r in primary]
    svals=[num(r["selected_magnitude"]) for r in sensitivity]
    assert all(abs(m/DELTA-round(m/DELTA))<1e-6 for m in pvals+svals), "Magnitude grid differs from 0.1"
    all_samples=[("primary_mb_ISC_including_se",pvals),("sensitivity_mb_ISC_excluding_se",svals)]
    fmd_rows=[]; gft_rows=[]; summary_rows=[]
    for name,values in all_samples:
        fmd=build_fmd(values)
        for row in fmd: fmd_rows.append({"sample":name,**row})
        gft=gft_curve(values)
        for row in gft: gft_rows.append({"sample":name,**row})
        modes=maxc_modes(values)
        candidates=[]
        for mc in modes:
            candidates += [("MAXC raw",mc),("MAXC + 0.2",round(mc+.2,1))]
        for level in (90,95):
            found=next((x for x in gft if x["GFT_percent"]>=level),None)
            if found: candidates.append((f"GFT {level}%",found["Mc"]))
        for method,mc in candidates:
            f=fit_b(values,mc); score=next((x["GFT_percent"] for x in gft if x["Mc"]==mc),"")
            ci=bootstrap_ci(values,mc) if method.startswith("GFT") else ("","","")
            summary_rows.append({"sample":name,"method":method,"Mc":mc,"n_above_Mc":f["n"],
                "mean_M_above_Mc":f["mean"],"b_discrete_MLE":f["b"],"b_Utsu_approx":f["b_utsu"],
                "a_value":f["a"],"GFT_percent":score,"bootstrap_95_low":ci[0],
                "bootstrap_95_high":ci[1],"bootstrap_sd":ci[2]})
    write_csv(OUT/"w03_gr_fmd.csv",fmd_rows)
    write_csv(OUT/"w03_gft_curves.csv",gft_rows)
    write_csv(OUT/"w03_gr_summary.csv",summary_rows)
    write_csv(OUT/"w03_mc_candidates.csv",summary_rows)

    # Annual and decade diagnostics use actual event rows.
    year_groups={}
    decade_groups={}
    for r in primary:
        y=int(r["origin_date"][:4]); m=num(r["selected_magnitude"])
        year_groups.setdefault(y,[]).append(m)
        decade_groups.setdefault((y//10)*10,[]).append(m)
    annual=[]; temporal=[]
    for y,vals in sorted(year_groups.items()):
        annual.append({"year":y,"n_events":len(vals),"minimum_magnitude":min(vals),
            "median_magnitude":statistics.median(vals),"maximum_magnitude":max(vals),
            "n_magnitude_below_4":sum(v<4 for v in vals)})
    for d,vals in sorted(decade_groups.items()):
        g=gft_curve(vals); maxc=maxc_modes(vals)
        x90=next((x for x in g if x["GFT_percent"]>=90 and x["n"]>=50),None)
        x95=next((x for x in g if x["GFT_percent"]>=95 and x["n"]>=50),None)
        temporal.append({"decade":f"{d}s","n_events":len(vals),"minimum_magnitude":min(vals),
            "median_magnitude":statistics.median(vals),"maximum_magnitude":max(vals),
            "MAXC_modes":";".join(f"{x:.1f}" for x in maxc),
            "GFT90_Mc":x90["Mc"] if x90 else "","GFT90_n":x90["n"] if x90 else "",
            "GFT90_score":x90["GFT_percent"] if x90 else "",
            "GFT95_Mc":x95["Mc"] if x95 else "","GFT95_n":x95["n"] if x95 else "",
            "GFT95_score":x95["GFT_percent"] if x95 else ""})
    write_csv(OUT/"w03_annual_counts.csv",annual)
    write_csv(OUT/"w03_temporal_diagnostic.csv",temporal)

    # Recreate the principal figures from the catalogue.
    FIG.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cumulative_sets=[]
    for name, values in all_samples:
        fmd=build_fmd(values)
        cumulative_sets.append((name, [x["magnitude"] for x in fmd],
                                [x["cumulative_count"] for x in fmd]))
    fig,ax=plt.subplots(figsize=(9,6))
    for name,x,y in cumulative_sets:
        ax.plot(x,y,marker="o",markersize=3,label=name)
    ax.axvline(4.6,linestyle="--",label="GFT 90% Mc=4.6")
    ax.axvline(4.7,linestyle=":",label="GFT 95% Mc=4.7")
    ax.set_yscale("log"); ax.set_xlabel("Magnitude (mb)")
    ax.set_ylabel("Cumulative number of events, N(M >= m)")
    ax.set_title("Makran frequency-magnitude distribution")
    ax.grid(True,which="both",alpha=.25); ax.legend(); fig.tight_layout()
    fig.savefig(FIG/"w03_gr_fmd.png",dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(9,6))
    for name,values in all_samples:
        curve=gft_curve(values)
        ax.plot([x["Mc"] for x in curve],[x["GFT_percent"] for x in curve],
                marker="o",markersize=3,label=name)
    ax.axhline(90,linestyle="--",label="90% criterion")
    ax.axhline(95,linestyle=":",label="95% criterion")
    ax.set_xlabel("Candidate Mc"); ax.set_ylabel("Goodness of fit (%)")
    ax.set_title("GFT assessment across candidate Mc values")
    ax.grid(True,alpha=.25); ax.legend(); fig.tight_layout()
    fig.savefig(FIG/"w03_gft_curves.png",dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(10,5.5))
    ax.bar([x["year"] for x in annual],[x["n_events"] for x in annual],width=.85)
    ax.set_xlabel("Year"); ax.set_ylabel("Number of selected mb/ISC events")
    ax.set_title("Annual event counts in the primary sample")
    ax.grid(True,axis="y",alpha=.25); fig.tight_layout()
    fig.savefig(FIG/"w03_annual_counts.png",dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(10,5.5))
    yy=[x["year"] for x in annual]
    lo=[x["minimum_magnitude"] for x in annual]
    md=[x["median_magnitude"] for x in annual]
    hi=[x["maximum_magnitude"] for x in annual]
    ax.fill_between(yy,lo,hi,alpha=.18,label="Annual min-max range")
    ax.plot(yy,lo,marker=".",linewidth=1,label="Annual minimum")
    ax.plot(yy,md,marker="o",markersize=3,linewidth=1,label="Annual median")
    ax.plot(yy,hi,marker=".",linewidth=1,label="Annual maximum")
    ax.set_xlabel("Year"); ax.set_ylabel("Magnitude (mb)")
    ax.set_title("Annual magnitude range and median")
    ax.grid(True,alpha=.25); ax.legend(); fig.tight_layout()
    fig.savefig(FIG/"w03_magnitude_time.png",dpi=180); plt.close(fig)

    # A concise regenerated report; the fuller interpretation is included in the packaged report.
    p90=next((x for x in summary_rows if x["sample"]=="primary_mb_ISC_including_se" and x["method"]=="GFT 90%"),None)
    p95=next((x for x in summary_rows if x["sample"]=="primary_mb_ISC_including_se" and x["method"]=="GFT 95%"),None)
    s90=next((x for x in summary_rows if x["sample"]=="sensitivity_mb_ISC_excluding_se" and x["method"]=="GFT 90%"),None)
    s95=next((x for x in summary_rows if x["sample"]=="sensitivity_mb_ISC_excluding_se" and x["method"]=="GFT 95%"),None)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(
        "# W32 — Gutenberg-Richter and Mc analysis\n\n"
        f"Input: `{INPUT}`; rows={len(rows)}; primary n={len(primary)}; no-se n={len(sensitivity)}.\n\n"
        "Magnitude bin width: 0.1. b is estimated with the discrete grouped-magnitude MLE; "
        "Utsu half-bin correction is included as a comparison. GFT is evaluated on cumulative FMDs.\n\n"
        f"Primary GFT90: Mc={p90['Mc']}, b={p90['b_discrete_MLE']:.4f}, "
        f"95% bootstrap CI=[{p90['bootstrap_95_low']:.4f}, {p90['bootstrap_95_high']:.4f}].\n\n"
        f"Primary GFT95: Mc={p95['Mc']}, b={p95['b_discrete_MLE']:.4f}, "
        f"95% bootstrap CI=[{p95['bootstrap_95_low']:.4f}, {p95['bootstrap_95_high']:.4f}].\n\n"
        f"No-se GFT90: Mc={s90['Mc']}, b={s90['b_discrete_MLE']:.4f}; "
        f"No-se GFT95: Mc={s95['Mc']}, b={s95['b_discrete_MLE']:.4f}.\n\n"
        "Temporal diagnostics show decade-dependent thresholds; do not assume one stationary Mc "
        "for the complete 1964-2024 sample without further validation.\n", encoding="utf-8")

    print(f"Rows={len(rows)} primary={len(primary)} sensitivity={len(sensitivity)} flag_mismatches={len(mismatches)}")
    print("MAXC modes:", maxc_modes(pvals), "(primary);", maxc_modes(svals), "(sensitivity)")
    for r in summary_rows: print(r)

if __name__=="__main__":
    main()
