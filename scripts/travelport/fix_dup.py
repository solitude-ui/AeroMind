# fix_dup.py - One-off patcher (already applied, do not rerun blindly): deduped client.py and added passengers/cabin/return_date to main.py search endpoint.

path = "backend/app/flight_services/travelport/client.py"
lines = open(path, encoding="utf-8-sig").read().splitlines()
assert lines[483].startswith("def _normalize_iata"), lines[483]
assert lines[571].startswith("def search_flights_api"), lines[571]
new = lines[:483] + lines[571:]
open(path, "w", encoding="utf-8", newline="\n").write("\n".join(new) + "\n")
print("deduped", len(lines), "->", len(new))
m = "backend/app/main.py"
t = open(m, encoding="utf-8-sig").read()
t = t.replace("from fastapi import FastAPI, Query\n", "from fastapi import FastAPI, Query\nfrom typing import Optional\n", 1)
old_sig = "    depart_date: str = Query(None)\n):"
new_sig = "    depart_date: str = Query(None),\n    passengers: int = Query(1),\n    cabin: str = Query('Economy'),\n    return_date: Optional[str] = Query(None)\n):"
assert old_sig in t
t = t.replace(old_sig, new_sig, 1)
old_call = "search_flights_api(from_iata or '', to_iata or '', depart_date or '2027-06-11')"
new_call = "search_flights_api(from_iata or '', to_iata or '', depart_date or '2026-12-20', passengers=passengers, cabin=cabin, return_date=return_date)"
assert old_call in t
t = t.replace(old_call, new_call, 1)
open(m, "w", encoding="utf-8", newline="\n").write(t)
print("main.py patched")
