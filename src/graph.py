from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.agents import planner_node, coder_node, verifier_node

def route_after_verification(state: AgentState) -> str:
    """
    Doğrulama Ajanı'ndan sonra akışın nereye gideceğine karar verir:
    1. Adım onaylandı ve tüm plan bittiyse -> END
    2. Adım onaylandı ama sırada başka adım varsa -> coder (sonraki adım)
    3. Adım reddedildi ama deneme hakkı varsa -> coder (aynı adımı düzelt)
    4. Adım reddedildi ve deneme hakkı dolduysa -> planner (Yeniden Planlama / Replanning)
    """
    is_verified = state.get("is_step_verified", False)
    current_idx = state.get("current_step_index", 0)
    plan_len = len(state.get("plan", []))
    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 2)

    if is_verified:
        if current_idx >= plan_len:
            print("\n[SİSTEM] Tüm plan adımları başarıyla tamamlandı ve doğrulandı!")
            return "end"
        return "next_step"
    else:
        if retry_count <= max_retries:
            print(f"\n[SİSTEM] Hata tespit edildi! Kod Ajanı düzeltme için tekrar çağrılıyor (Deneme {retry_count}/{max_retries})...")
            return "retry_step"
        else:
            if state.get("replan_count", 0) < 2:
                print("\n[SİSTEM] Maksimum deneme aşıldı! Strateji değiştirmek için YENİDEN PLANLAMA (Replanning) tetikleniyor...")
                return "replan"
            else:
                print("\n[SİSTEM] Maksimum yeniden planlama sınırına ulaşıldı. Süreç sonlandırılıyor.")
                return "end"

def replan_node(state: AgentState) -> dict:
    """Yeniden planlama sayacını artırır ve retry sayacını sıfırlar."""
    return {
        "replan_count": state.get("replan_count", 0) + 1,
        "retry_count": 0
    }

def build_harness_graph():
    workflow = StateGraph(AgentState)

    # Düğümleri (Ajanları) ekle
    workflow.add_node("planner", planner_node)
    workflow.add_node("coder", coder_node)
    workflow.add_node("verifier", verifier_node)
    workflow.add_node("replan_manager", replan_node)

    # Başlangıç noktası: Plan Ajanı
    workflow.set_entry_point("planner")

    # Sabit geçişler
    workflow.add_edge("planner", "coder")
    workflow.add_edge("coder", "verifier")
    workflow.add_edge("replan_manager", "planner")

    # Koşullu geçişler (Doğrulama sonucuna göre)
    workflow.add_conditional_edges(
        "verifier",
        route_after_verification,
        {
            "next_step": "coder",
            "retry_step": "coder",
            "replan": "replan_manager",
            "end": END
        }
    )

    return workflow.compile()