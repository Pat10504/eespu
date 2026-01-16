"""
EV Energy Management Dashboard
ระบบจำลองการจัดการพลังงานสำหรับการชาร์จยานยนต์ไฟฟ้า

Dashboard นี้ประกอบด้วย:
1. Real-time Data Display - แสดงข้อมูลปัจจุบัน
2. Graph Visualization - กราฟพฤติกรรมโหลด
3. Control Panel - สถานะควบคุม
4. Alert System - ระบบแจ้งเตือน
"""

from flask import Flask, render_template, jsonify, request
import pandas as pd
import json
from datetime import datetime, timedelta
import os

app = Flask(__name__)

# Global variables
DATA_FILE = 'transformer_load_data.csv'
CHARGER_FILE = 'ev_chargers_info.csv'

def load_data():
    """โหลดข้อมูลจากไฟล์ CSV"""
    try:
        df = pd.read_csv(DATA_FILE)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df
    except Exception as e:
        print(f"Error loading data: {e}")
        return pd.DataFrame()

def load_charger_info():
    """โหลดข้อมูลสถานีชาร์จ"""
    try:
        return pd.read_csv(CHARGER_FILE)
    except Exception as e:
        print(f"Error loading charger info: {e}")
        return pd.DataFrame()

@app.route('/')
def index():
    """หน้าหลัก Dashboard"""
    return render_template('dashboard.html')

@app.route('/api/current-status')
def get_current_status():
    """API สำหรับดึงข้อมูลสถานะปัจจุบัน"""
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # ใช้ข้อมูลล่าสุด
    current = df.iloc[-1].to_dict()

    # คำนวณสถิติเพิ่มเติม
    today = df[df['date'] == df['date'].iloc[-1]]

    return jsonify({
        'current': {
            'timestamp': str(current['timestamp']),
            'total_load_kw': current['total_load_kw'],
            'total_load_percent': current['total_load_percent'],
            'base_load_kw': current['base_load_kw'],
            'ev_load_kw': current['ev_load_kw'],
            'transformer_temp_c': current['transformer_temp_c'],
            'active_chargers': int(current['active_chargers']),
            'total_chargers': int(current['total_chargers']),
            'is_peak_time': bool(current['is_peak_time']),
            'peak_period': current['peak_period'],
            'is_overload': bool(current['is_overload']),
            'is_critical': bool(current['is_critical']),
            'is_warning': bool(current['is_warning']),
            'available_capacity_kw': current['available_capacity_kw'],
            'transformer_rating_kw': current['transformer_rating_kw'],
            'load_limit_kw': current['load_limit_kw']
        },
        'today_stats': {
            'max_load_kw': today['total_load_kw'].max(),
            'min_load_kw': today['total_load_kw'].min(),
            'avg_load_kw': today['total_load_kw'].mean(),
            'peak_time_count': int(today['is_peak_time'].sum()),
            'overload_count': int(today['is_overload'].sum())
        }
    })

@app.route('/api/load-history')
def get_load_history():
    """API สำหรับดึงข้อมูลประวัติภาระ"""
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # รับพารามิเตอร์
    hours = request.args.get('hours', 24, type=int)

    # กรองข้อมูลตามช่วงเวลา
    end_time = df['timestamp'].max()
    start_time = end_time - timedelta(hours=hours)
    filtered_df = df[df['timestamp'] >= start_time]

    # เตรียมข้อมูลสำหรับกราฟ
    data = []
    for _, row in filtered_df.iterrows():
        data.append({
            'timestamp': row['timestamp'].strftime('%Y-%m-%d %H:%M'),
            'time': row['time'],
            'total_load_kw': row['total_load_kw'],
            'base_load_kw': row['base_load_kw'],
            'ev_load_kw': row['ev_load_kw'],
            'load_limit_kw': row['load_limit_kw'],
            'is_peak_time': bool(row['is_peak_time']),
            'total_load_percent': row['total_load_percent']
        })

    return jsonify(data)

@app.route('/api/daily-comparison')
def get_daily_comparison():
    """API สำหรับเปรียบเทียบภาระรายวัน"""
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # สรุปข้อมูลรายวัน
    daily = df.groupby('date').agg({
        'total_load_kw': ['max', 'min', 'mean'],
        'ev_load_kw': 'mean',
        'is_overload': 'sum',
        'is_peak_time': 'sum'
    }).reset_index()

    daily.columns = ['date', 'max_load', 'min_load', 'avg_load',
                     'avg_ev_load', 'overload_count', 'peak_time_count']

    return jsonify(daily.to_dict(orient='records'))

