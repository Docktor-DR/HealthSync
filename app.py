import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os
import pickle
import random
import time
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    'https://www.googleapis.com/auth/fitness.activity.read',
    'https://www.googleapis.com/auth/fitness.heart_rate.read',
    'https://www.googleapis.com/auth/fitness.body.read'
]

# Clean styling
st.markdown("""
<style>
    .main {padding: 2rem;}
    h1 {font-weight: 300; margin-bottom: 1rem;}
    .stButton>button {
        background: #000;
        color: #fff;
        border: none;
        padding: 0.75rem 2rem;
        border-radius: 4px;
        font-weight: 400;
    }
    .stButton>button:hover {background: #333;}
    .metric-row {margin: 2rem 0;}
</style>
""", unsafe_allow_html=True)

def generate_mock_data(days=7):
    dates = [(datetime.now() - timedelta(days=x)).strftime('%Y-%m-%d') for x in range(days)]
    return pd.DataFrame({
        'Date': dates,
        'Steps': [random.randint(5000, 15000) for _ in range(days)],
        'Calories': [random.randint(1800, 2800) for _ in range(days)],
        'Heart Rate': [random.randint(60, 100) for _ in range(days)],
        'Active Minutes': [random.randint(20, 90) for _ in range(days)],
        'Distance': [round(random.uniform(3, 12), 2) for _ in range(days)],
        'Move Minutes': [random.randint(30, 120) for _ in range(days)],
        'Heart Points': [random.randint(5, 50) for _ in range(days)],
        'Energy Expended': [random.randint(1800, 2800) for _ in range(days)],
        'Speed': [round(random.uniform(3, 8), 2) for _ in range(days)]
    })

def get_google_fit_service():
    creds = None
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                raise FileNotFoundError("credentials.json not found")
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    
    return build('fitness', 'v1', credentials=creds)

def get_fit_data(service, days=7):
    local_tz = datetime.now().astimezone().tzinfo
    end_time = datetime.now(local_tz).replace(hour=23, minute=59, second=59)
    start_time = (end_time - timedelta(days=days-1)).replace(hour=0, minute=0, second=0)
    data = []
    
    for i in range(days):
        day_start = (start_time + timedelta(days=i)).replace(hour=0, minute=0, second=0)
        day_end = day_start.replace(hour=23, minute=59, second=59)
        
        steps = 0
        calories = 0
        distance = 0
        heart_rate_values = []
        active_minutes = 0
        move_minutes = 0
        heart_points = 0
        speed_values = []
        
        start_ms = int(day_start.timestamp() * 1000)
        end_ms = int(day_end.timestamp() * 1000)
        
        # Steps
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{
                        "dataTypeName": "com.google.step_count.delta",
                        "dataSourceId": "derived:com.google.step_count.delta:com.google.android.gms:estimated_steps"
                    }],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            steps += value.get('intVal', 0)
        except:
            pass
        
        # Calories (Energy Expended)
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{
                        "dataTypeName": "com.google.calories.expended",
                        "dataSourceId": "derived:com.google.calories.expended:com.google.android.gms:merge_calories_expended"
                    }],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            calories += value.get('fpVal', 0)
        except:
            pass
        
        # Distance
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{
                        "dataTypeName": "com.google.distance.delta",
                        "dataSourceId": "derived:com.google.distance.delta:com.google.android.gms:merge_distance_delta"
                    }],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            distance += value.get('fpVal', 0)
        except:
            pass
        
        # Heart Rate
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{"dataTypeName": "com.google.heart_rate.bpm"}],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            hr = value.get('fpVal', 0)
                            if hr > 0:
                                heart_rate_values.append(hr)
        except:
            pass
        
        # Move Minutes
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{
                        "dataTypeName": "com.google.active_minutes",
                        "dataSourceId": "derived:com.google.active_minutes:com.google.android.gms:merge_active_minutes"
                    }],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            move_minutes += value.get('intVal', 0)
        except:
            pass
        
        # Heart Points (Intensity Minutes)
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{
                        "dataTypeName": "com.google.heart_minutes",
                        "dataSourceId": "derived:com.google.heart_minutes:com.google.android.gms:merge_heart_minutes"
                    }],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            heart_points += value.get('fpVal', 0)
        except:
            pass
        
        # Speed
        try:
            response = service.users().dataset().aggregate(
                userId='me',
                body={
                    "aggregateBy": [{"dataTypeName": "com.google.speed"}],
                    "bucketByTime": {"durationMillis": 86400000},
                    "startTimeMillis": start_ms,
                    "endTimeMillis": end_ms
                }
            ).execute()
            
            for bucket in response.get('bucket', []):
                for dataset in bucket.get('dataset', []):
                    for point in dataset.get('point', []):
                        for value in point.get('value', []):
                            spd = value.get('fpVal', 0)
                            if spd > 0:
                                speed_values.append(spd)
        except:
            pass
        
        avg_speed = sum(speed_values) / len(speed_values) if speed_values else 0
        
        data.append({
            'Date': day_start.strftime('%Y-%m-%d'),
            'Steps': steps,
            'Calories': int(calories),
            'Heart Rate': int(sum(heart_rate_values) / len(heart_rate_values)) if heart_rate_values else 0,
            'Active Minutes': int(active_minutes),
            'Distance': round(distance / 1000, 2),  # Convert to km
            'Move Minutes': int(move_minutes),
            'Heart Points': int(heart_points),
            'Energy Expended': int(calories),  # Same as calories
            'Speed': round(avg_speed * 3.6, 2)  # Convert m/s to km/h
        })
    
    return pd.DataFrame(data)


