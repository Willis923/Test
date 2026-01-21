import requests
import pandas as pd
from bs4 import BeautifulSoup
import sqlite3
import datetime
import os
import time

# 設定
DB_PATH = 'd:\\元大\\scraper_project\\finance_data.db'
URL = "https://mopsov.twse.com.tw/mops/web/ajax_t108sb30"

def get_roc_date(date_obj):
    """
    將 datetime 物件轉換為民國年
    """
    return str(date_obj.year - 1911), str(date_obj.month), str(date_obj.day)

def scrape_mops():
    """
    從公開資訊觀測站爬取資料
    """
    print("開始爬取資料...")
    
    # 設定 header 以模擬真實瀏覽器行為
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Referer": "https://mopsov.twse.com.tw/mops/web/t108sb30",
        "Origin": "https://mopsov.twse.com.tw"
    }
    
    # 設定 payload 參數
    # 預設查詢會回傳最新的資料。
    # 我們嘗試抓取預設檢視畫面 (step=1, firstin=1)
    
    payload = {
        'encodeURIComponent': '1',
        'step': '1',
        'firstin': '1',
        'off': '1',
        'TYPEK': 'all',
    }
    
    try:
        # Disable SSL warning
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        response = requests.post(URL, data=payload, headers=headers, timeout=30, verify=False)
        response.encoding = 'utf8'
        
        if response.status_code != 200:
            print(f"取得資料失敗: {response.status_code}")
            return None

        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 檢查是否有表格
        tables = soup.find_all('table')
        if not tables:
            print("HTTP 回應中未發現表格。")
            print("Response snippet:", response.text[:500])
            with open("d:\\元大\\scraper_project\\debug.html", "w", encoding='utf-8') as f:
                f.write(response.text)
            return None
            
        # 透過 BeautifulSoup 解析
        target_df = None
        
        for i, table in enumerate(tables):
            rows = table.find_all('tr')
            if not rows: continue
            
            headers = []
            data = []
            header_found = False
            
            for row in rows:
                # 檢查 th 表頭
                th_list = row.find_all('th')
                if th_list:
                   cols = [th.get_text(strip=True) for th in th_list]
                   if '公告日期' in cols or any('日期' in c for c in cols):
                       headers = cols
                       header_found = True
                       continue

                # 檢查 td 資料
                # 有時候如果沒有 th，表頭可能會在第一列的 td
                td_list = row.find_all('td')
                if not td_list: continue
                
                # 如果還沒找到表頭，但這列看起來像是表頭
                if not header_found:
                    cols = [td.get_text(strip=True) for td in td_list]
                    if '公告日期' in cols or any('日期' in c for c in cols):
                        headers = cols
                        header_found = True
                        continue
                
                # 資料列
                if header_found:
                    row_data = [td.get_text(strip=True) for td in td_list]
                    
                    if len(row_data) > len(headers):
                        # 如果發現資料列長度大於表頭長度，擴充表頭
                        # 這通常發生在表頭只涵蓋了前幾欄的情況
                        for k in range(len(headers), len(row_data)):
                            headers.append(f"Extra_{k}")
                    
                    if len(row_data) < len(headers):
                        row_data += [''] * (len(headers) - len(row_data))
                        
                    data.append(row_data)

            if header_found and data:
                print(f"找到表格 {i}，表頭為 {headers}")
                # 建立 DataFrame
                target_df = pd.DataFrame(data, columns=headers)
                break
                
        if target_df is None:
            print("找不到相關的資料表格。")
            return None
                
        if target_df is None:
            print("找不到相關的資料表格。")
            # 提供更多資訊以供除錯
            # with open("d:\\元大\\scraper_project\\debug.html", "w", encoding='utf-8') as f:
            #    f.write(response.text)
            return None
            
        print(f"已爬取 {len(target_df)} 筆資料。")
        return target_df

    except Exception as e:
        print(f"爬取過程發生錯誤: {e}")
        return None

def make_unique(columns):
    """
    處理重複的欄位名稱，將其加上後綴數字
    例如: ['名稱', '名稱'] -> ['名稱', '名稱_1']
    """
    seen = {}
    new_cols = []
    for col in columns:
        if col in seen:
            seen[col] += 1
            new_cols.append(f"{col}_{seen[col]}")
        else:
            seen[col] = 0
            new_cols.append(col)
    return new_cols

