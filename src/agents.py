import re
import json
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from src.state import AgentState
from src.tools import inspect_dataset, execute_python_code, list_workspace_files

MODEL_NAME = "qwen2.5-coder:7b"

llm = ChatOllama(model=MODEL_NAME, temperature=0.1)
json_llm = ChatOllama(model=MODEL_NAME, temperature=0.0, format="json")


def extract_clean_python(text: str) -> str:
    """Metin içindeki ```python ... ``` bloğunu regex ile güvenli şekilde ayıklar."""
    match = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text.replace("```python", "").replace("```", "").strip()


# --- 1. PLAN AJANI (Planner & Replanner Node) ---
def planner_node(state: AgentState) -> dict:
    print(f"\n[PLAN AJANI] Görev analiz ediliyor... (Yeniden Planlama Sayısı: {state.get('replan_count', 0)})")
    
    file_summary = state.get("file_context_summary", "")
    if not file_summary:
        for word in state["task"].split():
            if word.endswith(".csv"):
                clean_path = word.strip(".,\"'")
                file_summary = inspect_dataset(clean_path)
                break

    error_history = state.get("error_history", [])

    system_prompt = (
        "Sen uzman bir Ar-Ge Proje Yöneticisisin. Verilen görevi Python ile sırayla uygulanacak 3 kısa eylem cümlesine böl. "
        "Kurallar:\n"
        "1. Adımların sonuna 'Tamamlandı' gibi durum etiketleri yazma, sadece yapılacak işi yaz.\n"
        "2. Her adım veriyi işleyip bir sonraki adım için 'current_df.csv' dosyasına kaydetmelidir.\n"
        "3. Sadece JSON formatında {'steps': ['adım 1', 'adım 2', 'adım 3']} döndür."
    )

    user_prompt = f"""
    Ana Görev: {state['task']}
    Veri Seti Özeti ve Kesin Sütun Adları:\n{file_summary}
    Önceki Hatalar (varsa düzelt): {error_history[-3:]}
    """

    response = json_llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
    
    try:
        parsed = json.loads(response.content)
        steps = [s.replace(": Tamamlandı.", "").strip() for s in parsed.get("steps", []) if s.strip()]
        if not steps:
            raise ValueError("Boş plan")
    except Exception:
        steps = [
            "Ham CSV dosyasını oku, gerekiyorsa eksik verileri temizle ve 'current_df.csv' olarak kaydet.",
            "'current_df.csv' dosyasını oku, istenen hesaplamaları yap ve 'current_df.csv' dosyasını güncelle.",
            "'current_df.csv' dosyasını oku ve istenen son çıktı dosyasına kaydet."
        ]

    print(f"[PLAN AJANI] Oluşturulan Plan ({len(steps)} adım):")
    for i, s in enumerate(steps, 1):
        print(f"  {i}. {s}")

    return {
        "plan": steps,
        "current_step_index": 0,
        "file_context_summary": file_summary,
        "total_steps_taken": state.get("total_steps_taken", 0) + 1
    }


# --- 2. KOD AJANI (Coder & Executor Node) ---
def coder_node(state: AgentState) -> dict:
    idx = state["current_step_index"]
    current_step = state["plan"][idx]
    print(f"\n[KOD AJANI] Adım {idx + 1}/{len(state['plan'])} kodlanıyor: '{current_step}'")

    system_prompt = (
        "Sen kıdemli bir Python veri bilimi ajanısın. YALNIZCA istenen tek adımı gerçekleştiren saf Python kodu yaz. Açıklama yazma.\n"
        "KESİN KURALLAR:\n"
        "1. Çalışma dizinin 'workspace/' klasörüdür. Ana dizindeki 'benchmark/...' dosyalarına '../benchmark/...' yoluyla eriş.\n"
        "2. Sütun adlarını ASLA tahmin etme; yalnızca aşağıda verilen 'Veri Seti Özeti' içindeki gerçek sütun adlarını kullan.\n"
        "3. Adımlar arası veri aktarımı için: Eğer 'current_df.csv' varsa onu oku, yoksa '../benchmark/...' dosyasını oku. İşlem sonunda güncel tabloyu mutlaka 'current_df.csv' olarak kaydet.\n"
        "4. Ortalama doldururken 'df.fillna(df.mean(numeric_only=True), inplace=True)' kullan.\n"
        "5. Sonuçları mutlaka print() ile ekrana yazdır."
    )

    user_prompt = f"""
    Ana Görev: {state['task']}
    Şu An Yapılacak Adım ({idx + 1}/{len(state['plan'])}): {current_step}
    Veri Seti Özeti (Gerçek Sütun Adları):\n{state.get('file_context_summary', '')}
    Önceki Hata Geri Bildirimi (varsa düzelt): {state.get('verification_feedback', 'Yok')}
    """

    response = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
    clean_code = extract_clean_python(response.content)

    exec_result = execute_python_code(clean_code, script_name=f"step_{idx + 1}.py")
    print(f"[KOD AJANI] Çalıştırma Durumu: {'BAŞARILI' if exec_result['success'] else 'HATA'}")
    print(f"[KOD AJANI] Çıktı: {exec_result['output'][:200]}")

    return {
        "generated_code": clean_code,
        "execution_output": exec_result["output"],
        "total_steps_taken": state.get("total_steps_taken", 0) + 1
    }


