"""
delay_predictor.py - serves the XGBoost delay model (no training code, no FastAPI imports).

Loads  delay_model.joblib + model_metadata.json  written by the training notebook.
Handles: IATA carrier codes, case-insensitive input, unknown airline / airport / route
(with explicit flags), per-flight explanations, and ISO datetimes from the flight API.
"""
import calendar
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

# Half width of the Medium band, as a multiple of the spread (std dev) of predictions.
TIER_BAND_SIGMA = 0.75

DISCLAIMER = (
    "This is a statistical estimate based on historical patterns (airline, route, departure "
    "time, day and month). It does not use live weather, airport congestion or aircraft "
    "rotation, and is not a guarantee of the actual flight outcome. The training data is "
    "dominated by delayed flights, so use the estimate to compare options, not as a real-world probability."
)

# Flight-search APIs return IATA carrier codes - verify against real API responses.
IATA_CARRIERS = {"6E": "IndiGo", "AI": "Air India", "IX": "Air India Express", "QP": "Akasa Air",
                 "SG": "SpiceJet", "UK": "Vistara", "S5": "Star Air", "9I": "Alliance Air", "IC": "Fly91"}

# feature columns that belong to each human-readable factor
FACTOR_GROUPS = {
    "departure_time": ["Scheduled_Departure_Hour", "Peak_Hour"],
    "day_of_week": ["Day_of_Week", "Is_Weekend"],
    "month": ["Month"],
    "airline": ["Airline", "TE_Airline"],
    "route": ["Origin_Hub", "Dest_Hub", "TE_Origin_Airport", "TE_Route"],
}


