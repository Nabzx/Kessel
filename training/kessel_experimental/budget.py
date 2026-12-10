"""Cumulative pre-operation accounting for single-thread study workers."""

import time


class BudgetExceeded(RuntimeError):pass


class Budget:
    def __init__(self,limits):
        self.limits=dict(limits);self.counts={k:0 for k in ('decisions','updates','model_rows','teacher_queries')}
        if self.limits.get('cpu_threads')!=1:raise ValueError('one CPU thread required')
        self.started=time.monotonic()

    def charge(self,**counts):
        if time.monotonic()-self.started>self.limits['wall_s']:raise BudgetExceeded('wall-time cap exhausted')
        if any(k not in self.counts or type(v) is not int or v<0 for k,v in counts.items()):
            raise ValueError('non-negative known operation counts required')
        if any(self.counts[k]+v>self.limits[k] for k,v in counts.items()):raise BudgetExceeded('operation cap exhausted')
        for key,value in counts.items():self.counts[key]+=value

    def report(self):return dict(**self.counts,wall_s=time.monotonic()-self.started,cpu_threads=1)