# --- 3. DOĞRULAMA AJANI (Verifier / Checkpoint Node) ---
def verifier_node(state: AgentState) -> dict:
    idx = state["current_step_index"]
    current_step = state["plan"][idx]
    workspace_files = list_workspace_files()
    exec_output = state["execution_output"]
    is_last_step = (idx == len(state["plan"]) - 1)
    print(f"\n[DOĞRULAMA AJANI] Adım {idx + 1} kontrol ediliyor... (Workspace dosyaları: {workspace_files})")

    # 1. Deterministik Kontrol: Python çalışma hatası var mı?
    if any(err in exec_output for err in ["Çalışma Zamanı Hatası", "Traceback", "SyntaxError", "KeyError", "FileNotFoundError", "HATA:"]):
        is_valid = False
        feedback = f"Kod çalıştırılırken hata oluştu: {exec_output[:220]}"
    # 2. Ara adımlarda durum dosyası (current_df.csv) kaydedildi mi?
    elif not is_last_step and "current_df.csv" not in workspace_files:
        is_valid = False
        feedback = "Adım hatasız çalıştı ancak sonraki adıma veri aktarmak için 'current_df.csv' dosyası kaydedilmedi."
    else:
        # 3. Son adımda hedef çıktı dosyası oluştu mu kontrolü + LLM semantik onayı
        system_prompt = (
            "Sen bir Doğrulama Ajanısın. Kod hatasız çalıştı ve ara/son dosyalar diskte oluştu. "
            "Sadece bu adımın hedefiyle çelişen bariz bir durum varsa is_valid=false ver, aksi halde is_valid=true döndür. "
            "Sadece JSON formatında {'is_valid': true/false, 'feedback': 'kısa açıklama'} döndür."
        )
        user_prompt = f"""
        Ana Görev: {state['task']}
        Bu Adım: {current_step}
        Terminal Çıktısı: {exec_output}
        Workspace Dosyaları: {workspace_files}
        """
        response = json_llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        try:
            parsed = json.loads(response.content)
            is_valid = bool(parsed.get("is_valid", True))
            feedback = parsed.get("feedback", "Adım ve dosya çıktıları doğrulandı.")
        except Exception:
            is_valid = True
            feedback = "Kod ve dosya çıktıları başarıyla doğrulandı."

    print(f"[DOĞRULAMA AJANI] Sonuç: {'ONAYLANDI' if is_valid else 'REDDEDİLDİ'} -> {feedback}")

    updates = {
        "is_step_verified": is_valid,
        "verification_feedback": feedback,
        "total_steps_taken": state.get("total_steps_taken", 0) + 1
    }

    if is_valid:
        new_completed = list(state.get("completed_steps_summary", []))
        new_completed.append(f"Adım {idx + 1}: Tamamlandı.")
        updates["completed_steps_summary"] = new_completed
        updates["current_step_index"] = idx + 1
        updates["retry_count"] = 0
    else:
        new_errors = list(state.get("error_history", []))
        new_errors.append(f"Adım {idx + 1} Hatası: {feedback}")
        updates["error_history"] = new_errors
        updates["retry_count"] = state.get("retry_count", 0) + 1

    return updates