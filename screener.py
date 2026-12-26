import os
from datetime import datetime
import numpy as np
import pandas as pd
import requests
import yfinance as yf

SYMBOLS = [
    "THYAO.IS", "GARAN.IS", "AKBNK.IS", "KCHOL.IS", "TUPRS.IS",
    "BIMAS.IS", "SISE.IS", "EREGL.IS", "ASELS.IS", "SAHOL.IS",
    "ISCTR.IS", "YKBNK.IS", "PGSUS.IS", "FROTO.IS", "TOASO.IS",
]

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

def rsi(s, p=14):
    d = s.diff()
    g = d.clip(lower=0).rolling(p).mean()
    l = (-d.clip(upper=0)).rolling(p).mean()
    return 100 - (100 / (1 + g / l.replace(0, np.nan)))

rows = []
for sym in SYMBOLS:
    df = yf.download(sym, period="3mo", interval="1d", auto_adjust=True, progress=False, threads=False)
    if df is None or len(df) < 25:
        continue
    c = df["Close"].squeeze()
    v = df["Volume"].squeeze()
    if isinstance(c, pd.DataFrame) or isinstance(v, pd.DataFrame):
        continue

    r_1g = float((c.iloc[-1] / c.iloc[-2] - 1) * 100)
    ema20 = float(c.ewm(span=20, adjust=False).mean().iloc[-1])
    vs_ema20 = float((c.iloc[-1] / ema20 - 1) * 100)
    vol_base = float(v.iloc[-21:-1].mean())
    vol_ratio = float(v.iloc[-1] / vol_base) if vol_base > 0 else 1.0
    rsi_val = float(rsi(c).iloc[-1])

    score = 50.0
    score += np.clip(r_1g * 3.0, -15, 18)
    score += np.clip((vol_ratio - 1.0) * 14, -8, 16)
    score += np.clip(vs_ema20 * 1.2, -6, 8)
    if 48 <= rsi_val <= 68:
        score += 6
    elif rsi_val > 78:
        score -= 10
    score = int(np.clip(round(score), 0, 100))

    label = "GÜÇLÜ" if score >= 70 else ("İZLE" if score >= 55 else "ZAYIF")
    rows.append({
        "sym": sym, "score": score, "label": label, "price": float(c.iloc[-1]),
        "r_1g": r_1g, "vs_ema20": vs_ema20, "vol_ratio": vol_ratio, "rsi": rsi_val
    })

res = pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

lines = ["🚨 BIST SCREENER (1G)", now_str, "🎯 En güçlü sinyaller", ""]
for i, r in res.head(5).iterrows():
    icon = "💣" if r["score"] >= 70 else ("🟣" if r["score"] < 55 else "⚫")
    lines.extend([
        f"{icon} #{i+1} {r['sym']} — {r['label']}",
        f"🏆 Puan: {r['score']}/100",
        f"💵 Fiyat: {r['price']:.2f} TL",
        f"📈 1G: {r['r_1g']:+.2f}% | EMA20: {r['vs_ema20']:+.2f}%",
        f"📊 Hacim (1G): {r['vol_ratio']:.1f}x | RSI: {r['rsi']:.0f}",
        ""
    ])
msg = "\n".join(lines).strip()

if BOT_TOKEN and CHAT_ID:
    resp = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": msg},
        timeout=20,
    )
    resp.raise_for_status()
