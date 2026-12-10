import copy

import pytest
import torch

from kessel_experimental.cycle_imitation import episode,forward_episodes,supervised_loss
from kessel_experimental.recurrent import RecurrentPolicy


def sample(length=4,partition='train'):
    return episode([[0.0]*65 for _ in range(length)],[[.2,-.3,.4,-.5] for _ in range(length)],
                   [[-.1,.2,-.3,.4] for _ in range(length)],dict(partition=partition,seed=7))


def test_previous_command_is_applied_history_not_the_current_teacher_label():
    data=sample()
    assert data['inputs'].shape==(4,70)
    assert data['inputs'][0,65:].tolist()==[0,0,0,0,0]
    torch.testing.assert_close(data['inputs'][1,65:69],torch.tensor([.2,-.3,.4,-.5]))
    assert data['inputs'][1,69]==1
    with pytest.raises(ValueError):sample(partition='validation')


def test_packed_training_forward_matches_causal_runtime_without_phase_inputs():
    torch.set_num_threads(1);torch.manual_seed(7);policy=RecurrentPolicy()
    data=sample(5);actual,_,_=forward_episodes(policy,[data]);h=None;steps=[]
    for i,row in enumerate(data['inputs']):
        p=policy(row[None,None,:65],row[None,None,65:69],row[None,None,69].bool(),
                 torch.tensor([[i==0]]),h)
        steps.append(p['mean'][0].tanh());h=p['hidden']
    torch.testing.assert_close(actual,torch.stack(steps),rtol=1e-5,atol=1e-7)


def test_padding_never_produces_an_action_target_and_gradients_are_finite():
    torch.set_num_threads(1);torch.manual_seed(7);policy=RecurrentPolicy()
    predicted,target,valid=forward_episodes(policy,[sample(5),sample(2)])
    baseline=supervised_loss(predicted,target,valid)
    changed=target.clone();changed[~valid]=999
    torch.testing.assert_close(baseline,supervised_loss(predicted,changed,valid),rtol=0,atol=0)
    baseline.backward()
    assert all(p.grad is None or torch.isfinite(p.grad).all() for p in policy.parameters())


def test_appending_a_privileged_phase_feature_breaks_the_input_contract():
    with pytest.raises(ValueError):episode([[0.0]*66],[[0]*4],[[0]*4],dict(partition='train'))


def test_learner_evaluation_has_no_reference_or_teacher_fallback(monkeypatch):
    from kessel_training.environment import SceneConfig
    from kessel_experimental.budget import Budget
    from kessel_experimental import learning_study
    def forbidden(*args,**kwargs):raise AssertionError('teacher called during learner evaluation')
    monkeypatch.setattr(learning_study,'ReferenceController',forbidden)
    torch.set_num_threads(1);torch.manual_seed(7)
    budget=Budget(dict(decisions=2,updates=0,model_rows=2,teacher_queries=0,wall_s=30,cpu_threads=1))
    result=learning_study.evaluate(RecurrentPolicy(),7,SceneConfig(max_steps=1),budget,kind='observed_recurrent_imitation')
    assert result['decisions']==1 and budget.counts['teacher_queries']==0
