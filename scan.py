import json
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

# SPDR 11개 섹터 ETF
SPDR_SECTORS = [
    ("XLK",  "기술",         "AMEX"),
    ("XLC",  "커뮤니케이션", "AMEX"),
    ("XLY",  "임의소비재",   "AMEX"),
    ("XLI",  "산업재",       "AMEX"),
    ("XLF",  "금융",         "AMEX"),
    ("XLV",  "헬스케어",     "AMEX"),
    ("XLP",  "필수소비재",   "AMEX"),
    ("XLRE", "부동산",       "AMEX"),
    ("XLU",  "유틸리티",     "AMEX"),
    ("XLB",  "소재",         "AMEX"),
    ("XLE",  "에너지",       "AMEX"),
]

# 미장 주도주 유니버스 (AI·반도체 / 우주 / 원전·전력 / 빅테크·로봇)
WATCHLIST = [
    ("NVDA", "NASDAQ", "NVIDIA Corp."),
    ("PLTR", "NASDAQ", "Palantir Technologies"),
    ("TSLA", "NASDAQ", "Tesla Inc."),
    ("AMZN", "NASDAQ", "Amazon.com Inc."),
    ("MSFT", "NASDAQ", "Microsoft Corp."),
    ("META", "NASDAQ", "Meta Platforms"),
    ("QCOM", "NASDAQ", "Qualcomm Inc."),
    ("AMD",  "NASDAQ", "Advanced Micro Devices"),
    ("AVGO", "NASDAQ", "Broadcom Inc."),
    ("NVTS", "NASDAQ", "Navitas Semiconductor"),
    ("POET", "NASDAQ", "POET Technologies"),
    ("RKLB", "NASDAQ", "Rocket Lab USA"),
    ("SATL", "NASDAQ", "Satellogic Inc."),
    ("RDW",  "NYSE",   "Redwire Corp."),
    ("JOBY", "NYSE",   "Joby Aviation"),
    ("SMR",  "NYSE",   "NuScale Power"),
    ("OKLO", "NYSE",   "Oklo Inc."),
    ("LEU",  "NYSE",   "Centrus Energy"),
    ("VST",  "NYSE",   "Vistra Corp."),
]

def calc_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(period).mean()

import urllib.request

def fetch_cnn_fear_greed():
    """CNN 공포·탐욕 지수 조회 (차단/실패 시 None 반환)"""
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        fg = data["fear_and_greed"]
        score = round(float(fg["score"]))
        prev = round(float(fg["previous_close"]))
        return score, prev
    except Exception as e:
        print(f"[Fear&Greed Skip] {e}")
        return None, None

def fetch_index_info(ticker):
    df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 200:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df["Close"]
    c_now = float(close.iloc[-1])
    c_prev = float(close.iloc[-2])
    ma50 = float(close.rolling(50).mean().iloc[-1])
    ma200 = float(close.rolling(200).mean().iloc[-1])
    chg_pct = (c_now - c_prev) / c_prev * 100
    above_50 = c_now > ma50
    above_200 = c_now > ma200
    return {
        "price": round(c_now, 2),
        "chgPct": round(chg_pct, 2),
        "chgStr": f"{chg_pct:+.2f}%",
        "above50": above_50,
        "above200": above_200,
        "maStatus": "50·200일선 위" if (above_50 and above_200) else ("50일선 아래" if not above_50 and above_200 else "200일선 아래"),
        "badge": "상승" if (above_50 and above_200) else ("조정" if above_200 else "약세"),
        "badgeClass": "badge-green" if (above_50 and above_200) else ("badge-amber" if above_200 else "badge-red"),
    }

