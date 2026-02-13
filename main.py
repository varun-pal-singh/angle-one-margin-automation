import requests
import json
import os

def process_payload_and_get_margin():
    input_file = 'payload.json'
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
    process_payload_and_get_margin()