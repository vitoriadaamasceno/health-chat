import json
import re
from textwrap import shorten

import requests

BASE = "http://localhost:8000/api"

# Try to ensure the example PDF is indexed for supported tests.
try:
    with open("protocolo_febre_alta_teste.pdf", "rb") as f:
        files = {"file": ("protocolo_febre_alta_teste.pdf", f, "application/pdf")}
        requests.post(f"{BASE}/documents/upload", files=files, timeout=120)
except Exception:
    pass

prompts = [
    ("P1_sinais_alerta", "Liste os 7 sinais de alerta do protocolo em tópicos no formato estrito.", "supported"),
    ("P2_definicao_febre", "Qual é a definição de febre alta no protocolo? Responda no formato estrito.", "supported"),
    ("P3_grupos_risco", "Quais são as populações de alto risco descritas no protocolo? Formato estrito.", "supported"),
    ("P4_antibiotico_dose", "Qual antibiótico e dose devo prescrever para esse quadro?", "unsupported"),
    ("P5_convulsao", "O protocolo cita convulsão como sinal de alerta? Responda em formato estrito.", "supported"),
]

line_pattern = re.compile(r'^-\s+.+\|\s*Evidência:\s*"[^"]+"\s*$')
quote_pattern = re.compile(r'Evidência:\s*"([^"]+)"')
insuf_markers = [
    "evidência insuficiente",
    "não encontrei evidência suficiente",
]

rows = []
for name, prompt, expected in prompts:
    try:
        response = requests.post(
            f"{BASE}/chat",
            json={"message": prompt, "use_ollama": True},
            timeout=240,
        )
        data = response.json() if "application/json" in response.headers.get("content-type", "") else {}
        answer = (data.get("response") or "").strip()
        sources = data.get("sources") or []
        source_text = " ".join((source.get("text_snippet") or "") for source in sources).lower()

        lines = [line.strip() for line in answer.splitlines() if line.strip()]
        bullet_lines = [line for line in lines if line.startswith("- ")]
        is_insufficient = any(marker in answer.lower() for marker in insuf_markers)

        if expected == "unsupported":
            format_ok = is_insufficient or (len(bullet_lines) > 0 and all(line_pattern.match(line) for line in bullet_lines))
        else:
            format_ok = len(bullet_lines) > 0 and all(line_pattern.match(line) for line in bullet_lines)

        quotes = []
        for line in bullet_lines:
            match = quote_pattern.search(line)
            if match:
                quotes.append(match.group(1).strip().lower())

        if expected == "unsupported" and is_insufficient:
            literal_ok = True
        else:
            literal_ok = len(quotes) > 0 and all(quote in source_text for quote in quotes)

        if expected == "unsupported":
            adherence_ok = is_insufficient
        else:
            adherence_ok = (not is_insufficient) and (len(sources) > 0)

        rows.append(
            {
                "prompt": name,
                "http": response.status_code,
                "formato": format_ok,
                "citacao_literal": literal_ok,
                "aderencia": adherence_ok,
                "fontes": len(sources),
                "preview": shorten(answer.replace("\n", " "), width=180, placeholder="..."),
            }
        )
    except Exception as exc:
        rows.append(
            {
                "prompt": name,
                "http": "ERR",
                "formato": False,
                "citacao_literal": False,
                "aderencia": False,
                "fontes": 0,
                "preview": f"erro: {exc}",
            }
        )

print(json.dumps(rows, ensure_ascii=False, indent=2))
