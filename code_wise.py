import requests
import json
import os
import pandas as pd
from datetime import datetime, date

today = date.today()
formatted_date = today.strftime("%Y%m%d")

# --- Configuration ---
INPUT_FILE = f"files/{formatted_date}.CSV"
INPUT_FILE = "files/sample_positions.CSV"
OUTPUT_JSON = "files/code_wise_margin.json"     # Output JSON File
OUTPUT_CSV  = "files/code_wise_margin.csv"      # Output CSV File (New)

def parse_expiry(date_str):
    # Converts '24-Feb-2026' to '24FEB26'
    try:
        dt = datetime.datetime.strptime(date_str, "%d-%b-%Y")
        return dt.strftime("%d%b%y").upper()
    except Exception as e:
        return date_str

def get_grouped_positions():
    """
    CSV read karke positions ko Client Code ke hisab se group karta hai.
    Returns: Dictionary { "HPC178": [pos1, pos2], "HPC36": [...] }
    """
    try:
        if not os.path.exists(INPUT_FILE):
            print(f"Error: File '{INPUT_FILE}' nahi mili.")
            return {}

        df = pd.read_csv(INPUT_FILE, header=None)
        client_data = {} 
        
        for index, row in df.iterrows():
            try:
                # 0. Client Code (Grouping Key) - Column 2 (Index 1)
                client_code = str(row[1]).strip()
                
                # 1. Exchange
                user_id = row[0]
                if user_id == 13176:
                    exchange = "NFO"
                elif user_id == 6112:
                    exchange = "BFO"
                else:
                    exchange = "NFO" 
                
                # 2. Product
                instrument = str(row[4]).upper().strip()

                if instrument in ["FUTSTK", "FUTIDX"]:
                    product = "FUTURE"
                elif instrument in ["OPTSTK", "OPTIDX"]:
                    product = "OPTION"
                else:
                    continue # Skip invalid rows
                
                # 3. Contract
                symbol = row[5]
                if (symbol == "360ONE"):
                    continue
                elif (symbol == "SENSEX" or symbol == "BANKEX"):
                    exchange = "BFO"
                expiry_raw = row[6]
                expiry_fmt = parse_expiry(expiry_raw)
                contract = f"{symbol}-{expiry_fmt}"
                
                # 4. Quantity & Trade Type
                raw_qty = row[9]
                qty = abs(int(raw_qty))
                trade_type = "BUY" if raw_qty > 0 else "SELL"
                
                # 5. Strike Price
                strike_price = float(row[8])
                
                # Basic Item Structure
                item = {
                    "contract": contract,
                    "exchange": exchange,
                    "product": product,
                    "qty": qty,
                    "strikePrice": strike_price,
                    "tradeType": trade_type
                }
                
                # 6. Option Type
                if product == "OPTION":
                    opt_type_raw = str(row[7]).upper().strip()
                    if opt_type_raw == "CE":
                        item["optionType"] = "CALL"
                    elif opt_type_raw == "PE":
                        item["optionType"] = "PUT"
                
                # Add to specific client's list
                if client_code not in client_data:
                    client_data[client_code] = []
                client_data[client_code].append(item)

            except Exception as row_error:
                continue
        
        return client_data

    except Exception as e:
        print(f"CSV process karne me error: {e}")
        return {}

def save_to_csv(results_dict):
    """
    JSON Dictionary ko flat CSV format me convert karke save karta hai.
    Columns: ClientCode, netPremium, SPANMargin, exposureMargin, etc.
    """
    print("Converting data to CSV format...")
    csv_rows = []

    for client, data in results_dict.items():
        row = {"ClientCode": client}
        
        # Check if API gave a valid 'margin' object
        if isinstance(data, dict) and "margin" in data:
            margin_details = data["margin"]
            # Add all margin fields to the row
            row.update(margin_details)
        elif isinstance(data, dict) and "error" in data:
            # Handle error case
            row["Error"] = data["error"]
            row["Msg"] = data.get("msg", "")
        else:
            row["Error"] = "Unknown Response Format"

        csv_rows.append(row)

    if csv_rows:
        df = pd.DataFrame(csv_rows)
        
        # Ensure 'ClientCode' is the first column
        cols = ["ClientCode"] + [c for c in df.columns if c != "ClientCode"]
        df = df[cols]
        
        df.to_csv(OUTPUT_CSV, index=False)
        print(f"Success! CSV file created at: {OUTPUT_CSV}")
    else:
        print("No data available to write to CSV.")

def process_and_calculate():
    # 1. Group Data
    print("Reading and grouping positions...")
    grouped_data = get_grouped_positions()
    
    if not grouped_data:
        print("No positions found.")
        return

    # 2. API Setup
    url = "https://margin-calc-arom-prod.angelbroking.com/margin-calculator/SPAN"
    headers = {
        "authority": "margin-calc-arom-prod.angelbroking.com",
        "method": "POST",
        "scheme": "https",
        "accept": "application/json, text/javascript, */*; q=0.01",
        "content-type": "application/json",
        "origin": "https://www.angelone.in",
        "referer": "https://www.angelone.in/",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
    }

    final_results = {}
    total_clients = len(grouped_data)
    print(f"Processing margin for {total_clients} clients...")

    count = 0
    for client_code, positions in grouped_data.items():
        count += 1
        payload = {"position": positions}
        print(f"[{count}/{total_clients}] Fetching margin for: {client_code} ({len(positions)} positions)")

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            if response.status_code == 200:
                final_results[client_code] = response.json()
            else:
                print(f"  -> Failed. Status: {response.status_code}")
                final_results[client_code] = {"error": "API Error", "status_code": response.status_code, "msg": response.text}
        except Exception as e:
            print(f"  -> Error: {e}")
            final_results[client_code] = {"error": str(e)}

    # 3. Save JSON
    with open(OUTPUT_JSON, 'w') as f:
        json.dump(final_results, f, indent=4)
    print(f"\nJSON saved to '{OUTPUT_JSON}'")

    # 4. Save CSV (New Step)
    save_to_csv(final_results)

if __name__ == "__main__":
    process_and_calculate()