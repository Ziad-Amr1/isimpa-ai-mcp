"""
Tests for ISO 3382 Acoustic Parameters Calculator
=================================================
Verifies reverberation time, clarity ratios, Schroeder integration, and numerical edge cases.
"""

import math
import numpy as np
import pytest

from isimpa_mcp.iso3382 import (
    schroeder_decay,
    fit_decay,
    compute_iso3382_metrics,
    calculate_sabine_rt60,
    calculate_eyring_rt60
)
from isimpa_mcp.validation import ValidationError


def test_schroeder_decay_basic():
    t = np.linspace(0.0, 1.0, 100)
    e = np.exp(-13.82 * t / 1.0)  # Standard 60dB decay in 1 second
    t_out, decay_db = schroeder_decay(t, e)

    assert len(t_out) == len(t)
    assert abs(decay_db[0] - 0.0) < 1e-4
    assert decay_db[-1] < -30.0


def test_schroeder_decay_all_zeros():
    t = np.array([0.0, 0.1, 0.2])
    e = np.array([0.0, 0.0, 0.0])
    _, decay_db = schroeder_decay(t, e)
    assert np.all(decay_db == -120.0)


def test_fit_decay_exponential():
    target_rt = 2.0
    t = np.linspace(0.0, 2.5, 500)
    decay_db = - (60.0 / target_rt) * t  # Linear dB decay with known RT
    rt = fit_decay(t, decay_db, start_db=-5.0, end_db=-35.0)
    assert rt is not None
    assert abs(rt - target_rt) < 0.05


def test_fit_decay_flat_or_rising():
    t = np.linspace(0.0, 1.0, 50)
    decay_flat = np.full_like(t, -10.0)
    assert fit_decay(t, decay_flat, -5.0, -35.0) is None

    decay_rising = np.linspace(-30.0, 0.0, 50)
    assert fit_decay(t, decay_rising, -5.0, -35.0) is None


def test_fit_decay_near_zero_slope():
    t = np.linspace(0.0, 1000.0, 500)
    # Extremely flat slope (-1e-6 dB/s), effectively non-decaying
    decay_near_zero = -1e-6 * t - 5.0
    assert fit_decay(t, decay_near_zero, -5.0, -35.0) is None


def test_fit_decay_long_reverberation_scenario():
    # Long reverberation scenario (e.g. Inchindown oil tanks, colossal cathedral)
    target_rt = 112.0  # seconds
    t = np.linspace(0.0, 150.0, 1500)
    decay = - (60.0 / target_rt) * t
    rt = fit_decay(t, decay, start_db=-5.0, end_db=-35.0)
    assert rt is not None
    assert abs(rt - 112.0) < 0.5

    # With optional user-specified cap
    assert fit_decay(t, decay, start_db=-5.0, end_db=-35.0, max_rt60=100.0) is None
    assert fit_decay(t, decay, start_db=-5.0, end_db=-35.0, max_rt60=120.0) is not None


def test_fit_decay_insufficient_dynamic_range():
    # Decay only drops to -20 dB, never reaches -35 dB (T30 requirement) or -25 dB (T20 requirement)
    t = np.linspace(0.0, 2.0, 100)
    decay = np.linspace(0.0, -20.0, 100)
    assert fit_decay(t, decay, start_db=-5.0, end_db=-35.0) is None
    assert fit_decay(t, decay, start_db=-5.0, end_db=-25.0) is None


def test_fit_decay_curved_non_linear():
    # Severely curved decay curve with poor linear fit (r^2 < 0.80)
    t = np.linspace(0.0, 2.0, 200)
    # Quadratic curvature + sinusoidal ripple
    decay = -5.0 - 15.0 * (t ** 2) + 8.0 * np.sin(4.0 * np.pi * t)
    assert fit_decay(t, decay, start_db=-5.0, end_db=-35.0, min_r2=0.85) is None


def test_fit_decay_noise_floor_contamination():
    # Decays to -18 dB and then hits flat noise floor
    t = np.linspace(0.0, 2.0, 200)
    decay_clean = np.linspace(0.0, -18.0, 100)
    noise_floor = np.full(100, -18.0)
    decay = np.concatenate([decay_clean, noise_floor])
    # T30 requires -35 dB; should be rejected
    assert fit_decay(t, decay, start_db=-5.0, end_db=-35.0) is None


def test_compute_iso3382_metrics_realistic():
    target_rt = 1.8
    t = np.linspace(0.0, 3.0, 600)
    # Exponential energy decay plus direct sound impulse at t=0
    e = np.exp(-13.82 * t / target_rt)
    e[0] += 5.0  # direct sound arrival

    res = compute_iso3382_metrics(list(t), list(e))

    assert res["T30"] is not None
    assert abs(res["T30"] - target_rt) < 0.25
    assert res["EDT"] is not None
    assert res["C50"] is not None
    assert res["C80"] is not None
    assert res["D50"] is not None
    assert 0.0 <= res["D50"] <= 100.0
    assert res["Ts"] is not None
    assert res["SPL"] is not None


def test_compute_iso3382_mismatched_lengths():
    with pytest.raises(ValidationError, match="identical length"):
        compute_iso3382_metrics([0.0, 0.1, 0.2], [1.0, 0.5])


def test_compute_iso3382_empty_or_zero():
    res = compute_iso3382_metrics([], [])
    assert res["T30"] is None
    assert res["C50"] is None

    res_zero = compute_iso3382_metrics([0.1, 0.2, 0.3], [0.0, 0.0, 0.0])
    assert res_zero["T30"] is None


def test_compute_iso3382_nan_filtering():
    t = [0.0, 0.05, float("nan"), 0.1, 0.15]
    e = [1.0, 0.8, 0.5, float("nan"), 0.3]
    res = compute_iso3382_metrics(t, e)
    # Filtered valid samples should still compute without crash
    assert "SPL" in res


def test_calculate_sabine_rt60_valid():
    v = 1000.0
    a = 161.0
    # T60 = (0.161 * 1000) / 161 = 1.0 s
    rt = calculate_sabine_rt60(v, a)
    assert abs(rt - 1.0) < 1e-4


def test_calculate_sabine_invalid_inputs():
    with pytest.raises(ValidationError, match="volume_m3"):
        calculate_sabine_rt60(0.0, 100.0)

    with pytest.raises(ValidationError, match="absorption_area_m2"):
        calculate_sabine_rt60(1000.0, 0.0)


def test_calculate_eyring_rt60_valid():
    v = 1000.0
    s = 600.0
    alpha = 0.25
    rt = calculate_eyring_rt60(v, s, alpha)
    assert rt > 0.0
    # Eyring RT60 is slightly shorter than Sabine
    sabine = calculate_sabine_rt60(v, s * alpha)
    assert rt <= sabine


def test_calculate_eyring_invalid_inputs():
    with pytest.raises(ValidationError, match="volume_m3"):
        calculate_eyring_rt60(-100.0, 600.0, 0.2)
