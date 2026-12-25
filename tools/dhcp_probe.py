import socket, struct, random, time

def discover():
    xid = random.getrandbits(32)
    pkt = struct.pack("!BBBBIHH4s4s4s4s6s10s192s", 1, 1, 6, 0, xid, 0, 0x8000,
                      b"\0"*4, b"\0"*4, b"\0"*4, b"\0"*4, b"\0"*6, b"\0"*10, b"\0"*192)
    pkt += b"\x63\x82\x53\x63" + b"\x35\x01\x01" + b"\xff"  # msg type discover + end
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", 68))
    s.settimeout(1.0)
    s.sendto(pkt, ("255.255.255.255", 67))
    end = time.time() + 4
    while time.time() < end:
        try:
            data, addr = s.recvfrom(1024)
        except socket.timeout:
            continue
        if len(data) > 240 and data[0] == 2 and data[4:8] == struct.pack("!I", xid):
            yiaddr = socket.inet_ntoa(data[16:20])
            server = socket.inet_ntoa(data[20:24])
            print("DHCP offer from", addr, "offered IP", yiaddr, "server", server)
            return
    print("no DHCP offer received")

discover()
