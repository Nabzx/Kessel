"""Untrained observation-only neural prototypes; no runtime integration."""

import math

import torch
from torch import nn
from torch.nn import functional as F


def finite_cpu(tensor,name):
    if not isinstance(tensor,torch.Tensor) or tensor.device.type != 'cpu' or not tensor.is_floating_point() or not torch.isfinite(tensor).all():
        raise ValueError(f'{name} requires finite CPU floating-point values')


class HistoryEncoder(nn.Module):
    def __init__(self,hidden=32):
        super().__init__()
        if type(hidden) is not int or not 4 <= hidden <= 128: raise ValueError('bounded recurrent width required')
        self.hidden = hidden
        self.gru = nn.GRU(70,hidden)

    def forward(self,observations,previous_actions,previous_known,reset,hidden=None):
        finite_cpu(observations,'observations'); finite_cpu(previous_actions,'previous actions')
        if observations.ndim != 3 or observations.shape[-1] != 65:
            raise ValueError('observations require time,batch,65 shape')
        t,b,_ = observations.shape
        if not 1 <= t <= 64 or not 1 <= b <= 64 or previous_actions.shape != (t,b,4):
            raise ValueError('bounded sequence/action shapes required')
        for mask in (previous_known,reset):
            if mask.dtype != torch.bool or mask.device.type != 'cpu' or mask.shape != (t,b):
                raise ValueError('boolean sequence masks required')
        if (previous_actions.abs() > 1).any(): raise ValueError('normalised action bounds exceeded')
        if observations.dtype != self.gru.weight_ih_l0.dtype or previous_actions.dtype != observations.dtype:
            raise ValueError('prototype dtype differs from parameters')
        if hidden is None: hidden = observations.new_zeros((1,b,self.hidden))
        finite_cpu(hidden,'hidden state')
        if hidden.shape != (1,b,self.hidden) or hidden.dtype != observations.dtype:
            raise ValueError('hidden-state shape/dtype differs')
        inputs = torch.cat((observations,previous_actions*previous_known[...,None],
                            previous_known[...,None].to(observations.dtype)),dim=-1)
        outputs = []
        for i in range(t):
            hidden = hidden*(~reset[i])[None,:,None]
            output,hidden = self.gru(inputs[i:i+1],hidden)
            outputs.append(output)
        return torch.cat(outputs,dim=0),hidden


def log_probability(mean,log_std,latent):
    normal = torch.distributions.Normal(mean,log_std.exp())
    jacobian = 2*(math.log(2)-latent-F.softplus(-2*latent))
    return (normal.log_prob(latent)-jacobian).sum(dim=-1)


class RecurrentPolicy(nn.Module):
    def __init__(self,hidden=32):
        super().__init__()
        self.encoder = HistoryEncoder(hidden)
        self.actor = nn.Linear(hidden,4)
        self.critic = nn.Linear(hidden,1)
        self.log_std = nn.Parameter(torch.full((4,),-0.5))

    def forward(self,observations,previous_actions,previous_known,reset,hidden=None):
        features,hidden = self.encoder(observations,previous_actions,previous_known,reset,hidden)
        return {'mean':self.actor(features),'log_std':self.log_std.clamp(-5,1).expand(*features.shape[:2],4),
                'value':self.critic(features).squeeze(-1),'hidden':hidden}

    @staticmethod
    def sample(prediction,*,generator,deterministic=False):
        mean,std = prediction['mean'],prediction['log_std'].exp()
        latent = mean if deterministic else mean+std*torch.randn(mean.shape,dtype=mean.dtype,generator=generator)
        return {'action':latent.tanh(),'latent':latent,
                'log_probability':log_probability(mean,prediction['log_std'],latent)}


