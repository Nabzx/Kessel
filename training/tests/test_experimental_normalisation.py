import json

import pytest

from kessel_experimental.normalisation import Normalisation


def test_training_only_statistics_match_direct_batch_population_moments():
    norm = Normalisation(2)
    norm.update([[1,5],[3,5]],partition='train')
    assert norm.mean == [2,5] and norm.m2 == [2,0] and norm.count == [2,2]
    norm.freeze()
    assert norm.transform([[1,5],[3,5]],partition='test')['values'] == [[-1,0],[1,0]]
    for partition in ('train','validation','test'):
        with pytest.raises(ValueError): norm.update([[4,5]],partition=partition)


def test_masked_values_never_update_statistics_or_become_clean_measurements():
    norm = Normalisation(2)
    norm.update([[1,None],[3,None]],partition='train',masks=[[True,False],[True,False]])
    assert norm.count == [2,0] and norm.mean == [2,0]
    norm.freeze()
    result = norm.transform([[1,None]],partition='test',masks=[[True,False]])
    assert result == {'values':[[-1,0]],'valid':[[True,False]]}


def test_json_checkpoint_continuation_is_identical_and_eval_cannot_fit():
    norm = Normalisation(2)
    with pytest.raises(ValueError): norm.transform([[1,2]],partition='validation')
    with pytest.raises(ValueError): norm.update([[1,2]],partition='validation')
    norm.update([[1,2]],partition='train')
    restored = Normalisation.restore(json.loads(json.dumps(norm.state_dict())))
    for target in (norm,restored): target.update([[3,4],[5,6]],partition='train')
    assert norm.state_dict() == restored.state_dict()
    bad = norm.state_dict(); bad['count'][0] = True
    with pytest.raises(ValueError): Normalisation.restore(bad)
