from flask import Flask, render_template
import requests
from datetime import datetime
import os
import time

app = Flask(__name__)

ASSETS_URL = "https://api.coinlore.net/api/assets/"
TICKER_URL = "https://api.coinlore.net/api/ticker/"

# The symbols identify the coins we want to monitor.
COINS = ["DOGE", "SHIB", "PEPE", "BONK", "WIF"]
COIN_NAMES = {
    "DOGE": "Dogecoin",
    "SHIB": "Shiba Inu",
    "PEPE": "Pepe",
    "BONK": "Bonk",
    "WIF": "dogwifhat",
}


def get_market_data(symbols):
    # First, get CoinLore's coin list so we can find each coin's ID.
    response = requests.get(ASSETS_URL, timeout=20)
    response.raise_for_status()
    assets = response.json()["data"]

    coin_ids = {}
    for asset in assets:
        symbol = asset.get("symbol", "").upper()
        name = asset.get("name", "").lower()
        if symbol in symbols and symbol not in coin_ids:
            # Use the expected name as an extra check for common symbols.
            expected_name = COIN_NAMES.get(symbol, "").lower()
            if not expected_name or expected_name in name or name in expected_name:
                coin_ids[symbol] = asset["id"]

    missing = [symbol for symbol in symbols if symbol not in coin_ids]
    if missing:
        raise ValueError("CoinLore could not find: " + ", ".join(missing))

    # CoinLore recommends spacing requests about one second apart.
    time.sleep(1)

    # Then request live market information for the selected coins.
    response = requests.get(
        TICKER_URL,
        params={"id": ",".join(coin_ids[symbol] for symbol in symbols)},
        timeout=20,
    )
    response.raise_for_status()
    ticker_data = response.json()
    by_symbol = {coin["symbol"].upper(): coin for coin in ticker_data}

    coins = []
    for symbol in symbols:
        coin = by_symbol[symbol]
        price = float(coin.get("price_usd") or 0)
        change = float(coin.get("percent_change_24h") or 0)
        volume = float(coin.get("volume24") or 0)
        market_cap = float(coin.get("market_cap_usd") or 0)
        turnover = volume / market_cap if market_cap else 0

        coin["price_text"] = (
            f"${price:,.2f}" if price >= 1 else f"${price:.8f}".rstrip("0")
        )
        coin["change_text"] = f"{change:+.2f}%"
        coin["change_class"] = "up" if change >= 0 else "down"
        coin["bar_width"] = min(abs(change) * 8, 100)
        coin["volume_text"] = short_money(volume)
        coin["market_cap_text"] = short_money(market_cap)
        coin["turnover_text"] = f"{turnover:.1%}"

        if change >= 3:
            coin["reading"] = "Positive momentum"
            coin["reading_class"] = "up"
        elif change <= -3:
            coin["reading"] = "Negative pressure"
            coin["reading_class"] = "down"
        else:
            coin["reading"] = "Mixed movement"
            coin["reading_class"] = "neutral"

        if turnover >= 0.10:
            coin["activity"] = "High relative turnover"
        elif turnover >= 0.03:
            coin["activity"] = "Moderate relative turnover"
        else:
            coin["activity"] = "Low relative turnover"

        coins.append(coin)

    return coins


def short_money(value):
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    return f"${value:,.0f}"


@app.route("/")
def home():
    try:
        coins = get_market_data(COINS)
        return render_template(
            "index.html", coins=coins, updated=datetime.now().strftime("%H:%M")
        )
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return render_template(
            "index.html", coins=[], error="Market data is temporarily unavailable."
        )


@app.route("/coin/<coin_id>")
def coin_detail(coin_id):
    if coin_id not in COINS:
        return "Coin not found", 404

    try:
        coins = get_market_data([coin_id])
        coin = coins[0] if coins else None
        return render_template(
            "index.html", coin=coin, updated=datetime.now().strftime("%H:%M")
        )
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return render_template(
            "index.html", coin=None, error="Market data is temporarily unavailable."
        )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
