# 🛒 Dodot Monitor

Monitor automático de preços de fraldas e toalhitas Dodot no Continente e Amazon.es.
Corre no GitHub Actions — não precisas de PC ligado.

---

## 📦 Produtos monitorizados

| Produto | Loja | Alerta abaixo de |
|---|---|---|
| Fraldas Dodot T4 (44un) | Continente | 13.00€ |
| Fraldas Dodot T4 (52un) | Continente | 14.00€ |
| Fraldas Dodot T4 | Amazon.es | 13.00€ |
| Toalhitas Dodot | Amazon.es | 5.00€ |

---

## 📁 Estrutura do projeto
dodot_monitor/
├── dodot_monitor.py     # Lógica principal — scraping e alertas
├── requirements.txt     # Dependências
└── .github/
└── workflows/
└── monitor.yml  # Corre automaticamente às 8h e 20h

---

## ⚙️ Configuração

1. Adiciona os Secrets no GitHub (Settings → Secrets → Actions):
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`

2. O monitor corre automaticamente às **8h e 20h** (hora de Portugal).

---

## 💻 Uso local

```bash
pip install -r requirements.txt
python dodot_monitor.py --verificar
python dodot_monitor.py --teste
```

---

## 🛠️ Stack

- Python 3.11
- requests + BeautifulSoup — scraping
- GitHub Actions — automação gratuita
- Telegram API — alertas de preço
