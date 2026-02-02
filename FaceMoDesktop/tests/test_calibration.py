from facemo.core.calibration.profile import CalibrationProfile
from facemo.core.calibration.calibrator import Calibrator

def test_calibration_profile():
    profile = CalibrationProfile(name="test")
    cal = Calibrator(profile)

    cal.begin_neutral()
    cal.feed(features={"mouthGap_norm": 0.1}, channels={})
    cal.end_neutral()

    assert "mouthGap_norm" in profile.features.neutral
