from wolfeggs import balance as B


def test_table_has_all_waves():
    assert len(B.WAVE_TABLE) == B.TOTAL_WAVES == 20


def test_final_wave_matches_previous_wave_14_tempo():
    assert B.WAVE_TABLE[0][:2] == (3.0, 1.6)
    assert B.WAVE_TABLE[-1][:2] == (1.85, .68)
    assert B.CLASSIC_WAVE_TABLE[-1][:2] == (1.4, .55)


def test_new_row_slows_eggs_by_at_least_twenty_percent():
    for first in (11, 16):
        previous = B.WAVE_TABLE[first - 2]
        current = B.WAVE_TABLE[first - 1]
        assert previous[0] / current[0] <= .8
        assert current[0] > B.BOSS_ROLL
        assert current[1] > previous[1]


def test_roll_speed_rises_gradually_within_late_seasons():
    for start in (10, 15):
        times = [row[0] for row in B.WAVE_TABLE[start:start+5]]
        assert all(a > b for a, b in zip(times, times[1:]))


def test_sawtooth_rolls_back_at_stage_start():
    for first in (6, 11, 16):
        prev_peak = B.WAVE_TABLE[first - 2][1]
        assert B.WAVE_TABLE[first - 1][1] > prev_peak  # интервал больше = легче


def test_active_coops_fit_open_rows():
    for n, row in enumerate(B.WAVE_TABLE, start=1):
        stage = (n - 1) // B.WAVES_PER_STAGE + 1
        assert 3 <= row[3] <= 2 * len(B.STAGE_OPEN_ROWS[stage])


def test_min_gap_never_below_one_step():
    assert all(row[2] >= B.HUMAN_STEP_TIME for row in B.WAVE_TABLE)


def test_only_gold_rush_waves_remain():
    assert B.SPECIAL_WAVES == {5: "gold_rush", 15: "gold_rush"}


def test_new_egg_always_reachable_from_anywhere():
    # инвариант, на котором держится проверка честности в спавнере (spec 5.7)
    min_roll = min(row[0] for row in B.WAVE_TABLE)
    assert B.TELEGRAPH_TIME + min_roll >= (max(B.REACTION_BY_STAGE.values())
                                           + 4 * B.HUMAN_STEP_TIME + B.MOVE_MARGIN)
