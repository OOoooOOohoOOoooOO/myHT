import json
import urllib.request
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

# SPDR 11개 섹터 ETF + 섹터별 대표 주도주 (1~2등 섹터 자동 편입)
SPDR_SECTORS = [
    ("XLK",  "기술",         "AMEX", ["AAPL", "MSFT", "NVDA", "AVGO", "ORCL"]),
    ("XLC",  "커뮤니케이션", "AMEX", ["META", "GOOGL", "NFLX", "TMUS"]),
    ("XLY",  "임의소비재",   "AMEX", ["AMZN", "TSLA", "HD", "BKNG"]),
    ("XLI",  "산업재",       "AMEX", ["GE", "CAT", "ETN", "LMT", "RTX"]),
    ("XLF",  "금융",         "AMEX", ["JPM", "BRK-B", "V", "MA", "GS"]),
    ("XLV",  "헬스케어",     "AMEX", ["LLY", "UNH", "JNJ", "ISRG"]),
    ("XLP",  "필수소비재",   "AMEX", ["COST", "WMT", "PG", "KO"]),
    ("XLRE", "부동산",       "AMEX", ["PLD", "AMT", "EQIX", "O"]),
    ("XLU",  "유틸리티",     "AMEX", ["NEE", "CEG", "VST", "SO"]),
    ("XLB",  "소재",         "AMEX", ["LIN", "FCX", "NEM", "SHW"]),
    ("XLE",  "에너지",       "AMEX", ["XOM", "CVX", "COP", "SLB"]),
]

# 트렌디 테마 풀 (AI·반도체 / 사이버보안 / 우주·드론 / 원전·전력 / 크립토 / 방산·바이오)
TRENDY_POOL = [
    # AI & 빅테크
    ("NVDA", "NASDAQ", "NVIDIA Corp.", "AI·반도체"),
    ("PLTR", "NASDAQ", "Palantir Technologies", "AI·소프트웨어"),
    ("TSLA", "NASDAQ", "Tesla Inc.", "자율주행·로봇"),
    ("AMZN", "NASDAQ", "Amazon.com Inc.", "빅테크"),
    ("MSFT", "NASDAQ", "Microsoft Corp.", "빅테크"),
    ("META", "NASDAQ", "Meta Platforms", "빅테크"),
    ("ANET", "NYSE",   "Arista Networks", "AI·네트워크"),
    ("VRT",  "NYSE",   "Vertiv Holdings", "AI·데이터센터"),
    ("SMCI", "NASDAQ", "Super Micro Computer", "AI·서버"),
    # 반도체 & 광통신
    ("QCOM", "NASDAQ", "Qualcomm Inc.", "반도체"),
    ("AMD",  "NASDAQ", "Advanced Micro Devices", "반도체"),
    ("AVGO", "NASDAQ", "Broadcom Inc.", "반도체"),
    ("NVTS", "NASDAQ", "Navitas Semiconductor", "전력반도체"),
    ("POET", "NASDAQ", "POET Technologies", "광통신"),
    # 사이버보안
    ("CRWD", "NASDAQ", "CrowdStrike Holdings", "사이버보안"),
    ("PANW", "NASDAQ", "Palo Alto Networks", "사이버보안"),
    ("ZS",   "NASDAQ", "Zscaler Inc.", "사이버보안"),
    ("FTNT", "NASDAQ", "Fortinet Inc.", "사이버보안"),
    # 우주·항공·드론
    ("RKLB", "NASDAQ", "Rocket Lab USA", "우주·항공"),
    ("ASTS", "NASDAQ", "AST SpaceMobile", "우주·통신"),
    ("SATL", "NASDAQ", "Satellogic Inc.", "우주·위성"),
    ("RDW",  "NYSE",   "Redwire Corp.", "우주·인프라"),
    ("JOBY", "NYSE",   "Joby Aviation", "드론·UAM"),
    ("ACHR", "NYSE",   "Archer Aviation", "드론·UAM"),
    ("KTOS", "NASDAQ", "Kratos Defense", "드론·방산"),
    # 원전·전력
    ("SMR",  "NYSE",   "NuScale Power", "원전"),
    ("OKLO", "NYSE",   "Oklo Inc.", "원전"),
    ("LEU",  "NYSE",   "Centrus Energy", "원전"),
    ("VST",  "NYSE",   "Vistra Corp.", "전력"),
    ("CEG",  "NASDAQ", "Constellation Energy", "원전·전력"),
    # 크립토·핀테크
    ("MSTR", "NASDAQ", "MicroStrategy", "크립토"),
    ("COIN", "NASDAQ", "Coinbase Global", "크립토"),
    ("HOOD", "NASDAQ", "Robinhood Markets", "핀테크·크립토"),
    # 방산·바이오
    ("LMT",  "NYSE",   "Lockheed Martin", "방산"),
    ("RTX",  "NYSE",   "RTX Corp.", "방산"),
    ("LLY",  "NYSE",   "Eli Lilly", "바이오·비만"),
    ("ISRG", "NASDAQ", "Intuitive Surgical", "의료로봇"),
]

