"""
dodot_monitor.py
================
Monitor de preços de produtos Dodot no Continente e Amazon.
Envia alertas via Telegram quando o preço desce.

Quando corre no GitHub Actions, as credenciais vêm de variáveis
de ambiente (Secrets) — nunca ficam expostas no código.

Dependências:
  pip install requests beautifulsoup4 lxml

Uso local:
  python dodot_monitor.py --verificar
  python dodot_monitor.py --teste
"""

# ==============================================================================
# IMPORTAÇÕES
import os            # Para ler variáveis de ambiente (os.environ)
import json
import time
import logging
import argparse
import re
from datetime    import datetime
from dataclasses import dataclass, asdict, field
from typing      import Optional
from pathlib     import Path

import requests
from bs4 import BeautifulSoup
# ==============================================================================


# ==============================================================================
# LOGGING
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)
# ==============================================================================


# ==============================================================================
# CONFIGURAÇÃO
#
# As credenciais são lidas de variáveis de ambiente.
# No GitHub Actions vêm dos Secrets configurados no repositório.
# Localmente podes definir antes de correr:
#   set TELEGRAM_TOKEN=o_teu_token       (Windows)
#   export TELEGRAM_TOKEN=o_teu_token    (Mac/Linux)
#
# Se as variáveis não existirem, usamos os valores de fallback abaixo
# (útil para testes rápidos locais).

TELEGRAM_TOKEN   = os.environ.get("TELEGRAM_TOKEN",   "8788594588:AAELx6ODQDGSedmXvKy1eC-pnWRsgWyv66o")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "5898541746")

