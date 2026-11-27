"""Monotonic playback clock. This never runs a scientific algorithm."""
from dataclasses import dataclass
@dataclass
class Playback:
    duration: float
    position: float = 0.
    speed: float = 1.
    state: str = 'stopped'
    anchor: float = 0.
    def tick(self, clock):
        if self.state=='playing':
            self.position=min(self.duration,max(0.,self.position+(clock-self.anchor)*self.speed))
            if self.position>=self.duration:self.state='ended'
        self.anchor=clock
        return self.position
    def action(self, action, clock, value=None):
        self.tick(clock)
        if action in ('play','resume'):
            if self.position>=self.duration:self.position=0.
            self.state='playing'
        elif action=='pause':self.state='paused'
        elif action in ('stop','reset'):self.position=0.;self.state='stopped'
        elif action=='seek':self.position=min(self.duration,max(0.,float(value)))
        elif action=='speed':
            if value not in (.25,.5,1.,2.,4.,8.):raise ValueError('invalid_speed')
            self.speed=value
        else:raise ValueError('invalid_action')
        return self.position
