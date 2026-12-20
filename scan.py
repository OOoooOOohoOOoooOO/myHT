import json
import urllib.request
from datetime import datetime
import pandas as pd
import yfinance as yf

# ==========================================
# 1. 미장 (US) - SPDR 11개 섹터 & 핵심 테마 보완 풀
# ==========================================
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

# S&P 500 / 나스닥 100에 없을 수 있는 핵심 테마 주도주 보완
US_EXTRA_THEMES = {
    "RKLB": ("NASDAQ", "우주·항공"),
    "ASTS": ("NASDAQ", "우주·통신"),
    "RDW":  ("NYSE",   "우주·인프라"),
    "JOBY": ("NYSE",   "드론·UAM"),
    "SMR":  ("NYSE",   "원전"),
    "OKLO": ("NYSE",   "원전"),
    "LEU":  ("NYSE",   "원전"),
    "VRT":  ("NYSE",   "AI·데이터센터"),
    "HOOD": ("NASDAQ", "핀테크·크립토"),
    "MSTR": ("NASDAQ", "크립토"),
    "COIN": ("NASDAQ", "크립토"),
}

# ==========================================
# 2. 국장 (KRX) - 시총 상위 우량 주도주
# ==========================================
KR_POOL = [
    ("005930.KS", "KRX:005930", "삼성전자",          "반도체"),
    ("000660.KS", "KRX:000660", "SK하이닉스",        "반도체·HBM"),
    ("042700.KS", "KRX:042700", "한미반도체",        "반도체장비"),
    ("011790.KS", "KRX:011790", "SKC",               "유리기판"),
    ("005380.KS", "KRX:005380", "현대차",            "자동차"),
    ("000270.KS", "KRX:000270", "기아",              "자동차"),
    ("012330.KS", "KRX:012330", "현대모비스",        "자동차·로봇"),
    ("012450.KS", "KRX:012450", "한화에어로스페이스","방산"),
    ("034020.KS", "KRX:034020", "두산에너빌리티",    "원전"),
    ("207940.KS", "KRX:207940", "삼성바이오로직스",  "바이오"),
    ("068270.KS", "KRX:068270", "셀트리온",          "바이오"),
    ("373220.KS", "KRX:373220", "LG에너지솔루션",    "2차전지"),
    ("035420.KS", "KRX:035420", "NAVER",             "AI·플랫폼"),
    ("105560.KS", "KRX:105560", "KB금융",            "금융"),
]

# ==========================================
# 3. 크립토 (Crypto) - 메이저·상위 유동성 코인
# ==========================================
CRYPTO_POOL = [
    ("BTC-USD",      "BINANCE:BTCUSDT",  "Bitcoin (BTC)",   "대장"),
    ("ETH-USD",      "BINANCE:ETHUSDT",  "Ethereum (ETH)",  "메이저"),
    ("SOL-USD",      "BINANCE:SOLUSDT",  "Solana (SOL)",    "메이저"),
    ("XRP-USD",      "BINANCE:XRPUSDT",  "XRP (XRP)",       "메이저"),
    ("DOGE-USD",     "BINANCE:DOGEUSDT", "Dogecoin (DOGE)", "밈·메이저"),
    ("ADA-USD",      "BINANCE:ADAUSDT",  "Cardano (ADA)",   "메이저알트"),
    ("AVAX-USD",     "BINANCE:AVAXUSDT", "Avalanche (AVAX)","메이저알트"),
    ("LINK-USD",     "BINANCE:LINKUSDT", "Chainlink (LINK)","오라클"),
    ("SUI20947-USD", "BINANCE:SUIUSDT",  "Sui (SUI)",       "레이어1"),
]

def get_us_universe():
    """위키피디아에서 S&P 500 + 나스닥 100 명단 자동 수집 (실패 시 기본 대형주 풀 사용)"""
    universe = {}  # ticker -> (exchange, name, theme)
    try:
        # S&P 500
        sp500_tables = pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")
        sp_df = sp500_tables[0]
        for _, row in sp_df.iterrows():
            t = str(row["Symbol"]).replace(".", "-").strip()
            name = str(row["Security"]).strip()
            sector = str(row["GICS Sector"]).strip()
            universe[t] = ("NYSE", name, sector)
    except Exception as e:
        print(f"[S&P500 Fetch Skip] {e}")

    try:
        # 나스닥 100
        ndq_tables = pd.read_html("https://en.wikipedia.org/wiki/Nasdaq-100")
        for tbl in ndq_tables:
            if "Ticker" in tbl.columns and "Company" in tbl.columns:
                for _, row in tbl.iterrows():
                    t = str(row["Ticker"]).replace(".", "-").strip()
                    name = str(row["Company"]).strip()
                    universe[t] = ("NASDAQ", name, "나스닥100")
                break
    except Exception as e:
        print(f"[NDQ100 Fetch Skip] {e}")

    # 위키피디아 접속 실패 대비 최소 안전망
    if len(universe) < 50:
        for t in ["NVDA","AAPL","MSFT","AMZN","META","GOOGL","TSLA","AVGO","PLTR","AMD","QCOM","CRWD","PANW","FTNT","ANET","LLY","ISRG","JPM","V","MA","LMT","RTX","VST","CEG"]:
            universe[t] = ("NASDAQ", t, "대형주")

    # 핵심 테마 주도주 보완
    for t, (exch, theme) in US_EXTRA_THEMES.items():
        if t not in universe:
            universe[t] = (exch, t, theme)

    return universe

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
    except Exception:
        return None, None

