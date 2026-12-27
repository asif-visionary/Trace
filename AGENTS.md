
# Trace - Project Instructions

## Project
Trace is an Intelligent Cybercrime Investigation
and Digital Evidence Correlation System for PS01.

## Architecture
- Frontend: React + TypeScript + Vite.
- Styling: Tailwind CSS.
- Backend: Python + FastAPI.
- Processing: Pandas, NetworkX, hashlib and regex.
- Graph: @xyflow/react.
- Charts: Recharts.
- Reports: ReportLab.
- Testing: Pytest.

## Main requirement
Both investigation scenarios must be functional.

Scenario A:
Phishing and UPI Fraud.

Scenario B:
After-Hours Insider Data Theft & Account Takeover.

Scenario B is the alternative insider-theft scenario,
NOT the older murder-investigation scenario.

Both scenarios must use the same investigation engine.

## Engineering rules
1. Implement real functionality, not static mockups.
2. Never hardcode performance results.
3. Never fabricate source line references.
4. Every finding must reference actual evidence.
5. Every graph edge must have a reason and source.
6. Preserve original timestamps alongside corrected times.
7. Apply clock correction only to the configured source.
8. Preserve uploaded evidence files.
9. Use deterministic, explainable detection rules.
10. No paid AI services or external API dependencies.
11. No authentication, RBAC or cloud deployment in MVP.
12. Do not create non-functional buttons or empty pages.

## Ethical and safety rules
- Synthetic or authorised public evidence only.
- No live network scanning.
- No malware execution.
- No real personal or financial records.
- Use masked fictional phone numbers and reserved test IPs.
- Treat findings as investigation leads, not proof of guilt.

## Development workflow
- Inspect existing code before editing.
- Keep backend and frontend concerns separate.
- Run tests after core implementation.
- Fix errors before declaring completion.
- Maintain the README and architecture documentation.
- Prefer simple working solutions over unnecessary abstractions.
