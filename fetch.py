import re
from io import StringIO
import sqlite3
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from bs4 import BeautifulSoup

TZ = ZoneInfo("Asia/Taipei")
DB = Path("data/etf_holdings.db")
ETF_CODES = ["0056", "00878", "00919", "00933B"]
BASE = "https://www.moneydj.com/etf/x/Basic/Basic0007.xdjhtm?etfid={}.TW"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ETFHoldingsMonitor/1.0)"}

def clean_num(value):
    if pd.isna(value):
        return None
    s = str(value).replace(",", "").replace("%", "").strip()
    if s in ("", "-", "N/A", "nan"):
        return None
    try:
        return float(s)
    except ValueError:
        return None

def parse_one(etf):
    url = BASE.format(etf)
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True)

    # 抓取「持股明細」區塊的資料日期，避免誤用產業分布日期
    match = re.search(r"持股明細\s*資料日期[：:]\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})", text)
    if not match:
        match = re.search(r"持股明細.{0,100}?資料日期[：:]\s*(\d{4})/(\d{1,2})/(\d{1,2})", text)
    if not match:
        raise ValueError(f"{etf}: 找不到持股明細資料日期，可能來源頁面格式已變更")
    report_date = f"{int(match.group(1)):04d}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"

    tables = pd.read_html(StringIO(response.text))
    chosen = None
    for table in tables:
        cols = [str(c) for c in table.columns]
        joined = " ".join(cols)
        if "個股名稱" in joined and "投資比例" in joined:
            chosen = table.copy()
            break
    if chosen is None:
        # pandas 可能將欄名放在第一列
        for table in tables:
            if table.shape[1] >= 3:
                first = " ".join(map(str, table.iloc[0].tolist()))
                if "個股名稱" in first and "投資比例" in first:
                    table.columns = table.iloc[0]
                    chosen = table.iloc[1:].copy()
                    break
    if chosen is None:
        raise ValueError(f"{etf}: 找不到持股明細表格")

    # 正規化欄名
    chosen.columns = [str(c).strip() for c in chosen.columns]
    name_col = next((c for c in chosen.columns if "個股名稱" in c or "持股名稱" in c), None)
    weight_col = next((c for c in chosen.columns if "投資比例" in c or "比例" in c), None)
    qty_col = next((c for c in chosen.columns if "持有股數" in c or "持有數量" in c), None)
    if not name_col or not weight_col:
        raise ValueError(f"{etf}: 持股表格欄位辨識失敗：{list(chosen.columns)}")

    rows = []
    for _, row in chosen.iterrows():
        raw_name = str(row.get(name_col, "")).strip()
        if not raw_name or raw_name.lower() == "nan":
            continue
        # 例如：中信金(2891.TW)；債券則保留完整債券名稱
        ticker_match = re.search(r"\(([A-Z0-9.]+)\)", raw_name)
        ticker = ticker_match.group(1).replace(".TW", "") if ticker_match else ""
        asset_name = re.sub(r"\([A-Z0-9.]+\)", "", raw_name).strip()
        weight = clean_num(row.get(weight_col))
        quantity = clean_num(row.get(qty_col)) if qty_col else None
        if weight is None:
            continue
        rows.append({
            "etf": etf,
            "report_date": report_date,
            "rank": len(rows) + 1,
            "asset_name": asset_name,
            "ticker": ticker or asset_name,
            "weight": weight,
            "quantity": quantity,
            "asset_type": "bond" if etf == "00933B" else "equity",
            "source_url": url,
            "captured_at": datetime.now(TZ).isoformat(timespec="seconds"),
        })
    if not rows:
        raise ValueError(f"{etf}: 解析後沒有持股資料")
    return rows

def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS holdings (
            etf TEXT NOT NULL,
            report_date TEXT NOT NULL,
            rank INTEGER NOT NULL,
            asset_name TEXT NOT NULL,
            ticker TEXT NOT NULL,
            weight REAL,
            quantity REAL,
            asset_type TEXT,
            source_url TEXT,
            captured_at TEXT,
            PRIMARY KEY (etf, report_date, asset_name)
        )
        """)

def main():
    init_db()
    success, errors = 0, []
    with sqlite3.connect(DB) as con:
        for etf in ETF_CODES:
            try:
                rows = parse_one(etf)
                con.executemany("""
                    INSERT OR REPLACE INTO holdings
                    (etf, report_date, rank, asset_name, ticker, weight, quantity,
                     asset_type, source_url, captured_at)
                    VALUES (:etf, :report_date, :rank, :asset_name, :ticker, :weight,
                            :quantity, :asset_type, :source_url, :captured_at)
                """, rows)
                success += 1
                print(f"[OK] {etf}: {len(rows)} rows, date={rows[0]['report_date']}")
            except Exception as exc:
                errors.append(f"{etf}: {exc}")
                print(f"[ERROR] {etf}: {exc}")
    print(f"完成：成功 {success}/{len(ETF_CODES)} 檔")
    if errors:
        print("\n".join(errors))
    if success == 0:
        raise SystemExit("全部 ETF 抓取失敗；請檢查網路或來源頁面格式。")

if __name__ == "__main__":
    main()
