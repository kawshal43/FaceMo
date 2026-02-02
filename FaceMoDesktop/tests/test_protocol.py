from facemo.core.net.protocol import PacketFramer, FrameCodec

def test_frame_pack_unpack():
    framer = PacketFramer()
    codec = FrameCodec()

    data = {"hello": "world", "v": 1}
    payload = codec.encode(data)
    framed = framer.pack(payload)

    buf = bytearray(framed)
    out = framer.unpack_from_buffer(buf)

    decoded = codec.decode(out)
    assert decoded["hello"] == "world"
