"""
paper_juti/generate_juti_paper_v10.py
Generates the fully audited JUTI (Jurnal Ilmiah Teknologi Informasi, ITS) v10 manuscript
integrating the Step 1 v9 forensic audit and all preregistered v10 extensions (E1-E6):
  - Frozen v9 manuscript/code/results remain 100% untouched.
  - Exact JUTI A4 layout, headers/footers, JUTI banner logo, clickable green ORCID badges
  - Three authors: Farell Alvaro Theriono (*), Mickhael Niklas, Handri Santoso (Universitas Pradita)
  - 100% Native Mendeley Word XML inline citations (ADDIN CSL_CITATION {...}) + CSL_BIBLIOGRAPHY
  - 44 verified references (42 CrossRef/DataCite DOIs + 2 primary manuals MKJI 1997 & Webster 1958)
    in strict ascending first-appearance order [1]..[44]
  - 7 crisp 300-DPI English figures, 8 JUTI booktabs tables (incl. WIN-MAP), 13 native OMML equations
  - Resolves all 7 Step 1 v9 audit findings (1a-1g) and incorporates all E1-E6 findings transparently.
"""

import json
import shutil
import sys
import zipfile
from pathlib import Path
from lxml import etree
from docx import Document

PAPER_DIR = Path(__file__).resolve().parent
BASE = PAPER_DIR.parent
sys.path.insert(0, str(PAPER_DIR))

from generate_juti_paper import (
    M_NS,
    SAMPLE_DOCX,
    W_NS,
    MendeleyCitationEngine,
    add_body_p,
    add_equation,
    add_h1,
    add_h2,
    add_juti_figure,
    add_juti_table,
    add_numbered_item,
    append_to_body,
    make_text_run,
    om_frac,
    om_run,
    om_sub,
    om_subsup,
    om_sum,
    om_sup,
    w_el,
)

REFS_JSON = PAPER_DIR / "verified_references_44.json"
FIG_DIR = PAPER_DIR / "figures"
RES_V10 = BASE / "results_v10"
OUT_DOCX = PAPER_DIR / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v10.docx"

PAPER_TITLE = (
    "Comparative evaluation of analytical Webster extensions, bio-inspired metaheuristics, "
    "and Hybrid PSO\u2013ABC for mixed-traffic signal control using UAV video"
)

KEYWORDS = [
    "Artificial Bee Colony",
    "CMA-ES",
    "Comparative Optimization",
    "Equivalence Testing",
    "Mixed Traffic",
    "MOPSO",
    "Particle Swarm Optimization",
    "Steady-State",
    "Traffic Signal Control",
    "Webster Timing",
]

ABSTRACT_TEXT = (
    "Pretimed signals at motorcycle-dense Indonesian intersections are frequently tuned with metaheuristics "
    "benchmarked against weak analytical baselines over short horizons. We calibrate an MKJI 1997 "
    "point-queue simulator from 4K nadir unmanned aerial vehicle (UAV) video (Morning and Midday sessions; "
    "unseen four-wheeler F1 = 0.981; Midday saturation error 1.8% eastbound, 15.6% westbound; delayed-queue "
    "error 34.4%, so all gains remain simulator-internal) and execute a preregistered comparative study "
    "spanning analytical Webster extensions (Webster-1D, power-law Webster-(C, \u03b2), Robust Webster-1D, "
    "Carryover Webster-3D), Nelder\u2013Mead, CMA-ES, PSO, ABC, DE, GA, NSGA-II, MOPSO, and both default "
    "and validation-tuned Hybrid PSO\u2013ABC across 100 unseen test seeds and 1,800 s steady-state horizons "
    "(N = 30\u201350 runs). Four findings emerge. First, even after validation-only hyperparameter tuning, "
    "Hybrid PSO\u2013ABC remains practically equivalent (\u00b15% TOST, p < 0.001) to PSO, DE, and CMA-ES "
    "at 275 s and 600-eval 1,800 s runs, while trailing PSO under generation-starved 240-eval 1,800 s "
    "budgets (+6.95% Hard W_avg, Holm p = 0.0011). Second, Webster-informed seeding eliminates daytime "
    "overfitting, yet Webster-1D still leads daytime J_eq, all W_avg regimes, Morning\u2192Midday transfer, "
    "tail-risk CVaR_85 perturbation, and 1,800 s steady state (\u221226.9% to \u221273.0% vs. field timing). "
    "Third, 2-parameter Webster-(C, \u03b2) lowers Hard worst-arm wait to 48.53 s (highest Hypervolume "
    "396.58 at 45,750 sims), whereas single-pass MOPSO reaches equivalent Hypervolume (385.88) at 1/15th "
    "the cost (3,000 sims). Fourth, proportional Webster fails only under non-proportional arm-specific "
    "queue caps (where 4-D solvers cut penalized cost 67%\u201380% at 275 s), whereas short-window Hard "
    "equity and queue-cap advantages reverse at 1,800 s steady state."
)


