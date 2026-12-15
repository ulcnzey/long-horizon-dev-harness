import os
import json
import time
import shutil
import pandas as pd
from src.agents import planner_node, coder_node
from src.graph import build_harness_graph

def prepare_benchmark_datasets():
    os.makedirs("benchmark", exist_ok=True)
    
    # Görev 1 Verisi: Eksik değerli satış verisi
    df1 = pd.DataFrame({
        "Kategori": ["Elektronik", "Giyim", "Elektronik", "Ev", "Giyim"],
        "Satis_Adedi": [10, None, 20, 5, 15],
        "Birim_Fiyat": [1000.0, 200.0, 1200.0, None, 300.0]
    })
    df1.to_csv("benchmark/task1_sales.csv", index=False)

    # Görev 2 Verisi: Öğrenci notları (filtreleme ve ortalama)
    df2 = pd.DataFrame({
        "Ogrenci": ["Ali", "Ayse", "Mehmet", "Fatma", "Can"],
        "Vize": [45, 80, 90, 30, 70],
        "Final": [55, 85, 95, 40, 75]
    })
    df2.to_csv("benchmark/task2_grades.csv", index=False)

def run_baseline_single_pass(task: str, expected_file: str) -> dict:
    """Doğrulama ve yeniden planlama OLMAKSIZIN tek geçişli standart ajan çalıştırır."""
    start = time.time()
    shutil.rmtree("workspace", ignore_errors=True)
    os.makedirs("workspace", exist_ok=True)

    state = {
        "task": task,
        "plan": [],
        "current_step_index": 0,
        "file_context_summary": "",
        "completed_steps_summary": [],
        "generated_code": "",
        "execution_output": "",
        "is_step_verified": False,
        "verification_feedback": "",
        "error_history": [],
        "retry_count": 0,
        "max_retries": 0,
        "total_steps_taken": 0,
        "replan_count": 0,
        "final_report": None
    }

    state.update(planner_node(state))
    all_success = True
    for i in range(len(state["plan"])):
        state["current_step_index"] = i
        res = coder_node(state)
        state.update(res)
        if "HATA" in res["execution_output"] or "Traceback" in res["execution_output"]:
            all_success = False

    file_created = os.path.exists(os.path.join("workspace", expected_file))
    duration = round(time.time() - start, 2)
    return {
        "success": all_success and file_created,
        "steps": state["total_steps_taken"],
        "replans": 0,
        "duration_sec": duration
    }

def run_full_harness(task: str, expected_file: str) -> dict:
    """Doğrulama ve yeniden planlama AÇIK tam Harness mimarisini çalıştırır."""
    start = time.time()
    shutil.rmtree("workspace", ignore_errors=True)
    os.makedirs("workspace", exist_ok=True)

    initial_state = {
        "task": task,
        "plan": [],
        "current_step_index": 0,
        "file_context_summary": "",
        "completed_steps_summary": [],
        "generated_code": "",
        "execution_output": "",
        "is_step_verified": False,
        "verification_feedback": "",
        "error_history": [],
        "retry_count": 0,
        "max_retries": 2,
        "total_steps_taken": 0,
        "replan_count": 0,
        "final_report": None
    }

    app = build_harness_graph()
    final_state = app.invoke(initial_state)

    file_created = os.path.exists(os.path.join("workspace", expected_file))
    duration = round(time.time() - start, 2)
    return {
        "success": file_created and final_state.get("is_step_verified", False),
        "steps": final_state.get("total_steps_taken", 0),
        "replans": final_state.get("replan_count", 0),
        "duration_sec": duration
    }

def main():
    prepare_benchmark_datasets()
    tasks = [
        {
            "name": "Görev 1: Eksik Veri Doldurma ve Ciro Raporu",
            "prompt": "'benchmark/task1_sales.csv' dosyasını oku, eksik sayısal değerleri sütun ortalamalarıyla doldur, kategori bazlı ciroyu hesapla ve 'task1_report.txt' olarak kaydet.",
            "expected": "task1_report.txt"
        },
        {
            "name": "Görev 2: Çok Adımlı Not Analizi ve Filtreleme",
            "prompt": "'benchmark/task2_grades.csv' dosyasını oku, Ortalama = Vize*0.4 + Final*0.6 sütunu ekle, ortalaması 60 ve üzeri olan öğrencileri 'gecenler.csv' olarak kaydet.",
            "expected": "gecenler.csv"
        }
    ]

    results = []
    for t in tasks:
        print(f"\n>>> TEST BAŞLIYOR: {t['name']} <<<")
        base_res = run_baseline_single_pass(t["prompt"], t["expected"])
        harness_res = run_full_harness(t["prompt"], t["expected"])
        results.append({
            "task": t["name"],
            "baseline": base_res,
            "harness": harness_res
        })

    os.makedirs("logs", exist_ok=True)
    with open("logs/benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 65)
    print("KARŞILAŞTIRMALI DENEY SONUÇLARI (BASELINE vs HARNESS)")
    print("=" * 65)
    for r in results:
        print(f"Görev: {r['task']}")
        print(f"  - Baseline (Doğrulama Yok) : Başarı={r['baseline']['success']} | Adım={r['baseline']['steps']} | Süre={r['baseline']['duration_sec']}s")
        print(f"  - Harness  (Doğrulama Var) : Başarı={r['harness']['success']} | Adım={r['harness']['steps']} | Replan={r['harness']['replans']} | Süre={r['harness']['duration_sec']}s")
    print("=" * 65)

if __name__ == "__main__":
    main()