"""Speed-only temporal correction; all weights and other prediction heads are frozen."""
import numpy as np

from .sensor_height_variant import HeightVariant
from .sensor_temporal_model import validate,prepare,load
from .sensor_temporal_geometry import gather,window_indices

MODES={'blend50':.5,'causal':1.}


def prepare_speed(history,actions,present,base):
    result=prepare(history,actions,present,base)
    v=history[:,0,4];previous=history[:,1,4]
    result['causal_speed']=np.clip(v+np.where(present[:,1],v-previous,0),-1.5,2.)
    return result


def prepared_speed_data(data,base,budget):
    indices=window_indices(data);parts={k:[] for k in ('load','height','confidence','nearest','base','input_usable','causal_speed')}
    for start in range(0,len(indices),512):
        budget.check();h,a,p=gather(data,indices[start:start+512]);result=prepare_speed(h,a,p,base)
        for key in parts:parts[key].append(result[key])
    return {k:np.concatenate(v) for k,v in parts.items()},indices


class SpeedVariant:
    def __init__(self,model,mode):
        if mode not in MODES:raise ValueError('unknown frozen speed variant')
        self.model=model;self.mode=mode;self.height=HeightVariant(model,'geometric')

    def predict_prepared(self,prepared):
        result=self.height.predict_prepared(prepared);result['observation']=result['observation'].copy();weight=MODES[self.mode]
        result['observation'][:,4]=np.clip((1-weight)*result['observation'][:,4]+weight*prepared['causal_speed'],-1.5,2.)
        result['source']='temporal_geometric_height_speed_'+self.mode
        result['known_priors']=[*result['known_priors'],'observed-speed extrapolation blend '+str(weight)]
        result['score_source']='frozen original-model empirical score; validation calibrated for selected variant'
        return result

    def predict(self,history,actions,present):
        history,actions,present=validate(history,actions,present)
        return self.predict_prepared(prepare_speed(history,actions,present,self.model.base))


def load_variant(checkpoint,base_checkpoint,mode):
    model,metadata=load(checkpoint,base_checkpoint);return SpeedVariant(model,mode),metadata
