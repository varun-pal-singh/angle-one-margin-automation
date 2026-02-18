import requests
import json
import os
import pandas as pd
import datetime
import time

# --- Configuration ---
# Is file me wo specific client ka data hona chahiye jo apne example me diya
INPUT_FILE = "files/single_code_positions.CSV" 
OUTPUT_FILE = "files/individual_vs_portfolio_margin.csv"

def parse_expiry(date_str):
    try:
        dt = datetime.datetime.strptime(date_str, "%d-%b-%Y")
        return dt.strftime("%d%b%y").upper()
    except Exception as e:
        return date_str

def get_positions_from_csv():
    """
    CSV padh ke positions ki list return karega.
    """
    positions_list = []
    
    if not os.path.exists(INPUT_FILE):
        print(f"Error: '{INPUT_FILE}' file nahi mili.")
        return []

    try:
        df = pd.read_csv(INPUT_FILE, header=None)
        
        for index, row in df.iterrows():
            try:
                # 1. Exchange Logic
                user_id = row[0]
                exchange = "NFO" # Default
                if user_id == 6112: exchange = "BFO"

                # 2. Product Logic
                instrument = str(row[4]).upper()
                if "FUT" in instrument:
                    product = "FUTURE"
                elif "OPT" in instrument:
                    product = "OPTION"
                else:
                    continue 

                # 3. Contract Details
                symbol = row[5]
                if (symbol == "360ONE"):
                    continue
                elif (symbol == "SENSEX" or symbol == "BANKEX"):
                    exchange = "BFO"
                expiry_fmt = parse_expiry(row[6])
                contract = f"{symbol}-{expiry_fmt}"
                
                # 4. Quantity & Trade Type
                raw_qty = row[9]
                qty = abs(int(raw_qty))
                trade_type = "BUY" if raw_qty > 0 else "SELL"
                
                # 5. Option Details
                strike_price = float(row[8])
                option_type = ""
                if product == "OPTION":
                    opt_type_raw = str(row[7]).upper().strip()
                    if opt_type_raw == "CE": option_type = "CALL"
                    elif opt_type_raw == "PE": option_type = "PUT"

                # Item Object
                item = {
                    "contract": contract,
                    "exchange": exchange,
                    "product": product,
                    "qty": qty,
                    "strikePrice": strike_price,
                    "tradeType": trade_type
                }
                if product == "OPTION":
                    item["optionType"] = option_type
                
                # Store original row info for CSV report
                item["_display_symbol"] = symbol
                item["_display_instrument"] = instrument
                
                positions_list.append(item)

            except Exception as e:
                print(f"Row {index} skip hui due to error: {e}")
                continue
                
        return positions_list

    except Exception as e:
        print(f"CSV read error: {e}")
        return []

def call_margin_api(position_list):
    """
    Angel One API ko call karta hai provided position list ke liye.
    Returns: Margin Object or None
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
    
    # Remove internal display keys before sending to API
    clean_positions = []
    for p in position_list:
        clean_p = {k: v for k, v in p.items() if not k.startswith("_")}
        clean_positions.append(clean_p)

    payload = {"position": clean_positions}

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except Exception:
        return None

def main():
    print(f"Reading positions from {INPUT_FILE}...")
    positions = get_positions_from_csv()
    
    if not positions:
        print("No valid positions found.")
        return

    report_data = []
    
    print(f"Found {len(positions)} positions. Calculating Individual Margins...")

    # --- 1. Individual Margin Calculation ---
    total_individual_sum = 0
    
    for i, pos in enumerate(positions):
        # Ek single position ki list banao
        single_pos_list = [pos]
        
        print(f"Processing {i+1}/{len(positions)}: {pos['_display_symbol']} ({pos['tradeType']})")
        
        api_res = call_margin_api(single_pos_list)
        
        row = {
            "Symbol": pos["_display_symbol"],
            "Instrument": pos["_display_instrument"],
            "Type": pos.get("optionType", "FUT"),
            "Side": pos["tradeType"],
            "Qty": pos["qty"],
            "Strike": pos["strikePrice"],
            "Scenario": "Individual" # Tagging
        }

        if api_res and "totalMargin" in api_res:
            margin_val = api_res["totalMargin"]
            row["RequiredMargin"] = margin_val
            row["NetPremium"] = api_res.get("margin", {}).get("netPremium", 0)
            total_individual_sum += margin_val
        else:
            row["RequiredMargin"] = 0
            row["NetPremium"] = 0
            row["Error"] = "API Failed"

        report_data.append(row)
        # Thoda delay taaki server load na le
        # time.sleep(0.1) 

    # --- 2. Portfolio Margin Calculation ---
    print("\nCalculating Combined Portfolio Margin...")
    portfolio_res = call_margin_api(positions)
    
    portfolio_margin = 0
    portfolio_premium = 0
    
    if portfolio_res and "totalMargin" in portfolio_res:
        portfolio_margin = portfolio_res["totalMargin"]
        portfolio_premium = portfolio_res.get("margin", {}).get("netPremium", 0)
    
    # Add Portfolio Row
    report_data.append({
        "Symbol": "ALL POSITIONS",
        "Instrument": "PORTFOLIO",
        "Type": "-",
        "Side": "-",
        "Qty": "-",
        "Strike": "-",
        "Scenario": "Combined (Hedged)",
        "RequiredMargin": portfolio_margin,
        "NetPremium": portfolio_premium
    })

    # --- 3. Save to CSV ---
    df_out = pd.DataFrame(report_data)
    
    # Optional: Add Summary Info in Console
    benefit = total_individual_sum - portfolio_margin
    print("-" * 50)
    print(f"Sum of Individual Margins:  {total_individual_sum:,.2f}")
    print(f"Combined Portfolio Margin:  {portfolio_margin:,.2f}")
    print(f"Hedge Benefit (Saved):      {benefit:,.2f}")
    print("-" * 50)

    df_out.to_csv(OUTPUT_FILE, index=False)
    print(f"Report saved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()