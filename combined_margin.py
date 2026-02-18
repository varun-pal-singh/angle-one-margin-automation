import requests
import json
import os
import pandas as pd
from datetime import datetime
from datetime import date


today = date.today()
formatted_date = today.strftime("%Y%m%d")

# --- Configuration ---
INPUT_FILE = "files/sample_positions.CSV"
# INPUT_FILE = f"files/{formatted_date}.CSV"
OUTPUT_FILE = "files/payload.json"

print("INPUT_FILE", INPUT_FILE)

def parse_expiry(date_str):
    # Converts '24-Feb-2026' to '24FEB26'
    try:
        dt = datetime.datetime.strptime(date_str, "%d-%b-%Y")
        return dt.strftime("%d%b%y").upper()
    except Exception as e:
        return date_str

def csv_to_json():
    try:
        # File read karein (Assuming no header)
        df = pd.read_csv(INPUT_FILE, header=None)
        
        positions = []
        
        for index, row in df.iterrows():
            # 1. Exchange
            user_id = row[0]
            if user_id == 13176:
                exchange = "NFO"
            elif user_id == 6112:
                exchange = "BFO"
            else:
                exchange = "NFO" # Default
            
            # 2. Product
            instrument = str(row[4]).upper()
            if "FUT" in instrument:
                product = "FUTURE"
            elif "OPT" in instrument:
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
            
            # 6. Option Type (Only if Option)
            if product == "OPTION":
                opt_type_raw = str(row[7]).upper().strip()
                if opt_type_raw == "CE":
                    item["optionType"] = "CALL"
                elif opt_type_raw == "PE":
                    item["optionType"] = "PUT"
            
            positions.append(item)
        
        # Wrap in final structure
        final_payload = {"position": positions}
        
        # Save to JSON file
        with open(OUTPUT_FILE, "w") as f:
            json.dump(final_payload, f, indent=4)
            
        print(f"Success! JSON file '{OUTPUT_FILE}' has been created.")
        print(f"Total positions processed: {len(positions)}")
        
    except Exception as e:
        print(f"Error: {e}")

def process_payload_and_get_margin():
    input_file = 'files/payload.json'
    # input_file = 'sample_payload.json'
    output_file = 'response.json'

    if not os.path.exists(input_file):
        print(f"'{input_file}' file nahi mili! Pehle CSV se JSON bana lo.")
        return

    print(f"Reading {input_file}...")
    try:
        with open(input_file, 'r') as f:
            payload_data = json.load(f)
    except Exception as e:
        print(f"JSON file padhne me dikkat aayi: {e}")
        return

    url = "https://margin-calc-arom-prod.angelbroking.com/margin-calculator/SPAN"
    
    headers = {
        "authority": "margin-calc-arom-prod.angelbroking.com",
        "method": "POST",
        "scheme": "https",
        "accept": "application/json, text/javascript, */*; q=0.01",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "en-US,en;q=0.7",
        "content-type": "application/json",
        "origin": "https://www.angelone.in",
        "referer": "https://www.angelone.in/",
        "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Brave";v="144"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "cross-site",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
    }

    try:
        response = requests.post(url, headers=headers, json=payload_data)
        
        # 4. Saving Response
        if response.status_code == 200:
            result = response.json()
            with open(output_file, 'w') as f_out:
                json.dump(result, f_out, indent=4)
            print(f"Result '{output_file}' me save kar diya hai.")
        else:
            print(f"Error. Status Code: {response.status_code}")
            print("Server Response:", response.text)

    except Exception as e:
        print(f"API call fail ho gayi: {e}")

if __name__ == "__main__":
    csv_to_json()
    process_payload_and_get_margin()