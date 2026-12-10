import torch

from kessel_experimental.world_study import SequenceDynamics,batch,calibrate,rollout


def fixture():
    observations=torch.zeros((12,65));observations[:,3]=1;observations[:,12]=1;observations[:,40:]=1
    observations[:,0]=torch.arange(12)*0.01
    return [dict(observations=observations,actions=torch.zeros((11,4))) ]


def test_free_rollout_is_different_from_teacher_forcing_and_differentiable():
    torch.set_num_threads(1);torch.manual_seed(7)
    data=batch(fixture(),[(0,5)])
    model=SequenceDynamics();free=rollout(model,data,teacher_forced=False);teacher=rollout(model,data,teacher_forced=True)
    torch.testing.assert_close(free[0]['numeric_mean'],teacher[0]['numeric_mean'])
    assert not torch.equal(free[2]['numeric_mean'],teacher[2]['numeric_mean'])
    assert torch.allclose(torch.linalg.vector_norm(free[2]['numeric_mean'][...,2:4],dim=-1),torch.ones((1,1)))
    free[2]['numeric_mean'].sum().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())


def test_refusal_calibration_uses_only_the_given_validation_rows_and_can_fail():
    rows=[dict(objective='multi_step',teacher_forced=False,horizon=1,
               load_disagreement=float(i),errors={'high_error':i>1}) for i in range(4)]
    chosen=calibrate(rows)
    assert chosen['passed'] and chosen['threshold']==1
    for row in rows:row['errors']['high_error']=True
    failed=calibrate(rows)
    assert not failed['passed'] and failed['threshold'] is None
