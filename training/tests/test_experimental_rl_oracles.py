"""Independent scalar references checked against the actual PPO implementation."""

import math

import pytest
import torch

from kessel_training.ppo import PPO, PPOConfig, Rollout, advantages


def scalar_gae(rewards,values,next_values,terminated,truncated,gamma,lam):
    # Sum finite TD residual paths, independently of the reverse recursive kernel.
    result = []
    for start in range(len(rewards)):
        total = 0.0
        for end in range(start,len(rewards)):
            delta = rewards[end]-values[end]
            if not terminated[end]: delta += gamma*next_values[end]
            total += (gamma*lam)**(end-start)*delta
            if terminated[end] or truncated[end]: break
        result.append(total)
    return result


@pytest.mark.parametrize('gamma,lam',[(0.995,0.95),(1,1),(0.5,0)])
def test_real_gae_matches_forward_path_sum_across_mixed_boundaries(gamma,lam):
    rewards = [[1.,2.],[-3.,4.],[5.,-6.],[100.,200.]]
    values = [[.1,.2],[.3,.4],[.5,.6],[.7,.8]]
    nv = [[.3,.4],[.5,.6],[.7,.8],[.9,1.0]]
    term = [[False,False],[True,False],[False,False],[False,True]]
    trunc = [[False,False],[False,True],[False,False],[False,False]]
    tensors = [torch.tensor(v,dtype=torch.float64) for v in (rewards,values,nv)]
    actual,returns = advantages(*tensors,torch.tensor(term),torch.tensor(trunc),gamma,lam)
    for env in range(2):
        expected = scalar_gae(*[[row[env] for row in v] for v in (rewards,values,nv,term,trunc)],gamma,lam)
        assert actual[:,env].tolist() == pytest.approx(expected,abs=1e-12)
        assert returns[:,env].tolist() == pytest.approx([a+row[env] for a,row in zip(expected,values)])


class LikelihoodFixture(torch.nn.Module):
    feature_size = 1

    def __init__(self):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.tensor(0.,dtype=torch.float64))

    def evaluate(self,features,latent,*,generator):
        return features[:,0]+self.bias,self.bias.expand(len(features)),self.bias.expand(len(features))*0


def test_real_ppo_signed_clipping_loss_and_kl_match_scalar_objective():
    torch.set_num_threads(1)
    ratios = [1.4,0.6,1.4,0.6]
    rewards = [-2.,-1.,1.,2.]
    features = torch.tensor([math.log(v) for v in ratios],dtype=torch.float64).reshape(1,4,1)
    zeros = torch.zeros((1,4),dtype=torch.float64)
    rollout = Rollout(features,torch.zeros((1,4,4),dtype=torch.float64),zeros.clone(),zeros.clone(),
        zeros.clone(),torch.tensor([rewards],dtype=torch.float64),
        torch.ones((1,4),dtype=torch.bool),torch.zeros((1,4),dtype=torch.bool),[])
    cfg = PPOConfig(epochs=1,minibatch=4,value_weight=0,entropy_weight=0,target_kl=100)
    stats = PPO(LikelihoodFixture(),cfg).update(rollout,torch.Generator().manual_seed(7))
    scale = math.sqrt(sum(v*v for v in rewards)/4)+1e-8
    objective = sum(min(r*a/scale,max(0.8,min(1.2,r))*a/scale) for r,a in zip(ratios,rewards))/4
    assert stats['policy_loss'] == pytest.approx(-objective,abs=1e-12)
    assert stats['approximate_kl'] == pytest.approx(sum(r-1-math.log(r) for r in ratios)/4,abs=1e-12)
    assert stats['clip_fraction'] == 1 and stats['minibatch_updates'] == 1


def test_real_ppo_rejects_nonfinite_ratios_and_rolls_back():
    policy = LikelihoodFixture()
    zeros = torch.zeros((1,1),dtype=torch.float64)
    rollout = Rollout(torch.full((1,1,1),1000.,dtype=torch.float64),
        torch.zeros((1,1,4),dtype=torch.float64),zeros.clone(),zeros.clone(),zeros.clone(),
        torch.ones((1,1),dtype=torch.float64),torch.ones((1,1),dtype=torch.bool),
        torch.zeros((1,1),dtype=torch.bool),[])
    with pytest.raises(FloatingPointError):
        PPO(policy).update(rollout,torch.Generator().manual_seed(7))
    assert policy.bias.item() == 0
