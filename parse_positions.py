import pandas as pd
import json
import datetime

# --- Configuration ---
INPUT_FILE = "fo_positions.CSV"
INPUT_FILE = "sample_positions.CSV"
OUTPUT_FILE = "payload.json"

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

if __name__ == "__main__":
    csv_to_json()