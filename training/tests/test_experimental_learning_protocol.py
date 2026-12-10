import numpy as np
import pytest

from kessel_training.curriculum import TrainingEnv
from kessel_experimental.budget import Budget,BudgetExceeded
from kessel_experimental.learning_study import NoShapingEnv,metric_rank


def test_selection_never_rewards_a_faster_failed_cycle():
    a=dict(success=False,delivered_kg=0,collision=False,spilled_kg=0,cycle_s=60)
    assert metric_rank(a)==metric_rank(dict(a,cycle_s=1))
    assert metric_rank(dict(a,success=True,delivered_kg=2000))>metric_rank(a)


def test_no_shaping_arm_removes_stage_bonus_and_potential(monkeypatch):
    raw=np.array([.1]);info={'training_reward':{'raw_delivery_reward':raw}}
    monkeypatch.setattr(TrainingEnv,'step',lambda self,action:({},np.array([1.2]),None,None,info))
    env=object.__new__(NoShapingEnv)
    assert env.step(None)[1][0]==.1


def test_budget_checks_before_an_operation_and_does_not_charge_a_refused_call():
    b=Budget(dict(cpu_threads=1,wall_s=30,decisions=2,updates=0,model_rows=0,teacher_queries=0))
    b.charge(decisions=2)
    with pytest.raises(BudgetExceeded):b.charge(decisions=1)
    assert b.counts['decisions']==2
