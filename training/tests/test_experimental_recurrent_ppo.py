import copy

import pytest
import torch

from kessel_training.environment import LoaderEnv,SceneConfig
from kessel_training.ppo import PPOConfig
from kessel_experimental.recurrent import RecurrentPolicy
from kessel_experimental.recurrent_ppo import Collector,RecurrentPPO


def setup(max_steps=600):
    torch.set_num_threads(1);torch.manual_seed(7)
    policy=RecurrentPolicy()
    collector=Collector(LoaderEnv(2,seed=7,scene=SceneConfig(max_steps=max_steps)),policy,torch.Generator().manual_seed(19))
    return policy,collector


def test_recurrent_collection_bootstraps_final_time_limit_before_reset():
    policy,collector=setup(1);r=collector.collect(3)
    assert r['truncated'].all() and not r['terminated'].any() and len(r['episodes'])==6
    assert r['reset'].all() and not r['known'].any()
    assert not torch.equal(r['values'],r['next_values'])
    assert collector.env.episode_index.tolist()==[3,3]


def test_interrupted_collection_retains_environment_rng_and_memory_exactly():
    policy,collector=setup();collector.collect(4);state=collector.state_dict()
    expected=collector.collect(4)
    restored=Collector(LoaderEnv(2,seed=7),copy.deepcopy(policy),torch.Generator())
    restored.restore(state);actual=restored.collect(4)
    for key in ('observations','latent','values','next_values','rewards','reset','known'):
        torch.testing.assert_close(expected[key],actual[key],rtol=0,atol=0)


def test_recurrent_minibatches_preserve_sequences_and_mask_burn_in():
    policy,collector=setup();r=collector.collect(8);before=copy.deepcopy(policy.state_dict())
    algorithm=RecurrentPPO(policy,PPOConfig(epochs=1),burn_in=2,minibatch_envs=1)
    stats=algorithm.update(r,collector.generator)
    assert stats['minibatch_updates']==2
    assert sum(v['scored_rows'] for v in stats['records'])==12
    assert sum(v['burn_in_rows'] for v in stats['records'])==4
    assert any(not torch.equal(v,before[k]) for k,v in policy.state_dict().items())


def test_bad_update_rolls_back_parameters_optimizer_and_sampling_state():
    policy,collector=setup();r=collector.collect(4);before=copy.deepcopy(policy.state_dict());rng=collector.generator.get_state().clone()
    r['rewards'][1,0]=float('nan');algorithm=RecurrentPPO(policy,burn_in=1)
    with pytest.raises((FloatingPointError,ValueError)):algorithm.update(r,collector.generator)
    for key,value in policy.state_dict().items():torch.testing.assert_close(value,before[key],rtol=0,atol=0)
    torch.testing.assert_close(collector.generator.get_state(),rng,rtol=0,atol=0)
    assert not algorithm.optimiser.state
