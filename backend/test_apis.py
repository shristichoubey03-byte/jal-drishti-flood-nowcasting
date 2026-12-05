import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'jal_drishti.settings')
django.setup()

from django.test import Client

def run_tests():
    c = Client()
    endpoints = [
        ('/api/pilot-areas/', 'Pilot Areas List'),
        ('/api/roads/', 'Road Segments List'),
        ('/api/drainage/', 'Drainage Network List'),
        ('/api/historical-events/', 'Historical Events List'),
        ('/api/citizen-reports/', 'Citizen Reports List'),
        ('/api/weather/current/', 'Live Weather Current'),
        ('/api/weather/forecast/', 'Weather 0-3h Forecast'),
        ('/api/risk/summary/', 'Risk Summary KPI'),
        ('/api/telemetry/summary/', 'Telemetry Summary'),
        ('/api/roads/1/forecast/', 'Road 1 Forecast Timeline'),
        ('/api/roads/1/explanation/', 'Road 1 Explainability'),
    ]

    print("========================================")
    print("  JAL DRISHTI BACKEND API TEST SUITE   ")
    print("========================================")
    passed = 0
    for url, desc in endpoints:
        res = c.get(url)
        status_ok = (res.status_code == 200)
        mark = "[PASS]" if status_ok else "[FAIL]"
        print(f"{mark} {res.status_code} - {desc:<30} ({url})")
        if status_ok:
            passed += 1

    # Test POST /api/routes/calculate/
    route_res = c.post('/api/routes/calculate/', data={
        'origin_lat': 28.5540,
        'origin_lon': 77.2330,
        'dest_lat': 28.5465,
        'dest_lon': 77.2415,
        'time_horizon': 'now'
    }, content_type='application/json')
    route_ok = (route_res.status_code == 200)
    print(f"{'[PASS]' if route_ok else '[FAIL]'} {route_res.status_code} - Safe Route Calculation       (/api/routes/calculate/)")
    if route_ok:
        passed += 1

    # Test POST /api/citizen-reports/
    report_res = c.post('/api/citizen-reports/', data={
        'description': 'Waterlogging near metro gate with severe flooding',
        'category': 'WATERLOGGING',
        'severity': 'HIGH',
        'latitude': 28.5520,
        'longitude': 77.2350
    }, content_type='application/json')
    report_ok = (report_res.status_code == 201)
    print(f"{'[PASS]' if report_ok else '[FAIL]'} {report_res.status_code} - Citizen GPS Report Submit   (/api/citizen-reports/)")
    if report_ok:
        passed += 1

    print("========================================")
    print(f"RESULT: {passed}/{len(endpoints) + 2} API Tests Passed Successfully!")
    print("========================================")

if __name__ == '__main__':
    run_tests()
