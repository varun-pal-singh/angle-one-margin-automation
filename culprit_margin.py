import requests
import json
import os
import pandas as pd
import datetime
from datetime import date


today = date.today()
formatted_date = today.strftime("%Y%m%d")

# --- Configuration ---
INPUT_FILE = "files/single_code_positions.CSV" 
INPUT_FILE = f"files/{formatted_date}.CSV"
OUTPUT_JSON = "files/position_debug_report.json"
OUTPUT_CSV = "files/position_debug_report.csv" # CSV bhi banayenge easy reading ke liye

def parse_expiry(date_str):
    try:
        dt = datetime.datetime.strptime(date_str, "%d-%b-%Y")
        return dt.strftime("%d%b%y").upper()
    except Exception as e:
        return date_str

def get_raw_positions():
    """
    CSV se data read karke list of dictionaries return karta hai.
    """
    positions = []
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} nahi mili.")
        return []

    try:
        df = pd.read_csv(INPUT_FILE, header=None)
        for index, row in df.iterrows():
            try:
                # Common Fields
                user_id = row[0]
                exchange = "NFO" if user_id == 13176 else ("BFO" if user_id == 6112 else "NFO")
                
                # Instrument Logic
                raw_instr = str(row[4]).upper()
                product = "FUTURE" if "FUT" in raw_instr else ("OPTION" if "OPT" in raw_instr else "")
                if not product: continue

                symbol = str(row[5]).strip()
                expiry = parse_expiry(row[6])
                contract = f"{symbol}-{expiry}"
                
                qty = abs(int(row[9]))
                trade_type = "BUY" if row[9] > 0 else "SELL"
                strike = float(row[8])

                item = {
                    "exchange": exchange,
                    "product": product,
                    "contract": contract,
                    "qty": qty,
                    "strikePrice": strike,
                    "tradeType": trade_type,
                    # Extra fields for our reference (API won't use these directly inside payload)
                    "_symbol": symbol,
                    "_raw_instrument": raw_instr
                }

                if product == "OPTION":
                    opt_type = str(row[7]).upper().strip()
                    item["optionType"] = "CALL" if opt_type == "CE" else "PUT"
                
                positions.append(item)

            except Exception as e:
                print(f"Row {index} skipping: {e}")
                continue
    except Exception as e:
        print(f"CSV Read Error: {e}")
    
    return positions

def get_margin_from_api(position_list):
    """
    API call karta hai.
    Success: Returns JSON response
    Fail: Returns None (aur status code print karta hai)
    """
    url = "https://margin-calc-arom-prod.angelbroking.com/margin-calculator/SPAN"
    headers = {
        "authority": "margin-calc-arom-prod.angelbroking.com",
        "method": "POST",
        "scheme": "https",
        "content-type": "application/json",
        "origin": "https://www.angelone.in",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
    }

    # API ke liye sirf valid keys bhejo (undescore _ wali keys hata do)
    clean_payload = []
    for p in position_list:
        clean_item = {k: v for k, v in p.items() if not k.startswith("_")}
        clean_payload.append(clean_item)

    try:
        response = requests.post(url, headers=headers, json={"position": clean_payload}, timeout=5)
        if response.status_code == 200:
            return True, response.json()
        else:
            return False, response.text
    except Exception as e:
        return False, str(e)

def debug_positions():
    print(f"Reading positions from {INPUT_FILE}...")
    all_positions = get_raw_positions()
    
    if not all_positions:
        print("No positions found.")
        return

    print(f"Total Positions Found: {len(all_positions)}")
    print("Starting ONE-BY-ONE check to find faulty positions...\n")

    valid_positions = []
    invalid_positions = []
    
    report_data = []

    # --- STEP 1: Check One by One ---
    for idx, pos in enumerate(all_positions):
        symbol = pos["_symbol"]
        print(f"Checking [{idx+1}/{len(all_positions)}]: {symbol}...", end=" ")
        
        # Sirf current position ko list me dalke bhejo
        is_success, response = get_margin_from_api([pos])
        
        row_data = {
            "Symbol": symbol,
            "Contract": pos["contract"],
            "Product": pos["product"],
            "Qty": pos["qty"],
            "Side": pos["tradeType"]
        }

        if is_success:
            print("OK ✅")
            margin_val = response.get("totalMargin", 0)
            
            # Store API data
            pos["individual_margin"] = margin_val
            valid_positions.append(pos)
            
            # Update Report Row
            row_data["Status"] = "VALID"
            row_data["IndividualMargin"] = margin_val
            row_data["ErrorMsg"] = ""
        else:
            print("FAILED ❌")
            print(f"   -> Error: {response}")
            
            # Store Error
            pos["error_msg"] = response
            invalid_positions.append(pos)
            
            # Update Report Row
            row_data["Status"] = "INVALID"
            row_data["IndividualMargin"] = 0
            row_data["ErrorMsg"] = str(response)

        report_data.append(row_data)

    # --- STEP 2: Calculate Portfolio Margin for ONLY VALID positions ---
    portfolio_margin = 0
    if valid_positions:
        print(f"\nCalculating Portfolio Margin for {len(valid_positions)} valid positions (skipping {len(invalid_positions)} invalid)...")
        is_success, portfolio_res = get_margin_from_api(valid_positions)
        
        if is_success:
            portfolio_margin = portfolio_res.get("totalMargin", 0)
            print(f"Combined Portfolio Margin: {portfolio_margin}")
        else:
            print(f"Portfolio calculation failed even with cleaned list. Error: {portfolio_res}")

    # --- STEP 3: Save Output ---
    
    # 3.1 JSON Output
    final_json = {
        "summary": {
            "total_scanned": len(all_positions),
            "valid_count": len(valid_positions),
            "invalid_count": len(invalid_positions),
            "portfolio_margin_of_valid_only": portfolio_margin
        },
        "invalid_positions": invalid_positions, # Pehle dikhana taaki nazar jaye
        "valid_positions": valid_positions
    }
    
    with open(OUTPUT_JSON, "w") as f:
        json.dump(final_json, f, indent=4)
        
    # 3.2 CSV Output (Easier to read errors)
    df = pd.DataFrame(report_data)
    # Reorder columns to put Status and ErrorMsg first
    cols = ["Status", "Symbol", "ErrorMsg", "IndividualMargin", "Contract", "Side", "Qty"]
    df = df[cols]
    df.to_csv(OUTPUT_CSV, index=False)

    print("\n" + "="*50)
    print("REPORT GENERATED")
    print(f"Total Invalid Positions Found: {len(invalid_positions)}")
    if invalid_positions:
        print("Faulty Symbols:")
        for inv in invalid_positions:
            print(f" - {inv['_symbol']} ({inv['error_msg']})")
    
    print(f"\nDetails saved in '{OUTPUT_CSV}' and '{OUTPUT_JSON}'")
    print("="*50)

if __name__ == "__main__":
    debug_positions()