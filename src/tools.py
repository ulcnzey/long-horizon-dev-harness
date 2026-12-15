import os
import subprocess
import pandas as pd

WORKSPACE_DIR = "workspace"

def inspect_dataset(file_path: str) -> str:
    """
    Bağlam Yönetimi (Context Management) aracı:
    Büyük bir CSV dosyasının tamamını LLM'e vermek yerine;
    satır/sütun sayısını, veri tiplerini, eksik değerleri ve ilk 3 satırı özetler.
    """
    if not os.path.exists(file_path):
        return f"HATA: '{file_path}' dosyası bulunamadı."
    
    try:
        df = pd.read_csv(file_path)
        summary = [
            f"Dosya Yolu: {file_path}",
            f"Boyut: {df.shape[0]} satır, {df.shape[1]} sütun",
            f"Sütunlar ve Veri Tipleri:\n{df.dtypes.to_string()}",
            f"Eksik (NaN) Değer Sayıları:\n{df.isnull().sum().to_string()}",
            f"İlk 3 Satır Örneği:\n{df.head(3).to_string()}"
        ]
        return "\n\n".join(summary)
    except Exception as e:
        return f"Dosya okuma hatası: {str(e)}"


def execute_python_code(code: str, script_name: str = "step_script.py") -> dict:
    """
    Kod Ajanı'nın yazdığı Python kodunu izole 'workspace' klasöründe çalıştırır.
    Hem standart çıktıyı hem de hata mesajlarını yakalar.
    """
    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    script_path = os.path.join(WORKSPACE_DIR, script_name)
    
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(code)
    
    try:
        result = subprocess.run(
            ["python", script_name],
            cwd=WORKSPACE_DIR,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            return {
                "success": True,
                "output": result.stdout.strip() or "Kod hatasız çalıştı (çıktı üretilmedi)."
            }
        else:
            return {
                "success": False,
                "output": f"Çalışma Zamanı Hatası (Stderr):\n{result.stderr.strip()}"
            }
            
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "output": "HATA: Kod 30 saniyeden uzun sürdüğü için durduruldu (Timeout)."
        }
    except Exception as e:
        return {
            "success": False,
            "output": f"Sistem Hatası: {str(e)}"
        }

def list_workspace_files() -> list:
    """Doğrulama Ajanı'nın workspace içinde hangi dosyaların oluştuğunu kontrol etmesini sağlar."""
    if not os.path.exists(WORKSPACE_DIR):
        return []
    return os.listdir(WORKSPACE_DIR)