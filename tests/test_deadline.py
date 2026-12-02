from core.pokeleague.deadline import Deadline


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_a_deadline_counts_down_and_expires():
    clock = FakeClock()
    deadline = Deadline(10, clock=clock)

    assert deadline.remaining() == 10 and not deadline.expired()
    clock.now += 4
    assert deadline.remaining() == 6 and deadline.elapsed() == 4
    clock.now += 7
    assert deadline.remaining() == 0 and deadline.expired()