def calc_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(period).mean()

def fetch_cnn_fear_greed():
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        fg = data["fear_and_greed"]
        return round(float(fg["score"])), round(float(fg["previous_close"]))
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
        "maStatus": "50·200일선 위" if (above_50 and above_200) else ("50일선 아래" if above_200 else "200일선 아래"),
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
    above50_count = 0
    for ticker, name, exch, leaders in SPDR_SECTORS:
        try:
            df = yf.download(ticker, period="4mo", interval="1d", progress=False, auto_adjust=True)
            if df.empty or len(df) < 51:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            close = df['Close']
            c_now = float(close.iloc[-1])
            c_1d = float(close.iloc[-2])
            c_20d = float(close.iloc[-21])
            ma50 = float(close.rolling(50).mean().iloc[-1])
            if c_now > ma50:
                above50_count += 1
            chg1 = (c_now - c_1d) / c_1d * 100
            chg20 = (c_now - c_20d) / c_20d * 100
            sectors.append({
                "ticker": ticker,
                "name": name,
                "exch": exch,
                "leaders": leaders,
                "chg1dVal": round(chg1, 2),
                "chg20dVal": round(chg20, 2),
                "chg1d": f"{chg1:+.2f}%",
                "chg20d": f"{chg20:+.2f}%",
            })
        except Exception as e:
            print(f"[Sector Skip] {ticker}: {e}")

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

    clean_sectors = [{k: v for k, v in s.items() if k != "leaders"} for s in by_20d]
    top2_tickers = []
    for s in by_20d[:2]:
        for t in s["leaders"]:
            exch_guess = "NYSE" if t in ["BRK-B","V","MA","GS","JPM","JNJ","UNH","LLY","HD","CAT","ETN","LMT","RTX","GE","KO","PG","WMT","XOM","CVX","COP","SLB","O","PLD","NEE","SO","FCX","NEM","SHW"] else "NASDAQ"
            top2_tickers.append((t, exch_guess, t, f"1·2등섹터({s['name']})"))

    breadth_pct = round(above50_count / len(sectors) * 100) if sectors else 50
    return clean_sectors, summary, top2_tickers, breadth_pct

