import pytest

from kessel_experimental.received_errors import errors


def test_empty_and_shortened_received_targets_never_get_zero_height_error():
    predicted=[0.0]*65;target=predicted.copy()
    assert errors(predicted,target,.1)['valid_height_mae_m'] is None
    assert errors(predicted,target,.04) is None
    target[40]=1;predicted[15]=.3
    result=errors(predicted,target,.1)
    assert result['valid_height_mae_m']==.3 and result['target_valid_cells']==1
    target[11]=.3
    assert errors(predicted,target,.1)['valid_height_mae_m'] is None
    with pytest.raises(ValueError):errors(predicted,target,.2)