DB_PATH = Path("dodot_precos.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-PT,pt;q=0.9,es;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

REQUEST_TIMEOUT     = 15
DELAY_ENTRE_PEDIDOS = 3
# ==============================================================================


# ==============================================================================
# ESTRUTURA DE DADOS
@dataclass
class Produto:
    nome:       str
    loja:       str
    url:        str
    preco_alvo: float
    historico:  list = field(default_factory=list)

    @property
    def preco_atual(self) -> Optional[float]:
        return self.historico[-1]["preco"] if self.historico else None

    @property
    def id(self) -> str:
        return f"{self.loja}_{self.nome}".replace(" ", "_").lower()
# ==============================================================================


# ==============================================================================
# PRODUTOS A MONITORIZAR
PRODUTOS = [
    Produto(
        nome="Fraldas Dodot Sensitive T4 (44un)",
        loja="Continente",
        url="https://www.continente.pt/produto/fraldas-sensitive-extra-10-15kg-t4-dodot-dodot-8188433.html",
        preco_alvo=13.00,
    ),
    Produto(
        nome="Fraldas Dodot Sensitive T4 (52un)",
        loja="Continente",
        url="https://www.continente.pt/produto/fraldas-sensitive-9-14kg-t4-dodot-dodot-8602474.html",
        preco_alvo=14.00,
    ),
    Produto(
        nome="Fraldas Dodot T4",
        loja="Amazon",
        url="https://www.amazon.es/dp/B0CP5Y3HHN",
        preco_alvo=13.00,
    ),
    Produto(
        nome="Toalhitas Dodot",
        loja="Amazon",
        url="https://www.amazon.es/dp/B07M98CL6Y",
        preco_alvo=5.00,
    ),
]
# ==============================================================================


# ==============================================================================
# BASE DE DADOS (JSON local)
def carregar_historico() -> dict:
    if DB_PATH.exists():
        try:
            return json.loads(DB_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            logger.warning("Histórico corrompido. A reiniciar.")
    return {}


def guardar_historico(dados: dict) -> None:
    DB_PATH.write_text(
        json.dumps(dados, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def registar_preco(produto: Produto, preco: float) -> None:
    dados = carregar_historico()
    if produto.id not in dados:
        dados[produto.id] = []
    dados[produto.id].append({
        "preco": preco,
        "data":  datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    dados[produto.id] = dados[produto.id][-100:]
    guardar_historico(dados)
    produto.historico = dados[produto.id]
# ==============================================================================


# ==============================================================================
# TELEGRAM
def enviar_telegram(mensagem: str) -> bool:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id":                  TELEGRAM_CHAT_ID,
        "text":                     mensagem,
        "parse_mode":               "HTML",
        "disable_web_page_preview": True,
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logger.info("Telegram: mensagem enviada.")
        return True
    except requests.exceptions.RequestException as e:
        logger.error("Telegram: falha — %s", e)
        return False


def testar_telegram() -> None:
    enviar_telegram(
        "🤖 <b>Dodot Monitor activo!</b>\n\n"
        f"A monitorizar {len(PRODUTOS)} produtos.\n"
        "Receberás alertas quando algum preço descer abaixo do valor alvo. 🛒"
    )
# ==============================================================================


# ==============================================================================
# UTILITÁRIO: EXTRAIR PREÇO DE TEXTO
def _extrair_preco_texto(texto: str) -> Optional[float]:
    if not texto:
        return None
    match = re.search(r"(\d+)[,.](\d{2})", texto)
    if match:
        try:
            return float(f"{match.group(1)}.{match.group(2)}")
        except ValueError:
            pass
    match = re.search(r"(\d+)", texto)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass
    return None
# ==============================================================================


# ==============================================================================
# SCRAPER: CONTINENTE
def scrape_continente(produto: Produto) -> Optional[float]:
    try:
        response = requests.get(produto.url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logger.warning("Continente [%s]: erro — %s", produto.nome, e)
        return None

    soup = BeautifulSoup(response.text, "lxml")

    preco_tag = soup.find("span", class_="value", attrs={"content": True})
    if preco_tag:
        try:
            return float(preco_tag["content"])
        except (ValueError, KeyError):
            pass

    preco_tag = soup.find(attrs={"data-testid": "product-price"})
    if preco_tag:
        return _extrair_preco_texto(preco_tag.get_text())

    for span in soup.find_all("span"):
        texto = span.get_text(strip=True)
        if "€" in texto and len(texto) < 15:
            preco = _extrair_preco_texto(texto)
            if preco:
                return preco

    logger.warning("Continente [%s]: preço não encontrado.", produto.nome)
    return None
# ==============================================================================


# ==============================================================================
# SCRAPER: AMAZON
def scrape_amazon(produto: Produto) -> Optional[float]:
    headers_amazon = {
        **HEADERS,
        "Accept-Encoding": "gzip, deflate, br",
        "Connection":      "keep-alive",
        "Referer":         "https://www.amazon.es/s?k=dodot",
    }
    try:
        response = requests.get(produto.url, headers=headers_amazon, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logger.warning("Amazon [%s]: erro — %s", produto.nome, e)
        return None

    if "captcha" in response.url.lower() or "captcha" in response.text.lower()[:500]:
        logger.warning("Amazon [%s]: CAPTCHA detectado.", produto.nome)
        return None

    soup = BeautifulSoup(response.text, "lxml")

    deal = soup.find(id="priceblock_dealprice")
    if deal:
        return _extrair_preco_texto(deal.get_text())

    normal = soup.find(id="priceblock_ourprice")
    if normal:
        return _extrair_preco_texto(normal.get_text())

    inteiro = soup.find("span", class_="a-price-whole")
    fracao  = soup.find("span", class_="a-price-fraction")
    if inteiro and fracao:
        try:
            texto = inteiro.get_text(strip=True).replace(",", "").replace(".", "") \
                    + "." + fracao.get_text(strip=True)
            return float(texto)
        except ValueError:
            pass

    preco_tag = soup.find("span", class_="a-offscreen")
    if preco_tag:
        return _extrair_preco_texto(preco_tag.get_text())

    logger.warning("Amazon [%s]: preço não encontrado.", produto.nome)
    return None
# ==============================================================================


# ==============================================================================
# LÓGICA DE ALERTA
def verificar_produto(produto: Produto) -> None:
    logger.info("A verificar: %s (%s)", produto.nome, produto.loja)

    scraper = {"Continente": scrape_continente, "Amazon": scrape_amazon}.get(produto.loja)
    if scraper is None:
        logger.error("Loja desconhecida: %s", produto.loja)
        return

    preco_atual = scraper(produto)
    if preco_atual is None:
        logger.warning("[%s] %s: preço não obtido.", produto.loja, produto.nome)
        return

    preco_anterior = produto.preco_atual
    registar_preco(produto, preco_atual)

    logger.info("[%s] %s: %.2f€ (alvo: %.2f€)",
                produto.loja, produto.nome, preco_atual, produto.preco_alvo)

    preco_desceu   = (preco_anterior is None) or (preco_atual < preco_anterior)
    em_promocao    = preco_atual <= produto.preco_alvo

    if em_promocao and preco_desceu:
        _enviar_alerta(produto, preco_atual, preco_anterior)
    elif em_promocao:
        logger.info("Preço baixo mas já notificado.")


def _enviar_alerta(produto: Produto, preco_atual: float, preco_anterior: Optional[float]) -> None:
    linha_desconto = ""
    if preco_anterior and preco_anterior > preco_atual:
        desconto = ((preco_anterior - preco_atual) / preco_anterior) * 100
        linha_desconto = f"📉 Desceu de <b>{preco_anterior:.2f}€</b> (−{desconto:.0f}%)\n"

    enviar_telegram(
        f"🛒 <b>PROMOÇÃO DETECTADA!</b>\n\n"
        f"📦 <b>{produto.nome}</b>\n"
        f"🏪 {produto.loja}\n"
        f"💰 Preço actual: <b>{preco_atual:.2f}€</b>\n"
        f"{linha_desconto}"
        f"🎯 Teu alvo: {produto.preco_alvo:.2f}€\n\n"
        f"🔗 <a href=\"{produto.url}\">Ver produto</a>\n\n"
        f"⏰ {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    )
# ==============================================================================


# ==============================================================================
# CICLO PRINCIPAL
def verificar_todos() -> None:
    logger.info("=== Início da verificação (%d produtos) ===", len(PRODUTOS))
    dados = carregar_historico()
    for produto in PRODUTOS:
        produto.historico = dados.get(produto.id, [])

    for i, produto in enumerate(PRODUTOS):
        verificar_produto(produto)
        if i < len(PRODUTOS) - 1:
            time.sleep(DELAY_ENTRE_PEDIDOS)

    logger.info("=== Verificação concluída ===")
# ==============================================================================


# ==============================================================================
# PONTO DE ENTRADA
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitor de preços Dodot")
    parser.add_argument("--verificar", action="store_true",
                        help="Verifica uma vez e sai")
    parser.add_argument("--teste", action="store_true",
                        help="Envia mensagem de teste ao Telegram")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.teste:
        testar_telegram()
    else:
        verificar_todos()
# ==============================================================================
