import os
import json
import pandas as pd
from src.graph import build_harness_graph

def create_sample_benchmark_data():
    """Test için içinde kasıtlı eksik değerler (NaN) bulunan örnek bir satış veri seti oluşturur."""
    os.makedirs("benchmark", exist_ok=True)
    csv_path = "benchmark/sales_data.csv"
    
    data = {
        "Tarih": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05", "2026-01-06"],
        "Kategori": ["Elektronik", "Giyim", "Elektronik", "Ev", "Giyim", "Elektronik"],
        "Satis_Adedi": [15, None, 22, 8, 19, None],
        "Birim_Fiyat": [1200.0, 350.0, 1150.0, None, 400.0, 1300.0]
    }
    df = pd.DataFrame(data)
    df.to_csv(csv_path, index=False)
    return csv_path

def run_harness():
    csv_path = create_sample_benchmark_data()
    os.makedirs("logs", exist_ok=True)

    task_description = (
        f"'{csv_path}' dosyasını incele. Eksik (NaN) sayısal değerleri sütun ortalamalarıyla doldur, "
        "her kategori için toplam ciroyu (Satis_Adedi * Birim_Fiyat) hesapla ve sonuçları "
        "'ozet_rapor.txt' dosyasına kaydet."
    )

    initial_state = {
        "task": task_description,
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

    print("=" * 60)
    print("LONG-HORIZON AGENT HARNESS BAŞLATILIYOR...")
    print("=" * 60)

    app = build_harness_graph()
    final_state = app.invoke(initial_state)

    # Tüm yürütme izini (trace) JSON olarak kaydet
    trace_path = "logs/trace_log.json"
    with open(trace_path, "w", encoding="utf-8") as f:
        json.dump(final_state, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("DENEYSEL ÇALIŞMA ÖZETİ:")
    print(f"- Toplam Ajan Geçişi (Adım): {final_state.get('total_steps_taken')}")
    print(f"- Yeniden Planlama (Replan) Sayısı: {final_state.get('replan_count')}")
    print(f"- Kaydedilen Hata Sayısı: {len(final_state.get('error_history', []))}")
    print(f"- Detaylı Trace Log: {trace_path}")
    print("=" * 60)

if __name__ == "__main__":
    run_harness()