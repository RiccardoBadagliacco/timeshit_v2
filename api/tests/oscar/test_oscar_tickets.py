import pytest

from app.oscar.tickets import TICKET_TTL_S, TicketStore, TicketStoreFull


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(clock: Clock) -> TicketStore:
    return TicketStore(clock=clock)


def issue(store: TicketStore, user_id: int = 1, role: str = "cam", name: str = "Ann") -> str:
    return store.issue(user_id=user_id, name=name, role=role)


def test_a_ticket_is_url_safe_and_unguessable(store):
    first, second = issue(store), issue(store, user_id=2)
    assert first != second
    assert len(first) >= 43
    assert first.replace("-", "").replace("_", "").isalnum()


def test_consume_returns_who_the_ticket_was_issued_to(store):
    token = issue(store, user_id=7, role="regia", name="Bea")
    ticket = store.consume(token)
    assert (ticket.user_id, ticket.role, ticket.name) == (7, "regia", "Bea")


def test_a_ticket_works_once(store):
    token = issue(store)
    assert store.consume(token) is not None
    assert store.consume(token) is None


def test_a_ticket_expires_after_thirty_seconds(store, clock):
    assert TICKET_TTL_S == 30
    token = issue(store)
    clock.now += 29.9
    assert store.consume(token) is not None
    other = issue(store, user_id=2)
    clock.now += 30
    assert store.consume(other) is None


@pytest.mark.parametrize("bad", ["", "nope", "x" * 5000, None, 5, ["a"], "è" * 43, "\ud800"])
def test_anything_that_is_not_a_ticket_is_just_none(store, bad):
    issue(store)
    assert store.consume(bad) is None


def test_the_store_keeps_only_digests(store):
    token = issue(store)
    assert all(token.encode() != key for key in store._tickets)


def test_expired_tickets_are_dropped_when_the_next_one_is_issued(store, clock):
    for user in range(5):
        issue(store, user_id=user)
    clock.now += TICKET_TTL_S + 1
    issue(store, user_id=99)
    assert len(store) == 1


def test_expired_tickets_are_dropped_on_consume_too(store, clock):
    token = issue(store, user_id=1)
    issue(store, user_id=2)
    clock.now += TICKET_TTL_S + 1
    assert store.consume(token) is None
    assert len(store) == 0


def test_one_user_cannot_hold_more_than_five_tickets_and_the_oldest_goes(store):
    tokens = [issue(store, user_id=1) for _ in range(8)]
    assert len(store) == 5
    assert [store.consume(t) is not None for t in tokens] == [False] * 3 + [True] * 5


def test_a_flooding_user_does_not_evict_someone_elses_ticket(store):
    mine = issue(store, user_id=1)
    for _ in range(50):
        issue(store, user_id=2)
    assert store.consume(mine) is not None


def test_the_per_user_index_is_cleaned_with_the_tickets(store, clock):
    token = issue(store, user_id=1)
    store.consume(token)
    issue(store, user_id=2)
    clock.now += TICKET_TTL_S + 1
    issue(store, user_id=3)
    assert set(store._by_user) == {3}


def test_a_global_cap_refuses_instead_of_growing(clock):
    store = TicketStore(clock=clock, max_total=3)
    for user in range(3):
        issue(store, user_id=user)
    with pytest.raises(TicketStoreFull):
        issue(store, user_id=10)
    clock.now += TICKET_TTL_S + 1
    assert issue(store, user_id=10)
