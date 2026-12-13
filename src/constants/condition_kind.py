def hp_less_then_percent(max_hp:int, hp:int, threshold_percent: float) -> bool:
    return hp / max_hp * 100 < threshold_percent

def hp_under_percent(max_hp:int, hp:int, threshold_percent: float) -> bool:
    return hp / max_hp * 100 <= threshold_percent

def hp_more_than_percent(max_hp:int, hp:int, threshold_percent: float) -> bool:
    return hp / max_hp * 100 > threshold_percent

def hp_over_percent(max_hp:int, hp:int, threshold_percent: float) -> bool:
    return hp / max_hp * 100 >= threshold_percent

def has_over_meter(meter: int, threshold_meter: int):
    return meter >= threshold_meter
