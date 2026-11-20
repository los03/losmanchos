import socket
import struct
import os

# STUN Binding Request (RFC 5389)
# Type: 0x0001 (Binding Request)
# Length: 0
# Magic Cookie: 0x2112A442
# Transaction ID: 12 byte rastgele

def stun_binding_request(server, port=3478, timeout=5):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    
    # Transaction ID (12 byte)
    tid = os.urandom(12)
    
    # STUN header: Type (2) + Length (2) + Magic Cookie (4) + TID (12)
    msg = struct.pack('>HHI', 0x0001, 0, 0x2112A442) + tid
    
    try:
        sock.sendto(msg, (server, port))
        data, addr = sock.recvfrom(1024)
        print(f'✅ {server}:{port} yanıt verdi ({len(data)} byte)')
        return True
    except socket.timeout:
        print(f'❌ {server}:{port} yanıt vermedi (timeout)')
        return False
    except Exception as e:
        print(f'❌ {server}:{port} hata: {e}')
        return False
    finally:
        sock.close()

# Test edilecek sunucular
servers = [
    ('turn.voximplant.com', 3478),
    ('turn.voximplant.com', 5349),
    ('stun.voximplant.com', 3478),
    ('stun.l.google.com', 19302),  # Referans için
]

for server, port in servers:
    print(f'\nTest: {server}:{port}')
    stun_binding_request(server, port)
