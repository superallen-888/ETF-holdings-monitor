import sqlite3
from pathlib import Path
from datetime import datetime
import pandas as pd
import streamlit as st
import plotly.express as px

DB = Path("data/etf_holdings.db")
ETF_NAMES = {
    "0056": "元大高股息",
    "00878": "國泰永續高股息",
    "00919": "群益台灣精選高息",
    "00933B": "國泰10年以上投資級金融債",
}

st.set_page_config(page_title="ETF 持股監控", page_icon="📊", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1200px;}
[data-testid="stMetric"] {background: rgba(128,128,128,.08); padding: 12px; border-radius: 12px;}
@media (max-width: 700px) {
  .block-container {padding-left: .8rem; padding-right: .8rem;}
  [data-testid="stDataFrame"] {font-size: 12px;}
}
</style>
""", unsafe_allow_html=True)

st.title("📊 ETF 前十大持股監控")
st.caption("追蹤 0056、00878、00919、00933B｜每日資料留存｜台灣時間")

def load_data():
    if not DB.exists():
        return pd.DataFrame()
    with sqlite3.connect(DB) as con:
        return pd.read_sql_query("SELECT * FROM holdings", con)

df = load_data()
if df.empty:
    st.warning("目前資料庫尚無持股快照。請先執行 `python fetch.py`，或使用下方重新抓取說明。")
    st.code("pip install -r requirements.txt\npython fetch.py\nstreamlit run app.py", language="bash")
    st.stop()

df["weight"] = pd.to_numeric(df["weight"], errors="coerce")
df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce")

with st.sidebar:
    st.header("篩選")
    selected = st.multiselect("選擇 ETF", list(ETF_NAMES), default=list(ETF_NAMES),
                              format_func=lambda x: f"{x}｜{ETF_NAMES[x]}")
    st.caption("資料來源：MoneyDJ 公開持股頁面；資料日期依來源公告。")
    st.markdown("[MoneyDJ ETF 持股狀況](https://www.moneydj.com/etf/x/Basic/Basic0007.xdjhtm?etfid=00878.TW)")
    st.markdown("[投信投顧公會 ETF 專區](https://www.sitca.org.tw/ROC/SITCA_ETF/etf-hub-basic.html)")

d = df[df["etf"].isin(selected)].copy()
latest_dates = d.groupby("etf")["report_date"].max().dropna()
c1, c2, c3 = st.columns(3)
c1.metric("追蹤 ETF", f"{len(selected)} 檔")
c2.metric("最新快照日期", latest_dates.max().strftime("%Y-%m-%d") if not latest_dates.empty else "—")
c3.metric("已保存資料列", f"{len(d):,}")

tab1, tab2, tab3, tab4 = st.tabs(["最新前十大", "跨 ETF 重疊", "持股權重趨勢", "資料狀態"])

with tab1:
    for etf in selected:
        x = d[d["etf"] == etf].copy()
        if x.empty:
            st.info(f"{etf} 尚無資料")
            continue
        latest = x["report_date"].max()
        x = x[x["report_date"] == latest].sort_values("weight", ascending=False).head(10)
        st.subheader(f"{etf}｜{ETF_NAMES[etf]}")
        st.caption(f"資料日期：{latest:%Y-%m-%d}｜資產類型：{'債券' if etf == '00933B' else '股票'}")
        show = x[["rank", "asset_name", "ticker", "weight", "quantity"]].copy()
        show.columns = ["排名", "標的名稱", "代號／識別碼", "權重(%)", "持有數量"]
        st.dataframe(show, hide_index=True, use_container_width=True)
        fig = px.bar(x.sort_values("weight"), x="weight", y="asset_name", orientation="h",
                     labels={"weight":"權重(%)","asset_name":"標的"}, title=f"{etf} 前十大權重")
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader("股票 ETF 共同持股")
    stocks = d[(d["etf"].isin(["0056", "00878", "00919"]))].copy()
    if stocks.empty:
        st.info("目前沒有可供比較的股票 ETF 資料。")
    else:
        latest_rows = []
        for etf in ["0056", "00878", "00919"]:
            xe = stocks[stocks["etf"] == etf]
            if not xe.empty:
                xe = xe[xe["report_date"] == xe["report_date"].max()]
                latest_rows.append(xe)
        if latest_rows:
            cur = pd.concat(latest_rows)
            pivot = cur.pivot_table(index=["ticker", "asset_name"], columns="etf",
                                    values="weight", aggfunc="first")
            pivot["持有 ETF 數"] = pivot.notna().sum(axis=1)
            pivot = pivot.sort_values(["持有 ETF 數"], ascending=False)
            pivot = pivot[pivot["持有 ETF 數"] >= 2]
            st.caption("只比較三檔台股股票 ETF；00933B 為債券 ETF，另列於最新前十大。")
            st.dataframe(pivot.reset_index(), hide_index=True, use_container_width=True)
            if not pivot.empty:
                st.bar_chart(pivot["持有 ETF 數"])

with tab3:
    st.subheader("單一標的歷史權重")
    choices = sorted(d["asset_name"].dropna().unique().tolist())
    target = st.selectbox("選擇標的", choices)
    trend = d[d["asset_name"] == target].sort_values("report_date")
    if not trend.empty:
        fig = px.line(trend, x="report_date", y="weight", color="etf", markers=True,
                      labels={"report_date":"資料日期","weight":"權重(%)","etf":"ETF"},
                      title=f"{target}｜歷史持股權重")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(trend[["etf","report_date","weight","quantity"]].rename(
            columns={"etf":"ETF","report_date":"資料日期","weight":"權重(%)","quantity":"持有數量"}),
            hide_index=True, use_container_width=True)

with tab4:
    st.subheader("各 ETF 最新資料狀態")
    status = []
    for etf in selected:
        xe = d[d["etf"] == etf]
        if xe.empty:
            status.append({"ETF": etf, "名稱": ETF_NAMES[etf], "資料日期": "尚無資料", "筆數": 0})
        else:
            status.append({"ETF": etf, "名稱": ETF_NAMES[etf],
                           "資料日期": xe["report_date"].max().strftime("%Y-%m-%d"),
                           "筆數": int((xe["report_date"] == xe["report_date"].max()).sum())})
    st.dataframe(pd.DataFrame(status), hide_index=True, use_container_width=True)
    st.caption("擷取時間是程式抓取時間；資料日期是來源網站公布日期。若兩者不同，以資料日期判斷持股新舊。")
    st.markdown("**更新方式**：在專案目錄執行 `python fetch.py`。部署到 GitHub 後，可啟用 `.github/workflows/daily.yml` 每個台灣交易日自動更新。")

st.divider()
st.caption("注意：持股揭露不是即時交易紀錄。相鄰揭露日的股數或權重變化，可能受到申購贖回、價格變動、匯率及基金調整影響，不等同基金經理人實際買賣。資料僅供研究參考。")