def fetch_index_info(ticker):
    df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True)
    if df.empty or len(df) < 51:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df["Close"].dropna()
    if len(close) < 51:
        return None
    c_now = float(close.iloc[-1])
    c_prev = float(close.iloc[-2])
    ma50 = float(close.rolling(50).mean().iloc[-1])
    ma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else ma50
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
    close = df["Close"].dropna()
    v_now = float(close.iloc[-1])
    v_prev = float(close.iloc[-2])
    diff = v_now - v_prev
    pct = (diff / v_prev) * 100 if v_prev else 0
    badge, bcls = ("안정", "badge-green") if v_now < 15 else (("보통·안정", "badge-amber") if v_now < 20 else (("주의", "badge-amber") if v_now < 30 else ("공포", "badge-red")))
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
    for ticker, name, exch in SPDR_SECTORS:
        try:
            df = yf.download(ticker, period="4mo", interval="1d", progress=False, auto_adjust=True)
            if df.empty or len(df) < 51:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            close = df['Close'].dropna()
            c_now, c_1d, c_20d = float(close.iloc[-1]), float(close.iloc[-2]), float(close.iloc[-21])
            ma50 = float(close.rolling(50).mean().iloc[-1])
            if c_now > ma50:
                above50_count += 1
            chg1 = (c_now - c_1d) / c_1d * 100
            chg20 = (c_now - c_20d) / c_20d * 100
            sectors.append({
                "ticker": ticker, "name": name, "exch": exch,
                "chg1dVal": round(chg1, 2), "chg20dVal": round(chg20, 2),
                "chg1d": f"{chg1:+.2f}%", "chg20d": f"{chg20:+.2f}%",
            })
        except Exception:
            pass
    by_1d = sorted(sectors, key=lambda x: x["chg1dVal"], reverse=True)
    by_20d = sorted(sectors, key=lambda x: x["chg20dVal"], reverse=True)
    summary = {
        "1d":  {"strong": [f"{s['name']} ({s['chg1d']})" for s in by_1d[:3]],  "weak": [f"{s['name']} ({s['chg1d']})" for s in by_1d[-3:][::-1]]},
        "20d": {"strong": [f"{s['name']} ({s['chg20d']})" for s in by_20d[:3]], "weak": [f"{s['name']} ({s['chg20d']})" for s in by_20d[-3:][::-1]]},
    }
    breadth_pct = round(above50_count / len(sectors) * 100) if sectors else 50
    return by_20d, summary, breadth_pct

