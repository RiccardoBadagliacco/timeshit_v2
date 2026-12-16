from app.awards.metrics import MetricValue
from app.awards.ranking import Place, pick_mvp, rank_podium


def values(**by_user: float) -> dict[int, MetricValue]:
    return {int(u.removeprefix("u")): MetricValue(v) for u, v in by_user.items()}


def ranks(podium: list[Place]) -> list[tuple[int, list[int]]]:
    return [(place.rank, [u for u, _ in place.entries]) for place in podium]


def everyone_has(n: int, users: range = range(1, 9)) -> dict[int, int]:
    return {u: n for u in users}


def test_descending_orders_highest_first_with_dense_ranks():
    podium = rank_podium(
        values(u1=5, u2=9, u3=7, u4=1), direction="desc", logs=everyone_has(10), min_logs=0
    )
    assert ranks(podium) == [(1, [2]), (2, [3]), (3, [1])]


def test_ascending_orders_lowest_first():
    podium = rank_podium(
        values(u1=5, u2=9, u3=7, u4=1), direction="asc", logs=everyone_has(10), min_logs=0
    )
    assert ranks(podium) == [(1, [4]), (2, [1]), (3, [3])]


def test_ties_share_a_rank_and_the_next_rank_follows_without_a_gap():
    podium = rank_podium(
        values(u1=9, u2=9, u3=7, u4=7, u5=7, u6=3, u7=1),
        direction="desc",
        logs=everyone_has(10),
        min_logs=0,
    )
    assert ranks(podium) == [(1, [1, 2]), (2, [3, 4, 5]), (3, [6])]


def test_only_three_rank_groups_are_kept():
    podium = rank_podium(
        values(u1=4, u2=3, u3=2, u4=1), direction="desc", logs=everyone_has(10), min_logs=0
    )
    assert [p.rank for p in podium] == [1, 2, 3]
    assert 4 not in [u for p in podium for u, _ in p.entries]


def test_fewer_than_three_groups_is_fine():
    podium = rank_podium(values(u1=4, u2=4), direction="desc", logs=everyone_has(10), min_logs=0)
    assert ranks(podium) == [(1, [1, 2])]
    assert rank_podium({}, direction="desc", logs={}, min_logs=0) == []


def test_min_logs_excludes_players_below_the_floor_and_not_just_from_first_place():
    logs = {1: 49, 2: 50, 3: 80}
    podium = rank_podium(values(u1=1, u2=2, u3=3), direction="asc", logs=logs, min_logs=50)
    assert ranks(podium) == [(1, [2]), (2, [3])]


def test_non_players_are_never_ranked():
    podium = rank_podium(values(u1=1, u2=2), direction="desc", logs={2: 4}, min_logs=0)
    assert ranks(podium) == [(1, [2])]


def test_zero_is_not_a_placement_when_more_is_better_but_is_when_less_is_better():
    logs = everyone_has(10)
    assert rank_podium(values(u1=0, u2=0), direction="desc", logs=logs, min_logs=0) == []
    assert ranks(rank_podium(values(u1=0, u2=1), direction="asc", logs=logs, min_logs=0)) == [
        (1, [1]),
        (2, [2]),
    ]


def podiums(*groups: list[tuple[int, list[int]]]) -> list[list[Place]]:
    return [
        [Place(rank, tuple((u, MetricValue(0.0)) for u in users)) for rank, users in group]
        for group in groups
    ]


def test_mvp_has_the_most_firsts():
    mvp = pick_mvp(
        podiums([(1, [1]), (2, [2])], [(1, [1]), (2, [2])], [(1, [2]), (2, [1])]),
        logs={1: 5, 2: 50},
    )
    assert (mvp.user_id, mvp.golds, mvp.podiums) == (1, 2, 3)


def test_mvp_firsts_tie_goes_to_the_most_podium_places():
    mvp = pick_mvp(
        podiums([(1, [1]), (2, [2])], [(1, [2]), (3, [1])], [(2, [1])], [(3, [1])]),
        logs={1: 5, 2: 50},
    )
    assert (mvp.user_id, mvp.golds, mvp.podiums) == (1, 1, 4)


def test_mvp_full_tie_goes_to_the_most_logs_then_the_lowest_id():
    tied = podiums([(1, [1, 2])], [(2, [1, 2])])
    assert pick_mvp(tied, logs={1: 5, 2: 9}).user_id == 2
    assert pick_mvp(tied, logs={1: 9, 2: 9}).user_id == 1


def test_a_shared_first_counts_for_everyone_who_shares_it():
    mvp = pick_mvp(podiums([(1, [3, 4])]), logs={3: 1, 4: 2})
    assert (mvp.user_id, mvp.golds) == (4, 1)


def test_no_placements_means_no_mvp():
    assert pick_mvp(podiums([], []), logs={}) is None
    assert pick_mvp([], logs={}) is None
