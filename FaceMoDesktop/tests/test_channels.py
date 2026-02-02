from facemo.core.channels.compute_channels import ChannelComputer

def test_channels_basic():
    cc = ChannelComputer(profile=None)

    features = {
        "mouthGap_norm": 0.2,
        "mouthCenterX_norm": 0.0,
        "eyeGapL_norm": 0.05,
        "eyeGapR_norm": 0.05,
        "browGapL_norm": 0.02,
        "browGapR_norm": 0.02,
    }

    ch = cc.compute(features)
    assert "jawOpen" in ch
    assert 0.0 <= ch["jawOpen"] <= 1.0
