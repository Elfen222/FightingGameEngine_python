from defs.motion import Motion


class Character:
    def __init__(self, character_name, max_hp, motions):
        self.name = character_name
        self.max_hp = max_hp
        self.motions = motions # Dictionary of Motion objects
        self.character_id = 0 # Placeholder if needed, or derived
        self.stan_gauge = 100 # Default if not in new config structure, or add to config

    def to_json(self):
        motion_dict = {}
        for name, motion in self.motions.items():
            motion_dict[name] = motion.to_json()
            
        return {
            "max_hp": self.max_hp,
            # "max_stan_gauge": self.stan_gauge, # Not in sample config, add if needed
            "motion": motion_dict
        }

    @classmethod
    def from_json(cls, name, data):
        motions = {}
        for m_name, m_data in data.get("motion", {}).items():
            motions[m_name] = Motion.from_json(m_name, m_data)
            
        return cls(
            character_name=name,
            max_hp=data.get("max_hp", 100),
            motions=motions
        )
