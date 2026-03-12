# future changes- containorize, instead of popping input data into a folder handle internally, maybe pass input into the function signature? 

def icsp_adds():
    import pandas as pd
    import os
    import re
    import shutil
    import unicodedata
    from datetime import datetime
    from config import PATHS

    # === CONFIGURATION ===


    folder = PATHS["prodadds"]
    archive_subfolder = os.path.join(folder, "Archive")
    export_folder = folder
    log_path = os.path.join(export_folder, "upload log.xlsx")

    os.makedirs(export_folder, exist_ok=True)

    # === LOAD DEFAULT LOOKUP FILE ===


    default_path = os.path.join(folder, "icspdefaults.xlsx")
    if not os.path.exists(default_path):
        raise FileNotFoundError(f"Missing required file: {default_path}")

    default_df = pd.read_excel(default_path)
    default_df["arpvendno"] = default_df["arpvendno"].astype(int)



    # === HELPER FUNCTIONS ===
    def clean_description(desc):
        if pd.isna(desc):
            return ""
        text = str(desc)

    # Normalize to strip accents, weird encodings like Â®, etc.
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")

        # Replace punctuation chars with space if not surrounded by space
        text = re.sub(r'(?<!\s)[\'\",/;\\](?!\s)', ' ', text)  # No space on either side
        text = re.sub(r'[\'\",/;\\]', ' ', text)  # Replace remaining with space
        text = re.sub(r'\s+', ' ', text)  # Collapse multiple spaces
        return text.strip().upper()[:24]

    def clean_description3(desc):
        if pd.isna(desc):
            return ""
        text = str(desc)
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
        text = re.sub(r'(?<!\s)[\'\",/;\\](?!\s)', ' ', text)
        text = re.sub(r'[\'\",/;\\]', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip().upper()  

    def default_1(val):
        return val if pd.notna(val) else 1

    def default_val(vendor, field_value, field_name):
        """Return the field_value if present, else look up the default value for the vendor; field_name should be one of: "BRAND CODE", "PRODUCT CAT", "WEBSITE CAT, "SEASONAL"""
        # Return field_value if it exists
        if pd.notna(field_value) and str(field_value).strip():
            return field_value

        # Ensure vendor is int
        vendor = int(vendor)

        # Ensure default_df vendor column is int
        default_df["arpvendno"] = default_df["arpvendno"].astype(int)

        if vendor not in default_df["arpvendno"].values:
            raise ValueError(f"Vendor {vendor} not found in Defaults")

        field_map = {
            "BRAND CODE": "default_brandcode",
            "PRODUCT CAT": "default_prodcat",
            "WEBSITE CAT": "default_webcat",
            "PRODUCT LINE": "default_prodline",
            "SEASONAL": "seasonal_flag"
        }
        if field_name not in field_map:
            raise ValueError(f"Field '{field_name}' not recognized")

        subset = default_df[default_df["arpvendno"] == vendor]
        vals = subset[field_map[field_name]].mode()
        if vals.empty:
            return None
        return vals.iloc[0]



    # === LOAD FILE ===
    files = [f for f in os.listdir(folder) if f.startswith("PROD ADDS") and f.endswith(".xlsx")]
    if not files:
        raise FileNotFoundError("No input file found in folder.")
    latest_file = max(files, key=lambda f: os.path.getmtime(os.path.join(folder, f)))
    input_path = os.path.join(folder, latest_file)

    df = pd.read_excel(input_path)

    # === PROCESSING ===
    records = []

    for _, row in df.iterrows():
        prod = str(row['PRODUCT']).strip()
        vendor_no = int(float(row['VENDOR NO']))
        core_flag = str(row.get('CORE FLAG (Y)', '')).strip().upper()
        prodtype = 'r' if core_flag == 'Y' else ''
        prodline = default_val(vendor_no, None, "PRODUCT LINE")  # look up default_prodline
        repl_cost = row.get('REPL COST', None)
        base_price = row.get('BASE PRICE', None)
        list_price = row.get('LIST PRICE', None)
        impliedcoreprod = ''
        dirtycoreprod = ''
        impliedqty = ''
        graceperiod = ''

        # Default descriptions
        description1 = clean_description(row['DESCRIPTION'])
        description3 = clean_description3(row['DESCRIPTION'])



        # Dimensions and cube
        length = default_1(row['LENGTH'])
        width = default_1(row['WIDTH'])
        height = default_1(row['HEIGHT'])
        weight = default_1(row['WEIGHT'])
        cubes = length * width * height

        # WP WISE and TR RETURNABLE fallback
        wp_wise = row['WP WISE'] if pd.notna(row['WP WISE']) and str(row['WP WISE']).strip() else "NA"
        tr_returnable = row['TR RETURNABLE'] if pd.notna(row['TR RETURNABLE']) and str(row['TR RETURNABLE']).strip() else "NA"

        
        # Apply default lookup for BRAND CODE, PRODUCT CAT, WEBSITE CAT
        brandcode = default_val(vendor_no, row['BRAND CODE'], "BRAND CODE")
        prodcat = default_val(vendor_no, row['PRODUCT CAT'], "PRODUCT CAT")
        webcat = default_val(vendor_no, row['WEBSITE CAT'], "WEBSITE CAT")
        seasonal = default_val(vendor_no, None, "SEASONAL")

        # Adjust for CORE FLAG = Y
        if core_flag == 'Y':
            prodtype = 'r'
            impliedcoreprod = "IC" + prod
            dirtycoreprod = "DC" + prod
            impliedqty = '1'
            graceperiod = '36'
            if vendor_no == 360:    #============================changed from '360' to 360
                description1 = "CONTROL - ADD 55.00 CORE"
            elif vendor_no == 825:       #============================changed from '825' to 825
                description1 = "CONTROL - ADD 60.00 CORE"
        

        # Date for change field
        slchgdt = datetime.today().strftime("%m/%d/%y")

        # Build original/base record
        base_record = [
            prod,
            description1,
            "", 
            description3,
            "", "", "", "", "", 
            weight, cubes, length, width, height,'EA', 
            "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", 
            prodcat ,"", "",brandcode, webcat,
            "", "", "", "", "", "", "", "", "", "", "", "", 
            "", "",
            "", "", "", 
            slchgdt,
            "", "", "", "", "", "", "", "", "", "", 
            prodtype, impliedcoreprod, 
            impliedqty, 
            dirtycoreprod, 
            "", graceperiod, "", graceperiod, "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
            wp_wise, tr_returnable,
            "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""
        ]
        records.append(base_record)

        # === IC/DC RECORD BLOCK  ===
        if core_flag == 'Y':
            impliedcoreprod = "IC" + prod
            dirtycoreprod = "DC" + prod
            core_description_ic_dc = f"CORE {prod}"
            if vendor_no == 825:
                prodline_icdc = "WPCORE"
                repl_cost_icdc = base_price_icdc = list_price_icdc = 60
            elif vendor_no == 360:
                prodline_icdc = "GECORE"
                repl_cost_icdc = base_price_icdc = list_price_icdc = 55


            def build_core_record(p, status, prodtype):
                return [
                    p,
                    core_description_ic_dc,
                    "", core_description_ic_dc,
                    "", "", "", status, "", 
                    1, 1, 1, 1, 1, 'EA', "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", 
                    prodcat ,"", "",brandcode, webcat,
                    "", "", "", "", "", "", "", "", "", "", "", "", 
                    "", "",
                    "", "", "",
                    slchgdt, "", "", "", "", "", "", "", "", "", "", 
                    prodtype, "", 
                    "", 
                    "", 
                    "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
                    wp_wise, tr_returnable,
                    "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""
                ]

            records.append(build_core_record(impliedcoreprod, 'L', 'i'))
            records.append(build_core_record(dirtycoreprod, 'A', 'C'))


    # === CREATE DATAFRAME AND EXPORT ===
    export_df = pd.DataFrame(records)

    from datetime import datetime

    day_of_year = datetime.today().timetuple().tm_yday  # e.g., 141
    seconds = datetime.today().second + datetime.today().minute * 60
    hash_part = format(seconds % (36**3), '03x')  # 3-digit hash (hex for simplicity)

    output_filename = f"cp{day_of_year:03}{hash_part}.csv"


    output_path = os.path.join(export_folder, output_filename)
    export_df.to_csv(output_path, index=False, header=True) #L@@K

    # === LOG FILE ENTRY ===
    try:
        # Count lines (excluding header)
        with open(output_path, 'r', encoding='utf-8') as f:
            line_count = sum(1 for _ in f)

        # Get current timestamp
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Prompt user for optional notes
        notes = "ICSP product adds from price files"
        # notes = input("\nAdd a note for upload log (or press Enter to skip): ").strip()
        # if not notes:
        #     notes = ""

        # Load or create log file
        if os.path.exists(log_path):
            log_df = pd.read_excel(log_path)
        else:
            log_df = pd.DataFrame(columns=["File Name", "Date", "Line Count", "Notes"])

        # Append new record
        new_entry = {
            "File_Name": output_filename,
            "File_Creation_TS": now_str,
            "Update_Count": line_count,
            "Notes": notes
        }
        log_df = pd.concat([log_df, pd.DataFrame([new_entry])], ignore_index=True)

        # Save back
        log_df.to_excel(log_path, index=False)

        print(f"✅ Log updated: {log_path}")

    except Exception as e:
        print(f"⚠️ Could not update log: {e}")


    # === MOVE PROCESSED FILE TO ARCHIVE ===
    if not os.path.exists(archive_subfolder):
        os.makedirs(archive_subfolder)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    archived_name = f"{os.path.splitext(latest_file)[0]}_{timestamp}.xlsx"
    archived_path = os.path.join(archive_subfolder, archived_name)
    shutil.move(input_path, archived_path)

    print(f"Export complete: {output_path}")
    print(f"Archived original: {archived_path}")

    # === CREATE STEP 2 INPUT EXPORT ===
    step2_records = []

    for _, row in df.iterrows():
        vendor_no = int(float(row['VENDOR NO']))
        prodline = default_val(vendor_no, None, "PRODUCT LINE")
        repl_cost = row.get('REPL COST', None)
        base_price = row.get('BASE PRICE', None)
        list_price = row.get('LIST PRICE', None)
        core_flag = str(row.get('CORE FLAG (Y)', '')).strip().upper()
        prod = str(row['PRODUCT']).strip()

        # ✅ Always use seasonal from defaults (vendor-based)
        seasonal = default_val(vendor_no, None, "SEASONAL")

        # Default case
        step2_records.append([
            vendor_no,
            prodline,
            prod,
            repl_cost,
            base_price,
            list_price,
            seasonal
        ])

        # Handle IC/DC cores
        if core_flag == "Y":
            if vendor_no == 825:
                prodline_override = "WPCORE"
                repl_cost_icdc = base_price_icdc = list_price_icdc = 60
            elif vendor_no == 360:
                prodline_override = "GECORE"
                repl_cost_icdc = base_price_icdc = list_price_icdc = 55
            else:
                prodline_override = prodline
                repl_cost_icdc = repl_cost
                base_price_icdc = base_price
                list_price_icdc = list_price

            step2_records.append([
                vendor_no, prodline_override, "IC" + prod,
                repl_cost_icdc, base_price_icdc, list_price_icdc, seasonal
            ])
            step2_records.append([
                vendor_no, prodline_override, "DC" + prod,
                repl_cost_icdc, base_price_icdc, list_price_icdc, seasonal
            ])

    # Create DataFrame with the new SEASONAL column
    step2_df = pd.DataFrame(step2_records, columns=[
        "VENDOR NO", "PRODLINE", "PRODUCT",
        "REPL COST", "BASE PRICE", "LIST PRICE", "SEASONAL"
    ])

    step2_output = os.path.join(folder, "rawicswdata.csv")
    step2_df.to_csv(step2_output, index=False)
    print(f"ICSP upload generated for catalog adds, ICSW raw data export complete: {step2_output}")
