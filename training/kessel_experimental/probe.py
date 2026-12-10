"""Snapshot/replay of the isolated longitudinal actuator and sensor test bed."""

from dataclasses import asdict

from .mechanics import Actuator, traction
from .sensors import SensorStream, Channel


class Probe:
    def __init__(self,seed=7):
        self.actuator = Actuator()
        self.sensors = SensorStream({'x_m':Channel('m','world',noise_sigma=0.01,noise_tau_s=0.3,
            delay_s=0.2,delay_jitter_s=0.1,dropout_enter=0.1,dropout_exit=0.4)},seed=seed)
        self.x = self.speed = 0.0
        self.index = 0

    def step(self,command):
        for _ in range(5):
            applied = self.actuator.step(command,0.02)
            a = traction(self.speed,applied,0,0.6,0)['acceleration_m_s2']
            next_speed = self.speed+a*0.02
            if self.speed*next_speed<0 and command==0: next_speed=0.0
            self.speed = next_speed
            self.x += self.speed*0.02
        now = self.index/10
        self.sensors.capture({'x_m':self.x},now)
        record = self.sensors.receive(now)
        self.index += 1
        return dict(x_m=self.x,speed_m_s=self.speed,record=record)

    def state_dict(self):
        return dict(version='experimental-probe-1',x=self.x,speed=self.speed,index=self.index,
                    actuator=asdict(self.actuator),sensors=self.sensors.state_dict())

    @classmethod
    def restore(cls,saved):
        if saved['version'] != 'experimental-probe-1': raise ValueError('unknown probe snapshot')
        from .contracts import number
        number(saved['x']); number(saved['speed'])
        if type(saved['index']) is not int or saved['index'] < 0: raise ValueError('invalid probe clock')
        probe = cls()
        probe.x,probe.speed,probe.index = saved['x'],saved['speed'],saved['index']
        probe.actuator = Actuator(**saved['actuator'])
        probe.sensors = SensorStream.restore(saved['sensors'])
        return probe
