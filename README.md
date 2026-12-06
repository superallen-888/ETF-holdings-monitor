# ETF 前十大持股監控

追蹤：0056、00878、00919、00933B。  
介面：Streamlit 響應式網頁，可用手機瀏覽器開啟。  
資料庫：SQLite，依 ETF + 持股資料日期保存歷史快照。

## 1. 本機啟動（Windows / macOS）

安裝 Python 3.10 或更新版本，解壓縮專案後，在專案資料夾執行：

```bash
python -m venv .venv
```

Windows：
```bash
.venv\Scripts\activate
```

macOS：
```bash
source .venv/bin/activate
```

安裝套件、抓取資料、啟動網站：

```bash
pip install -r requirements.txt
python fetch.py
streamlit run app.py
```

瀏覽器開啟終端機顯示的網址，通常是 `http://localhost:8501`。

## 2. 每日自動更新

專案已附 GitHub Actions 工作流程 `.github/workflows/daily.yml`：
- 台灣時間週一至週五 18:30 執行（GitHub 排程可能延遲）。
- 抓取四檔 ETF 持股。
- 更新 `data/etf_holdings.db` 並提交回 GitHub。
- 也可在 GitHub Actions 頁面手動執行 `workflow_dispatch`。

啟用方式：
1. 建立自己的 GitHub repository。
2. 將本專案所有檔案上傳到 repository。
3. 到 Settings → Actions → General，允許 Actions 寫入 repository（Workflow permissions 選 Read and write）。
4. 在 Actions 頁面手動執行一次 Daily ETF holdings refresh。
5. 若要讓手機隨時連線，可在 Streamlit Community Cloud 建立 App，選擇此 repository 的 `app.py`。

## 3. 資料來源與限制

第一版以 MoneyDJ ETF 持股頁面為資料擷取來源。來源網址格式：
`https://www.moneydj.com/etf/x/Basic/Basic0007.xdjhtm?etfid=代碼.TW`

程式會解析「持股明細」資料日期、標的名稱、投資比例及持有股數。網站若改版、反爬蟲或暫時無資料，該 ETF 會在執行紀錄顯示錯誤，不會捏造資料。請以投信官方公告為最終依據。

- 各 ETF 的揭露日期可能不同，請勿把不同日期的持股當成同一天比較。
- 00933B 是債券 ETF，前十大是債券部位，不是股票。
- 持股股數變化不等於基金經理人實際買賣；申購贖回、價格、匯率等都可能影響。
- 若來源網站條款限制自動擷取，應改接官方下載檔或取得授權 API。
- GitHub Actions 不是保證準時執行；資料新舊應看頁面上的「資料日期」。

## 4. 下一版可擴充

- 改接各投信官方 CSV / JSON，降低對第三方頁面的依賴。
- 增加持股新增、剔除、權重增減通知。
- 同一標的跨 ETF 加權彙總、產業分類與持股集中度。
- 加入電子郵件或 LINE 通知。
