"""Training-partition Welford statistics with frozen evaluation and checkpoints."""

import copy
import math

from .contracts import number


class Normalisation:
    def __init__(self, size=65, *, epsilon=1e-6):
        if type(size) is not int or not 1 <= size <= 256 or number(epsilon) <= 0:
            raise ValueError('bounded normalisation shape and positive epsilon required')
        self.size,self.epsilon = size,epsilon
        self.count,self.mean,self.m2 = [0]*size,[0.0]*size,[0.0]*size
        self.frozen = False

    def _rows(self,rows,masks):
        if not isinstance(rows,list) or not 1 <= len(rows) <= 10000:
            raise ValueError('bounded feature batch required')
        if masks is None: masks = [[True]*self.size for _ in rows]
        if len(masks) != len(rows): raise ValueError('mask batch differs')
        for row,mask in zip(rows,masks):
            if len(row) != self.size or len(mask) != self.size or any(type(v) is not bool for v in mask):
                raise ValueError('feature shape or validity mask differs')
            for value,valid in zip(row,mask):
                if valid: number(value)
        return masks

    def update(self, rows, *, partition, masks=None):
        if partition != 'train' or self.frozen:
            raise ValueError('statistics update requires an unfrozen training partition')
        masks = self._rows(rows,masks)
        for row,mask in zip(rows,masks):
            for j,(value,valid) in enumerate(zip(row,mask)):
                if not valid: continue
                self.count[j] += 1
                delta = value-self.mean[j]
                self.mean[j] += delta/self.count[j]
                self.m2[j] += delta*(value-self.mean[j])

    def freeze(self): self.frozen = True

    def transform(self, rows, *, partition, masks=None):
        if partition not in ('train','validation','test') or (partition != 'train' and not self.frozen):
            raise ValueError('evaluation requires frozen training statistics')
        masks = self._rows(rows,masks)
        scales = [math.sqrt(max(self.m2[i]/max(self.count[i],1),self.epsilon**2)) for i in range(self.size)]
        output = [[(value-self.mean[i])/scales[i] if valid else 0.0
                   for i,(value,valid) in enumerate(zip(row,mask))] for row,mask in zip(rows,masks)]
        return {'values':output,'valid':copy.deepcopy(masks)}

    def state_dict(self):
        return copy.deepcopy(dict(version='experimental-normalisation-1',size=self.size,
            epsilon=self.epsilon,count=self.count,mean=self.mean,m2=self.m2,frozen=self.frozen))

    @classmethod
    def restore(cls,saved):
        if set(saved) != {'version','size','epsilon','count','mean','m2','frozen'} or saved['version'] != 'experimental-normalisation-1':
            raise ValueError('unknown normalisation snapshot')
        norm = cls(saved['size'],epsilon=saved['epsilon'])
        if type(saved['frozen']) is not bool: raise ValueError('invalid frozen state')
        for key in ('count','mean','m2'):
            if len(saved[key]) != norm.size: raise ValueError('snapshot shape differs')
        if any(type(v) is not int or v < 0 for v in saved['count']): raise ValueError('invalid observation counts')
        for mean,m2 in zip(saved['mean'],saved['m2']):
            number(mean)
            if number(m2) < -1e-12: raise ValueError('invalid second moment')
        norm.count = saved['count'].copy(); norm.mean = saved['mean'].copy()
        norm.m2 = [max(0,v) for v in saved['m2']]; norm.frozen = saved['frozen']
        return norm
