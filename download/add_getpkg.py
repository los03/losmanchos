path = "c2m/smali/com/connected2/ozzy/c2m/C2MApplication.smali"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# Sınıfın sonuna getPackageName override ekle (varsa atla)
if "getPackageName" in content:
    print("SKIP: getPackageName zaten var")
else:
    override = '''
# virtual methods
.method public getPackageName()Ljava/lang/String;
    .locals 1

    const-string v0, "com.conneccted2.ozzy.c2m.dual"

    return-object v0
.end method
'''
    content = content.rstrip() + "\n" + override
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("OK: getPackageName override eklendi")