# Config
st.set_page_config(page_title="Biometric Dashboard", layout="wide")

# Header
st.title("Biometric Data Dashboard")
st.caption("Extract and visualize fitness data from Google Fit")

# Sidebar
with st.sidebar:
    st.header("Settings")
    
    demo_mode = st.checkbox("Demo Mode", value=False)
    days = st.slider("Days to Extract", 1, 30, 7)
    
    st.markdown("---")
    st.subheader("Auto-Refresh")
    
    auto_refresh = st.checkbox("Enable Auto-Refresh", value=False)
    if auto_refresh:
        interval = st.selectbox("Refresh Interval", [1, 5, 10, 15, 30], 
                               format_func=lambda x: f"{x} minute{'s' if x > 1 else ''}")
        st.caption(f"Data will refresh every {interval} minute{'s' if interval > 1 else ''}")
    
    st.markdown("---")
    
    if 'last_sync' in st.session_state:
        try:
            last = datetime.strptime(st.session_state['last_sync'], '%Y-%m-%d %H:%M:%S')
            mins = int((datetime.now() - last).total_seconds() / 60)
            if mins < 1:
                st.success("Last sync: Just now")
            else:
                st.success(f"Last sync: {mins} minute{'s' if mins > 1 else ''} ago")
        except:
            st.success(f"Last sync: {st.session_state['last_sync']}")
    
    st.markdown("---")
    
    with st.expander("About This Project"):
        st.markdown("""
        **Student:** Yurii  
        **Project:** PAP - Biometric Data Extraction
        
        **Original Goal:** Extract MyKronoz smartwatch data  
        **Challenge:** No public API available  
        **Solution:** Google Fit API integration  
        **Result:** Functional data extraction pipeline
        
        **Technologies:**
        - Python, Streamlit
        - Google Fit REST API
        - OAuth 2.0 Authentication
        - Plotly Visualizations
        """)
    
    with st.expander("How It Works"):
        st.markdown("""
        **Data Extraction Process:**
        1. OAuth 2.0 authentication with Google
        2. REST API calls to Google Fit endpoints
        3. Daily data aggregation
        4. Real-time visualization
        5. CSV export capability
        
        **Data Sources:**
        - Steps: Phone accelerometer
        - Calories: Estimated from activity
        - Heart Rate: Connected devices
        - Distance: GPS tracking
        - Active Minutes: Movement detection
        """)

