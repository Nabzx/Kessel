import hashlib
import json
from pathlib import Path

import torch


def digest(weights):
    value=hashlib.sha256()
    for name,tensor in sorted(weights.items()):value.update(name.encode());value.update(tensor.numpy().tobytes())
    return value.hexdigest()


def test_each_selected_checkpoint_matches_the_saved_initial_or_fitted_policy():
    root=Path(__file__).resolve().parents[2]/'docs/phase-11/experimental-realism/learning-study'
    report=json.loads((root/'report.json').read_bytes())
    for row in report['runs']:
        state=torch.load(root/row['checkpoint'],map_location='cpu',weights_only=True)
        assert state['selected_final']==(row['selected']=='final')
        expected=state['final'] if state['selected_final'] else state['initial']
        for key in expected:torch.testing.assert_close(state['selected'][key],expected[key],rtol=0,atol=0)
        assert digest(state['selected'])==row['test']['checkpoint_sha256']