class DelayPredictor:
    def __init__(self, model_dir):
        d = Path(model_dir)
        self.model = joblib.load(d / "delay_model.joblib")
        with open(d / "model_metadata.json") as f:
            self.meta = json.load(f)
        m = self.meta
        self.features = m["features"]
        self.airlines = m["airlines"]
        self.hubs = set(m["hubs"])
        self.peak_hours = set(m["peak_hours"])
        self.weekend = set(m["weekend_days"])
        self.maps = m["te_maps"]
        self.global_te = m["te_global_rate"]
        self.base_rate = m.get("base_rate", self.global_te)
        self.low_cut = m["risk_cutoffs"]["low_below"]
        self.high_cut = m["risk_cutoffs"]["high_from"]
        self.threshold = m["threshold"]
        self.known_airports = set(m["known_airports"])
        self.route_counts = m["route_counts"]
        self.reference = pd.DataFrame(m["reference_rows"])[self.features]
        self._airline_lookup = {a.casefold(): a for a in self.airlines}
        self.typical_average, self.typical_spread = self._typical_stats()

        covered = [c for cols in FACTOR_GROUPS.values() for c in cols]
        assert sorted(covered) == sorted(self.features), "every feature must belong to one factor group"
        self.predict("IndiGo", "DEL", "BOM", "2026-01-05T10:00:00")  # warm-up

    def _typical_stats(self):
        """Mean and spread of predicted risk over a fixed grid of common routes, hours and airlines."""
        rows = []
        for airline in self.airlines:
            for org, dst in (("DEL", "BOM"), ("BOM", "BLR"), ("DEL", "BLR"), ("MAA", "HYD"), ("CCU", "DEL")):
                for hour in (8, 13, 19):
                    ts = pd.Timestamp(f"2027-01-08T{hour:02d}:25:00")
                    rows.append(self._row(airline, org, dst, ts))
        frame = pd.DataFrame(rows)[self.features]
        frame["Airline"] = pd.Categorical(frame["Airline"], categories=self.airlines)
        probs = self.model.predict_proba(frame)[:, 1]
        return float(probs.mean()), float(probs.std())

    # ----------------------------------------------------------------
    def _norm_airline(self, airline):
        a = str(airline).strip()
        a = IATA_CARRIERS.get(a.upper(), a)
        return self._airline_lookup.get(a.casefold(), a)

    def _te(self, col, key):
        return float(self.maps[col].get(key, self.global_te))

    def _row(self, airline, origin, dest, ts):
        known_airline = airline in self.airlines
        return {
            "Airline": airline if known_airline else None,       # None -> missing category (XGBoost handles it)
            "Scheduled_Departure_Hour": ts.hour,
            "Day_of_Week": ts.dayofweek,
            "Month": ts.month,
            "Is_Weekend": int(ts.dayofweek in self.weekend),
            "Peak_Hour": int(ts.hour in self.peak_hours),
            "Origin_Hub": int(origin in self.hubs),
            "Dest_Hub": int(dest in self.hubs),
            "TE_Airline": self._te("Airline", airline) if known_airline else self.global_te,
            "TE_Origin_Airport": self._te("Origin_Airport", origin),
            "TE_Route": self._te("Route", f"{origin}_{dest}"),
        }

    def tier_for(self, probability, average=None, spread=None):
        """Normalise a probability into Low/Medium/High around the average risk.

        The Medium band is average +/- TIER_BAND_SIGMA * spread (std dev).
        """
        avg = self.typical_average if average is None else float(average)
        sd = self.typical_spread if spread is None else float(spread)
        band = TIER_BAND_SIGMA * sd
        if probability < avg - band:
            return "Low"
        if probability <= avg + band:
            return "Medium"
        return "High"

    def _tier(self, p, average=None, spread=None):
        return self.tier_for(p, average, spread)

    # ----------------------------------------------------------------
    def predict(self, airline, origin, destination, departure_datetime=None, flight_id=None,
                flight_date=None, departure_hour=None, average=None, spread=None):
        t0 = time.perf_counter()
        if departure_datetime is not None:
            ts = pd.Timestamp(departure_datetime)               # local time; timezone ignored
        elif flight_date is not None and departure_hour is not None:
            hour = int(departure_hour)
            if not 0 <= hour <= 23:
                raise ValueError("departure_hour must be 0-23")
            ts = pd.Timestamp(flight_date) + pd.Timedelta(hours=hour)
        else:
            raise ValueError("provide departure_datetime, or flight_date and departure_hour")

        airline_n = self._norm_airline(airline)
        org, dst = str(origin).strip().upper(), str(destination).strip().upper()
        if org == dst:
            raise ValueError("origin and destination must differ")

        real = pd.DataFrame([self._row(airline_n, org, dst, ts)])
        k = len(self.reference)
        frames = [real]
        for cols in FACTOR_GROUPS.values():                       # swap one factor group for reference flights
            swapped = pd.concat([real] * k, ignore_index=True)
            for c in cols:
                swapped[c] = self.reference[c].values
            frames.append(swapped)
        batch = pd.concat(frames, ignore_index=True)[self.features]
        batch["Airline"] = pd.Categorical(batch["Airline"], categories=self.airlines)
        probs = self.model.predict_proba(batch)[:, 1]
        p = float(probs[0])
        deltas = {g: p - float(probs[1 + i * k: 1 + (i + 1) * k].mean()) for i, g in enumerate(FACTOR_GROUPS)}

        return {
            "flight_id": flight_id,
            "input": {"airline": airline_n, "origin": org, "destination": dst,
                      "departure_datetime": ts.isoformat()},
            "delay_probability": round(p, 3),
            "delay_percent": round(p * 100, 1),
            "base_rate_percent": round(self.base_rate * 100, 1),
            "vs_average_pp": round((p - self.base_rate) * 100, 1),
            "predicted_delayed": bool(p >= self.threshold),
            "risk_tier": self._tier(p, average, spread),
            "top_factors": self._describe(deltas, airline_n, org, dst, ts),
            "fallbacks": self._fallbacks(airline_n, org, dst),
            "estimator": self.meta["model"],
            "estimator_version": self.meta["version"],
            "disclaimer": DISCLAIMER,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    # ----------------------------------------------------------------
    def _describe(self, deltas, airline, org, dst, ts, top_k=3):
        hour_txt = f"{ts.hour:02d}:00 hour" + (", peak period" if ts.hour in self.peak_hours else "")
        labels = {
            "departure_time": f"Departure time ({hour_txt})",
            "day_of_week": f"Day of week ({calendar.day_name[ts.dayofweek]})",
            "month": f"Month ({calendar.month_name[ts.month]})",
            "airline": f"Airline track record ({airline})",
            "route": f"Route and airports ({org} to {dst})",
        }
        ranked = sorted(deltas.items(), key=lambda kv: abs(kv[1]), reverse=True)
        return [{"factor": labels[g],
                 "effect": "increases risk" if d > 0 else "decreases risk",
                 "impact_pct_points": round(float(abs(d)) * 100, 1)}
                for g, d in ranked[:top_k] if abs(d) >= 0.002]

    def _fallbacks(self, airline, org, dst):
        known_airline = airline in self.airlines
        known_org, known_dst = org in self.known_airports, dst in self.known_airports
        seen = int(self.route_counts.get(f"{org}_{dst}", 0))
        notes = []
        if not known_airline:
            notes.append(f"Airline '{airline}' not in training data; using the overall average airline effect.")
        if not known_org:
            notes.append(f"Origin airport '{org}' not in training data; using the overall average.")
        if not known_dst:
            notes.append(f"Destination airport '{dst}' not in training data; using the overall average.")
        if known_org and known_dst and seen == 0:
            notes.append(f"Route {org}-{dst} has no history; using airport-level and overall averages.")
        elif 0 < seen < 10:
            notes.append(f"Route {org}-{dst} has only {seen} historical flights; estimate is less reliable.")
        return {"used": bool(notes), "unknown_airline": not known_airline, "unknown_origin": not known_org,
                "unknown_destination": not known_dst, "unknown_route": seen == 0,
                "route_flights_seen": seen, "notes": notes}

    def model_info(self):
        m = self.meta
        return {"model": m["model"], "version": m["version"], "target": m["target"],
                "trained_on": m["trained_on"], "threshold": self.threshold,
                "risk_cutoffs": m["risk_cutoffs"], "base_rate_percent": round(self.base_rate * 100, 1),
                "test_metrics": m["test_metrics_evaluation_phase"],
                "test_confidence_intervals": m.get("test_confidence_intervals"),
                "split_robustness": m.get("split_robustness"),
                "library_versions": m["library_versions"], "limitations": m["limitations"]}
