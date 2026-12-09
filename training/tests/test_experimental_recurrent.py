import copy
import io

import pytest
import torch

from kessel_experimental.recurrent import ObservedDynamics,RecurrentPolicy


@pytest.fixture(autouse=True)
def bounded_cpu():
    torch.set_num_threads(1)
    torch.manual_seed(7)


def inputs():
    observation = torch.zeros((4,2,65))
    observation[...,3] = 1
    observation[...,12] = 1
    observation[...,40:] = 1
    actions = torch.zeros((4,2,4))
    known = torch.ones((4,2),dtype=torch.bool); known[0] = False
    reset = torch.zeros((4,2),dtype=torch.bool); reset[0] = True
    return observation,actions,known,reset


def test_actor_actions_likelihoods_values_and_gradients_are_finite():
    policy = RecurrentPolicy()
    prediction = policy(*inputs())
    sample = policy.sample(prediction,generator=torch.Generator().manual_seed(9))
    assert sample['action'].shape == (4,2,4) and sample['action'].abs().max() <= 1
    assert prediction['value'].shape == (4,2)
    assert torch.isfinite(sample['log_probability']).all()
    (sample['log_probability'].mean()+prediction['value'].square().mean()).backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in policy.parameters())


def test_reset_erases_prior_hidden_state_and_unknown_actions():
    policy = RecurrentPolicy()
    args = list(inputs())
    reference = policy(*args,hidden=torch.ones((1,2,32)))
    zero = policy(*args,hidden=torch.zeros((1,2,32)))
    torch.testing.assert_close(reference['mean'],zero['mean'],rtol=0,atol=0)
    args[1][0] = 1  # Unknown initial previous commands are masked, not features.
    unknown = policy(*args)
    torch.testing.assert_close(zero['mean'],unknown['mean'],rtol=0,atol=0)


def test_future_observation_does_not_change_an_earlier_policy_output():
    policy = RecurrentPolicy()
    args = list(inputs())
    before = policy(*args)['mean'].detach().clone()
    args[0][3] = 100
    after = policy(*args)['mean']
    torch.testing.assert_close(before[:3],after[:3],rtol=0,atol=0)
    assert not torch.equal(before[3],after[3])


def test_sequence_chunks_preserve_policy_state_without_resets():
    policy = RecurrentPolicy()
    args = inputs()
    whole = policy(*args)
    first = policy(*(v[:2] for v in args))
    second = policy(*(v[2:] for v in args),hidden=first['hidden'])
    torch.testing.assert_close(whole['mean'][2:],second['mean'],rtol=0,atol=0)


def test_model_conditions_on_proposed_action_and_has_finite_masked_loss():
    model = ObservedDynamics()
    args = inputs()
    actions = args[1]
    prediction = model(*args,actions)
    changed = model(*args,torch.ones_like(actions))
    assert not prediction['uncertainty_calibrated']
    assert not torch.equal(prediction['numeric_mean'],changed['numeric_mean'])
    target = args[0].clone()
    target[...,40:] = 0  # Entirely missing range must not add fake zero targets.
    zero = model.loss(prediction,target)
    missing_value = target.clone()
    missing_value[...,15:40] = 10000
    masked = model.loss(prediction,missing_value)
    torch.testing.assert_close(zero['loss'],masked['loss'],rtol=0,atol=0)
    zero['loss'].backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())


def test_probabilistic_samples_and_memory_checkpoint_are_reproducible():
    model = ObservedDynamics()
    args = inputs()
    prediction = model(*args,args[1])
    a = model.sample(prediction,generator=torch.Generator().manual_seed(13))
    b = model.sample(prediction,generator=torch.Generator().manual_seed(13))
    torch.testing.assert_close(a,b,rtol=0,atol=0)
    assert a.shape == (4,2,65) and torch.isfinite(a).all()
    assert ((a[...,40:]==0)|(a[...,40:]==1)).all()
    checkpoint = io.BytesIO(); torch.save(model.state_dict(),checkpoint); checkpoint.seek(0)
    restored = ObservedDynamics(); restored.load_state_dict(torch.load(checkpoint,weights_only=True))
    again = restored(*args,args[1])
    torch.testing.assert_close(prediction['numeric_mean'],again['numeric_mean'],rtol=0,atol=0)


def test_invalid_shapes_masks_and_nonfinite_features_are_rejected():
    policy = RecurrentPolicy()
    args = list(inputs())
    args[3] = args[3].float()
    with pytest.raises(ValueError): policy(*args)
    args = list(inputs()); args[0][0,0,0] = float('nan')
    with pytest.raises(ValueError): policy(*args)
    args = list(inputs()); args[1][0,0,0] = 2
    with pytest.raises(ValueError): policy(*args)
