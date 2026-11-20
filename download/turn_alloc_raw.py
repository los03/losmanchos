import socket
import struct
import os
import hashlib

def make_turn_allocate(username, password, realm, nonce, server='turn.voximplant.com', port=3478):
    """
    TURN Allocate request (RFC 5766) with long-term credential.
    """
    # 1. İlk istek: kimlik doğrulama olmadan (401 almak için)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5)
    
    tid = os.urandom(12)
    
    # STUN header: Type=0x0003 (Allocate), Length=0, Magic Cookie, TID
    # Attributes: Requested-Transport (UDP=17) = 0x0019
    attr_transport = struct.pack('>HHBBH', 0x0019, 4, 17, 0, 0)  # UDP
    length = len(attr_transport)
    
    msg = struct.pack('>HHI', 0x0003, length, 0x2112A442) + tid + attr_transport
    
    try:
        sock.sendto(msg, (server, port))
        data, addr = sock.recvfrom(2048)
        print(f'✅ İlk Allocate yanıtı: {len(data)} byte')
        
        # STUN header'ı parse et
        msg_type, msg_len, magic = struct.unpack('>HHI', data[:8])
        print(f'   Type: 0x{msg_type:04x}, Length: {msg_len}')
        
        # 401 Unauthorized mı?
        if msg_type == 0x0113:  # Allocate Error Response
            print('   → 401 Unauthorized (beklenen, kimlik doğrulama gerekli)')
            
            # Error Code attribute'u bul (0x0009)
            # Realm (0x0014) ve Nonce (0x0015) attribute'larını çıkar
            offset = 20
            while offset < len(data):
                attr_type, attr_len = struct.unpack('>HH', data[offset:offset+4])
                attr_val = data[offset+4:offset+4+attr_len]
                
                if attr_type == 0x0014:  # REALM
                    realm = attr_val.decode('utf-8', errors='ignore')
                    print(f'   Realm: {realm}')
                elif attr_type == 0x0015:  # NONCE
                    nonce = attr_val.decode('utf-8', errors='ignore')
                    print(f'   Nonce: {nonce[:40]}...')
                
                offset += 4 + attr_len + ((4 - attr_len % 4) % 4)
            
            return True
        else:
            print(f'   Beklenmeyen yanıt tipi: 0x{msg_type:04x}')
            return False
            
    except socket.timeout:
        print(f'❌ {server}:{port} timeout')
        return False
    except Exception as e:
        print(f'❌ Hata: {e}')
        return False
    finally:
        sock.close()

# Test
print('TURN Allocate test (kimlik doğrulama olmadan):')
make_turn_allocate('4838282113', '27f9d2fb96a597ffde2c39452f4697dd', '', '')
