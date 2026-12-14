import fitz, pathlib

REF = pathlib.Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\referensi")
for idx, fname in [
    (14, "14_celtek2020.pdf"),
    (15, "15_Fu_2021_How_to_Improve_Urban_Intelligent_Traffic_Swarm.pdf"),
    (16, "16_Comert_2021_Grey_models_for_short_term_queue_length.pdf"),
    (26, "26_Harth_2022_Automated_Calibration_of_Traffic_Demand_and_Traffic.pdf"),
    (27, "27_Jithender_2022_Estimation_of_Queue_Length_at_Signalized_Intersection.pdf"),
]:
    d = fitz.open(str(REF / fname))
    print("=" * 85)
    print(f"[{idx}] {fname} ({len(d)} pp)")
    print("--- PAGE 1 ---")
    print(d[0].get_text("text")[:1500])
    print("--- LAST 2 PAGES ---")
    for pi in range(max(0, len(d)-2), len(d)):
        txt = d[pi].get_text("text")
        if pi == len(d)-1 or "conclusion" in txt.lower() or "rmse" in txt.lower() or "mape" in txt.lower() or "results" in txt.lower():
            print(f"[p.{pi+1}]:", txt[:2200])
    d.close()
