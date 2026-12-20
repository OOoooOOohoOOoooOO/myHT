import json
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

# 미장 주도주 유니버스 (AI·반도체 / 우주 / 원전·전력 / 빅테크·로봇)
WATCHLIST = [
    # AI & 빅테크
    ("NVDA", "NASDAQ", "NVIDIA Corp."),
    ("PLTR", "NASDAQ", "Palantir Technologies"),
    ("TSLA", "NASDAQ", "Tesla Inc."),
    ("AMZN", "NASDAQ", "Amazon.com Inc."),
    ("MSFT", "NASDAQ", "Microsoft Corp."),
    ("META", "NASDAQ", "Meta Platforms"),
    # 반도체 & 광통신
    ("QCOM", "NASDAQ", "Qualcomm Inc."),
    ("AMD",  "NASDAQ", "Advanced Micro Devices"),
    ("AVGO", "NASDAQ", "Broadcom Inc."),
    ("NVTS", "NASDAQ", "Navitas Semiconductor"),
    ("POET", "NASDAQ", "POET Technologies"),
    # 우주·항공
    ("RKLB", "NASDAQ", "Rocket Lab USA"),
    ("SATL", "NASDAQ", "Satellogic Inc."),
    ("RDW",  "NYSE",   "Redwire Corp."),
    ("JOBY", "NYSE",   "Joby Aviation"),
    # 원전·전력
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

def analyze_stock(ticker, exchange, name):
    df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 130:
        return None

    # 멀티인덱스 컬럼 방지
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df['Close']
    high = df['High']
    low = df['Low']
    vol = df['Volume']

    # 이동평균선
    ema8 = close.ewm(span=8, adjust=False).mean()
    ema21 = close.ewm(span=21, adjust=False).mean()
    ema55 = close.ewm(span=55, adjust=False).mean()
    trend_up = (close.iloc[-1] > ema55.iloc[-1]) and (ema21.iloc[-1] > ema55.iloc[-1])

    # ATR & 변동성 비율(%)
    atr14 = calc_atr(df, 14)
    atr_ratio = (atr14 / close) * 100
    cur_atr_pct = round(float(atr_ratio.iloc[-1]), 2)

    # 거래량 평균
    vol_avg20 = vol.rolling(20).mean()
    vol_spike = vol.iloc[-1] > vol_avg20.iloc[-1] * 1.4

    # 볼린저밴드 스퀴즈 (120일 하위 20%)
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_width = ((bb_mid + 2 * bb_std) - (bb_mid - 2 * bb_std)) / bb_mid * 100
    sqz_thresh = bb_width.rolling(120).quantile(0.20)
    in_squeeze = bool(bb_width.iloc[-1] <= sqz_thresh.iloc[-1])

    # VCP 수축 (정배열 + 변동성 축소 + 거래량 감소)
    in_vcp = bool(
        trend_up
        and atr_ratio.iloc[-1] < atr_ratio.rolling(20).mean().iloc[-1] * 0.85
        and vol.iloc[-1] < vol_avg20.iloc[-1] * 0.85
    )

    # 최근 10일 내 스퀴즈/VCP 이력 + 20일 고점 돌파
    recent_sqz_vcp = bool(
        ((bb_width <= sqz_thresh) | (atr_ratio < atr_ratio.rolling(20).mean() * 0.85)).iloc[-11:-1].any()
    )
    prev_high20 = high.iloc[-21:-1].max()
    is_breakout = bool(trend_up and close.iloc[-1] > prev_high20 and vol_spike and recent_sqz_vcp)

    # 시그널 분류
    if is_breakout:
        signal, sig_type, badge = "돌파 진입", "BREAKOUT", "badge-green"
    elif in_squeeze:
        signal, sig_type, badge = "BB 스퀴즈", "SQUEEZE", "badge-amber"
    elif in_vcp:
        signal, sig_type, badge = "VCP 형성", "VCP", "badge-slate"
    else:
        return None  # 조건 미달 종목은 제외

    # ATR% 기반 손절 모드 자동 추천
    if cur_atr_pct >= 4.0:
        rec_mode = 10
        rec_reason = f"변동성(ATR {cur_atr_pct}%)이 커서 -5%는 휩소 위험 → 비중 50%(-10% 손절) 추천"
    else:
        rec_mode = 5
        rec_reason = f"변동성(ATR {cur_atr_pct}%)이 낮아 20일선 이탈 기준 -5% 칼손절 적합"

    price = round(float(close.iloc[-1]), 2)
    prev_close = float(close.iloc[-2])
    chg_pct = (price - prev_close) / prev_close * 100
    chg_str = f"{chg_pct:+.2f}%"

    return {
        "symbol": f"{exchange}:{ticker}",
        "ticker": ticker,
        "name": name,
        "price": price,
        "chg": chg_str,
        "signal": signal,
        "signalType": sig_type,
        "badgeClass": badge,
        "elapsed": "최근 마감 기준",
        "atrPct": cur_atr_pct,
        "recMode": rec_mode,
        "recReason": rec_reason,
    }

def main():
    results = []
    for ticker, exch, name in WATCHLIST:
        try:
            row = analyze_stock(ticker, exch, name)
            if row:
                results.append(row)
        except Exception as e:
            print(f"[Skip] {ticker}: {e}")

    # 돌파 진입 -> BB 스퀴즈 -> VCP 순 정렬
    order = {"BREAKOUT": 0, "SQUEEZE": 1, "VCP": 2}
    results.sort(key=lambda x: order.get(x["signalType"], 9))

    payload = {
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stocks": results,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"완료! 총 {len(results)}개 종목 포착 → data.json 저장됨")

if __name__ == "__main__":
    main()