def process_data(df):
    """
    處理與正規化爬取到的資料
    """
    if df is None: return None
    
    # Debug: 印出原始欄位和第一筆資料
    print("原始欄位:", df.columns.tolist())
    if not df.empty:
        print("第一筆資料範例:", df.iloc[0].tolist())
        
    # 欄位去重複並清理 (移除換行與空白)
    df.columns = make_unique([str(c).replace('\n', '').replace(' ', '') for c in df.columns])
    
    print("清理後欄位:", df.columns.tolist())
    
    # 欄位對應
    # 根據觀察到的 T108SB30 結構，Header 可能是 ['日期', '序號', '代號', '名稱', '代號_1', '名稱_1', ...]
    # 其中 '名稱_1' 常常是主旨欄位
    
    renamed_df = pd.DataFrame()
    
    # 直接根據觀察到的結構進行對應
    if '日期' in df.columns: renamed_df['date'] = df['日期']
    if '代號' in df.columns: renamed_df['stock_code'] = df['代號']
    if '名稱' in df.columns: renamed_df['stock_name'] = df['名稱']
    if '名稱_1' in df.columns: 
        renamed_df['subject'] = df['名稱_1']
        renamed_df['content'] = df['名稱_1'] # 暫時用主旨當作內容
    elif '主旨' in df.columns:
        renamed_df['subject'] = df['主旨']
        renamed_df['content'] = df['主旨']
        
    # 後備對應方案 (若上述欄位未找到)
    col_map = {
        '公司代號': 'stock_code',
        '公告日期': 'date',
        '主旨': 'subject',
    }
    
    for c in df.columns:
        if c not in renamed_df.columns: 
             for k, v in col_map.items():
                if k in c and v not in renamed_df.columns:
                    renamed_df[v] = df[c]
    
    required_cols = ['date', 'stock_code', 'stock_name', 'subject', 'content']
    
    for col in required_cols:
         if col not in renamed_df.columns:
             renamed_df[col] = ''
             
    renamed_df['scraped_at'] = datetime.datetime.now().isoformat()
    return renamed_df[required_cols + ['scraped_at']]

def filter_split_data(df):
    """
    篩選含有「分割」或「反分割」關鍵字的資料
    """
    if df is None or df.empty:
        return pd.DataFrame()
    
    # 搜尋範圍: 'subject' (主旨) 和 'content' (內容)
    mask = df['subject'].astype(str).str.contains('分割|反分割', na=False) | \
           df['content'].astype(str).str.contains('分割|反分割', na=False)
           
    filtered = df[mask].copy()
    return filtered

def save_to_db(df, table_name='announcements'):
    """
    將資料儲存至 SQLite 資料庫
    """
    if df is None or df.empty:
        print("沒有資料可儲存。")
        return
        
    conn = sqlite3.connect(DB_PATH)
    try:
        # 如果資料表不存在會自動建立
        # 使用 'append' 模式以保留歷史資料
        # "需保留每次刷取之歷史資料"
        
        df.to_sql(table_name, conn, if_exists='append', index=False)
        print(f"已儲存 {len(df)} 筆資料至 {table_name}。")
    except Exception as e:
        print(f"資料庫錯誤: {e}")
    finally:
        conn.close()

def main():
    # 1. 執行爬蟲
    raw_df = scrape_mops()
    
    if raw_df is not None:
        # 2. 資料處理
        clean_df = process_data(raw_df)
        
        # 3. 過濾資料
        target_df = filter_split_data(clean_df)
        
        print("\n--- 篩選結果 (分割/反分割) ---")
        if not target_df.empty:
            print(target_df[['date', 'stock_code', 'stock_name', 'subject']].to_string())
        else:
            print("本次抓取資料中未發現符合條件的公告。")
            
        # 4. 儲存
        # 將篩選後的資料存入 database
        
        if not target_df.empty:
            save_to_db(target_df, 'split_announcements_history')
        
        # 可選: 儲存原始資料
        # save_to_db(clean_df, 'raw_scrape_history')
        
    else:
        print("爬蟲未回傳任何資料。")

if __name__ == "__main__":
    main()
