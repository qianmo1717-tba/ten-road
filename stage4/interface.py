"""Stage 5 integration. Never call the proxy replay filter here."""
from model import Filter,load,predict

class Online:
    def __init__(self):
        self.weights=load()
        self.belief=Filter()
    def forecast(self,key,state,candidates):
        prior=self.belief.get(key)
        return [predict(state,u,self.weights,prior) for u in candidates]
    def close(self,key,start,state,plan,actual,observation):
        # key = (scenario, seed, target). Only a final, matching command counts.
        def matches(x):
            return tuple(x.get("key",()))==key and x.get("start")==start and x.get("end")==start+25
        u=actual.get("action") if actual and actual.get("final") is True else None
        aligned=matches(observation) and (u is None or
            (matches(actual) and observation.get("code")==u["code"]))
        event=self.belief.observe(key,start,observation.get("end"),state,plan,u,
            observation.get("mode"),self.weights,aligned=aligned,
            usable=observation.get("usable") is True and not observation.get("forced",False))
        return dict(scenario=key[0],seed=key[1],target=key[2],state=state,
                    final_record=actual,observation=observation,audit=event)
    def reset(self):
        self.belief.reset()