def update_front_matter_v10(doc):
    body = doc.element.body
    children = list(body)

    # P[0]: Title
    p0 = children[0]
    for r in list(p0.findall(f"{{{W_NS}}}r")):
        p0.remove(r)
    p0.append(make_text_run(PAPER_TITLE, bold=True, sz_halfpt=32))

    # P[1]: Authors with 3 green ORCID icon runs
    p1 = children[1]
    orcid_runs = [el for el in list(p1) if el.tag.split("}")[-1] == "r" and el.find(f".//{{{W_NS}}}drawing") is not None]
    assert len(orcid_runs) == 3, f"Expected 3 ORCID badge runs in template P[1], found {len(orcid_runs)}"
    for el in list(p1):
        if el.tag.split("}")[-1] != "pPr":
            p1.remove(el)

    def make_author_run(txt, bold=True, sup=False):
        r = w_el("r")
        rPr = w_el("rPr")
        rPr.append(w_el("b") if bold else w_el("bCs"))
        rPr.append(w_el("color", val="000000"))
        rPr.append(w_el("sz", val="24"))
        rPr.append(w_el("szCs", val="24"))
        if sup:
            rPr.append(w_el("vertAlign", val="superscript"))
        r.append(rPr)
        t = w_el("t", xml_space="preserve")
        t.text = txt
        r.append(t)
        return r

    p1.append(make_author_run("Farell Alvaro Theriono "))
    p1.append(make_author_run("*", bold=False, sup=True))
    p1.append(make_text_run(" "))
    p1.append(orcid_runs[0])
    p1.append(make_author_run(", Mickhael Niklas "))
    p1.append(orcid_runs[1])
    p1.append(make_author_run(", Handri Santoso "))
    p1.append(orcid_runs[2])

    # P[2]: Affiliation
    p2 = children[2]
    for el in list(p2):
        if el.tag.split("}")[-1] != "pPr":
            p2.remove(el)
    p2.append(make_text_run(
        "Department of Informatics Program, Universitas Pradita, Jl. Gading Serpong Boulevard "
        "No. 1 Tower 1, Kabupaten Tangerang 15810, Banten, Indonesia",
        italic=True, sz_halfpt=16,
    ))

    # P[3]: Table 0 (ARTICLE INFO | spacer | ABSTRACT)
    tbl0 = children[3]
    tcs = tbl0.findall(f".//{{{W_NS}}}tc")
    tc_left, _, tc_right = tcs[0], tcs[1], tcs[2]
    for p in list(tc_left.findall(f"{{{W_NS}}}p")):
        tc_left.remove(p)

    def add_info_p(parent, txt, sz=16, italic=True, before=None, after="0"):
        p = w_el("p")
        pPr = w_el("pPr")
        sp_attrs = {"after": after, "line": "264", "lineRule": "auto"}
        if before:
            sp_attrs["before"] = before
        pPr.append(w_el("spacing", **sp_attrs))
        p.append(pPr)
        p.append(make_text_run(txt, italic=italic, sz_halfpt=sz))
        parent.append(p)

    add_info_p(tc_left, "ARTICLE INFO", sz=19, italic=False, after="80")
    add_info_p(tc_left, "Keywords:", sz=16, italic=True, after="0")
    for kw in KEYWORDS:
        add_info_p(tc_left, kw, sz=16, italic=True, after="0")
    add_info_p(tc_left, "* Corresponding author:", sz=16, italic=True, before="140", after="0")
    add_info_p(tc_left, "farell.alvaro@student.pradita.ac.id", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Article history:", sz=16, italic=True, before="140", after="0")
    add_info_p(tc_left, "Received: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Revised: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Accepted: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Available online: xxx, xxx", sz=16, italic=True, after="0")

    for p in list(tc_right.findall(f"{{{W_NS}}}p")):
        tc_right.remove(p)
    add_info_p(tc_right, "ABSTRACT", sz=19, italic=False, after="60")
    p_abs = w_el("p")
    pPr_a = w_el("pPr")
    pPr_a.append(w_el("spacing", after="0", line="235", lineRule="auto"))
    pPr_a.append(w_el("jc", val="both"))
    p_abs.append(pPr_a)
    p_abs.append(make_text_run(ABSTRACT_TEXT, sz_halfpt=17))
    tc_right.append(p_abs)

    for el in list(body)[5:]:
        if el.tag.split("}")[-1] != "sectPr":
            body.remove(el)


def populate_manuscript_v10(doc, ce):
    # ==========================================================================
    # 1. INTRODUCTION
    # ==========================================================================
    add_h1(doc, "1. Introduction")

    add_body_p(doc, (
        "Fixed-time municipal traffic controllers along asymmetric urban corridors routinely accumulate severe "
        "standing queues on dominant arterials while imposing long red spans on minor approaches. Consequently, "
        "bio-inspired metaheuristics\u2014including swarm intelligence and evolutionary algorithms\u2014have been "
        "widely explored as derivative-free solvers for pretimed traffic signal control (TSC) [[cite:1,2]]. "
        "In Southeast Asian cities, however, mixed streams dominated by motorcycles diverge markedly from "
        "lane-disciplined Western traffic: under the Indonesian Highway Capacity Manual (MKJI 1997) [[cite:3]], "
        "motorcycles filter beside four-wheelers into advanced waiting boxes, altering approach-width saturation "
        "flows and passenger-car-unit (PCU) equivalences, while classical analytical timing follows Webster's "
        "critical-flow cycle formula [[cite:4]]. Empirical Asian studies confirm strong local departures in base "
        "saturation flow and dynamic PCUs [[cite:5,6]], whereas analytical and fuzzy-Webster adaptations adjust "
        "fixed splits using priority rules [[cite:7,8]]. Although deep reinforcement learning (DRL) enables "
        "adaptive phase control where live loop or connected-vehicle sensors exist [[cite:9]], isolated municipal "
        "junctions without real-time telemetry still rely on offline pretimed optimization."
    ), ce)

    add_body_p(doc, (
        "Nadir unmanned aerial vehicle (UAV) video eliminates roadside perspective occlusion, capturing lane "
        "geometry, modal mix, and stop-line discharge simultaneously as demonstrated by pNEUMA and subsequent "
        "urban drone surveys [[cite:10,11,12]]. Coupled with simulators ranging from microscopic SUMO [[cite:13]] "
        "to discrete-time point-queue surrogates, aerial observations ground signal capacity directly in field "
        "data. On the optimization side, canonical Particle Swarm Optimization (PSO) with Clerc\u2013Kennedy "
        "constriction [[cite:14,15]], Artificial Bee Colony (ABC) [[cite:16,17]], Differential Evolution "
        "(DE/rand/1/bin) [[cite:18]], and real-coded Genetic Algorithms (GA) with simulated binary crossover "
        "(SBX) [[cite:19]] represent contrasting continuous search mechanics. By the No Free Lunch theorem "
        "[[cite:20]], combining two heuristics yields practical benefit only when problem multimodality, "
        "multi-objectivity, or hard constraints exploit complementary operators rather than being equally solved "
        "by a single solver\u2014or by properly extended analytical timing."
    ), ce)

    add_body_p(doc, (
        "Rather than presuming hybrid metaheuristic superiority, this study asks a direct empirical question: "
        "on a motorcycle-dense Indonesian intersection parameterized from 4K UAV recordings, **exactly when do "
        "bio-inspired metaheuristics or Hybrid PSO\u2013ABC outperform analytical Webster extensions**, and when "
        "are analytical parameterizations sufficient? We make four concrete contributions aligned with our "
        "four principal findings:"
    ), ce, after="40")

    add_numbered_item(doc, "1.", (
        "We extract and audit traffic dynamics from two daytime 4K nadir UAV sessions using ORB+RANSAC "
        "stabilization, YOLO11m-OBB four-wheeler detection, background-residual motorcycle extraction, and "
        "Dual-Line conservation, reporting three-tier accuracy (including unseen frames and 60 moving crossings) "
        "and cross-session MKJI 1997 capacity and queue validation with explicit attrition disclosure."
    ), ce)
    add_numbered_item(doc, "2.", (
        "We conduct a preregistered, matched-coefficient equivalence benchmark spanning canonical PSO, ABC, DE, "
        "GA, Nelder\u2013Mead, CMA-ES, default Hybrid PSO\u2013ABC (with active bee/scout ablations), and a "
        "validation-only 27-configuration tuned Hybrid (Hybrid-Tuned), together with a 7\u00d75\u00d73\u00d72 "
        "Webster-informed initialization and box-restriction factorial (N = 30\u201350 runs, 100 unseen test "
        "seeds, \u00b15% TOST equivalence, and global Holm\u2013Bonferroni correction)."
    ), ce)
    add_numbered_item(doc, "3.", (
        "We introduce a 2-parameter analytical power-law extension, **Webster-(C, \u03b2)** (g__d__ \u221d "
        "y__d__^^\u03b2^^), and benchmark it against scalarized \u03b1__eq__ sweeps and true multi-objective "
        "NSGA-II and MOPSO via exact 2-D Hypervolume and Inverted Generational Distance (IGD), separating "
        "absolute frontier quality from simulator-call efficiency."
    ), ce)
    add_numbered_item(doc, "4.", (
        "We map exact operating boundaries across cross-session transfer (Morning\u2194Midday), synthetic "
        "\u00b115% per-arm perturbation robustness (Mean and CVaR__85__), synthetic 12-D multi-period queue "
        "carryover, synthetic tightly constrained camera-FOV queue caps, and 30-minute steady-state horizon "
        "verification (T = 1,800 s, N = 30), compiling a complete WIN-MAP giving analytical and metaheuristic "
        "wins equal prominence."
    ), ce)

    add_body_p(doc, (
        "Section 2 reviews related literature; Section 3 details aerial extraction, simulator calibration, and "
        "all core and extended v10 benchmark protocols; Section 4 presents calibration errors, comparative "
        "results, WIN-MAP boundaries, and limitations; and Section 5 concludes. Supporting audit tables "
        "(Tables S1\u2013S14), algorithm pseudocode (Algorithm S1), and diagnostic figures (Figs. S1\u2013S4) "
        "are provided in the companion Supplementary Material."
    ), ce)

    # ==========================================================================
    # 2. RELATED WORK
    # ==========================================================================
    add_h1(doc, "2. Related work")

    add_h2(doc, "2.1. Analytical, mixed-traffic, and swarm signal timing")
    add_body_p(doc, (
        "In Indonesian practice, pretimed signal design relies primarily on MKJI 1997 capacity adjustments "
        "[[cite:3]] paired with Webster's analytical cycle formulation [[cite:4]], which balances approach "
        "saturation ratios in closed form whenever flow stays below capacity. Recent Indonesian and South Asian "
        "field surveys show that non-lane motorcycle filtering and commercial side friction reduce realized base "
        "saturation flows relative to standard defaults [[cite:5,6]], while analytical simulation benchmarks "
        "compare Webster timing against priority-based and fuzzy-logic controllers inside SUMO [[cite:7,8,13]]. "
        "Within swarm TSC, Garcia-Nieto et al. [[cite:21]] optimized urban cycle programs with PSO in SUMO "
        "against municipal static plans and random search; Celtek et al. [[cite:22]] compared social-learning "
        "swarm control against fixed-time and actuated controllers; Fu et al. [[cite:23]] applied swarm search "
        "to a weighted delay\u2013queue\u2013stops objective without an analytical Webster baseline; and "
        "Luki\u0107 et al. [[cite:24]] combined metaheuristics with fuzzy multi-criteria ranking. Because prior "
        "swarm studies rarely benchmark against cycle-searched or power-law analytical Webster extensions under "
        "matched simulation budgets and steady-state horizons, the exact regime where metaheuristics add "
        "practical value remains under-characterized."
    ), ce)

    add_h2(doc, "2.2. Hybrid PSO\u2013ABC and fair comparative benchmarking")
    add_body_p(doc, (
        "Because pretimed green splits [g__N__, g__E__, g__S__, g__W__] form a continuous 4-D decision "
        "vector rather than a discrete graph tour, continuous swarm solvers avoid the discretization and "
        "pheromone-encoding overhead required by discrete heuristics such as Ant Colony Optimization (ACO). "
        "Within continuous bio-inspired computing, PSO [[cite:14,15]] and ABC [[cite:16,17]] offer "
        "theoretically complementary mechanics: PSO delivers rapid global momentum toward personal and "
        "swarm leaders but can stagnate prematurely on noisy landscapes, whereas ABC provides fine "
        "single-coordinate neighborhood exploitation and stagnation-triggered scout resets at the cost of "
        "slower initial convergence. Hybrid PSO\u2013ABC therefore represents a natural mechanistic hypothesis "
        "and has improved high-dimensional route planning [[cite:25]], microarray feature selection [[cite:26]], "
        "and cloud scheduling [[cite:27]], though transfer to smooth low-dimensional signal timing is not "
        "guaranteed [[cite:20]]. Isolating true hybridization value requires holding Clerc\u2013Kennedy "
        "coefficients (w = 0.7298, c__1__ = c__2__ = 1.49618) [[cite:15]] identical across standalone and "
        "hybrid PSO, testing validation-tuned hybrid hyperparameters, verifying active bee/scout triggers, "
        "and benchmarking against strong continuous evolutionary comparators (DE/rand/1/bin [[cite:18]], "
        "SBX GA [[cite:19]], covariance-matrix adaptation, direct-search simplexes) alongside equal-strength "
        "analytical Webster baselines."
    ), ce)

    add_h2(doc, "2.3. UAV traffic monitoring and oriented vehicle tracking")
    add_body_p(doc, (
        "High-altitude nadir UAV surveys such as pNEUMA [[cite:10,11,12]] enable full-intersection observation "
        "without roadside occlusion. Because rotated top-down vehicles fit axis-aligned boxes poorly, Ultralytics "
        "YOLO11 [[cite:28]] paired with oriented bounding box (OBB) formulations from DOTA [[cite:29]], aerial "
        "YOLO11 evaluations [[cite:30]], and dedicated smart-city aerial benchmarks such as UAV-OBB [[cite:31]] "
        "tighten four-wheeler localization across turning lanes. Pairing OBB detections with multi-object "
        "trackers such as ByteTrack [[cite:32]] recovers crossing trajectories, though dense tropical "
        "motorcycle clusters and roadside tree canopies can still induce recall bias and track fragmentation "
        "that must be audited quantitatively."
    ), ce)

    add_h2(doc, "2.4. Mixed-traffic cycle calibration and queuing consistency")
    add_body_p(doc, (
        "Cycle-length optimization for isolated mixed-traffic intersections [[cite:33]] and automated SUMO "
        "calibration studies [[cite:34]] underscore that empirical saturation flows, physical intergreen lost "
        "times, and left-turn slip lanes govern delay predictions. Under non-lane mixed queues [[cite:35]], "
        "comparing point-queue simulators against segment-level UAV counts N__in__(t) \u2212 N__out__(t) "
        "requires removing free-flow traverse occupancy via Little's Law [[cite:36]], matching camera "
        "field-of-view truncation, and testing calibrated constants on held-out sessions."
    ), ce)

    # ==========================================================================
    # 3. METHODOLOGY
    # ==========================================================================
    add_h1(doc, "3. Methodology")

    add_h2(doc, "3.1. 4K UAV Field Extraction, Privacy Protocol, and CV Validation")
    add_body_p(doc, (
        "Aerial footage was recorded from a hovering nadir quadcopter above a four-approach signalized "
        "intersection in Greater Jakarta marked with a central yellow box junction (3840 \u00d7 2160 px at "
        "59.94 fps, 11 min 33 s total; pipeline overview and workstation hardware in Supplementary Fig. S1 "
        "and Table S1). Operations followed local daytime visual-line-of-sight UAV regulations over a public "
        "roadway; at the stabilized 1080p scale (6 fps, calibrated GSD = 13.85 px/m \u2248 7.2 cm/px), "
        "license plates and pedestrian faces are unresolvable, and the raw MP4 file is retained locally by "
        "the corresponding author rather than redistributed publicly. Two stable segments\u2014Morning "
        "(11:00 WIB, 272 s) and Midday (12:00 WIB, 275 s)\u2014were aligned via ORB+RANSAC homography "
        "(95.5% inliers, removing wind drift up to 53.6 px). Four-wheelers were detected via DOTAv1-pretrained "
        "YOLO11m-OBB [[cite:28,29,30,31]] with 18 px centroid NMS deduplication, while motorcycles were "
        "extracted via object-masked temporal median background residuals (120\u20131,150 px\u00b2, aspect "
        "ratio \u2264 3.5), linked by dual ByteTrack [[cite:32]] across calibrated ROI gates (Fig. 1)."
    ), ce)

    add_juti_figure(
        doc, 1, FIG_DIR / "fig2_drone_roi_and_tracking.png",
        "4K UAV extraction and ROI geometry: (a) stabilized 1080p frame showing upstream gates (Line A), "
        "unoccluded stop-line gates (Line B), exits, and crosswalks; (b) YOLO11m-OBB four-wheeler (unseen "
        "F1 = 0.981) and background-residual motorcycle (unseen F1 = 0.886) trajectories.",
        width_in=6.35,
    )

    add_body_p(doc, (
        "A single human annotator audited extraction accuracy across three tiers (without multi-rater "
        "inter-annotator agreement; full Dev-12 calibration in Supplementary Table S1). On 12 development "
        "frames (Dev-12, 427 GT vehicles; 240 cars + 7 heavy vehicles = 247 four-wheelers), calibrating the "
        "18 px NMS rule raised four-wheeler precision from 0.954 to 0.991 (F1 = 0.958), while static "
        "motorcycle recall inside densely packed red waiting boxes (RHK) reached 0.750. Evaluated on 12 "
        "disjoint unseen frames (Unseen-12, 424 GT; 239 cars + 8 heavy vehicles = 247 four-wheelers), the "
        "frozen rule removed 7/7 duplicate four-wheeler false positives (F1 = 0.981, MAE = 0.75 veh/frame; "
        "motorcycle F1 = 0.886). Because signal flow depends on moving stop-line crossings rather than static "
        "waiting boxes, we verified 60 live Line-B crossings across all four arms, attaining 95.0% recall "
        "(95% Wilson CI [86.3%, 98.3%]; four-wheelers 96.4%, motorcycles 93.8%) and 100.0% precision "
        "(Table 1). ByteTrack gap interpolation affected 1.08% (Morning) and 1.55% (Midday) of trajectory "
        "steps, shifting average PCU/vehicle (0.6316) by at most \u22122.07% under moving crossing recall."
    ), ce)

    add_juti_table(
        doc, 1,
        "Three-tier single-annotator computer vision validation summary (Dev-12 breakdown in Supplementary Table S1).",
        ["Audit Tier & Class", "GT", "Det / TP", "FP / FN", "Prec.", "Rec.", "F1", "MAE / Bias / 95% CI"],
        [
            ["Dev-12: 4W (240C+7HV) / Moto", "247 / 180", "231/229 | 147/135", "2/18 | 12/45", "0.991 / 0.918", "0.927 / 0.750", "0.958 / 0.826", "NMS 18 px tuned"],
            ["**Unseen-12: 4W (239C+8HV)**", "**247**", "**238 / 238**", "**0 / 9**", "**1.000**", "**0.964**", "**0.981**", "MAE 0.75 (\u22123.6%)"],
            ["Unseen-12: Moto / Pooled", "177 / **424**", "148/144 | 386/382", "4/33 | 4/42", "0.973 / **0.990**", "0.814 / **0.901**", "0.886 / **0.943**", "Pooled \u22129.0%"],
            ["**Moving Crossings (4 Arms)**", "**60**", "**57 / 57**", "**0 / 3**", "**1.000**", "**0.950**", "**0.974**", "**[86.3%, 98.3%]** Wilson"],
            ["Track Gaps & PCU Shift", "700 / 634 trk", "\u2014", "\u2014", "\u2014", "\u2014", "Gap 1.08 / 1.55%", "PCU \u22122.07% mov"],
        ],
        [2420, 920, 1480, 920, 920, 920, 960, 1060],
        ["left", "center", "center", "center", "center", "center", "center", "left"],
    )

    add_h2(doc, "3.2. MKJI 1997 Point-Queue Simulator and Analytical Webster Baseline")
    add_body_p(doc, (
        "Because roadside tree canopies obscure mid-block WEST queues while stop-line Line B is unobstructed "
        "on every arm (Fig. 1a), Dual-Line conservation N__in__(t) \u2212 N__out__(t) tracks vehicle counts "
        "on EAST (43.96 m) and WEST (38.22 m). To compare consistently against point-queue outputs, raw "
        "segment occupancy Q\u0304__IO__ is stripped of free-flow traverse occupancy using empirical "
        "10th-percentile traverse times \u03c4__free__ (5.50/5.61 s EAST; 5.14/4.25 s WEST) via (1), while "
        "paired Line-A to Line-B trajectories yield independent control delay W__paired__ via (2), stratified "
        "into main-lane (W__paired,main__) versus free slip-lane traffic to audit ByteTrack attrition:"
    ), ce)

    add_equation(doc, [
        om_sub([om_run("Q\u0302")], [om_run("delayed", plain=True)]),
        om_run(" = max(0, ", plain=True),
        om_sub([om_run("Q\u0304")], [om_run("IO", plain=True)]),
        om_run(" \u2212 "),
        om_sub([om_run("\u03bb")], [om_run("eff", plain=True)]),
        om_sub([om_run("\u03c4")], [om_run("free", plain=True)]),
        om_run(")"),
    ], 1)

    add_equation(doc, [
        om_sub([om_run("W")], [om_run("paired", plain=True)]),
        om_run(" = "),
        om_frac([om_run("1", plain=True)], [om_sub([om_run("N")], [om_run("pair", plain=True)])]),
        om_sum([om_run("k=1", plain=True)], [om_sub([om_run("N")], [om_run("pair", plain=True)])], [
            om_run("("),
            om_sub([om_run("t")], [om_run("B,k", plain=True)]),
            om_run(" \u2212 "),
            om_sub([om_run("t")], [om_run("A,k", plain=True)]),
            om_run(" \u2212 "),
            om_sub([om_run("\u03c4")], [om_run("free", plain=True)]),
            om_run(")", plain=True),
        ]),
    ], 2)

    add_body_p(doc, (
        "Dedicated continuous left-turn slip lanes are excluded from signal queues on NORTH (77.0% bypass) "
        "and EAST (pooled 25.4%; 28.5% Morning, 21.7% Midday, aligned with main-lane width W__e__ = 8.41 m), "
        "whereas SOUTH and WEST carry 0% bypass. During queue validation, simulated EAST and WEST queues are "
        "truncated to match camera FOV jam capacities (22 and 19 vehicles across 3 lanes at ~6.0 m spacing). "
        "Stop-line discharge waves establish the phase sequence EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH "
        "across eight cycle intervals spanning 111.29\u2013116.44 s (median C = 115.1 s; Supplementary Fig. S2). "
        "Empirical start-up headway excess averaged 1.18 s (median 0.84 s), grounding start-up lost time "
        "l__s__ = 1.0 s. Combined with 3.0 s yellow, 1.0 s all-red clearance (r__all__ = 1.0 s), and 1.0 s "
        "yellow end-gain, physical lost time equals L = 16.0 s/cycle (4.0 s/phase), reconciling field display "
        "greens to g__real__ = [15.88, 41.32, 11.28, 30.62] s ([NORTH, EAST, SOUTH, WEST]) with non-green "
        "wait span R__d__ defined in (3):"
    ), ce)

    add_equation(doc, [
        om_sub([om_run("R")], [om_run("d")]),
        om_run(" = C("), om_run("x", bold=True), om_run(") \u2212 "),
        om_sub([om_run("g")], [om_run("d")]),
        om_run(",    C("), om_run("x", bold=True), om_run(") = "),
        om_sum([om_run("d \u2208 D")], [], [om_sub([om_run("g")], [om_run("d")])]),
        om_run(" + 4(y + "), om_sub([om_run("r")], [om_run("all", plain=True)]), om_run(")"),
    ], 3)

    add_body_p(doc, (
        "Per-arm MKJI 1997 capacities [[cite:3,5,6]] use measured non-LTOR widths W__e__ = {6.23, 8.41, 6.35, "
        "8.99} m (S__0,d__ = 600W__e,d__) and protected PCU equivalents (emp__MC__ = 0.20, emp__HV__ = 1.30 "
        "\u21d2 0.6316 PCU/veh on 51.1% car, 46.8% motorcycle, 2.1% heavy vehicle). Fitting the single scalar "
        "F__calib__ = 0.5800 strictly to Morning sustained discharge waves (gaps \u2264 1.8 s) produces "
        "capacities S__d__ = {0.9535, 1.2872, 0.9719, 1.3759} veh/s (3,433\u20134,953 veh/h), leaving Midday "
        "held out. Upstream Morning Line-A timestamps normalized into 10 cycle deciles (modulo C__up__ = "
        "115.1 s) drive cyclostationary arrivals A__d__(t), while stationary uniform arrivals are retained "
        "in sensitivity sweeps (Supplementary Table S5). Every simulation prepends a discarded warm-up period "
        "of max(120.0 s, C) prior to the T = 275.0 s recording window (\u0394t = 0.5 s; total duration "
        "\u2265 395.0 s), recording delay via (4)\u2013(5). Analytical Webster timing [[cite:4]] computes "
        "C__web__ via (6) from y__d__ = \u03bb__d__(1 \u2212 ltor__d__)/S__d__ and Y = \u2211y__d__; when "
        "C__web__ exceeds C__max__, Clamped Webster applies iterative proportional shedding above G__min__:"
    ), ce)

    add_equation(doc, [
        om_sub([om_run("Q")], [om_run("d")]), om_run("(t + \u0394t) = "),
        om_run("max", plain=True), om_run("(0, "),
        om_sub([om_run("Q")], [om_run("d")]), om_run("(t) + "),
        om_sub([om_run("A")], [om_run("d")]), om_run("(t) \u2212 "),
        om_sub([om_run("\u03b4")], [om_run("ov,d", plain=True)]),
        om_run("(t)"),
        om_sub([om_run("S")], [om_run("d")]),
        om_run("),    "),
        om_sub([om_run("S")], [om_run("d")]),
        om_run(" = "),
        om_frac([om_run("600"), om_sub([om_run("W")], [om_run("e,d", plain=True)]), om_sub([om_run("F")], [om_run("calib", plain=True)])],
                [om_run("3600 \u00b7 "), om_sub([om_run("PCU", plain=True)], [om_run("avg", plain=True)])]),
    ], 4)

    add_equation(doc, [
        om_sub([om_run("W")], [om_run("avg", plain=True)]),
        om_run(" = "),
        om_frac(
            [om_sum([om_run("d")], [], [om_sum([om_run("t")], [], [om_sub([om_run("Q")], [om_run("d")]), om_run("(t)\u0394t")])])],
            [om_sub([om_run("V")], [om_run("tot", plain=True)])],
        ),
    ], 5)

    add_equation(doc, [
        om_sub([om_run("C")], [om_run("web", plain=True)]),
        om_run(" = "),
        om_frac([om_run("1.5L + 5", plain=True)], [om_run("1 \u2212 Y", plain=True)]),
    ], 6)

    add_h2(doc, "3.3. Dual-Objective Formulations and Demand Regimes")
    add_body_p(doc, (
        "Because summing mean delay and queue mixes units and exhibits collinearity under Little's Law "
        "[[cite:36]], our primary objective uses dimensionally uniform Equity-Penalized Delay J__eq__(x) in "
        "seconds with \u03b1__eq__ = 0.50 via (7)\u2013(9), supplemented by a separate Webster-aligned Mean "
        "Delay benchmark (\u03b1__eq__ = 0.0, J = W__avg__ + P). Bounds [G__min__, G__max__] = [10.0, 60.0] s "
        "(0.1 s step) reflect measured crosswalk widths (10.4\u201313.4 m \u21d2 8.7\u201311.1 s pedestrian "
        "clearance at 1.2 m/s). Pre-optimization verification across five canonical schedules confirmed exact "
        "5/5 cost ranking and monotonic constraint penalties (Supplementary Table S2):"
    ), ce)

    add_equation(doc, [
        om_sub([om_run("J")], [om_run("eq", plain=True)]),
        om_run("("), om_run("x", bold=True), om_run(") = "),
        om_sub([om_run("W")], [om_run("avg", plain=True)]), om_run("("), om_run("x", bold=True), om_run(") + "),
        om_sub([om_run("\u03b1")], [om_run("eq", plain=True)]),
        om_sub([om_run("max", plain=True)], [om_run("d \u2208 D")]), om_run(" "),
        om_sub([om_run("W")], [om_run("d")]), om_run("("), om_run("x", bold=True), om_run(") + P("),
        om_run("x", bold=True), om_run(")"),
    ], 7)

    add_equation(doc, [
        om_run("P("), om_run("x", bold=True), om_run(") = 50"),
        om_sum([om_run("d")], [], [om_sup([om_sub([om_run("v")], [om_run("b,d")])], [om_run("2", plain=True)])]),
        om_run(" + 25"),
        om_sup([om_sub([om_run("v")], [om_run("c")])], [om_run("2", plain=True)]),
        om_run(" + 50 \u00b7 "), om_sub([om_run("I", bold=True)], [om_run("hard", plain=True)]),
        om_run(" \u00b7 "),
        om_sup([om_run("max(0, C \u2212 120)", plain=True)], [om_run("2", plain=True)]),
    ], 8)

    add_equation(doc, [
        om_run("F("), om_run("x", bold=True), om_run(") = "),
        om_frac([om_run("1", plain=True)], [om_run("1 + max(0, ", plain=True),
                om_sub([om_run("J")], [om_run("eq", plain=True)]), om_run("(", plain=True),
                om_run("x", bold=True), om_run("))", plain=True)]),
    ], 9)

    add_body_p(doc, (
        "Observed Midday (3,220 veh/h, Y = 0.491) and Morning (3,812 veh/h, Y = 0.575) UAV counts define the "
        "Easy and Medium regimes (60 \u2264 C \u2264 180 s). To probe near-saturated operation, Hard "
        "(5,146 veh/h, Y = 0.776) applies a **synthetic parametric 1.35\u00d7 demand multiplier** to Morning "
        "rates via (10) alongside a strict cycle ceiling C \u2264 120.0 s; this stress case preserves daytime "
        "directional asymmetry and is not an empirical evening recording. Under Hard flows, raw analytical "
        "Webster expands to C__web,raw__ = 129.66 s (129.8 s when scaling unrounded intervals in 2-D sweeps), "
        "triggering the 120 s cycle cap (Table 2):"
    ), ce)

    add_equation(doc, [
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("PM", plain=True)]),
        om_run(" = 1.35 \u00b7 ", plain=True),
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("Morning", plain=True)]),
        om_run(",    ", plain=True),
        om_sub([om_run("Y")], [om_run("PM", plain=True)]),
        om_run(" = 0.776,    ", plain=True),
        om_sub([om_run("C")], [om_run("web,raw", plain=True)]),
        om_run(" = 129.66 s > 120 s", plain=True),
    ], 10)

    add_juti_table(
        doc, 2,
        "Three demand regimes (two observed UAV sessions plus one synthetic 1.35x stress case) and matched optimizer setup.",
        ["Regime / Optimizer Component", "Easy (Midday 12:00 Real)", "Medium (Morning 11:00 Real)", "Hard (Synthetic 1.35x Stress)"],
        [
            ["Approach Flows [N / E / S / W] (veh/h)", "772 / 1,689 / 170 / 589", "913 / 2,091 / 172 / 635", "1,233 / 2,823 / 232 / 858"],
            ["**Total Flow / Flow Ratio Y / C Cap**", "**3,220 / Y = 0.491 / \u2264180 s**", "**3,812 / Y = 0.575 / \u2264180 s**", "**5,146 / Y = 0.776 / \u2264120 s**"],
            ["Population / Eval & Sim Budget", "N = 30 / 600 CRN5 (3,000 sims)", "N = 30 / 600 CRN5 (3,000 sims)", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["PSO & Hybrid Matched Coefficients", "w = 0.7298, c1 = c2 = 1.49618", "v9: Top-50% ABC, Stag=4", "Tuned (E5): +abc_limit=60"],
            ["Other Solvers & Analytical Baselines", "ABC, DE, GA, CMA-ES, NM", "Webster-1D & Webster-(C, \u03b2)", "NSGA-II, MOPSO, Grid, Rob-Web"],
        ],
        [2580, 2340, 2340, 2340],
        ["left", "center", "center", "center"],
    )

    add_h2(doc, "3.4. Core Metaheuristics, Variance Control, and Equivalence Criteria")
    add_body_p(doc, (
        "All core continuous metaheuristics use population N = 30, feasibility-first elitism, and a "
        "600-candidate budget evaluated over R = 5 Common Random Number (CRN) replications (3,000 simulator "
        "calls/run = 0.825M eval-s; training seeds [700 + 10s + k]) across paired independent seeds (N = 50 "
        "for core benchmarks; N = 30 for all extended v10 suites). Standalone PSO [[cite:14,15]] and Hybrid "
        "PSO\u2013ABC share identical Clerc\u2013Kennedy coefficients (w = 0.7298, c__1__ = c__2__ = 1.49618, "
        "v__max__ = 10.0 s) via (11), while ABC [[cite:16,17]] applies coordinate perturbation (12) with "
        "SN = 15 employed + 15 onlooker bees (limit = 60). In Hybrid PSO\u2013ABC (Supplementary Algorithm S1), "
        "each generation executes Phase-1 PSO updates (30 evals), Phase-2 elite ABC refinements on the top "
        "50% (15 evals), and Phase-3 scout resets at stagnation = 4 (verified active alongside NoBee and "
        "NoScout ablations). Core evolutionary comparators include DE/rand/1/bin [[cite:18]] and SBX GA "
        "[[cite:19]]:"
    ), ce)

    add_equation(doc, [
        om_subsup([om_run("v")], [om_run("i,d")], [om_run("t+1")]),
        om_run(" = w"),
        om_subsup([om_run("v")], [om_run("i,d")], [om_run("t")]),
        om_run(" + "), om_sub([om_run("c")], [om_run("1", plain=True)]), om_sub([om_run("r")], [om_run("1", plain=True)]),
        om_run("("), om_sub([om_run("pbest", plain=True)], [om_run("i,d")]), om_run(" \u2212 "),
        om_subsup([om_run("x")], [om_run("i,d")], [om_run("t")]), om_run(") + "),
        om_sub([om_run("c")], [om_run("2", plain=True)]), om_sub([om_run("r")], [om_run("2", plain=True)]),
        om_run("("), om_sub([om_run("gbest", plain=True)], [om_run("d")]), om_run(" \u2212 "),
        om_subsup([om_run("x")], [om_run("i,d")], [om_run("t")]), om_run(")"),
    ], 11)

    add_equation(doc, [
        om_sub([om_run("v")], [om_run("i,j")]),
        om_run(" = "),
        om_sub([om_run("x")], [om_run("i,j")]),
        om_run(" + "),
        om_sub([om_run("\u03c6")], [om_run("i,j")]),
        om_run("("),
        om_sub([om_run("x")], [om_run("i,j")]),
        om_run(" \u2212 "),
        om_sub([om_run("x")], [om_run("k,j")]),
        om_run(")"),
    ], 12)

    add_body_p(doc, (
        "All candidate plans are evaluated strictly out-of-sample on disjoint seed partitions: validation "
        "seeds 4000\u20134049 (never used for testing), 100 unseen 275 s test seeds (5000\u20135099), and 50 "
        "unseen 1,800 s (+300 s warm-up) steady-state test seeds (6000\u20136049). Across all tables, "
        "deterministic plans report cross-test-seed dispersion (SD__seed__), whereas stochastic optimizers "
        "report cross-run dispersion (SD__run__), and comparisons against deterministic baselines denote "
        "one-sample paired tests against a fixed plan. Nonparametric statistical inference [[cite:37,38]] "
        "applies Friedman tests, Holm\u2013Bonferroni adjusted paired Wilcoxon tests, Hodges\u2013Lehmann "
        "(HL) shifts with 95% bootstrap CIs, and Wilcoxon Two One-Sided Tests (TOST) [[cite:39]] under a "
        "single simulator-derived **\u00b15% equivalence margin** grounded in local 4-arm \u00b10.5 s "
        "quantization sensitivity |\u2202J/\u2202g| (1.12%\u20135.82%; Supplementary Table S4). Under our "
        "preregistered decision rules, a **practical WIN** requires ALL THREE of (i) \u22655.0% relative HL "
        "improvement, (ii) 95% HL CI excluding 0, and (iii) Holm-adjusted p < 0.05; statistically detectable "
        "shifts below 5% are labeled **MINOR_LEAD**, while p__TOST__ \u2264 0.05 establishes **EQUIVALENT**."
    ), ce)

    add_h2(doc, "3.5. Preregistered Extended Protocols (E1\u2013E6)")
    add_body_p(doc, (
        "To eliminate baseline weakness, tuning bias, and narrow scope, six preregistered experimental "
        "suites (E1\u2013E6, locked before execution in PREREGISTRATION_v10.md; N = 30 paired runs at equal "
        "3,000 sims/run unless noted) extend the core 4-D benchmark while giving analytical Webster an equally "
        "strong extension in every new scenario. First (**E5**, Fair Hybrid Tuning & Continuous Baselines), "
        "a 27-configuration grid over elite bee fraction {0.25, 0.50, 0.75}, scout trigger {2, 4, 8}, and "
        "colony-stagnation reset horizon abc__limit__ \u2208 {30, 60, 120} was ranked strictly on validation "
        "seeds 4000\u20134019 (N = 10 disjoint tuning seeds 101\u2013110 across Medium and Hard), freezing "
        "**Hybrid-Tuned** (bee_ratio = 0.50, stag_limit = 4, abc_limit = 60) for blind testing alongside "
        "multi-start Nelder\u2013Mead [[cite:40]] and canonical Hansen CMA-ES [[cite:41]] (\u03c3__0__ = "
        "10.0 s). Second (**E1**, Webster-Informed Factorial), seven search methods (PSO, ABC, Hybrid-v9, "
        "Hybrid-Tuned, DE, CMA-ES, RandomSearch) were evaluated across five domains: Random-4D, W-seeded "
        "(exact Webster-1D plus N(0, 3.0 s) initial population on [10, 60]^^4^^), and W-restricted boxes "
        "(\u00b15, \u00b110, and \u00b115 s around Webster-1D), totaling 5,130 new runs."
    ), ce)

    add_body_p(doc, (
        "Third (**E2**, Equity & Multi-Objective Frontier), we extend proportional Webster-1D (\u03b2 = 1.0; "
        "61\u00d750 = 3,050 sims Hard, 121\u00d750 = 6,050 sims Easy/Med) to the 2-parameter analytical "
        "power law **Webster-(C, \u03b2)** via (13) across \u03b2 \u2208 {0.10, 0.20, ..., 1.50} (15 values "
        "\u00d7 61 cycles \u00d7 50 val seeds = 45,750 sims Hard; \u03b2 < 1 transfers green toward minor "
        "arms), benchmarking it against 5-weight scalarized sweeps (\u03b1__eq__ \u2208 {0, 0.25, 0.5, 1, 2}) "
        "and single-run multi-objective **NSGA-II** [[cite:42]] (3,000 and 15,000 sims) and **MOPSO** "
        "[[cite:43]] (3,000 sims, crowding-pruned archive of 30) via exact 2-D Hypervolume (fixed reference "
        "(40.0, 75.0) s) and IGD against the pooled non-dominated front:"
    ), ce)

    # Eq (13): Webster-(C, beta) power-law split
    add_equation(doc, [
        om_sub([om_run("g")], [om_run("d")]),
        om_run("("), om_run("C, \u03b2"), om_run(") = "),
        om_run("clip", plain=True), om_run("["),
        om_run("(C \u2212 4(y + "), om_sub([om_run("r")], [om_run("all", plain=True)]), om_run(")) \u00b7 "),
        om_frac(
            [om_subsup([om_run("y")], [om_run("d")], [om_run("\u03b2")])],
            [om_sum([om_run("k \u2208 D")], [], [om_subsup([om_run("y")], [om_run("k")], [om_run("\u03b2")])])],
        ),
        om_run("; "), om_sub([om_run("G")], [om_run("min,d", plain=True)]),
        om_run(", "), om_sub([om_run("G")], [om_run("max,d", plain=True)]), om_run("]"),
    ], 13)

    add_body_p(doc, (
        "Fourth (**E3**, Transfer & Perturbation Robustness), we test blind Morning\u2194Midday cross-session "
        "transfer (E3a) and a synthetic \u00b115% per-arm saturation and arrival perturbation benchmark "
        "(E3b: 100 fixed scenarios split 50 train + 50 unseen test on Hard), comparing nominal and robust "
        "metaheuristics (600 evals \u00d7 5 quintile-stratified train scenarios = 3,000 sims/run) against "
        "equal-information **Robust Webster-1D** (61 \u00d7 50 = 3,050 sims) under both Mean J__eq__ and "
        "exact Rockafellar\u2013Uryasev Conditional Value-at-Risk (CVaR__85__) [[cite:44]]. Fifth (**E4**, "
        "Explicitly Labeled Synthetic Extended Spaces), we test (i) **E4a**: a synthetic 12-D K = 3 "
        "sequential multi-period plan (Midday \u2192 Morning \u2192 1.35\u00d7 Surge from empirical 30 s bins, "
        "825 s total) with **unbroken queue carryover**, comparing cold metaheuristics (at 600 and doubled "
        "1,200 evals) against Per-Period Webster-1D, **Carryover Webster-3D** (searching [C__1__, C__2__, "
        "C__3__] jointly in 6,100 val sims), and warm-started 12-D Nelder\u2013Mead; and (ii) **E4b**: a "
        "synthetic tightly constrained Hard problem with per-arm G__min__ = [15, 20, 15, 18] s, C \u2264 "
        "120 s, and hard FOV mean queue caps (Q__EAST__ \u2264 22.0, Q__WEST__ \u2264 19.0 veh), comparing "
        "Constrained Webster-1D (clamp-and-renormalize, 1,850 sims), Constrained 4-D Grid (20,700 val sims), "
        "Constrained Nelder\u2013Mead, and six constrained metaheuristics. Sixth (**E6**, Steady-State "
        "Verification), we transfer the top-3 plans from E1\u2013E4 onto T = 1,800 s (+300 s warm-up, 50 "
        "unseen seeds 6000\u20136049, N = 30) to detect rank reversals, expand all direct 1,800 s comparisons "
        "to **N = 30** across both 240\u00d72 (0.864M eval-s) and 600\u00d72 (2.16M eval-s) budgets, and add "
        "direct 1,800 s Hybrid-Tuned and CMA-ES runs. Cross-simulator SUMO testing (E7) was skipped because "
        "SUMO is not installed on the execution workstation."
    ), ce)

    # ==========================================================================
    # 4. RESULTS AND DISCUSSION
    # ==========================================================================
    add_h1(doc, "4. Results and discussion")

    add_h2(doc, "4.1. Cross-Session Calibration, Matched-FOV Validation, and Attrition")
    add_body_p(doc, (
        "Across both recordings, 106,321 detections and 534 stop-line crossings reveal pronounced asymmetry "
        "(Table 3): 3L EAST carries 54.9% of Morning volume (2,091 veh/h) versus 4.5% on 2L SOUTH (172 veh/h), "
        "with 46.8% motorcycles, 51.1% cars, and 2.1% heavy vehicles (0.6316 PCU/veh). Fitting F__calib__ = "
        "0.5800 solely to Morning sustained saturation waves (\u0394t__gap__ \u2264 1.8 s) matches Morning "
        "saturation within 2.07% MAPE and transfers to held-out Midday waves at **8.69% mean saturation error**, "
        "comprising **1.79% error on EAST** (4,634 vs. 4,552 veh/h) and **15.60% error on WEST** (4,953 vs. "
        "4,285 veh/h; reverse Midday\u2192Morning fit yields 7.55% MAPE). Across headway thresholds "
        "\u0394t__gap__ \u2208 {1.5, 1.8, 2.0, 2.5} s, Morning-fitted F__calib__ spans 0.486\u20130.661 while "
        "Midday mean saturation error stays within 5.55%\u20138.69% (Supplementary Table S5). Because Morning "
        "(11:00) and Midday (12:00) were recorded one hour apart on the same day, this split tests "
        "short-interval transfer rather than multi-day stationarity."
    ), ce)

    add_body_p(doc, (
        "Comparing point-queue predictions under matched 44 m EAST (22 veh) and 38 m WEST (19 veh) FOV "
        "truncation (50 seeds, 95% bootstrap CIs; Table 3 and Fig. 2a), the Morning 10-decile cyclostationary "
        "feeder reduces delayed-queue MAPE from 32.97% to 25.77% in Morning and from 39.94% to **34.43% in "
        "Midday**. Two calibration shortcomings remain clear: EAST over-predicts Midday standing queues by "
        "**+52.8%** (10.53 [10.07, 10.98] vs. 6.89 veh), and on sparser WEST the cyclostationary feeder "
        "worsens Midday error (8.66% uniform \u2192 16.02%) due to ~5.8 vehicles/bin (\u00b141.5% Poisson "
        "sampling noise). For independent delay validation (Fig. 2b), paired main-lane delay W__paired,main__ "
        "measures 17.95 s (Morning) and 18.13 s (Midday) on EAST versus simulated 25.71\u201328.96 s, while "
        "tree-occluded WEST retains only 25.0%\u201328.9% of tracks (12/48 Morning; 13/45 Midday), biasing "
        "WEST W__paired,main__ downward (12.51 s Midday vs. 39.21 s simulated). All subsequent optimization "
        "gains must therefore be interpreted strictly as simulator-internal estimates."
    ), ce)

    add_juti_table(
        doc, 3,
        "Per-arm UAV geometry, MKJI 1997 capacity (F_calib = 0.5800), and Morning/Midday matched-FOV validation (50 seeds, 95% CIs).",
        ["Approach (Lanes, We)", "Obs Sat M/Mid vs. Sim", "LTOR / Field G (s)", "Field Q_del M / Mid", "Sim Q FOV Cyclo M / Mid [95% CI]", "W_paired,m M / Mid (s)", "Sim W_main M / Mid & Attrition"],
        [
            ["EAST (3L, 8.41 m)", "4,538 / **4,552** vs. 4,634 (**1.8%**)", "25.4% / 41.32", "8.78 / 6.89", "11.19 [10.7,11.8] / 10.53 [10.1,11.0]", "18.0 / 18.1 (n=48/54)", "25.7 / 29.0 (51\u201357% paired)"],
            ["WEST (3L, 8.99 m)", "5,056 / **4,285** vs. 4,953 (**15.6%**)", "0.0% / 30.62", "9.59 / 5.43", "7.28 [7.0,7.6] / 6.30 [6.0,6.6]", "30.3 / 12.5 (n=12/13)", "41.7 / 39.2 (**25\u201329% paired**)"],
            ["NORTH (2L, 6.23\u00a0m)", "Calib: 3,433 veh/h", "77.0% / 15.88", "1.58* / 1.62*", "Short vertical FOV (no Line A)", "Short FOV", "Non-green span 99.22 s"],
            ["SOUTH (2L, 6.35\u00a0m)", "Calib: 3,499 veh/h", "0.0% / 11.28", "2.19* / 2.87*", "Short vertical FOV (no Line A)", "Short FOV", "Non-green span 103.82 s"],
            ["**Summary (C=115.1\u00a0s)**", "**Mid Sat MAPE: 8.69%**", "**L = 16.0 s/cyc**", "**PCU = 0.6316**", "**FOV Q MAPE: 25.8% M / 34.4% Mid**", "**EAST +53% Q Mid**", "**WEST bin CV = \u00b141.5%**"],
        ],
        [1480, 1620, 1140, 1020, 1660, 1280, 1400],
        ["left", "center", "center", "center", "center", "center", "center"],
    )

    add_juti_figure(
        doc, 2, FIG_DIR / "fig4_calibration_and_holdout.png",
        "Cross-session Morning calibration and Midday hold-out test (F_calib = 0.5800, L = 16.0 s, 50 seeds): "
        "(a) matched 44 m/38 m FOV-truncated standing queues (Morning 25.8%, Midday 34.4% MAPE); "
        "(b) independent paired main-lane delay W_paired,main (95% bootstrap CIs) versus simulated main-lane delay.",
        width_in=6.25,
    )

    add_h2(doc, "4.2. Short-Window (275 s) Benchmarks, Tuning (E5), and Webster-Informed Search (E1)")
    add_body_p(doc, (
        "We first report 100-seed out-of-sample benchmarks on the 275 s window matching the UAV recordings "
        "(Tables 4\u20135, Figs. 3\u20134; full 12-solver archive in Table S7 and full E1/E5 tables in Tables "
        "S10 and S12). **Unless stated otherwise, rankings in Sections 4.2\u20134.3 apply strictly to the 275 s "
        "window** and are stress-tested at steady state (1,800 s) in Section 4.4. Under Random-4D initialization, "
        "analytical **Webster timing alone** already lowers field J__eq__ by **27.1% (Easy, 34.57 s) and "
        "21.1% (Medium, 38.50 s)**, while **Webster-1D (33.84 s Easy, C^^*^^ = 71 s; 37.48 s Medium, "
        "C^^*^^ = 77 s)** virtually matches the 25,250-eval 4-D reference grid (33.85 / 37.38 s) within "
        "0.10 s and beats every Random-4D metaheuristic. Full Easy/Medium reporting of canonical **ABC** "
        "(omitted from compressed main tables in earlier audits; Table S8) exposes slow single-coordinate "
        "exploration on daytime loads: ABC averages **37.92 \u00b1 3.40 s** on Easy (+5.06%\u20135.31% worse "
        "than PSO/DE/Hybrid, p \u2264 0.0018; +10.47% worse than Webster-1D) and **41.19 \u00b1 2.76 s** on "
        "Medium (+10.11% worse than Webster-1D), catching up only on Hard (54.04 \u00b1 1.39 s). Strong "
        "continuous **CMA-ES** (E5) achieves the tightest run-to-run stability on Hard J__eq__ (**53.86 \u00b1 "
        "0.79 s**, \u22121.07% vs. Webster-1D, MINOR_LEAD+EQUIV) yet still loses outright to Webster-1D on "
        "Easy (36.79 s, +5.48% WIN_Webster-1D) and Medium (41.61 s, +10.29% WIN_Webster-1D). Across all "
        "three single-objective **W__avg__** regimes (Table 5), Webster-1D (17.65 / 18.48 / 24.02 s) beats "
        "every Random-4D solver (0/50 metaheuristic wins on Hard)."
    ), ce)

    add_body_p(doc, (
        "Experiment **E1** (7 methods \u00d7 5 domains \u00d7 3 regimes \u00d7 2 objectives, 5,130 runs at "
        "N = 30; Fig. 6, Table S12) directly tests whether Random-4D's daytime loss stems merely from cold "
        "initialization. Seeding around Webster-1D (W_seeded) or restricting search to \u00b15/\u00b110/"
        "\u00b115 s boxes dramatically removes daytime overfitting: Easy J__eq__ drops from 36.1\u201337.9 s "
        "to **34.48 \u00b1 0.71 s** (PSO@W_seeded) and Medium J__eq__ drops from 40.0\u201341.6 s to "
        "**38.23 \u00b1 0.57 s** (DE@W_box_pm5), bringing all seven solvers\u2014including RandomSearch@W_seeded "
        "(+2.1% Easy, +2.8% Medium)\u2014into \u00b15% equivalence with Webster-1D (p__TOST__ < 0.0001). "
        "Crucially, however, **no Webster-informed metaheuristic produces a \u22655% WIN in any cell**: "
        "Webster-1D still leads Easy J__eq__ (+1.93%, p__Holm__ = 0.0080), Medium J__eq__ (+1.98%, p__Holm__ "
        "< 0.0001), and all three W__avg__ regimes (+0.72% to +0.83%), while DE@W_box_pm5 achieves only a "
        "\u22121.62% sub-threshold lead on Hard J__eq__ (53.51 \u00b1 0.56 vs. 54.33 s, MINOR_LEAD+EQUIV)."
    ), ce)

    add_juti_table(
        doc, 4,
        "Short-window (275 s) 100-seed out-of-sample Equity-Delay benchmarks (J_eq = W_avg + 0.5*W_max; (s) = SD_seed; (r,50)/(r,30) = SD_run over N = 50 / N = 30 runs; full archive in Tables S7a & S12).",
        ["Level", "Method (Random-4D unless noted)", "OOS Mean \u00b1 SD*", "OOS Med (IQR)", "W_avg (s)", "W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "RealExisting (Field)", "47.40 \u00b1 7.11 (s)", "47.40 (0.00)", "22.00", "50.81", "115.1"],
            ["Easy", "Webster (Analytical)", "34.57 \u00b1 4.52 (s)", "34.57 (0.00)", "**17.59**", "33.96", "71.1"],
            ["Easy", "**Webster-1D (Val\u2192Test)**", "**33.84 \u00b1 4.26 (s)**", "**33.72**", "17.90", "**31.89**", "71.0"],
            ["Easy", "Val\u2192Test Grid [10,23,10,12]", "33.85 \u00b1 4.25 (s)", "33.73 (4.51)", "17.86", "31.98", "71.0"],
            ["Easy", "PSO@W_seeded (E1 Best)", "34.48 \u00b1 0.71 (r,30)", "34.42", "18.19", "32.59", "72.6"],
            ["Easy", "DE / PSO / Hybrid-v9", "35.57 / 36.08 / 36.17 (r,50)", "35.30 / 34.90 / 34.77", "18.4\u201318.6", "34.4\u201335.1", "75.7\u201377.5"],
            ["Easy", "Hybrid-Tuned / CMA-ES (E5)", "36.21\u00b14.09 / 36.79\u00b13.84 (r,30)", "34.67 / 35.56", "18.7 / 19.0", "35.1 / 35.6", "78.2 / 80.1"],
            ["Easy", "ABC (Canonical, N=50 audit)", "37.92 \u00b1 3.40 (r,50)", "36.90 (4.10)", "19.48", "36.88", "81.6"],
            ["Med", "RealExisting (Field)", "48.78 \u00b1 5.59 (s)", "48.78 (0.00)", "23.79", "49.99", "115.1"],
            ["Med", "**Webster-1D (Val\u2192Test)**", "**37.48 \u00b1 5.43 (s)**", "**36.41**", "**19.41**", "36.14", "77.0"],
            ["Med", "Val\u2192Test Grid [10,28,10,13]", "37.38 \u00b1 5.18 (s)", "36.40 (5.76)", "19.61", "**35.54**", "77.0"],
            ["Med", "DE@W_box_pm5 (E1 Best)", "38.23 \u00b1 0.57 (r,30)", "38.28", "19.86", "36.74", "78.8"],
            ["Med", "DE / PSO / Hybrid-v9", "39.96 / 40.17 / 40.11 (r,50)", "38.95 / 38.59 / 38.84", "20.0\u201320.1", "39.7\u201340.4", "84.8\u201385.6"],
            ["Med", "Hybrid-Tuned / CMA-ES (E5)", "39.98\u00b13.00 / 41.61\u00b13.59 (r,30)", "39.32 / 41.05", "20.1 / 20.5", "39.7 / 42.3", "84.9 / 88.2"],
            ["Med", "ABC (Canonical, N=50 audit)", "41.19 \u00b1 2.76 (r,50)", "40.21 (5.35)", "20.75", "40.89", "86.6"],
            ["Hard", "RealExisting / Clamped Web", "67.22 / 56.72 (s)", "67.22 / 56.72", "38.8 / 26.0", "56.9 / 61.5", "115.1 / 120"],
            ["Hard", "Webster-1D (C*=97\u00a0s)", "54.33 \u00b1 9.21 (s)", "51.92", "26.68", "55.30", "97.0"],
            ["Hard", "**Webster-(C, \u03b2=0.90) (E2b)**", "**53.05 \u00b1 8.85 (s)**", "**50.61**", "26.79", "**52.53**", "97.0"],
            ["Hard", "Val\u2192Test Grid [10,41,10,19]", "52.49 \u00b1 8.46 (s)", "50.13 (8.93)", "27.50", "49.98", "96.0"],
            ["Hard", "DE@W_box_pm5 (E1 Best)", "53.51 \u00b1 0.56 (r,30)", "53.45", "26.65", "53.72", "97.9"],
            ["Hard", "ABC / PSO / Hybrid-v9", "54.04 / 54.07 / 54.14 (r,50)", "53.55 / 53.63 / 53.81", "26.8\u201327.1", "54.0\u201354.7", "100.7\u2013101.4"],
            ["Hard", "Hybrid-Tuned / CMA-ES (E5)", "53.84\u00b11.14 / 53.86\u00b10.79 (r,30)", "53.58 / 53.72", "26.8 / 26.6", "54.2 / 54.5", "100.7 / 100.1"],
        ],
        [580, 2500, 2060, 1520, 960, 960, 1020],
        ["center", "left", "center", "center", "center", "center", "center"],
    )

    add_juti_table(
        doc, 5,
        "Short-window (275 s) single-objective Mean-Delay (W_avg) benchmarks aligned to Webster 1958 (100 test seeds; full archive in Tables S7b, S8 & S12).",
        ["Level", "Method", "OOS W_avg Mean \u00b1 SD*", "OOS Med (IQR)", "OOS W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "**Webster (Analytical)** / **Web-1D**", "**17.59 \u00b1 2.10** / 17.65 \u00b1 1.61 (s)", "17.59 / 17.31", "**33.96** / 35.34", "71.1 / 78.0"],
            ["Easy", "PSO@W_box_pm10 (E1 Best)", "17.83 \u00b1 0.34 (r,30)", "17.75", "38.23", "81.9"],
            ["Easy", "CMA-ES / Hybrid-Tuned (E5)", "18.31\u00b10.54 / 18.40\u00b10.73 (r,30)", "18.21 / 18.39", "44.0 / 44.3", "91.8 / 93.3"],
            ["Easy", "PSO / Hybrid-v9 / ABC (N=50)", "18.42 / 18.37 / 18.50 (r,50)", "18.53 / 18.50 / 18.53", "43.9\u201346.8", "90.7\u201395.7"],
            ["Med", "**Webster-1D (C*=107\u00a0s)**", "**18.48 \u00b1 2.30 (s)**", "**18.26**", "52.80", "107.0"],
            ["Med", "Hybrid-v9@W_box_pm10 (E1 Best)", "18.66 \u00b1 0.17 (r,30)", "18.63", "51.63", "105.0"],
            ["Med", "CMA-ES / Hybrid-Tuned (E5)", "18.69\u00b10.24 / 18.94\u00b10.49 (r,30)", "18.64 / 18.78", "50.7 / 52.3", "102.7 / 104.2"],
            ["Med", "PSO / Hybrid-v9 / ABC (N=50)", "18.93 / 18.83 / 18.98 (r,50)", "18.70 / 18.71 / 18.81", "51.5\u201353.0", "101.7\u2013103.8"],
            ["Hard", "**Webster-1D (C*=107\u00a0s)**", "**24.02 \u00b1 3.63 (s)**", "**23.36**", "**61.15**", "107.0"],
            ["Hard", "RandomSearch@W_seeded (E1 Best)", "24.27 \u00b1 0.32 (r,30)", "24.21", "62.89", "107.1"],
            ["Hard", "CMA-ES / Hybrid-Tuned (E5)", "24.48\u00b10.44 / 24.50\u00b10.46 (r,30)", "24.37 / 24.35", "63.9 / 64.1", "106.9 / 107.3"],
            ["Hard", "ABC / PSO / Hybrid-v9 (N=50)", "24.56 / 24.65 / 24.63 (r,50)", "24.39 / 24.37 / 24.32", "63.9\u201365.3", "107.1\u2013107.3"],
        ],
        [600, 2720, 2240, 1520, 1280, 1240],
        ["center", "left", "center", "center", "center", "center"],
    )

    add_juti_figure(
        doc, 3, FIG_DIR / "fig5_convergence_all_levels.png",
        "R = 5 CRN convergence curves (600 candidates = 3,000 simulator calls/run, mean +/- 1 SD over 50 runs) "
        "across (a) Easy, (b) Medium, and (c) Hard regimes relative to analytical Webster.",
        width_in=6.15,
    )

    add_juti_figure(
        doc, 4, FIG_DIR / "fig6_boxplot_complexities.png",
        "100-seed out-of-sample distributions (N = 50 runs) across (a) Equity-Delay J_eq versus Webster and "
        "validation-selected grid, and (b) single-objective W_avg.",
        width_in=6.15,
    )

    add_juti_figure(
        doc, 5, FIG_DIR / "fig7_ablation_and_sensitivity.png",
        "Variance control, bound sensitivity, and separate 2-D regime maps vs. Clamped Webster (Delta = Webster - PSO; Delta > 0 favors PSO): "
        "(a) 3,000-sim parity comparing R = 5, R = 5 + Top-10 Re-Ranking, and R = 15 (PSO, N = 50); "
        "(b) G_min sweep; (c) 2-D J_eq map and (d) 2-D W_avg map (N = 20 runs/cell; * = C_web > 120 s clamped).",
        width_in=5.70,
    )

    add_juti_figure(
        doc, 6, FIG_DIR / "fig10_v10_e1_webster_informed_heatmap.png",
        "Experiment E1 factorial heatmap (N = 30 runs/cell, 5,130 new runs): mean % OOS J_eq change relative "
        "to Webster-1D across 7 search methods and 5 domains (Random-4D, W-seeded, and +/-5/+/-10/+/-15 s "
        "Webster-centered boxes). Seeding removes daytime overfitting yet never yields a >=5% metaheuristic win.",
        width_in=6.45,
    )

    add_h2(doc, "4.3. Complete Hybrid Equivalence, Tuning Null Result, and Sampling Control")
    add_body_p(doc, (
        "Table 6 closes every coverage gap identified in our Step 1 audit (full details in Tables S8\u2013S10). "
        "First, **Hybrid PSO\u2013ABC is practically equivalent (\u00b15% TOST) to both PSO and DE across all "
        "6/6 short-window cells**: Hybrid vs. DE yields HL shifts of \u22120.36% (Easy), \u22120.19% (Medium), "
        "and \u22120.11% (Hard) on J__eq__, and +0.23%, \u22120.33%, and \u22120.67% on W__avg__ (all "
        "p__TOST__ \u2264 0.0008). Second, **validation-only hyperparameter tuning (E5)** does not rescue "
        "hybridization: across 27 grid configurations on validation seeds 4000\u20134019, the winning "
        "Hybrid-Tuned (bee_ratio = 0.50, stag_limit = 4, abc_limit = 60, triggering ~3.0 colony restarts/run) "
        "remained strictly equivalent to canonical PSO on all 6/6 blind 275 s cells (\u22120.14% to +0.12%, "
        "p__TOST__ < 0.0001) and both direct 1,800 s Hard objectives (+0.73% J__eq__, +0.20% W__avg__, "
        "p__TOST__ \u2264 0.00002), confirming that lack of hybrid advantage is structural to the smooth 4-D "
        "landscape rather than parameter mis-tuning. Third, expanding all 1,800 s runs to **N = 30** with "
        "global 30-test Holm adjustment clarifies the compressed-budget effect: under 240\u00d72 (5.3 Hybrid "
        "generations vs. 8 PSO), Hybrid genuinely trails PSO on Hard J__eq__ (+4.32%, p__Holm30__ = 0.0131) "
        "and Hard W__avg__ (**+6.95%, p__Holm30__ = 0.0011, WIN_PSO**), whereas restoring 600 evals (600\u00d72) "
        "restores strict equivalence (+0.04% J__eq__, +0.07% W__avg__, p__TOST__ < 0.0001). Equal-compute "
        "variance ablations (Fig. 5a, Table S3) further confirm that sampling control (R = 5 CRN + Top-10 "
        "validation re-ranking, reducing median PSO to 33.98 / 37.51 s), not hybridization, governs "
        "metaheuristic generalization."
    ), ce)

    add_juti_table(
        doc, 6,
        "Paired Holm-Wilcoxon and +/-5% TOST equivalence tests across core 275 s (N = 50), E5 Hybrid-Tuned (N = 30), and expanded 1,800 s (N = 30, global 30-test Holm; dagger = one-sample vs. fixed deterministic plan; bold p_TOST <= 0.05 = equivalent).",
        ["Horizon & Regime: Pair", "W / T / L", "HL Shift (% Ref)", "p_Holm", "p_TOST (\u00b15%)", "Preregistered Verdict"],
        [
            ["275 s Easy J_eq: Hybrid vs. PSO / DE", "17/5/28 | 32/0/18", "+0.07% / \u22120.36%", "0.594 / 0.323", "**<0.0001 / 0.0008**", "EQUIVALENT (both)"],
            ["275 s Med J_eq: Hybrid vs. PSO / DE", "21/1/28 | 28/0/22", "+0.11% / \u22120.19%", "0.636 / 0.455", "**<0.0001 / <0.0001**", "EQUIVALENT (both)"],
            ["275 s Hard J_eq: Hybrid vs. PSO / DE", "22/6/22 | 27/0/23", "+0.04% / \u22120.11%", "1.000 / 0.572", "**<0.0001 / <0.0001**", "EQUIVALENT (both)"],
            ["275 s Easy/Med/Hard J_eq: Hyb-Tuned vs. PSO", "16/1/13 to 15/1/14", "\u22120.14% to +0.08%", "\u22650.946", "**<0.0001 (3/3)**", "**EQUIVALENT (E5 null)**"],
            ["275 s Easy/Med/Hard W_avg: Hyb-Tuned vs. PSO", "15/0/15 to 17/0/13", "\u22120.10% to +0.12%", "\u22650.946", "**<0.0001 (3/3)**", "**EQUIVALENT (E5 null)**"],
            ["275 s Easy/Med J_eq: ABC vs. Webster-1D\u2020", "3/0/47 | 2/0/48", "+10.47% / +10.11%", "**<0.0001**", "0.9999", "**Webster-1D WIN**"],
            ["275 s Hard J_eq: DE@Box \u00b15s vs. Web-1D\u2020", "28 / 0 / 2", "\u22121.62%", "**<0.0001**", "**<0.0001**", "DE lead (Eq)"],
            ["275 s Hard W_avg: Hybrid vs. Webster-1D\u2020", "0 / 0 / 50", "+1.51%", "**<0.0001**", "**<0.0001**", "Web-1D lead (Eq)"],
            ["1,800 s Hard J_eq (240\u00d72, N=30): Hyb vs. PSO", "8 / 0 / 22", "+4.32%", "**0.0131***", "0.4197", "PSO lead"],
            ["**1,800 s Hard W_avg (240\u00d72, N=30): Hyb vs. PSO**", "**3 / 0 / 27**", "**+6.95%**", "**0.0011***", "0.9210", "**PSO WIN (Starved)**"],
            ["**1,800 s Hard J_eq (600\u00d72, N=30): Hyb vs. PSO**", "14 / 2 / 14", "+0.04%", "1.000*", "**<0.0001**", "**EQUIVALENT Restored**"],
            ["**1,800 s Hard W_avg (600\u00d72, N=30): Hyb vs. PSO**", "13 / 1 / 16", "+0.07%", "1.000*", "**<0.0001**", "**EQUIVALENT Restored**"],
            ["1,800 s Hard J_eq/W_avg (600\u00d72): Hyb-Tuned vs. PSO", "10/1/19 | 13/1/16", "+0.73% / +0.20%", "0.233 / 1.000", "**<0.0001 (both)**", "**EQUIVALENT (E6)**"],
        ],
        [3340, 1280, 1340, 1020, 1060, 1560],
        ["left", "center", "center", "center", "center", "left"],
    )

    add_h2(doc, "4.4. Multi-Objective Frontier (E2), Robustness (E3), Extended Spaces (E4), and 1,800 s Verification (E6)")
    add_body_p(doc, (
        "Experiment **E2** overturns the intuitive assumption that free 4-D metaheuristics are required for "
        "worst-arm equity relief under heavy load (Table 7, Fig. 7a, Table S11). Generalizing Webster-1D "
        "with a single power-law exponent via (13) (**Webster-(C, \u03b2)**) immediately breaks Webster-1D's "
        "55.30 s worst-arm floor on Hard: at \u03b1__eq__ = 0.50, \u03b2^^*^^ = 0.90 lowers J__eq__ to "
        "**53.05 s** (W__max__ = 52.53 s); at \u03b1__eq__ = 1.00 and 2.00, \u03b2^^*^^ = 0.80 (C^^*^^ = 92 s, "
        "x = [10.1, 38.0, 10.0, 17.9] s) slashes worst-arm wait to **48.53 s** (J = 77.90 / 126.43 s), "
        "outperforming every 4-D scalarized metaheuristic (PSO-RR 50.68 / 49.80 s; ABC, Hybrid, Hybrid-Tuned, "
        "CMA-ES 79.5\u201380.2 s at \u03b1 = 1.0). Evaluated as a full W__avg__\u2013W__max__ frontier against "
        "reference point (40.0, 75.0) s, **Webster-(C, \u03b2) achieves the highest overall Hypervolume "
        "(396.58, IGD = 0.810 s)** vs. Webster-1D (313.93, IGD = 3.524 s) and beats all 5-weight scalarized "
        "sweeps (353.4\u2013358.3 at 15,000 sims, p__Holm__ < 0.0001). Conversely, **single-pass MOPSO_3k** "
        "(only **3,000 sims/run**) attains **HV = 385.88 \u00b1 24.28** (IGD = 1.179 s)\u2014statistically "
        "equivalent to Webster-(C, \u03b2) (\u22121.69%, p__TOST__ \u2264 0.05) at **1/15th the simulator cost** "
        "(3,000 vs. 45,750 sims), outperforming NSGA-II_3k (296.66 \u00b1 121.96, WIN_MOPSO_3k) and 5-weight "
        "scalarized sweeps at 1/5th the cost, and matching NSGA-II_15k (381.43 \u00b1 27.45 at 15,000 sims). "
        "MOPSO is thus the clearest genuine bio-inspired efficiency win in the entire study."
    ), ce)

    add_body_p(doc, (
        "Experiments **E3** and **E4** pinpoint where low-dimensional analytical timing dominates versus "
        "where it genuinely fails (Table 7, Tables S13\u2013S14). In **E3a (Morning\u2192Midday transfer)**, "
        "Webster-1D (35.15 s, +3.87% degradation vs. Midday optimum) wins outright against all six "
        "metaheuristics (38.12\u201340.02 s, **+5.39% to +13.35% worse, WIN_Webster-1D**); on reverse "
        "Midday\u2192Morning transfer, Nelder\u2013Mead (40.41 s) and Webster-1D (41.34 s) are equivalent "
        "(\u22122.62%). In **E3b (synthetic \u00b115% per-arm perturbations)**, Robust Webster-1D matches all "
        "six robust metaheuristics on Mean (53.15 vs. 53.31\u201353.76 s, EQUIV) and **leads all six on tail "
        "risk CVaR__85__** (62.81 vs. 65.46\u201366.32 s, +3.12% to +5.46% worse; widening to **186.04 vs. "
        "208.88 s, +12.31% WIN** at 1,800 s). In **E4a (synthetic 12-D K = 3 carryover)**, scaling dimension "
        "3\u00d7 does **not** favor cold-start swarms: **Carryover Webster-3D** (42.39 s, C^^*^^ = [64, 94, 88]) "
        "and warm-started 12-D Nelder\u2013Mead (41.96 \u00b1 0.38 s) decisively crush every cold 12-D "
        "metaheuristic (48.75\u201354.21 s at 600 evals; still 47.89\u201349.91 s at doubled 1,200 evals, "
        "+11.8% to +27.4% worse, WIN_Carryover_Web3D). By contrast, in **E4b (synthetic high G__min__ = "
        "[15, 20, 15, 18] s + hard FOV queue caps Q__E__ \u2264 22, Q__W__ \u2264 19)**, proportional "
        "**Constrained Webster-1D genuinely fails** (Q__E__ = 25.54 > 22.0, 0% feasible, J__pen__ = 688.87 s) "
        "because flow-ratio splitting refuses to pin WEST at 18.0 s. Constrained 4-D Grid locates the exact "
        "100%-feasible corner [15, 50, 15, 18] (Q__E__ = 21.90, Q__W__ = 17.16, J = 67.01 s at 20,700 sims), "
        "and all seven constrained 4-D solvers beat Constrained Webster-1D by **\u221267.1% to \u221279.6%** "
        "on penalized cost (though R = 5 stochastic sampling yields only 13.3%\u201320.0% strict 100-seed "
        "OOS feasibility near the boundary, highest for CMA-ES at 20.0%)."
    ), ce)

    add_body_p(doc, (
        "Finally, **E6 steady-state verification at T = 1,800 s (+300 s warm-up, 50 unseen seeds 6000\u20136049, "
        "N = 30; Table 7, Fig. 7b)** exposes **five critical cross-horizon rank reversals**: short-window Hard "
        "wins from E1 (DE@W_box_pm5 75.92 vs. Webster-1D 73.84 s), E2 \u03b1 = 1.0 (**Webster-(C, \u03b2) "
        "explodes 77.90 \u2192 167.47 s** and Hybrid 79.53 \u2192 156.44 s vs. Webster-1D **107.72 s**), "
        "E2 \u03b1 = 2.0 (267.55\u2013299.16 vs. 208.80 s), E4a (PerPeriod_Web1D 44.40 s reverses ahead of "
        "Carryover_Web3D 50.34 s), and E4b (0% FOV feasibility for all plans; Constrained Webster-1D 92.90 s "
        "beats Constrained Grid 137.57 s and PSO 140.92 s) all reverse because short-cycle or minor-arm-boosted "
        "splits silently cross dominant-arm oversaturation (\u03c1__d__ > 1) over 30 minutes. Under direct "
        "1,800 s Hard 600\u00d72 optimization (N = 30), matched-budget **Webster-1D (1,220 sims, C^^*^^ = 114 s; "
        "identical to 610-sim C^^*^^ = 114 s)** remains #1 (**59.63 \u00b1 7.11 s J__eq__, 28.12 \u00b1 3.74 s "
        "W__avg__**, cutting RealExisting 220.49 s by **\u221273.0%**), practically equivalent within \u00b15% "
        "to CMA-ES (60.84 / 29.06 s), Nelder\u2013Mead (61.18 / 29.05 s; early-stopping at 229\u2013245 evals "
        "via xatol = 0.1 s, fatol = 0.05 s explains identical 240/600 rows), PSO (61.34 / 31.12 s), Hybrid-v9 "
        "(61.35 / 29.25 s), and Hybrid-Tuned (62.48 / 29.25 s). Forensic inspection (Supplementary Fig. S4) "
        "confirms that PSO's elevated Hard W__avg__ mean (31.12 \u00b1 11.23 s vs. Hybrid 29.25 \u00b1 2.53 s) "
        "stems solely from Seed 3 converging to an oversaturated 85.6 s trap (89.90 s), while medians match "
        "identically (28.57 vs. 28.67 s, HL = +0.07%). Table 8 synthesizes every v10 regime in a unified WIN-MAP."
    ), ce)

    add_juti_table(
        doc, 7,
        "Extended v10 regime summary (E2 Multi-Objective, E3 Transfer/Perturbation, E4 Synthetic 12-D/Constrained, and E6 N = 30 Steady-State 1,800 s; full data in Tables S9 & S11-S14; footnote explains NM early stop & Web-1D C*=114 s).",
        ["Suite / Regime", "Analytical Baseline", "Best Search / MOO Solver", "Metric (OOS)", "HL Shift / Verdict", "1,800 s Reversal?"],
        [
            ["E2c Hard MOO (HV \u2191)", "**Web-(C,\u03b2)** HV **396.6** (45.8k)", "**MOPSO 3k** HV **385.9\u00b124.3** (3k)", "IGD 0.81 vs 1.18 s", "EQUIV (\u22121.7%; **15\u00d7 cheaper**)", "N/A (front)"],
            ["E2c Hard MOO (3k / 15k)", "Web-1D HV 313.9 (3.1k)", "NSGA-II 3k/15k: 296.7 / 381.4", "Scalar5: 353\u2013358 (15k)", "**MOPSO 3k WIN** vs NSGA 3k", "N/A (front)"],
            ["E2b Hard Equity (\u03b1=1.0)", "**Web-(C,\u03b2=0.8)** **77.90** (Wm 48.5)", "Hybrid-v9 79.53 / PSO-RR 78.66", "Web-1D: 81.98 (Wm 55.3)", "Web-\u03b2 lead (Eq)", "**YES** (Web1D 107.7 vs 167.5)"],
            ["E3a Morning\u2192Midday", "**Webster-1D** **35.15** (+3.9%)", "NM 36.52 / HybT 38.12 / PSO 39.40", "P90: 41.7\u201346.4 s", "**Web-1D WIN** (+5.4\u201313.4%)", "NO (Web1D 33.8 vs 35.6\u201337.7)"],
            ["E3b \u00b115% Perturb [SYN]", "**Rob-Web1D Mean** **53.15** (3.1k)", "Rob ABC 53.31 / Rob CMA 53.36", "50 unseen scenarios", "EQUIV (\u22120.29% to +0.59%)", "NO (105.7 vs 109.0)"],
            ["**E3b \u00b115% CVaR85 [SYN]**", "**Rob-Web1D CVaR** **62.81** (3.1k)", "Rob CMA 65.46 / Rob Hyb 66.32", "Tail risk (top 15%)", "**Rob-Web1D WIN** (+3.1\u20135.5%)", "NO (**186.0 vs 208.9, WIN**)"],
            ["**E4a 12-D Carry [SYN]**", "**Carry-Web3D** **42.39** (6.1k)", "**NM-Warm** **41.96\u00b10.38**; Cold 47.9\u201354.2", "Cold @ 1200e: 47.9\u201349.9", "**Web-3D WIN** vs all cold", "**YES** (PerPer 44.4 vs 50.3)"],
            ["**E4b FOV Caps [SYN]**", "Constr-Web1D **0% feas** (J_p 688.9)", "**Constr-Grid 100%** (67.0); PSO/CMA", "Solvers 13\u201320% feas", "**4-D WIN** (\u221267% to \u221290%)", "**YES** (0% feas; CW1D 92.9)"],
            ["E6 1,800 s RealExisting", "Field 48.15 / 52.48 / **220.49**", "**Webster-1D** **33.28 / 38.38 / 59.63**", "50 unseen long seeds", "**\u221230.9 / \u221226.9 / \u221273.0%**", "Verified steady state"],
            ["E6 Direct 1,800 s J_eq*", "**Web-1D** **59.63\u00b17.1 (s)** (1,220)", "CMA **60.84** / NM 61.18 / PSO 61.34", "Hyb 61.35 / HybT 62.48", "EQUIV (all within \u00b15%)", "N=30 direct steady state"],
            ["E6 Direct 1,800 s W_avg*", "**Web-1D** **28.12\u00b13.7 (s)** (1,220)", "NM **29.05** / CMA 29.06 / HybT 29.25", "PSO 31.12 (Seed 3: 89.9)", "Web-1D lead (Eq)", "N=30 direct steady state"],
        ],
        [1520, 1780, 1880, 1460, 1540, 1420],
        ["left", "left", "left", "center", "center", "center"],
    )

    add_juti_figure(
        doc, 7, FIG_DIR / "fig11_v10_pareto_and_1800s.png",
        "Key v10 discoveries: (a) Hard (C <= 120 s) out-of-sample W_avg vs. W_max Pareto frontier showing "
        "Webster-(C, beta) achieving the highest Hypervolume (396.6) while single-pass MOPSO_3k (385.9) reaches "
        "equivalent quality at 1/15th the simulator cost; (b) steady-state T = 1,800 s direct 600x2 results "
        "(N = 30; hatched = SD_seed, solid = SD_run) alongside the severe alpha = 1.0 cross-horizon reversal.",
        width_in=6.45,
    )

    add_juti_table(
        doc, 8,
        "Unified v10 WIN-MAP across all evaluated scenarios (equal prominence for analytical Webster wins and metaheuristic wins; negative cost margin or positive HV margin favors Winner; Practical WIN requires >=5% shift, CI excluding 0, Holm p < 0.05).",
        ["Scenario", "Objective", "Winner", "Runner-Up / Comparator", "Margin (HL %)", "95% HL CI", "Equiv (\u00b15%)?", "Cost Ratio"],
        [
            ["275 s Easy / Med (Rand-4D)", "J_eq", "**Webster-1D**", "DE / Hybrid-Tuned", "\u22124.24% / \u22124.58%", "[\u22121.88,\u22120.97] / [\u22123.67,\u22120.96]", "NO", "2.02\u00d7"],
            ["275 s Easy / Med (E1 W-Inf)", "J_eq", "**Webster-1D**", "PSO@W-sd / DE@\u00b15s", "\u22121.93% / \u22121.98%", "[\u22120.86,\u22120.26] / [\u22120.99,\u22120.54]", "YES", "0.67\u00d7"],
            ["275 s Hard (E1 W-Informed)", "J_eq", "**DE@Box \u00b15s**", "Webster-1D", "\u22121.62%", "[\u22121.04, \u22120.68]", "YES", "1.98\u00d7"],
            ["275 s All Regimes (6/6 cells)", "W_avg", "**Webster-1D**", "Best Search Solver", "\u22120.72% to \u22123.38%", "Excludes 0 (5/6)", "YES", "0.50\u20132.02\u00d7"],
            ["E2 Hard Equity (\u03b1=1.0 / 2.0)", "J(\u03b1)", "**Webster-(C, \u03b2=0.80)**", "Hybrid-v9 / ABC", "\u22121.71% / \u22121.69%", "[\u22122.27,\u22120.61] / [\u22123.68,\u22120.71]", "YES", "15.25\u00d7"],
            ["E2c Hard Multi-Obj (Abs HV)", "HV (\u2191)", "**Webster-(C, \u03b2)**", "MOPSO 3k", "+1.69%", "[\u22120.19, +14.69]", "YES", "15.25\u00d7"],
            ["**E2c Hard Multi-Obj (3k sims)**", "HV (\u2191)", "**MOPSO 3k**", "NSGA-II 3k / Scalar5", "**+16.0% / +8.0%**", "Excludes 0", "**NO (WIN)**", "**1.0\u00d7 / 0.2\u00d7**"],
            ["**E3a Morning\u2192Midday Xfer**", "Transfer J_eq", "**Webster-1D**", "All 6 Metaheuristics", "**\u22125.4% to \u221213.4%**", "Excludes 0 (6/6)", "**NO (WIN)**", "2.02\u00d7"],
            ["E3b \u00b115% Perturb [SYNTH]", "Mean / **CVaR85**", "**Rob. Webster-1D**", "Rob. ABC / CMA", "+0.29% / **\u22123.12%**", "[\u22120.24,+0.30] / [\u22123.92,\u22120.81]", "YES / **NO**", "1.02\u00d7"],
            ["**E4a 12-D Carryover [SYNTH]**", "Carry J_eq", "**NM-Warm / Web-3D**", "Best Cold 12-D (DE1200)", "**\u221211.8% to \u221227.4%**", "Excludes 0 (all cold)", "**NO (WIN)**", "0.5\u20131.0\u00d7"],
            ["**E4b Hard FOV Caps [SYNTH]**", "Pen. J_eq", "**Constr-Grid / PSO**", "Constr. Web-1D", "**\u221290.3% / \u221277.7%**", "[\u2212575.6, \u2212396.4]", "**NO (WIN)**", "11.2\u00d7 / 1.6\u00d7"],
            ["E6 1,800 s Direct (600\u00d72, N=30)", "J_eq / W_avg", "**Webster-1D (1,220)**", "CMA-ES / NM-Warm", "\u22120.11% / \u22121.39%", "[\u22120.81,+0.57] / [\u22120.55,\u22120.24]", "YES", "1.02\u00d7"],
        ],
        [1820, 880, 1460, 1440, 1140, 1340, 740, 780],
        ["left", "center", "center", "center", "center", "center", "center", "center"],
    )

    add_body_p(doc, (
        "Four methodological limitations remain transparent. First, UAV capture spans 11 min 33 s at one "
        "intersection with Morning and Midday separated by one hour on the same day, while Hard (1.35\u00d7), "
        "E3b perturbations, and E4a/E4b extended spaces are explicitly synthetic benchmarks without evening "
        "footage or municipal controller logs. Second, simulator calibration retains +52.8% Midday EAST queue "
        "over-prediction, 15.6% Midday WEST saturation error, sparse WEST decile noise (\u00b141.5%), and "
        "ByteTrack canopy attrition; all timing gains are therefore strictly simulator-internal. Third, CV "
        "auditing reflects a single annotator without inter-rater scoring, vertical frame edges truncate "
        "NORTH/SOUTH upstream queues, and R = 5 stochastic optimization exhibits boundary fragility under hard "
        "queue caps (E4b). Fourth, cross-simulator validation inside a microscopic car-following engine such "
        "as SUMO [[cite:13]] (preregistered E7) was skipped because SUMO is absent on the host machine and "
        "remains priority future work."
    ), ce)

    # ==========================================================================
    # 5. CONCLUSION
    # ==========================================================================
    add_h1(doc, "5. Conclusion")
    add_body_p(doc, (
        "This study conducted a preregistered, UAV-calibrated comparative evaluation of analytical Webster "
        "extensions (Webster-1D, power-law Webster-(C, \u03b2), Robust Webster-1D, Carryover Webster-3D, "
        "Constrained Webster-1D), direct-search Nelder\u2013Mead, canonical CMA-ES, PSO, ABC, DE, GA, "
        "multi-objective NSGA-II and MOPSO, and both default and validation-tuned Hybrid PSO\u2013ABC on a "
        "motorcycle-dense Indonesian intersection. Three-tier visual auditing confirmed 0.981 unseen "
        "four-wheeler F1 and 95.0% [86.3%, 98.3%] moving crossing recall, while cross-session calibration "
        "yielded 1.8% EAST and 15.6% WEST saturation error alongside 34.4% delayed-queue error."
    ), ce)
    add_body_p(doc, (
        "Across 100 unseen 275 s test seeds and 50 unseen 1,800 s steady-state seeds (N = 30\u201350 runs, "
        "Holm-adjusted \u00b15% TOST), our evidence establishes four findings that mirror our Introduction "
        "and Abstract: (1) **Hybrid PSO\u2013ABC offers no net gain over PSO, DE, or CMA-ES even after "
        "validation-only tuning** (E5: \u22120.14% to +0.12% across 6/6 cells, p__TOST__ < 0.0001; E6 600\u00d72 "
        "1,800 s: +0.04%\u20130.73%, p__TOST__ \u2264 0.00002), and actually suffers evaluation dilution under "
        "compressed 240-eval 1,800 s budgets (+6.95% Hard W__avg__, global Holm p = 0.0011); (2) **Webster-1D "
        "and its low-dimensional extensions dominate single-objective delay, transfer, tail-risk robustness, "
        "12-D carryover, and steady-state control**\u2014Webster seeding (E1) removes daytime overfitting yet "
        "never yields a \u22655% metaheuristic win, Webster-1D wins Morning\u2192Midday transfer (+5.4% to "
        "+13.4%), Robust Webster-1D leads \u00b115% CVaR__85__ (62.81 vs. 65.46\u201366.32 s; 186.0 vs. "
        "208.9 s at 1,800 s), Carryover Webster-3D + warm Nelder\u2013Mead beats all cold 12-D metaheuristics "
        "by 11.8%\u201327.4%, and direct 1,800 s Webster-1D cuts field delay by 26.9%\u201373.0%; (3) "
        "**2-parameter Webster-(C, \u03b2) eliminates the 4-D equity gap (W__max__ = 48.53 s, HV = 396.58), "
        "while single-pass MOPSO (3,000 sims, HV = 385.88) wins on multi-objective computational efficiency** "
        "(15\u00d7 cheaper than Webster-(C, \u03b2) and 5\u00d7 cheaper than scalarized sweeps); and (4) "
        "**proportional Webster breaks down specifically under non-proportional arm-specific physical queue "
        "caps (E4b)**, where 4-D solvers cut penalized cost 67%\u201380% on 275 s windows\u2014yet all "
        "short-window Hard equity and queue-cap wins reverse at T = 1,800 s whenever dominant-arm capacity is "
        "breached. Future work will capture multi-day evening UAV footage and cross-validate top plans in SUMO."
    ), ce)

    # ==========================================================================
    # MANDATORY JUTI BACK-MATTER
    # ==========================================================================
    add_h1(doc, "CRediT authorship contribution statement")
    add_body_p(doc, (
        "**Farell Alvaro Theriono:** Conceptualization, Methodology, Software, Data Curation, Validation, "
        "Formal Analysis, Investigation, Visualization, Writing \u2013 Original Draft, Writing \u2013 "
        "Review & Editing. **Mickhael Niklas:** Investigation, Data Curation, Software, Validation, "
        "Writing \u2013 Review & Editing. **Handri Santoso:** Supervision, Conceptualization, Methodology, "
        "Validation, Writing \u2013 Review & Editing."
    ), ce, indent=False, after="25")

    add_h1(doc, "Declaration of competing interest")
    add_body_p(doc, (
        "The authors declare that they have no known competing financial interests or personal "
        "relationships that could have appeared to influence the work reported in this paper."
    ), ce, indent=False, after="25")

    add_h1(doc, "Acknowledgement")
    add_body_p(doc, (
        "The authors thank the Department of Informatics Program, Universitas Pradita, for academic "
        "guidance and computational support throughout the aerial extraction, calibration, and comparative "
        "optimization experiments."
    ), ce, indent=False, after="25")

    add_h1(doc, "Data availability and ethics statement")
    add_body_p(doc, (
        "Complete Python code (v9 core and experiments_v10/), anonymized trajectory CSVs, 30-second demand "
        "bins, three-tier CV audits, PREREGISTRATION_v10.md, V10_AUDIT_STEP1.md, REPORT_v10.md, SHA256 "
        "manifest_v10.json, all raw per-run CSVs (results/ and results_v10/), and the companion Supplementary "
        "Material (Tables S1\u2013S14, Algorithm S1, Figs. S1\u2013S4) are publicly available at "
        "https://github.com/FarellAlva/final-traffic-light-problem-comparative. Aerial video was recorded over "
        "a public intersection under daytime visual-line-of-sight compliance; to protect privacy and respect "
        "storage limits (~2 GB), the raw 4K MP4 is archived locally by the corresponding author."
    ), ce, indent=False, after="25")

    add_h1(doc, "Declaration of generative AI and AI-assisted technologies in the writing process")
    add_body_p(doc, (
        "During manuscript preparation, the authors used generative AI-assisted tools solely to refine English "
        "academic phrasing, structure tables, and assist with figure formatting. All aerial recordings, visual "
        "annotations, MKJI calibrations, optimizer implementations, statistical tests, and scientific conclusions "
        "were independently executed and verified by the authors, who take full responsibility for the content."
    ), ce, indent=False, after="25")

    add_h1(doc, "ORCID")
    for line in [
        "Farell Alvaro Theriono: https://orcid.org/0009-0007-2882-3905",
        "Mickhael Niklas: https://orcid.org/0009-0003-5389-5186",
        "Handri Santoso: https://orcid.org/0000-0002-3265-8179",
    ]:
        p_o = w_el("p")
        pPr_o = w_el("pPr")
        pPr_o.append(w_el("spacing", after="0"))
        p_o.append(pPr_o)
        p_o.append(make_text_run(line))
        append_to_body(doc, p_o)

    add_h1(doc, "References")
    ce.append_bibliography_block(doc)


def postprocess_docx_zip_v10(docx_path: Path, end_page: int = 16):
    tmp_path = docx_path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            name = item.filename
            if name in (
                "word/media/image2.png",
                "word/media/image3.png",
                "word/media/image4.png",
                "word/media/image5.png",
            ):
                continue
            data = zin.read(name)

            if name == "word/header1.xml":
                hdr_xml = (
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    '<w:p><w:pPr><w:pStyle w:val="Header"/></w:pPr>'
                    '<w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
                    '<w:t xml:space="preserve">F. A. Theriono et al. \u2013 </w:t></w:r>'
                    '<w:r><w:rPr><w:i/><w:sz w:val="18"/></w:rPr>'
                    f'<w:t>{PAPER_TITLE}</w:t></w:r></w:p></w:hdr>'
                )
                data = hdr_xml.encode("utf-8")
            elif name in ("word/header2.xml", "word/header3.xml"):
                s = data.decode("utf-8")
                s = s.replace("February 2025: 1 \u2013 13", f"2026: 1 \u2013 {end_page}")
                data = s.encode("utf-8")
            elif name == "word/footer3.xml":
                s = data.decode("utf-8")
                s = s.replace("\u00a9 2025 The Authors.", "\u00a9 2026 The Authors.")
                data = s.encode("utf-8")
            elif name == "word/_rels/document.xml.rels":
                root = etree.fromstring(data)
                for rel in list(root):
                    rid = rel.get("Id")
                    if rid == "rId8":
                        rel.set("Target", "https://orcid.org/0009-0007-2882-3905")
                    elif rid == "rId10":
                        rel.set("Target", "https://orcid.org/0009-0003-5389-5186")
                    elif rid == "rId11":
                        rel.set("Target", "https://orcid.org/0000-0002-3265-8179")
                    elif rid in ("rId12", "rId13", "rId14", "rId15"):
                        root.remove(rel)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif name == "docProps/core.xml":
                root = etree.fromstring(data)
                dc_ns = "http://purl.org/dc/elements/1.1/"
                cp_ns = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
                for tag_ns, tag, val in [
                    (dc_ns, "title", PAPER_TITLE),
                    (dc_ns, "creator", "Farell Alvaro Theriono"),
                    (dc_ns, "subject", "Bio-Inspired Traffic Signal Control Optimization"),
                    (cp_ns, "keywords", ", ".join(KEYWORDS)),
                    (cp_ns, "lastModifiedBy", "Farell Alvaro Theriono"),
                ]:
                    el = root.find(f"{{{tag_ns}}}{tag}")
                    if el is None:
                        el = etree.SubElement(root, f"{{{tag_ns}}}{tag}")
                    el.text = val
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

            zout.writestr(item, data)
    shutil.move(str(tmp_path), str(docx_path))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=str, default=str(OUT_DOCX))
    parser.add_argument("--end-page", type=int, default=16)
    args = parser.parse_args()

    out_docx = Path(args.out)
    refs_list = json.loads(REFS_JSON.read_text(encoding="utf-8"))
    ce = MendeleyCitationEngine(refs_list)

    shutil.copy2(SAMPLE_DOCX, out_docx)
    doc = Document(str(out_docx))

    update_front_matter_v10(doc)
    populate_manuscript_v10(doc, ce)
    doc.save(str(out_docx))
    postprocess_docx_zip_v10(out_docx, end_page=args.end_page)

    expected = list(range(1, 45))
    print(f"[INFO] Output v10 DOCX saved to: {out_docx}")
    print(f"[INFO] Total inline Mendeley CSL_CITATION fields inserted: {ce.citation_field_count}")
    print(f"[INFO] Unique references cited: {len(ce.cited_set)}/44")
    print(f"[INFO] First-appearance order: {ce.first_seen_order}")
    missing = sorted(set(expected) - ce.cited_set)
    if missing:
        raise RuntimeError(f"UNCITED REFERENCES DETECTED: {missing}")
    if ce.first_seen_order != expected:
        raise RuntimeError(
            f"OUT-OF-ORDER CITATION DETECTED!\n  Expected: {expected}\n  Actual:   {ce.first_seen_order}"
        )
    print("[SUCCESS] ALL 44/44 verified references cited in strict ascending order [1]..[44]!")


if __name__ == "__main__":
    main()
