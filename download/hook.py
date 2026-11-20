import frida
import sys

print("[*] Gadget'a baglaniliyor...")
try:
    device = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
    session = device.attach("Gadget")
    print("[*] Gadget'a baglandi")
except Exception as e:
    print(f"[!] Baglanti hatasi: {e}")
    sys.exit(1)

script_code = """
Java.perform(function() {
    console.log("[*] Frida script yuklendi");
    
    try {
        var AuthKt = Java.use("com.connected2.ozzy.c2m.util.interceptor.AuthenticationInterceptorKt");
        AuthKt.getCheckSum.implementation = function(map) {
            console.log("\\n========== getCheckSum CAGRI ==========");
            try {
                var keys = map.keySet().toArray();
                console.log("[*] Map boyutu: " + keys.length);
                for (var i = 0; i < keys.length; i++) {
                    var k = keys[i];
                    var v = map.get(k);
                    console.log("    [" + k + "] = [" + v + "]");
                }
            } catch (e) {
                console.log("[!] Map okuma hatasi: " + e);
            }
            var result = this.getCheckSum(map);
            console.log("[*] getCheckSum SONUC: [" + result + "]");
            console.log("=======================================\\n");
            return result;
        };
        console.log("[*] getCheckSum hook'u OK");
    } catch (e) {
        console.log("[!] getCheckSum hook hatasi: " + e);
    }
    
    try {
        var Checksum = Java.use("com.connected2.ozzy.c2m.util.Checksum$Companion");
        Checksum.getChecksum.implementation = function(str) {
            console.log("\\n[NATIVE] checksumString: [" + str + "]");
            var result = this.getChecksum(str);
            console.log("[NATIVE] checksumResult: " + result);
            return result;
        };
        console.log("[*] getChecksum hook'u OK");
    } catch (e) {
        console.log("[!] getChecksum hook hatasi: " + e);
    }
    
    console.log("[*] Tum hook'lar kuruldu. Uygulamayi kullanin...");
});
"""

script = session.create_script(script_code)
script.on('message', lambda message, data: print("[Frida]", message))
script.load()

print("[*] Hook'lar yuklendi. Uygulamada islem yapin...")
print("[*] Cikmak icin Ctrl+C")
sys.stdin.read()