def analyze_df(df, tv_symbol, display_ticker, name, theme, market_type="us"):
    df = df.dropna(subset=["Close", "High", "Low", "Volume"])
    if len(df) < 60:
        return None
    close, high, vol = df['Close'], df['High'], df['Volume']
    price = float(close.iloc[-1])
    prev_close = float(close.iloc[-2])
    chg_pct = (price - prev_close) / prev_close * 100

    # 유동성 체크 (미장은 하루 평균 거래대금 5,000만 달러 이상만)
    dollar_vol = close * vol
    avg_dvol20 = float(dollar_vol.rolling(20).mean().iloc[-1])
    today_dvol = float(dollar_vol.iloc[-1])
    if market_type == "us" and avg_dvol20 < 50_000_000:
        return None

    dvol_ratio = today_dvol / avg_dvol20 if avg_dvol20 > 0 else 0
    is_hot_money = dvol_ratio >= 1.5
    is_warm_money = dvol_ratio >= 1.2

    ema21 = close.ewm(span=21, adjust=False).mean()
    ema55 = close.ewm(span=55, adjust=False).mean()
    ma_len = 200 if len(df) >= 200 else 60
    ma_ref = float(close.rolling(ma_len).mean().iloc[-1])
    above_200 = price > ma_ref
    trend_up = (price > float(ema55.iloc[-1])) and (float(ema21.iloc[-1]) > float(ema55.iloc[-1]))

    atr14 = calc_atr(df, 14)
    atr_ratio = (atr14 / close) * 100
    cur_atr_pct = round(float(atr_ratio.iloc[-1]), 2)

    vol_avg20 = vol.rolling(20).mean()
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_width = ((bb_mid + 2 * bb_std) - (bb_mid - 2 * bb_std)) / bb_mid * 100
    sqz_thresh = bb_width.rolling(min(120, len(df)-20)).quantile(0.25)
    in_squeeze = bool((bb_width <= sqz_thresh).iloc[-3:].any())

    atr_ma20 = atr_ratio.rolling(20).mean()
    in_vcp = bool(trend_up and ((atr_ratio < atr_ma20 * 0.90) & (vol < vol_avg20 * 0.90)).iloc[-3:].any())

    prev_high20 = float(high.iloc[-21:-1].max())
    near_high20 = price >= prev_high20 * 0.97
    is_breakout = bool(trend_up and (price > prev_high20) and (float(vol.iloc[-1]) > float(vol_avg20.iloc[-1]) * 1.25))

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

    # 미장은 500개 풀이라 타이트하게 필터링 (TOP 추천 + 핵심 조건 일치 + 돌파 직전 정배열)
    if market_type == "us" and core_count == 0 and not (near_high20 and trend_up and is_warm_money):
        return None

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
    elif is_warm_money:
        signal, sig_type, badge = "수급 유입", "TREND", "badge-amber"
    else:
        signal, sig_type, badge = "관심 유지", "TREND", "badge-slate"

    rec_mode = 10 if cur_atr_pct >= 4.0 else 5
    rec_reason = (f"[{theme}] 변동성(ATR {cur_atr_pct}%) 큼 → 비중 50%(-10% 손절) 추천"
                  if rec_mode == 10 else f"[{theme}] 변동성(ATR {cur_atr_pct}%) 낮음 → -5% 칼손절 적합")
    score = (10 if is_top_pick else 0) + (core_count * 3) + (2 if is_hot_money else 0) + (1 if is_warm_money else 0) + (1 if above_200 else 0)

    return {
        "symbol": tv_symbol,
        "ticker": display_ticker,
        "name": f"{name} · {theme}",
        "price": round(price, 0 if market_type == "kr" else (4 if price < 1 else 2)),
        "chg": f"{chg_pct:+.2f}%",
        "signal": signal,
        "signalType": sig_type,
        "badgeClass": badge,
        "elapsed": "최근 마감" if market_type != "crypto" else "24H 실시간",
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
    sectors, sector_summary, breadth_pct = fetch_sectors()

    # 1. 미장 (S&P 500 + 나스닥 100 + 핵심 테마) 배치 다운로드
    us_universe = get_us_universe()
    us_tickers = list(us_universe.keys())
    print(f"미장 스캔 대상: {len(us_tickers)}개")

    us_results = []
    batch_size = 100
    for i in range(0, len(us_tickers), batch_size):
        chunk = us_tickers[i:i+batch_size]
        try:
            data = yf.download(chunk, period="1y", interval="1d", group_by="ticker", progress=False, auto_adjust=True, threads=True)
            for t in chunk:
                try:
                    sub = data[t] if len(chunk) > 1 else data
                    exch, name, theme = us_universe[t]
                    row = analyze_df(sub, f"{exch}:{t}", t, name, theme, "us")
                    if row:
                        us_results.append(row)
                except Exception:
                    pass
        except Exception as e:
            print(f"[Batch Skip] {e}")

    us_results.sort(key=lambda x: (int(x["isTopPick"]), x["score"], x["dvolRatio"]), reverse=True)
    # 너무 길어지지 않도록 상위 60개만 엄선 저장
    us_results = us_results[:60]

    # 2. 국장 (시총 상위 우량 주도주)
    kospi = fetch_index_info("^KS11")
    kosdaq = fetch_index_info("^KQ11")
    usdkrw = fetch_index_info("KRW=X")
    kr_results = []
    for yf_t, tv_sym, name, theme in KR_POOL:
        try:
            sub = yf.download(yf_t, period="1y", interval="1d", progress=False, auto_adjust=True)
            if isinstance(sub.columns, pd.MultiIndex):
                sub.columns = sub.columns.get_level_values(0)
            row = analyze_df(sub, tv_sym, name, yf_t, theme, "kr")
            if row:
                kr_results.append(row)
        except Exception:
            pass
    kr_results.sort(key=lambda x: (int(x["isTopPick"]), x["score"], x["dvolRatio"]), reverse=True)

    # 3. 크립토 (메이저·상위 유동성)
    crypto_results = []
    for yf_t, tv_sym, name, theme in CRYPTO_POOL:
        try:
            sub = yf.download(yf_t, period="1y", interval="1d", progress=False, auto_adjust=True)
            if isinstance(sub.columns, pd.MultiIndex):
                sub.columns = sub.columns.get_level_values(0)
            row = analyze_df(sub, tv_sym, name.split(" (")[0], name, theme, "crypto")
            if row:
                crypto_results.append(row)
        except Exception:
            pass
    crypto_results.sort(key=lambda x: (int(x["isTopPick"]), x["score"], x["dvolRatio"]), reverse=True)

    payload = {
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "market": {
            "spy": spy, "qqq": qqq, "vix": vix,
            "fearGreed": {"score": fg_score, "prev": fg_prev} if fg_score is not None else None,
            "breadthPct": breadth_pct,
        },
        "stocks": us_results,
        "sectors": sectors,
        "sectorSummary": sector_summary,
        "kr": {"market": {"kospi": kospi, "kosdaq": kosdaq, "usdkrw": usdkrw}, "stocks": kr_results},
        "crypto": {"stocks": crypto_results},
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"완료! 미장 {len(us_results)} / 국장 {len(kr_results)} / 크립토 {len(crypto_results)} → data.json 저장됨")

if __name__ == "__main__":
    main()