@app.route('/api/peak-analysis')
def get_peak_analysis():
    """API สำหรับวิเคราะห์ช่วง Peak Time"""
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # แยกข้อมูลตาม peak period
    analysis = df.groupby('peak_period').agg({
        'total_load_kw': ['mean', 'max', 'min'],
        'ev_load_kw': 'mean',
        'active_chargers': 'mean'
    }).reset_index()

    analysis.columns = ['period', 'avg_load', 'max_load', 'min_load',
                        'avg_ev_load', 'avg_active_chargers']

    return jsonify(analysis.to_dict(orient='records'))

@app.route('/api/hourly-profile')
def get_hourly_profile():
    """API สำหรับดึงโปรไฟล์รายชั่วโมง"""
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # สรุปข้อมูลรายชั่วโมง
    hourly = df.groupby('hour').agg({
        'total_load_kw': 'mean',
        'base_load_kw': 'mean',
        'ev_load_kw': 'mean',
        'total_load_percent': 'mean',
        'active_chargers': 'mean'
    }).reset_index()

    hourly['is_peak'] = hourly['hour'].apply(
        lambda h: (9 <= h <= 11) or (18 <= h <= 21)
    )

    return jsonify(hourly.to_dict(orient='records'))

@app.route('/api/alerts')
def get_alerts():
    """API สำหรับดึงการแจ้งเตือน"""
    df = load_data()
    if df.empty:
        return jsonify([])

    alerts = []

    # ตรวจสอบการแจ้งเตือนล่าสุด
    recent = df.tail(10)

    for _, row in recent.iterrows():
        if row['is_critical']:
            alerts.append({
                'type': 'critical',
                'message': f"ภาระวิกฤต! {row['total_load_percent']:.1f}% ที่เวลา {row['time']}",
                'timestamp': str(row['timestamp']),
                'load_percent': row['total_load_percent']
            })
        elif row['is_overload']:
            alerts.append({
                'type': 'warning',
                'message': f"ภาระเกินขีดจำกัด {row['total_load_kw']:,.0f} kW ที่เวลา {row['time']}",
                'timestamp': str(row['timestamp']),
                'load_percent': row['total_load_percent']
            })
        elif row['is_warning']:
            alerts.append({
                'type': 'info',
                'message': f"ภาระใกล้ถึงขีดจำกัด {row['total_load_percent']:.1f}%",
                'timestamp': str(row['timestamp']),
                'load_percent': row['total_load_percent']
            })

    return jsonify(alerts[-5:])  # ส่งกลับ 5 การแจ้งเตือนล่าสุด

@app.route('/api/chargers')
def get_chargers():
    """API สำหรับดึงข้อมูลสถานีชาร์จ"""
    chargers = load_charger_info()
    if chargers.empty:
        return jsonify([])

    return jsonify(chargers.to_dict(orient='records'))

@app.route('/api/simulate-time')
def simulate_time():
    """
    API สำหรับจำลองการเปลี่ยนเวลา
    ใช้สำหรับทดสอบระบบ
    """
    df = load_data()
    if df.empty:
        return jsonify({'error': 'No data available'})

    # รับพารามิเตอร์เวลาที่ต้องการจำลอง
    index = request.args.get('index', 0, type=int)

    if index >= len(df):
        index = len(df) - 1

    row = df.iloc[index]

    return jsonify({
        'index': index,
        'max_index': len(df) - 1,
        'data': {
            'timestamp': str(row['timestamp']),
            'total_load_kw': row['total_load_kw'],
            'total_load_percent': row['total_load_percent'],
            'base_load_kw': row['base_load_kw'],
            'ev_load_kw': row['ev_load_kw'],
            'transformer_temp_c': row['transformer_temp_c'],
            'active_chargers': int(row['active_chargers']),
            'is_peak_time': bool(row['is_peak_time']),
            'peak_period': row['peak_period'],
            'is_overload': bool(row['is_overload']),
            'is_critical': bool(row['is_critical']),
            'is_warning': bool(row['is_warning']),
            'available_capacity_kw': row['available_capacity_kw']
        }
    })

if __name__ == '__main__':
    print("=" * 60)
    print("🔌 EV Energy Management Dashboard")
    print("=" * 60)
    print("\n📊 Starting server...")
    print("   Dashboard URL: http://localhost:5000")
    print("\n💡 API Endpoints:")
    print("   - GET /api/current-status")
    print("   - GET /api/load-history?hours=24")
    print("   - GET /api/daily-comparison")
    print("   - GET /api/peak-analysis")
    print("   - GET /api/hourly-profile")
    print("   - GET /api/alerts")
    print("   - GET /api/chargers")
    print("   - GET /api/simulate-time?index=0")
    print("\n" + "=" * 60)

    app.run(debug=True, host='0.0.0.0', port=5000)