class ObservedDynamics(nn.Module):
    """Conditional numeric Gaussian heads and Bernoulli validity, uncalibrated.

    Heading is deterministic and unit-normalised, trained by cosine distance.
    Gaussian means are unconstrained raw outputs; they require later physical
    plausibility/refusal gates before any proposed use in a viewer or controller.
    """

    def __init__(self,hidden=32):
        super().__init__()
        self.encoder = HistoryEncoder(hidden)
        self.head = nn.Sequential(nn.Linear(hidden+4,64),nn.SiLU(),nn.Linear(64,106))

    def forward(self,observations,previous_actions,previous_known,reset,proposed_actions,hidden=None):
        features,hidden = self.encoder(observations,previous_actions,previous_known,reset,hidden)
        finite_cpu(proposed_actions,'proposed actions')
        if proposed_actions.shape != (*observations.shape[:2],4) or (proposed_actions.abs()>1).any():
            raise ValueError('proposed action shape/bounds differ')
        if proposed_actions.dtype != observations.dtype: raise ValueError('proposed action dtype differs')
        outputs = self.head(torch.cat((features,proposed_actions),dim=-1))
        raw_mean = outputs[...,:40]
        raw_heading = raw_mean[...,2:4]
        norm = torch.linalg.vector_norm(raw_heading,dim=-1,keepdim=True)
        fallback = torch.zeros_like(raw_heading); fallback[...,1] = 1
        heading = torch.where(norm>1e-8,raw_heading/norm.clamp_min(1e-8),fallback)
        mean = torch.cat((raw_mean[...,:2],heading,raw_mean[...,4:]),dim=-1)
        return {'numeric_mean':mean,'numeric_log_std':outputs[...,40:80].clamp(-7,5),
                'freshness_logit':outputs[...,80],'range_logits':outputs[...,81:],
                'hidden':hidden,'uncertainty_calibrated':False}

    @staticmethod
    def loss(prediction,target):
        finite_cpu(target,'received targets')
        mean = prediction['numeric_mean']
        if target.shape != (*mean.shape[:2],65): raise ValueError('target observation shape differs')
        truth = target[...,:40]
        range_mask = target[...,40:65]
        freshness = target[...,12]
        if not (((range_mask==0)|(range_mask==1)).all() and ((freshness==0)|(freshness==1)).all()):
            raise ValueError('received target masks must be boolean-valued')
        if not torch.allclose(torch.linalg.vector_norm(truth[...,2:4],dim=-1),
                              torch.ones_like(freshness),atol=1e-5,rtol=1e-5):
            raise ValueError('target heading must be unit length')
        mask = torch.ones_like(truth)
        mask[...,2:4] = 0; mask[...,12] = 0; mask[...,15:40] = range_mask
        log_std = prediction['numeric_log_std']
        nll = 0.5*((truth-mean)*(-log_std).exp()).square()+log_std+0.5*math.log(2*math.pi)
        numeric = (nll*mask).sum()/mask.sum().clamp_min(1)
        heading = (1-(truth[...,2:4]*mean[...,2:4]).sum(dim=-1)).mean()
        validity = F.binary_cross_entropy_with_logits(prediction['range_logits'],range_mask)
        fresh = F.binary_cross_entropy_with_logits(prediction['freshness_logit'],freshness)
        loss = numeric+heading+validity+fresh
        if not torch.isfinite(loss): raise FloatingPointError('non-finite sensor model objective')
        return {'loss':loss,'numeric_nll':numeric,'heading_cosine':heading,
                'range_bce':validity,'freshness_bce':fresh}

    @staticmethod
    def sample(prediction,*,generator):
        mean = prediction['numeric_mean']
        value = mean+prediction['numeric_log_std'].exp()*torch.randn(mean.shape,dtype=mean.dtype,generator=generator)
        # Heading has a deterministic head, not an invented Gaussian angle model.
        value = torch.cat((value[...,:2],mean[...,2:4],value[...,4:]),dim=-1)
        fresh = (torch.rand(prediction['freshness_logit'].shape,generator=generator)<prediction['freshness_logit'].sigmoid()).to(value.dtype)
        validity = (torch.rand(prediction['range_logits'].shape,generator=generator)<prediction['range_logits'].sigmoid()).to(value.dtype)
        value = torch.cat((value[...,:12],fresh[...,None],value[...,13:]),dim=-1)
        return torch.cat((value,validity),dim=-1)
