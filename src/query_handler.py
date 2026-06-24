import re
from typing import Any, Dict, List, Optional, Tuple


class QueryHandler:
    _OBJECT_KEYWORDS: Dict[str, List[str]] = {
        "license_plate": ["licence plate", "license plate", "number plate", "registration plate", "plate"],
        "motorcycle":    ["motorcycle", "motorbike", "two-wheeler", "two wheeler", "bike"],
        "vehicle":       ["vehicle", "car", "truck", "bus", "van", "automobile"],
        "person":        ["person", "people", "man", "woman", "men", "women", "human", "pedestrian", "individual"],
    }

    _PERSON_ATTRIBUTES: Dict[str, List[str]] = {
        "long hair":   ["long hair", "long-haired", "longhaired"],
        "short hair":  ["short hair", "short-haired"],
        "backpack":    ["backpack", "rucksack", "bag"],
        "helmet":      ["helmet"],
        "mask":        ["mask", "face mask"],
        "glasses":     ["glasses", "spectacles", "sunglasses"],
        "jacket":      ["jacket", "coat"],
    }

    # Patterns to parse MM:SS or plain seconds/minutes
    _TIME_PAT = r"(\d{1,2}:\d{2}(?:\.\d+)?|\d+\.?\d*\s*(?:seconds?|s|min(?:utes?)?|hrs?|hours?))"

    def parse(self, query: str) -> Dict[str, Any]:
        q = query.lower().strip()

        parsed: Dict[str, Any] = {
            "raw": query,
            "object_types": [],
            "attributes": [],
            "time_range": None,
            "time_after": None,
            "time_before": None,
        }

        for obj_type, kws in self._OBJECT_KEYWORDS.items():
            if any(kw in q for kw in kws):
                parsed["object_types"].append(obj_type)

        # Detect person attributes (even without explicit "person" keyword)
        for attr, kws in self._PERSON_ATTRIBUTES.items():
            if any(kw in q for kw in kws):
                parsed["attributes"].append(attr)
                if "person" not in parsed["object_types"]:
                    parsed["object_types"].append("person")

        # "between T1 and T2" or "between T1 to T2"
        range_re = re.compile(
            rf"between\s+{self._TIME_PAT}\s+(?:and|to)\s+{self._TIME_PAT}", re.I
        )
        m = range_re.search(q)
        if m:
            parsed["time_range"] = (self._to_seconds(m.group(1)), self._to_seconds(m.group(2)))

        # "after T"
        m = re.search(rf"after\s+{self._TIME_PAT}", q, re.I)
        if m:
            parsed["time_after"] = self._to_seconds(m.group(1))

        # "before T"
        m = re.search(rf"before\s+{self._TIME_PAT}", q, re.I)
        if m:
            parsed["time_before"] = self._to_seconds(m.group(1))

        # "in the first N seconds/minutes"
        m = re.search(r"first\s+(\d+\.?\d*)\s*(seconds?|s|min(?:utes?)?)", q, re.I)
        if m:
            val = float(m.group(1))
            unit = m.group(2).lower()
            end = val * 60 if unit.startswith("min") else val
            parsed["time_range"] = (0.0, end)

        # Fallback: no object type → search everything
        if not parsed["object_types"]:
            parsed["object_types"] = ["license_plate", "motorcycle", "vehicle", "person"]

        return parsed

    def filter_results(self, all_results: List[Dict], parsed: Dict) -> List[Dict]:
        filtered = []
        t_range: Optional[Tuple[float, float]] = parsed.get("time_range")
        t_after: Optional[float] = parsed.get("time_after")
        t_before: Optional[float] = parsed.get("time_before")
        obj_types: List[str] = parsed.get("object_types", [])
        attrs: List[str] = parsed.get("attributes", [])

        for r in all_results:
            ts = r.get("timestamp_sec", 0.0)

            if t_range and not (t_range[0] <= ts <= t_range[1]):
                continue
            if t_after is not None and ts < t_after:
                continue
            if t_before is not None and ts > t_before:
                continue
            if obj_types and r.get("type") not in obj_types:
                continue

            # Attribute filter only for persons
            if attrs and r.get("type") == "person":
                r_attrs = r.get("attributes", [])
                if not any(a in r_attrs for a in attrs):
                    continue

            filtered.append(r)

        # Deduplicate near-identical detections within 1-second windows
        filtered = self._deduplicate(filtered)
        return filtered

    def _deduplicate(self, results: List[Dict]) -> List[Dict]:
        """Remove duplicate detections that appear on consecutive frames."""
        seen: List[Dict] = []
        for r in results:
            is_dup = False
            for s in seen[-8:]:  # check recent results only
                if (s.get("type") == r.get("type")
                        and abs(s.get("timestamp_sec", 0) - r.get("timestamp_sec", 0)) < 1.0
                        and s.get("text") == r.get("text")
                        and s.get("text") is not None):
                    is_dup = True
                    break
            if not is_dup:
                seen.append(r)
        return seen

    def _to_seconds(self, time_str: str) -> float:
        time_str = time_str.strip()

        if ":" in time_str:
            parts = time_str.split(":")
            return int(parts[0]) * 60 + float(parts[1])

        m = re.match(r"(\d+\.?\d*)\s*(seconds?|s|min(?:utes?)?|hrs?|hours?)?", time_str, re.I)
        if not m:
            return 0.0
        val = float(m.group(1))
        unit = (m.group(2) or "s").lower()
        if unit.startswith("h"):
            return val * 3600
        if unit.startswith("min"):
            return val * 60
        return val
