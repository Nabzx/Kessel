"""Two frozen height variants; motion/load, weights and empirical score stay fixed."""
import numpy as np

from .sensor_temporal_model import validate, prepare, load

MODES = ('learned','geometric')


class HeightVariant:
    def __init__(self,model,mode):
        if mode not in MODES: raise ValueError('unknown frozen height variant')
        self.model = model; self.mode = mode

    def predict_prepared(self,prepared):
        result = self.model.predict_prepared(prepared)
        if self.mode == 'geometric':
            result['observation'] = result['observation'].copy()
            result['observation'][:,15:40] = prepared['nearest']
            result['known_priors'] = [*result['known_priors'],'height residual disabled; nearest calibrated temporal geometry']
        result['source'] = 'temporal_load_'+self.mode+'_height'
        result['height_mode'] = self.mode
        return result

    def predict(self,history,actions,present):
        history,actions,present = validate(history,actions,present)
        return self.predict_prepared(prepare(history,actions,present,self.model.base))


def load_variant(checkpoint,base_checkpoint,mode):
    model,meta = load(checkpoint,base_checkpoint)
    return HeightVariant(model,mode),meta
