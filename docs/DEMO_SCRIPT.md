# Trace Backend Demo Script

## 1. Start the Backend API Server
From `c:\Users\Rehan\Desktop\Trace\backend`:
```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 2. Verify Health and Available Scenarios
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/scenarios
```

## 3. Demonstrate Scenario A (Phishing & UPI Fraud)
1. Load Scenario A:
   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/scenarios/scenario_a/load-demo
   ```
2. Inspect findings (`RULE-PHISH-01`, `RULE-WEB-01`, `RULE-SOCIAL-01`, `RULE-FRAUD-01`, `GAP-AUTH-01`):
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/api/cases/scenario_a/findings
   ```
3. Download source-linked PDF report:
   ```powershell
   Invoke-WebRequest http://127.0.0.1:8000/api/cases/scenario_a/report -OutFile scenario_a_report.pdf
   ```

## 4. Demonstrate Scenario B (Insider Data Theft & -120s Clock Drift)
1. Load Scenario B:
   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/scenarios/scenario_b/load-demo
   ```
2. Inspect chronological timeline showing `vpn_auth.csv` shifted by `-120s` (raw `17:04:45Z` -> corrected `17:02:45Z`, `22:32:45 IST`) ahead of `firewall.log` (`17:03:15Z`):
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/api/cases/scenario_b/timeline
   ```
3. Inspect `GAP-FW-01` detecting missing firewall corroboration for `203.0.113.88` and evaluation metrics:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/api/cases/scenario_b/findings
   Invoke-RestMethod http://127.0.0.1:8000/api/cases/scenario_b/evaluation
   ```
