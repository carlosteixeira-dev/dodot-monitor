# 🛒 Dodot Monitor

Monitor automático de preços de fraldas e toalhitas Dodot.
Corre no GitHub Actions — não precisas de PC ligado.

## Produtos monitorizados

| Produto | Loja | Alerta abaixo de |
|---|---|---|
| Fraldas Dodot T4 (44un) | Continente | 13.00€ |
| Fraldas Dodot T4 (52un) | Continente | 14.00€ |
| Fraldas Dodot T4 | Amazon | 13.00€ |
| Toalhitas Dodot | Amazon | 5.00€ |

## Configuração

1. Adiciona os Secrets no GitHub (Settings → Secrets → Actions):
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`

2. O monitor corre automaticamente às **8h e 20h** (hora de Portugal).

## Uso local

```bash
pip install -r requirements.txt
python dodot_monitor.py --verificar
python dodot_monitor.py --teste
```