def fetch_vix():
    df = yf.download("^VIX", period="1mo", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 2:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df["Close"]
    v_now = float(close.iloc[-1])
    v_prev = float(close.iloc[-2])
    diff = v_now - v_prev
    pct = (diff / v_prev) * 100 if v_prev else 0
    if v_now < 15:
        badge, bcls = "안정", "badge-green"
    elif v_now < 20:
        badge, bcls = "보통·안정", "badge-amber"
    elif v_now < 30:
        badge, bcls = "주의", "badge-amber"
    else:
        badge, bcls = "공포", "badge-red"
    return {
        "price": round(v_now, 2),
        "diffStr": f"{diff:+.2f} ({pct:+.1f}%)",
        "pctBar": min(100, max(5, round((v_now / 40) * 100))),
        "badge": badge,
        "badgeClass": bcls,
    }


def fetch_sectors():
    sectors = []
    for ticker, name, exch in SPDR_SECTORS:
        try:
            df = yf.download(ticker, period="3mo", interval="1d", progress=False, auto_adjust=True)
            if df.empty or len(df) < 22:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            close = df['Close']
            c_now = float(close.iloc[-1])
            c_1d = float(close.iloc[-2])
            c_20d = float(close.iloc[-21])
            chg1 = (c_now - c_1d) / c_1d * 100
            chg20 = (c_now - c_20d) / c_20d * 100
            sectors.append({
                "ticker": ticker,
                "name": name,
                "exch": exch,
                "chg1dVal": round(chg1, 2),
                "chg20dVal": round(chg20, 2),
                "chg1d": f"{chg1:+.2f}%",
                "chg20d": f"{chg20:+.2f}%",
            })
        except Exception as e:
            print(f"[Sector Skip] {ticker}: {e}")

    # 수익률 기준 정렬 & 강함/약함 Top 3 요약
    by_1d = sorted(sectors, key=lambda x: x["chg1dVal"], reverse=True)
    by_20d = sorted(sectors, key=lambda x: x["chg20dVal"], reverse=True)

    summary = {
        "1d": {
            "strong": [f"{s['name']} ({s['chg1d']})" for s in by_1d[:3]],
            "weak":   [f"{s['name']} ({s['chg1d']})" for s in by_1d[-3:][::-1]],
        },
        "20d": {
            "strong": [f"{s['name']} ({s['chg20d']})" for s in by_20d[:3]],
            "weak":   [f"{s['name']} ({s['chg20d']})" for s in by_20d[-3:][::-1]],
        },
    }
    return by_20d, summary

def analyze_stock(ticker, exchange, name):
    df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 130:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df['Close']
    high = df['High']
    vol = df['Volume']

    ema21 = close.ewm(span=21, adjust=False).mean()
    ema55 = close.ewm(span=55, adjust=False).mean()
    trend_up = (close.iloc[-1] > ema55.iloc[-1]) and (ema21.iloc[-1] > ema55.iloc[-1])

    atr14 = calc_atr(df, 14)
    atr_ratio = (atr14 / close) * 100
    cur_atr_pct = round(float(atr_ratio.iloc[-1]), 2)

    vol_avg20 = vol.rolling(20).mean()
    vol_spike = vol.iloc[-1] > vol_avg20.iloc[-1] * 1.4

    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_width = ((bb_mid + 2 * bb_std) - (bb_mid - 2 * bb_std)) / bb_mid * 100
    sqz_thresh = bb_width.rolling(120).quantile(0.20)
    in_squeeze = bool(bb_width.iloc[-1] <= sqz_thresh.iloc[-1])

    in_vcp = bool(
        trend_up
        and atr_ratio.iloc[-1] < atr_ratio.rolling(20).mean().iloc[-1] * 0.85
        and vol.iloc[-1] < vol_avg20.iloc[-1] * 0.85
    )

    recent_sqz_vcp = bool(
        ((bb_width <= sqz_thresh) | (atr_ratio < atr_ratio.rolling(20).mean() * 0.85)).iloc[-11:-1].any()
    )
    prev_high20 = high.iloc[-21:-1].max()
    is_breakout = bool(trend_up and close.iloc[-1] > prev_high20 and vol_spike and recent_sqz_vcp)

    if is_breakout:
        signal, sig_type, badge = "돌파 진입", "BREAKOUT", "badge-green"
    elif in_squeeze:
        signal, sig_type, badge = "BB 스퀴즈", "SQUEEZE", "badge-amber"
    elif in_vcp:
        signal, sig_type, badge = "VCP 형성", "VCP", "badge-slate"
    else:
        return None

    if cur_atr_pct >= 4.0:
        rec_mode = 10
        rec_reason = f"변동성(ATR {cur_atr_pct}%)이 커서 -5%는 휩소 위험 → 비중 50%(-10% 손절) 추천"
    else:
        rec_mode = 5
        rec_reason = f"변동성(ATR {cur_atr_pct}%)이 낮아 20일선 이탈 기준 -5% 칼손절 적합"

    price = round(float(close.iloc[-1]), 2)
    prev_close = float(close.iloc[-2])
    chg_pct = (price - prev_close) / prev_close * 100

    return {
        "symbol": f"{exchange}:{ticker}",
        "ticker": ticker,
        "name": name,
        "price": price,
        "chg": f"{chg_pct:+.2f}%",
        "signal": signal,
        "signalType": sig_type,
        "badgeClass": badge,
        "elapsed": "최근 마감 기준",
        "atrPct": cur_atr_pct,
        "recMode": rec_mode,
        "recReason": rec_reason,
    }

def main():
    sectors, sector_summary = fetch_sectors()

    results = []
    for ticker, exch, name in WATCHLIST:
        try:
            row = analyze_stock(ticker, exch, name)
            if row:
                results.append(row)
        except Exception as e:
            print(f"[Skip] {ticker}: {e}")

    order = {"BREAKOUT": 0, "SQUEEZE": 1, "VCP": 2}
    results.sort(key=lambda x: order.get(x["signalType"], 9))

    payload = {
        "market": market
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stocks": results,
        "sectors": sectors,
        "sectorSummary": sector_summary,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"완료! 종목 {len(results)}개 / 섹터 {len(sectors)}개 → data.json 저장됨")

if __name__ == "__main__":
    main()
