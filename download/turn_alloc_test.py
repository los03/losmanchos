import asyncio
from aiortc import RTCPeerConnection, RTCConfiguration, RTCIceServer

async def test_turn():
    config = RTCConfiguration(
        iceServers=[
            RTCIceServer(
                urls="turn:turn.voximplant.com:3478",
                username="4838282113",
                credential="27f9d2fb96a597ffde2c39452f4697dd"
            )
        ]
    )
    pc = RTCPeerConnection(config)
    
    # ICE candidate toplama
    candidates = []
    @pc.on("icecandidate")
    async def on_icecandidate(candidate):
        if candidate:
            candidates.append(candidate)
            print(f"✅ Candidate: {candidate.candidate[:80]}...")
    
    # Data channel aç (ICE başlatmak için)
    pc.createDataChannel("test")
    
    # Offer oluştur
    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    
    # ICE toplama bitene kadar bekle
    await asyncio.sleep(5)
    
    print(f"\nToplam {len(candidates)} candidate toplandı")
    
    # TURN candidate var mı?
    turn_candidates = [c for c in candidates if "typ relay" in c.candidate]
    if turn_candidates:
        print(f"✅ TURN relay candidate bulundu: {len(turn_candidates)}")
    else:
        print("❌ TURN relay candidate yok — TURN allocation başarısız")
    
    await pc.close()

asyncio.run(test_turn())