# Auto-connect on startup if credentials exist
if 'fit_data' not in st.session_state and not demo_mode:
    if os.path.exists('token.pickle') and os.path.exists('credentials.json'):
        try:
            with st.spinner("Connecting to Google Fit..."):
                service = get_google_fit_service()
                df = get_fit_data(service, days)
                st.session_state['fit_data'] = df
                st.session_state['last_sync'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                st.session_state['demo_mode'] = False
                st.success("Connected to Google Fit!")
        except Exception as e:
            st.info("Click 'Connect to Google Fit' to authenticate")


# Main actions
col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    if demo_mode:
        st.info("Demo mode enabled - Showing sample data")
        df = generate_mock_data(days)
        st.session_state['fit_data'] = df
        st.session_state['demo_mode'] = True
    else:
        if st.button("Connect to Google Fit", type="primary"):
            with st.spinner("Connecting to Google Fit..."):
                try:
                    service = get_google_fit_service()
                    df = get_fit_data(service, days)
                    st.session_state['fit_data'] = df
                    st.session_state['last_sync'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    st.session_state['demo_mode'] = False
                    st.success("Successfully connected and extracted data!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Connection error: {e}")

with col2:
    if 'fit_data' in st.session_state and not demo_mode:
        if st.button("Refresh Data"):
            with st.spinner("Refreshing data..."):
                try:
                    service = get_google_fit_service()
                    df = get_fit_data(service, days)
                    st.session_state['fit_data'] = df
                    st.session_state['last_sync'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    st.success("Data refreshed!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Refresh error: {e}")

with col3:
    if 'fit_data' in st.session_state:
        csv = st.session_state['fit_data'].to_csv(index=False)
        st.download_button(
            "Export CSV",
            csv,
            f"fitness_data_{datetime.now().strftime('%Y%m%d')}.csv",
            "text/csv"
        )

# Display data
if 'fit_data' in st.session_state:
    df = st.session_state['fit_data']
    is_demo = st.session_state.get('demo_mode', False)
    
    if not is_demo and df['Steps'].sum() == 0:
        st.warning("No fitness data found. Make sure Google Fit is tracking your activity, or try Demo Mode.")
    
    st.markdown("---")
    
    # Main Metrics
    st.subheader("Overview")
    col1, col2, col3, col4, col5 = st.columns(5)
    
    col1.metric("Total Steps", f"{df['Steps'].sum():,}")
    col2.metric("Avg Calories", f"{df['Calories'].mean():,.0f}")
    col3.metric("Total Distance", f"{df['Distance'].sum():.1f} km")
    
    avg_hr = df['Heart Rate'].mean()
    col4.metric("Avg Heart Rate", f"{avg_hr:.0f} bpm" if avg_hr > 0 else "N/A")
    col5.metric("Active Minutes", f"{df['Active Minutes'].sum()}")
    
    st.markdown("---")
    
    # Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["Charts", "Trends", "Analysis", "Raw Data"])      
       
    with tab1:
        st.subheader("Activity Charts")
        
        # Row 1
        col1, col2 = st.columns(2)
        
        with col1:
            # Steps
            fig = px.bar(df, x='Date', y='Steps', title='Daily Steps')
            fig.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig, use_container_width=True)
            
            # Heart Rate
            if df['Heart Rate'].sum() > 0:
                fig = px.line(df, x='Date', y='Heart Rate', title='Heart Rate Trend', markers=True)
                fig.update_layout(showlegend=False, height=300)
                fig.update_traces(line_color='#ff4b4b')
                st.plotly_chart(fig, use_container_width=True)
            
            # Move Minutes
            fig = px.bar(df, x='Date', y='Move Minutes', title='Move Minutes', color='Move Minutes')
            fig.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Energy Expended
            fig = px.line(df, x='Date', y='Energy Expended', title='Energy Expended (Calories)', markers=True)
            fig.update_layout(showlegend=False, height=300)
            fig.update_traces(line_color='#00cc96')
            st.plotly_chart(fig, use_container_width=True)
            
            # Distance
            fig = px.area(df, x='Date', y='Distance', title='Distance (km)')
            fig.update_layout(showlegend=False, height=300)
            fig.update_traces(fill='tozeroy', line_color='#ab63fa')
            st.plotly_chart(fig, use_container_width=True)
            
            # Heart Points
            fig = px.bar(df, x='Date', y='Heart Points', title='Heart Points', color='Heart Points', color_continuous_scale='Reds')
            fig.update_layout(showlegend=False, height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        # Row 2 - Speed
        if df['Speed'].sum() > 0:
            fig = px.line(df, x='Date', y='Speed', title='Average Speed (km/h)', markers=True)
            fig.update_layout(showlegend=False, height=300)
            fig.update_traces(line_color='#ffa15a')
            st.plotly_chart(fig, use_container_width=True)
