"""Agronomic calculations from weather: degree days, disease risk, spray windows, soil readiness.

Everything here is metric and free of I/O so it is easy to test and to reuse with any weather
provider. The disease rules are simple screening indicators, not diagnoses; growers should confirm
with their local extension service.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class Hour:
    time: datetime  # local time at the garden
    temp_c: float | None
    rh_pct: float | None
    precip_mm: float | None = 0.0
    precip_prob: float | None = None
    wind_kmh: float | None = None
    gust_kmh: float | None = None
    soil_temp_c: float | None = None
    is_day: bool = True


# ---------- Growing degree days ----------
def gdd(tmax_c: float, tmin_c: float, base_c: float = 10.0, upper_c: float = 30.0) -> float:
    """Modified averaging method: cap the high at `upper_c`, floor both temps at `base_c`.

    The standard method used by US extension services for corn and vegetables.
    """
    hi = min(max(tmax_c, base_c), upper_c)
    lo = min(max(tmin_c, base_c), upper_c)
    return max(0.0, (hi + lo) / 2 - base_c)


def c_days_to_f_days(value: float) -> float:
    """Degree days scale by 9/5 between Celsius and Fahrenheit (the base offsets cancel)."""
    return value * 9 / 5


# ---------- Leaf wetness and disease risk ----------
WET_RH = 90.0  # % relative humidity treated as a wet leaf when there is no wetness sensor
WET_PRECIP_MM = 0.1


def is_wet(h: Hour) -> bool:
    return (h.rh_pct is not None and h.rh_pct >= WET_RH) or (h.precip_mm or 0) >= WET_PRECIP_MM


@dataclass
class DaySummary:
    day: date
    tmin_c: float | None
    tmax_c: float | None
    wet_hours: int
    humid_hours: int  # hours with RH >= 90%
    mean_wet_temp_c: float | None
    soil_temp_c: float | None
    risks: list[dict] = field(default_factory=list)


def summarize_days(hours: list[Hour]) -> list[DaySummary]:
    by_day: dict[date, list[Hour]] = {}
    for h in hours:
        by_day.setdefault(h.time.date(), []).append(h)

    out = []
    for day in sorted(by_day):
        hs = by_day[day]
        temps = [h.temp_c for h in hs if h.temp_c is not None]
        wet = [h for h in hs if is_wet(h)]
        wet_temps = [h.temp_c for h in wet if h.temp_c is not None]
        soil = [h.soil_temp_c for h in hs if h.soil_temp_c is not None]
        out.append(
            DaySummary(
                day=day,
                tmin_c=min(temps) if temps else None,
                tmax_c=max(temps) if temps else None,
                wet_hours=len(wet),
                humid_hours=sum(1 for h in hs if h.rh_pct is not None and h.rh_pct >= WET_RH),
                mean_wet_temp_c=round(sum(wet_temps) / len(wet_temps), 1) if wet_temps else None,
                soil_temp_c=round(sum(soil) / len(soil), 1) if soil else None,
            )
        )
    return out


def _is_hutton_day(d: DaySummary) -> bool:
    return d.tmin_c is not None and d.tmin_c >= 10 and d.humid_hours >= 6


def assess_disease_risk(days: list[DaySummary]) -> list[DaySummary]:
    """Attach risk indicators to each day (mutates and returns `days`).

    - Late blight (tomato, potato): Hutton criteria, used by UK potato blight warnings: two
      consecutive days with a minimum of 10°C or more and at least 6 hours at 90%+ humidity.
    - Downy mildew (cucurbits, basil, lettuce, brassicas): screening heuristic of 6+ wet hours at
      a mild 10-25°C during the wet period.
    - Fungal leaf spots (early blight, Septoria, Alternaria): screening heuristic of 10+ wet
      hours at 15-30°C.
    """
    for i, d in enumerate(days):
        d.risks = []
        prev = days[i - 1] if i > 0 else None
        if _is_hutton_day(d):
            if prev is not None and _is_hutton_day(prev) and prev.day == d.day - timedelta(days=1):
                d.risks.append(_risk("Late blight", "high", "Hutton period: 2 warm, humid days",
                                     "Tomato, potato"))
            else:
                d.risks.append(_risk("Late blight", "watch", "Warm, humid day; one more starts a "
                                     "Hutton period", "Tomato, potato"))

        t = d.mean_wet_temp_c
        if t is not None and 10 <= t <= 25 and d.wet_hours >= 6:
            level = "high" if d.wet_hours >= 10 else "elevated"
            d.risks.append(_risk("Downy mildew", level, f"{d.wet_hours} wet hours at {t:.0f}°C",
                                 "Cucurbits, basil, lettuce, brassicas"))
        if t is not None and 15 <= t <= 30 and d.wet_hours >= 10:
            d.risks.append(_risk("Fungal leaf spots", "elevated",
                                 f"{d.wet_hours} wet hours at {t:.0f}°C",
                                 "Tomato (early blight, Septoria), carrots, beets"))
    return days


def _risk(name: str, level: str, reason: str, crops: str) -> dict:
    return {"disease": name, "level": level, "reason": reason, "crops": crops}


# ---------- Spray windows ----------
@dataclass(frozen=True)
class SprayRules:
    min_wind_kmh: float = 3.0  # below this, temperature inversions can carry drift far
    max_wind_kmh: float = 16.0  # ~10 mph
    max_gust_kmh: float = 24.0  # ~15 mph
    min_temp_c: float = 4.0
    max_temp_c: float = 29.0  # hotter raises volatility and leaf burn risk
    rainfast_hours: int = 4  # dry hours needed after spraying
    rain_prob_pct: float = 50.0


def hour_is_sprayable(hours: list[Hour], i: int, rules: SprayRules = SprayRules()) -> bool:
    h = hours[i]
    if not h.is_day or (h.precip_mm or 0) > 0:
        return False
    if h.wind_kmh is None or not (rules.min_wind_kmh <= h.wind_kmh <= rules.max_wind_kmh):
        return False
    if h.gust_kmh is not None and h.gust_kmh > rules.max_gust_kmh:
        return False
    if h.temp_c is None or not (rules.min_temp_c <= h.temp_c <= rules.max_temp_c):
        return False
    for later in hours[i + 1 : i + 1 + rules.rainfast_hours]:
        if (later.precip_mm or 0) >= 0.2 or (later.precip_prob or 0) >= rules.rain_prob_pct:
            return False
    return True


def spray_windows(
    hours: list[Hour], start: datetime, horizon_hours: int = 72, min_length: int = 2
) -> list[dict]:
    """Runs of consecutive sprayable hours from `start`, at least `min_length` hours long."""
    windows: list[dict] = []
    run: list[Hour] = []
    end = start + timedelta(hours=horizon_hours)

    def close_run():
        if len(run) >= min_length:
            winds = [h.wind_kmh for h in run if h.wind_kmh is not None]
            windows.append(
                {
                    "start": run[0].time,
                    "end": run[-1].time + timedelta(hours=1),
                    "hours": len(run),
                    "max_wind_kmh": round(max(winds), 1) if winds else None,
                }
            )

    for i, h in enumerate(hours):
        if h.time < start.replace(minute=0, second=0, microsecond=0) or h.time >= end:
            continue
        if hour_is_sprayable(hours, i):
            run.append(h)
        else:
            close_run()
            run = []
    close_run()
    return windows


# ---------- Soil readiness ----------
def sow_status(min_soil_c: float, recent_c: float | None, upcoming_c: float | None) -> str:
    """'ready' if soil has been and will stay warm enough, 'soon' if it's warming into range."""
    if recent_c is None:
        return "unknown"
    if recent_c >= min_soil_c and (upcoming_c is None or upcoming_c >= min_soil_c):
        return "ready"
    if upcoming_c is not None and upcoming_c >= min_soil_c:
        return "soon"
    return "too_cold"
