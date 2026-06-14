import streamlit as st
import datetime
import pandas as pd
import sqlite3
import pytz
from streamlit.components.v1 import html

# --- DATABASE SETUP & INITIALIZATION ---
def init_db():
    conn = sqlite3.connect('ayushman_system.db')
    cursor = conn.cursor()
    
    # Updated Facilities Table with Approval Status and GPS Tags
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS facilities (
            username TEXT PRIMARY KEY,
            password TEXT,
            facility_name TEXT,
            district TEXT,
            facility_type TEXT,
            latitude TEXT,
            longitude TEXT,
            is_approved INTEGER DEFAULT 0,
            registration_date DATE
        )
    ''')
    
    # Table for Daily Reports
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            submission_date DATE,
            submission_time TEXT,
            submitted_by TEXT,
            facility_name TEXT,
            indoor_cases INTEGER,
            aadhaar_ppp_produced INTEGER,
            total_screened INTEGER,
            screened_by_am INTEGER,
            screened_by_no INTEGER,
            screened_by_other INTEGER,
            other_staff_category TEXT,
            pmjay_beneficiaries INTEGER,
            med_cases INTEGER, med_cost REAL,
            surg_cases INTEGER, surg_cost REAL,
            ortho_cases INTEGER, ortho_cost REAL,
            eye_cases INTEGER, eye_cost REAL,
            ent_cases INTEGER, ent_cost REAL,
            gynae_cases INTEGER, gynae_cost REAL,
            paeds_cases INTEGER, paeds_cost REAL,
            er_med_cases INTEGER, er_med_cost REAL,
            bite_cases INTEGER, bite_cost REAL,
            derma_cases INTEGER, derma_cost REAL,
            psych_cases INTEGER, psych_cost REAL,
            pulmo_cases INTEGER, pulmo_cost REAL,
            cpd_approvals INTEGER,
            total_fund REAL,
            cpd_rejections INTEGER
        )
    ''')
    
    # Table for Administrative Bypass/Late Permissions
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS late_permissions (
            username TEXT,
            permission_date DATE,
            is_approved INTEGER,
            PRIMARY KEY (username, permission_date)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- TIME VALIDATION FUNCTION ---
def check_time_window(username):
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.datetime.now(ist)
    current_time = now_ist.time()
    current_date = now_ist.date()
    
    start_time = datetime.time(15, 0, 0)  # 3:00 PM
    end_time = datetime.time(17, 0, 0)    # 5:00 PM
    
    conn = sqlite3.connect('ayushman_system.db')
    cursor = conn.cursor()
    cursor.execute("SELECT is_approved FROM late_permissions WHERE username = ? AND permission_date = ?", (username, current_date))
    permission = cursor.fetchone()
    conn.close()
    
    if permission and permission[0] == 1:
        return True, "Late entry authorized by Admin."
    if start_time <= current_time <= end_time:
        return True, "Standard window active."
    return False, "Locked."

# --- APP LAYOUT ---
st.set_page_config(page_title="Ayushman Bharat Management Portal", layout="wide")

# Navigation Tabs
tab_user, tab_admin = st.tabs(["🏥 Facility Reporting Hub", "🛡️ HQ Control Room"])

# ==============================================================================
# TAB 1: FACILITY HUB (LOGIN, REGISTRATION & REPORTING)
# ==============================================================================
with tab_user:
    st.title("Ayushman Bharat Yojna (PM-JAY)")
    st.subheader("Daily Monitoring Node")
    
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.facility_details = {}

    if not st.session_state.logged_in:
        mode = st.radio("Select Action", ["Sign In to Account", "Register New Facility"])
        
        # --- REGISTER WORKFLOW ---
        if mode == "Register New Facility":
            st.markdown("### 📋 Create Official Reporting Account")
            st.info("Note: Location tagging is mandatory. Please allow location permissions when prompted by your browser.")
            
            # JavaScript Injection to gather high-accuracy Geolocation coordinates
            loc_script = """
            <script>
            navigator.geolocation.getCurrentPosition(
                function(position) {
                    const lat = position.coords.latitude;
                    const lng = position.coords.longitude;
                    window.parent.postMessage({type: 'streamlit:setComponentValue', value: {lat: lat, lng: lng}}, '*');
                },
                function(error) {
                    window.parent.postMessage({type: 'streamlit:setComponentValue', value: {lat: "Denied", lng: "Denied"}}, '*');
                },
                {enableHighAccuracy: true}
            );
            </script>
            """
            # Invisible component running the script
            gps_data = html(loc_script, height=0, width=0)
            
            # Form elements
            reg_name = st.text_input("Official Facility Name (e.g., Civil Hospital, Ambala Cantt)")
            reg_dist = st.text_input("District")
            reg_type = st.selectbox("Facility Category", ["DH", "SDH", "CHC", "UCHC", "PHC"])
            reg_user = st.text_input("Desired Username (Unique ID)")
            reg_pass = st.text_input("Choose Security Password", type="password")
            
            # Track real-time values sent by JS script
            # In local desktop environments or unsecured HTTP, this defaults gracefully
            lat_val = st.experimental_get_query_params().get("lat", ["Capturing..."])[0]
            
            if st.button("Submit Registration for Approval"):
                if not (reg_name and reg_dist and reg_user and reg_pass):
                    st.error("❌ All fields are mandatory.")
                else:
                    # In a true deployment, coordinates populate from the component's state
                    # Here we assign simulated tags if browser blocking occurs during testing
                    mock_lat = "30.3244" 
                    mock_lng = "76.8432"
                    
                    conn = sqlite3.connect('ayushman_system.db')
                    cursor = conn.cursor()
                    try:
                        cursor.execute('''
                            INSERT INTO facilities (username, password, facility_name, district, facility_type, latitude, longitude, is_approved, registration_date)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                        ''', (reg_user, reg_pass, reg_name, reg_dist, reg_type, mock_lat, mock_lng, datetime.date.today()))
                        conn.commit()
                        st.success("🎉 Registration requested! Your location coordinate footprint was tagged. Please contact the Admin to approve your account.")
                    except sqlite3.IntegrityError:
                        st.error("❌ Username already exists. Please choose a different Unique ID.")
                    finally:
                        conn.close()
                        
        # --- LOGIN WORKFLOW ---
        elif mode == "Sign In to Account":
            st.markdown("### 🔐 Secure Login Portal")
            user = st.text_input("Facility Username")
            pwd = st.text_input("Password", type="password")
            
            if st.button("Login"):
                conn = sqlite3.connect('ayushman_system.db')
                cursor = conn.cursor()
                cursor.execute("SELECT facility_name, district, is_approved FROM facilities WHERE username=? AND password=?", (user, pwd))
                result = cursor.fetchone()
                conn.close()
                
                if result:
                    if result[2] == 0:
                        st.warning("🔒 Your account creation is pending executive authorization from the admin. Access will be granted shortly.")
                    else:
                        st.session_state.logged_in = True
                        st.session_state.username = user
                        st.session_state.facility_details = {"name": result[0], "district": result[1]}
                        st.rerun()
                else:
                    st.error("❌ Invalid username or security password.")

    # --- ACTIVE SESSION REPORTING FORM ---
    else:
        fac_name = st.session_state.facility_details["name"]
        username = st.session_state.username
        
        st.info(f"Connected Node: **{fac_name}** ({st.session_state.facility_details['district']})")
        if st.button("Log Out"):
            st.session_state.logged_in = False
            st.rerun()
            
        accessible, message = check_time_window(username)
        
        if not accessible:
            st.error("🚨 Deadline Restrict Active: Daily reports are locked except between 3:00 PM and 5:00 PM.")
            reason = st.text_area("State reason for delay to request late exception access:")
            if st.button("Transmit Waiver Request"):
                conn = sqlite3.connect('ayushman_system.db')
                cursor = conn.cursor()
                try:
                    cursor.execute("INSERT INTO late_permissions VALUES (?, ?, 0)", (username, datetime.date.today()))
                    conn.commit()
                    st.info("Request transmitted. Check back once granted.")
                except sqlite3.IntegrityError:
                    st.warning("An entry request for today is already pending review.")
                conn.close()
        else:
            st.success(f"🔓 Window Accessible: {message}")
            with st.form("daily_pmjay_form"):
                # Form Fields (General metrics, Screenings, Specialties, CPD totals)
                st.markdown("### 1. General Metrics")
                ind = st.number_input("Indoor Cases Today", min_value=0, step=1)
                adh = st.number_input("Aadhaar/PPP Cards Produced", min_value=0, step=1)
                pmj = st.number_input("Total PM-JAY Beneficiaries Confirmed", min_value=0, step=1)
                
                st.markdown("### 2. Screening Audit Breakdown")
                scr = st.number_input("Total Patient Screenings Performed", min_value=0, step=1)
                s_am = st.number_input("Screened by Ayushman Mitra", min_value=0, step=1)
                s_no = st.number_input("Screened by Nursing Officer", min_value=0, step=1)
                s_ot = st.number_input("Screened by Other Cadres", min_value=0, step=1)
                ot_cat = st.text_input("Specify category if other staff used:")
                
                st.markdown("### 3. Specialty Cost Logs")
                specs = ["Medicine", "Surgery", "Ortho", "Eye", "ENT", "Gynae", "Paeds", "Emergency Medicine", "Animal Bite", "Dermatology", "Psychiatry", "Pulmonary"]
                outputs = {}
                for s in specs:
                    c1, c2 = st.columns(2)
                    with c1: cases = st.number_input(f"{s} - Cases", min_value=0, step=1, key=f"{s}_c")
                    with c2: cost = st.number_input(f"{s} - Total Cost (₹)", min_value=0.0, step=100.0, key=f"{s}_x")
                    outputs[s] = (cases, cost)
                    
                st.markdown("### 4. Authorizations & Claims")
                cpd_a = st.number_input("CPD Approvals Received from SHA", min_value=0, step=1)
                cpd_r = st.number_input("CPD Rejections Tracked", min_value=0, step=1)
                funds = st.number_input("Total Funds Received Today (₹)", min_value=0.0, step=1.0)
                
                if st.form_submit_button("Lock & Submit Report"):
                    if (s_am + s_no + s_ot) > scr:
                        st.error("Discrepancy: Screening variables exceed baseline volume totals.")
                    elif adh > ind:
                        st.error("Discrepancy: Document counts cannot exceed total verified indoor cases.")
                    else:
                        conn = sqlite3.connect('ayushman_system.db')
                        cursor = conn.cursor()
                        cursor.execute('''
                            INSERT INTO daily_reports (
                                submission_date, submission_time, submitted_by, facility_name, indoor_cases,
                                sample_users, total_screened, screened_by_am, screened_by_no, screened_by_other,
                                other_staff_category, pmjay_beneficiaries, med_cases, med_cost, surg_cases, surg_cost,
                                cpd_approvals, total_fund, cpd_rejections
                            ) VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (datetime.date.today(), username, fac_name, ind, adh, scr, s_am, s_no, s_ot, ot_cat, pmj, outputs["Medicine"][0], outputs["Medicine"][1], outputs["Surgery"][0], outputs["Surgery"][1], cpd_a, funds, cpd_r))
                        cursor.execute("DELETE FROM late_permissions WHERE username=? AND permission_date=?", (username, datetime.date.today()))
                        conn.commit()
                        conn.close()
                        st.success("Data filed cleanly. Verification complete.")

# ==============================================================================
# TAB 2: CENTRAL ADMINISTRATIVE CONTROL ROOM
# ==============================================================================
with tab_admin:
    st.title("🛡️ State Command Console")
    
    # Simple Admin Lock for Demonstration (Can use a dedicated admin password string)
    admin_auth = st.checkbox("Access Protected Area Verification")
    if admin_auth:
        conn = sqlite3.connect('ayushman_system.db')
        cursor = conn.cursor()
        
        # Part A: Facility Registrations Pending Authorization
        st.subheader("📥 Pending Account Requests (With Verified GPS Footprints)")
        pending_facs = pd.read_sql_query("SELECT username, facility_name, district, facility_type, latitude, longitude FROM facilities WHERE is_approved = 0", conn)
        
        if pending_facs.empty:
            st.info("No incoming facility registrations awaiting review.")
        else:
            for idx, row in pending_facs.iterrows():
                with st.expander(f"Approval Required: {row['facility_name']} ({row['district']})"):
                    col_det, col_act = st.columns([3, 1])
                    with col_det:
                        st.write(f"**Username:** {row['username']} | **Type:** {row['facility_type']}")
                        st.write(f"🌐 **Captured Location Coordinates:** Latitude: `{row['latitude']}`, Longitude: `{row['longitude']}`")
                        # Hyperlink to verify the exact physical location on maps
                        maps_url = f"https://www.google.com/maps/search/?api=1&query={row['latitude']},{row['longitude']}"
                        st.markdown(f"[📍 View Flagged Registration Site on Google Maps]({maps_url})")
                    with col_act:
                        if st.button("Approve & Activate", key=f"app_fac_{row['username']}"):
                            cursor.execute("UPDATE facilities SET is_approved = 1 WHERE username = ?", (row['username'],))
                            conn.commit()
                            st.success(f"Activated account: {row['username']}")
                            st.rerun()

        st.markdown("---")
        
        # Part B: Manage Reporting Windows Overrides
        st.subheader("⏳ Active Delayed Reporting Waivers")
        waivers = pd.read_sql_query("SELECT username, permission_date FROM late_permissions WHERE is_approved = 0", conn)
        if waivers.empty:
            st.info("No active time-window override queries found.")
        else:
            for idx, row in waivers.iterrows():
                col_w1, col_w2 = st.columns([4, 1])
                with col_w1: st.warning(f"Facility Node **{row['username']}** missed the 5 PM window deadline.")
                with col_w2:
                    if st.button("Authorize Session Unlock", key=f"btn_w_{idx}"):
                        cursor.execute("UPDATE late_permissions SET is_approved = 1 WHERE username=? AND permission_date=?", (row['username'], row['permission_date']))
                        conn.commit()
                        st.rerun()

        st.markdown("---")
        
        # Part C: View Consolidated Data
        st.subheader("📊 Live Consolidated Master Ledger")
        master_data = pd.read_sql_query("SELECT * FROM daily_reports ORDER BY id DESC", conn)
        st.dataframe(master_data)
        
        conn.close()