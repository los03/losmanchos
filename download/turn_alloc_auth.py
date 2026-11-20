import socket
import struct
import os
import hmac
import hashlib

def stun_attr(attr_type, value):
    """STUN attribute oluştur (padding dahil)"""
    padding = (4 - len(value) % 4) % 4
    return struct.pack('>HH', attr_type, len(value)) + value + b'\x00' * padding

def parse_stun_attrs(data, offset=20):
    """STUN attribute'larını parse et"""
    attrs = {}
    while offset < len(data):
        if offset + 4 > len(data):
            break
        attr_type, attr_len = struct.unpack('>HH', data[offset:offset+4])
        attr_val = data[offset+4:offset+4+attr_len]
        attrs[attr_type] = attr_val
        offset += 4 + attr_len + ((4 - attr_len % 4) % 4)
    return attrs

def turn_allocate(server, port, username, password):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5)
    
    # === 1. İlk istek: 401 almak için ===
    tid1 = os.urandom(12)
    attr_transport = stun_attr(0x0019, struct.pack('>BBH', 17, 0, 0))  # UDP
    msg1 = struct.pack('>HHI', 0x0003, len(attr_transport), 0x2112A442) + tid1 + attr_transport
    
    sock.sendto(msg1, (server, port))
    data1, _ = sock.recvfrom(2048)
    
    msg_type1, _, _ = struct.unpack('>HHI', data1[:8])
    if msg_type1 != 0x0113:
        print(f'❌ Beklenmeyen yanıt: 0x{msg_type1:04x}')
        return False
    
    attrs1 = parse_stun_attrs(data1)
    realm = attrs1.get(0x0014, b'').decode('utf-8', errors='ignore')
    nonce = attrs1.get(0x0015, b'')
    
    print(f'✅ 401 alındı')
    print(f'   Realm: {realm}')
    print(f'   Nonce: {nonce.hex()[:40]}...')
    
    # === 2. İkinci istek: kimlik doğrulamalı ===
    tid2 = os.urandom(12)
    
    # Username (0x0006)
    attr_username = stun_attr(0x0006, username.encode('utf-8'))
    # Realm (0x0014)
    attr_realm = stun_attr(0x0014, realm.encode('utf-8'))
    # Nonce (0x0015)
    attr_nonce = stun_attr(0x0015, nonce)
    # Requested-Transport (0x0019)
    attr_transport2 = stun_attr(0x0019, struct.pack('>BBH', 17, 0, 0))
    
    # Message Integrity (0x0008) için önce diğer attribute'larla birleştir
    msg_without_integrity = (
        struct.pack('>HHI', 0x0003, 0, 0x2112A442) + tid2 +
        attr_username + attr_realm + attr_nonce + attr_transport2
    )
    
    # HMAC-SHA1 anahtarı: MD5(username:realm:password)
    key_str = f'{username}:{realm}:{password}'
    key = hashlib.md5(key_str.encode('utf-8')).digest()
    
    # HMAC-SHA1 hesabı
    # Not: TURN'de integrity, message length'ı 0x0008 attribute'un uzunluğu + 4 + 20 olacak şekilde ayarlanır
    # Basitleştirme: length'i doğru ayarla
    integrity_len = 20
    total_len = len(attr_username) + len(attr_realm) + len(attr_nonce) + len(attr_transport2) + 4 + integrity_len
    # 4 = integrity attribute header (type + length)
    
    msg_for_hmac = (
        struct.pack('>HHI', 0x0003, total_len, 0x2112A442) + tid2 +
        attr_username + attr_realm + attr_nonce + attr_transport2
    )
    
    hmac_result = hmac.new(key, msg_for_hmac, hashlib.sha1).digest()
    attr_integrity = stun_attr(0x0008, hmac_result)
    
    msg2 = (
        struct.pack('>HHI', 0x0003, total_len, 0x2112A442) + tid2 +
        attr_username + attr_realm + attr_nonce + attr_transport2 + attr_integrity
    )
    
    sock.sendto(msg2, (server, port))
    data2, _ = sock.recvfrom(2048)
    
    msg_type2, msg_len2, _ = struct.unpack('>HHI', data2[:8])
    print(f'\n📨 İkinci yanıt: Type=0x{msg_type2:04x}, Length={msg_len2}')
    
    if msg_type2 == 0x0103:  # Allocate Success Response
        print('✅ TURN ALLOCATION BAŞARILI!')
        attrs2 = parse_stun_attrs(data2)
        # XOR-RELAYED-ADDRESS (0x0016)
        if 0x0016 in attrs2:
            relay = attrs2[0x0016]
            # XOR decode
            family = relay[1]
            port = struct.unpack('>H', relay[2:4])[0] ^ 0x2112
            ip_bytes = bytes([b ^ 0x21 for b in relay[4:8]])
            ip = '.'.join(str(b) for b in ip_bytes)
            print(f'   Relay adresi: {ip}:{port}')
        return True
    elif msg_type2 == 0x0113:
        print('❌ Hâlâ 401 — kimlik doğrulama başarısız')
        attrs2 = parse_stun_attrs(data2)
        if 0x0009 in attrs2:  # ERROR-CODE
            error_code = attrs2[0x0009]
            print(f'   Hata kodu: {error_code[2] * 100 + error_code[3]}')
        return False
    else:
        print(f'⚠️ Beklenmeyen yanıt tipi: 0x{msg_type2:04x}')
        return False

# Test
print('TURN Allocate (kimlik doğrulamalı) testi:\n')
turn_allocate(
    server='turn.voximplant.com',
    port=3478,
    username='4838282113',
    password='27f9d2fb96a597ffde2c39452f4697dd'
)
