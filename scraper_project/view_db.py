import sqlite3
import pandas as pd
import os

DB_PATH = 'd:\\元大\\scraper_project\\finance_data.db'
TABLE_NAME = 'split_announcements_history'

def view_data():
    if not os.path.exists(DB_PATH):
        print(f"資料庫檔案不存在: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    try:
        # 檢查資料表是否存在
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (TABLE_NAME,))
        if not cursor.fetchone():
            print(f"資料表 '{TABLE_NAME}' 尚未建立 (目前沒有符合「分割/反分割」的資料被儲存).")
            return

        # 讀取資料
        query = f"SELECT * FROM {TABLE_NAME}"
        df = pd.read_sql_query(query, conn)
        
        if df.empty:
            print(f"資料表 '{TABLE_NAME}' 是空的。")
        else:
            print(f"\n=== 資料庫內容: {TABLE_NAME} ({len(df)} 筆) ===")
            # 設定顯示選項以避免截斷
            pd.set_option('display.max_columns', None)
            pd.set_option('display.width', 1000)
            pd.set_option('display.max_colwidth', 50) 
            print(df.to_string())
            
            # Export to CSV for easy viewing
            csv_path = os.path.join(os.path.dirname(DB_PATH), 'split_announcements.csv')
            df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            print(f"\n[提示] 資料已匯出為 CSV 檔案，您可以直接開啟查看: {csv_path}")
            
    except Exception as e:
        print(f"讀取資料庫時發生錯誤: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    view_data()