def analyze_stock(ticker, exchange, name, theme):
    df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 130:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df['Close']
    high = df['High']
    vol = df['Volume']

    price = float(close.iloc[-1])
    prev_close = float(close.iloc[-2])
    chg_pct = (price - prev_close) / prev_close * 100

    # 거래대금(달러)
    dollar_vol = close * vol
    avg_dvol20 = float(dollar_vol.rolling(20).mean().iloc[-1])
    today_dvol = float(dollar_vol.iloc[-1])
    dvol_ratio = today_dvol / avg_dvol20 if avg_dvol20 > 0 else 0
    is_hot_money = (today_dvol >= 20_000_000) and (dvol_ratio >= 1.5)
    is_warm_money = (today_dvol >= 15_000_000) and (dvol_ratio >= 1.2)

    # 추세 / 200일선
    ema21 = close.ewm(span=21, adjust=False).mean()
    ema55 = close.ewm(span=55, adjust=False).mean()
    ma200 = close.rolling(200).mean().iloc[-1] if len(df) >= 200 else close.rolling(120).mean().iloc[-1]
    above_200 = bool(price > float(ma200))
    trend_up = (price > float(ema55.iloc[-1])) and (float(ema21.iloc[-1]) > float(ema55.iloc[-1]))

    # ATR(%)
    atr14 = calc_atr(df, 14)
    atr_ratio = (atr14 / close) * 100
    cur_atr_pct = round(float(atr_ratio.iloc[-1]), 2)

    vol_avg20 = vol.rolling(20).mean()

    # 핵심 조건 (최근 3거래일 내 발생 여부까지 풍성하게 체크)
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_width = ((bb_mid + 2 * bb_std) - (bb_mid - 2 * bb_std)) / bb_mid * 100
    sqz_thresh = bb_width.rolling(120).quantile(0.25)
    in_squeeze = bool((bb_width <= sqz_thresh).iloc[-3:].any())

    atr_ma20 = atr_ratio.rolling(20).mean()
    in_vcp = bool(trend_up and ((atr_ratio < atr_ma20 * 0.90) & (vol < vol_avg20 * 0.90)).iloc[-3:].any())

    prev_high20 = float(high.iloc[-21:-1].max())
    near_high20 = bool(price >= prev_high20 * 0.97)  # 20일 고점 -3% 이내 (돌파 직전)
    is_breakout = bool(trend_up and (price > prev_high20) and (float(vol.iloc[-1]) > float(vol_avg20.iloc[-1]) * 1.25))

    # 태그 & 점수
    tags = []
    if is_breakout:   tags.append("돌파")
    elif near_high20: tags.append("고점근접")
    if in_squeeze:    tags.append("BB스퀴즈")
    if in_vcp:        tags.append("VCP")
    if is_hot_money:  tags.append("수급폭발")
    elif is_warm_money: tags.append("수급유입")
    if above_200:     tags.append("200일선↑")

    core_count = int(is_breakout) + int(in_squeeze) + int(in_vcp)
    is_top_pick = (core_count >= 2 and above_200) or (is_breakout and is_hot_money and above_200)

    # 풍성한 포착 기준: 핵심 조건 1개 이상 OR 고점근접+정배열 OR 수급유입
    if core_count == 0 and not (near_high20 and trend_up) and not is_warm_money:
        return None

    # 대표 시그널 분류
    if is_top_pick:
        signal, sig_type, badge = "★ TOP 추천", "TOPPICK", "badge-green"
    elif is_breakout:
        signal, sig_type, badge = "돌파 진입", "BREAKOUT", "badge-green"
    elif in_squeeze:
        signal, sig_type, badge = "BB 스퀴즈", "SQUEEZE", "badge-amber"
    elif in_vcp:
        signal, sig_type, badge = "VCP 형성", "VCP", "badge-slate"
    elif near_high20 and trend_up:
        signal, sig_type, badge = "돌파 직전", "BREAKOUT", "badge-slate"
    else:
        signal, sig_type, badge = "수급 유입", "TREND", "badge-amber"

    if cur_atr_pct >= 4.0:
        rec_mode = 10
        rec_reason = f"[{theme}] 변동성(ATR {cur_atr_pct}%) 큼 → 비중 50%(-10% 손절) 추천"
    else:
        rec_mode = 5
        rec_reason = f"[{theme}] 변동성(ATR {cur_atr_pct}%) 낮음 → -5% 칼손절 적합"

    # 정렬용 종합 점수
    score = (10 if is_top_pick else 0) + (core_count * 3) + (2 if is_hot_money else 0) + (1 if is_warm_money else 0) + (1 if above_200 else 0)

    return {
        "symbol": f"{exchange}:{ticker}",
        "ticker": ticker,
        "name": f"{name} · {theme}",
        "price": round(price, 2),
        "chg": f"{chg_pct:+.2f}%",
        "signal": signal,
        "signalType": sig_type,
        "badgeClass": badge,
        "elapsed": "최근 마감",
        "atrPct": cur_atr_pct,
        "recMode": rec_mode,
        "recReason": rec_reason,
        "confluence": core_count,
        "isTopPick": is_top_pick,
        "hotMoney": is_hot_money,
        "tags": tags,
        "dvolRatio": round(dvol_ratio, 2),
        "score": score,
    }

def main():
    spy = fetch_index_info("SPY")
    qqq = fetch_index_info("QQQ")
    vix = fetch_vix()
    fg_score, fg_prev = fetch_cnn_fear_greed()
    sectors, sector_summary, top2_leaders, breadth_pct = fetch_sectors()

    seen = set()
    universe = []
    for item in TRENDY_POOL + top2_leaders:
        if item[0] not in seen:
            seen.add(item[0])
            universe.append(item)

    results = []
    for ticker, exch, name, theme in universe:
        try:
            row = analyze_stock(ticker, exch, name, theme)
            if row:
                results.append(row)
        except Exception as e:
            print(f"[Skip] {ticker}: {e}")

    # 타이트한 추천(TOP 추천) -> 종합 점수 -> 거래대금 비율 순으로 최상단 정렬
    results.sort(key=lambda x: (int(x["isTopPick"]), x["score"], x["dvolRatio"]), reverse=True)

    payload = {
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "market": {
            "spy": spy,
            "qqq": qqq,
            "vix": vix,
            "fearGreed": {"score": fg_score, "prev": fg_prev} if fg_score is not None else None,
            "breadthPct": breadth_pct,
        },
        "stocks": results,
        "sectors": sectors,
        "sectorSummary": sector_summary,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    top_cnt = sum(1 for r in results if r["isTopPick"])
    print(f"완료! 전체 포착 {len(results)}개 (★ TOP 추천 {top_cnt}개) / 섹터 {len(sectors)}개 → data.json 저장됨")

if __name__ == "__main__":
    main()
