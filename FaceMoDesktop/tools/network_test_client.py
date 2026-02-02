import time
from facemo.core.net.tcp_client import TcpClient

client = TcpClient("127.0.0.1", 9000)
print("Connecting...")
if not client.connect():
    print("Failed to connect")
    exit(1)

print("Sending test frames...")
for i in range(60):
    client.send_frame(
        frame_index=i,
        fps=30,
        channels={"jawOpen": i / 60.0}
    )
    time.sleep(1 / 30)

client.disconnect()
print("Done")
