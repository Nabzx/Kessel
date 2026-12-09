import copy
import json
import math

import pytest

from kessel_experimental.sensors import Channel, SensorStream, validate_record


def stream(**kwargs):
    return SensorStream({'carried_kg':Channel('kg','scalar',**kwargs)},seed=7)


def sample(sensor,value=10,t=0):
    sensor.capture({'carried_kg':value},t)
    return sensor.receive(t)


def test_clean_sensor_is_exact_and_quantisation_exposes_saturation():
    assert sample(stream(),12.3)['channels']['carried_kg']['value'] == 12.3
    quantised = sample(stream(resolution=0.5,minimum=0,maximum=10),12.3)['channels']['carried_kg']
    assert quantised['value'] == 10 and quantised['saturated']
    assert sample(stream(resolution=0.5),1.25)['channels']['carried_kg']['value'] == 1.0


def test_records_reject_privileged_data_future_clocks_and_duplicate_identity():
    record = sample(stream())
    bad = dict(record,physical_state=[1])
    with pytest.raises(ValueError): validate_record(bad)
    bad = copy.deepcopy(record); bad['channels']['carried_kg']['capture_s'] = 1
    with pytest.raises(ValueError): validate_record(bad)
    with pytest.raises(ValueError): validate_record(record,previous=record)
    bad = copy.deepcopy(record); bad['channels']['carried_kg']['unit'] = 'tonnes'
    with pytest.raises(ValueError): validate_record(bad)


def test_missing_channels_have_no_invented_values_or_calibration():
    record = stream(delay_s=1).receive(0)
    channel = record['channels']['carried_kg']
    assert channel['value'] is None and channel['capture_s'] is None and not channel['valid']
    channel['value'] = 0
    with pytest.raises(ValueError): validate_record(record)
    with pytest.raises(ValueError): SensorStream({'future_mass':Channel('kg','scalar')})


def test_fixed_bias_persists_without_becoming_a_target_or_a_random_walk():
    sensor = stream(fixed_bias=5,episode_bias_sigma=2)
    first = sample(sensor)['channels']['carried_kg']['value']
    assert sample(sensor,t=0.1)['channels']['carried_kg']['value'] == first
    assert sample(stream(fixed_bias=5,episode_bias_sigma=2))['channels']['carried_kg']['value'] == first
    assert sample(stream(fixed_bias=5))['channels']['carried_kg']['value'] == 15


def test_drift_stays_within_declared_bound():
    sensor = stream(drift_sigma_per_sqrt_s=5,drift_bound=0.4)
    values = [sample(sensor,t=i/10)['channels']['carried_kg']['value'] for i in range(100)]
    assert all(9.6 <= v <= 10.4 for v in values)
    assert len(set(values)) > 2
    with pytest.raises(ValueError): stream(drift_sigma_per_sqrt_s=1)


def test_correlated_noise_has_expected_lag_and_zero_noise_identity():
    def series(tau):
        sensor = stream(noise_sigma=1,noise_tau_s=tau)
        return [sample(sensor,0,i/10)['channels']['carried_kg']['value'] for i in range(1000)]
    def correlation(values):
        mean = sum(values)/len(values)
        return sum((a-mean)*(b-mean) for a,b in zip(values,values[1:]))/sum((a-mean)**2 for a in values[:-1])
    assert correlation(series(1)) > 0.75
    assert abs(correlation(series(0))) < 0.15
    assert sample(stream(noise_sigma=0,noise_tau_s=1),3)['channels']['carried_kg']['value'] == 3


def test_independent_sampling_clocks_and_held_reading_age():
    sensor = SensorStream({'x_m':Channel('m','world',period_s=0.1),
                           'carried_kg':Channel('kg','scalar',period_s=0.2)})
    sensor.capture({'x_m':0,'carried_kg':0},0)
    sensor.receive(0)
    sensor.capture({'x_m':1,'carried_kg':1},0.1)
    record = sensor.receive(0.1)
    assert record['channels']['x_m']['capture_s'] == 0.1
    assert record['channels']['carried_kg']['capture_s'] == 0
    assert record['channels']['carried_kg']['value'] == 0
    again = sensor.receive(0.31)
    assert again['channels']['carried_kg']['capture_s'] == 0
    assert not again['channels']['carried_kg']['valid']


def test_late_capture_counts_missed_slots_without_backfilled_history():
    sensor = stream()
    sample(sensor,t=0)
    record = sample(sensor,20,t=0.35)
    assert sensor.counts['skipped_capture_slots'] == 2
    assert record['channels']['carried_kg']['capture_s'] == 0.35
    assert sensor.counts['captured'] == 2


def test_burst_loss_never_substitutes_synthetic_truth():
    sensor = stream(dropout_enter=1,dropout_exit=0)
    for i in range(10):
        record = sample(sensor,1000,t=i/10)
        assert record['channels']['carried_kg']['value'] is None
    assert sensor.counts['dropped'] == 10 and not sensor.queue


def test_delivery_reordering_never_replaces_a_newer_capture():
    sensor = stream(delay_s=0.2,delay_jitter_s=0.3,max_age_s=10)
    previous = None
    for i in range(100):
        record = sample(sensor,i,i/10)
        validate_record(record,previous=previous)
        previous = record
    assert sensor.counts['stale_packets'] > 0
    assert sensor.counts['delivered'] > 0


def test_snapshot_resume_preserves_rng_bias_drift_bursts_and_packets_exactly():
    sensor = stream(episode_bias_sigma=1,noise_sigma=2,noise_tau_s=0.5,
                    drift_sigma_per_sqrt_s=0.2,drift_bound=1,
                    dropout_enter=0.2,dropout_exit=0.3,delay_s=0.3,delay_jitter_s=0.2)
    for i in range(10): sample(sensor,i,i/10)
    restored = SensorStream.restore(json.loads(json.dumps(sensor.state_dict())))
    for i in range(10,40):
        assert sample(sensor,i,i/10) == sample(restored,i,i/10)
    assert sensor.state_dict() == restored.state_dict()


def test_queue_overflow_is_bounded_visible_and_not_a_silent_delivery():
    sensor = SensorStream({'carried_kg':Channel('kg','scalar',delay_s=100)},queue_cap=2)
    for i in range(5): sample(sensor,i,i/10)
    assert len(sensor.queue) == 2 and sensor.counts['overflow_packets'] == 3
    with pytest.raises(ValueError): sensor.capture({'carried_kg':1},0.4)
    with pytest.raises(ValueError): sensor.receive(0.3)
