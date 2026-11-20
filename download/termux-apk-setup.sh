#!/data/data/com.termux/files/usr/bin/bash
# Termux APK Analiz & Bug Bounty Kurulum Scripti (v4 - openjdk-21 uyumlu)
# Kullanim: bash termux-apk-setup.sh

set -e
GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
log()  { echo -e "${GREEN}[+]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
info() { echo -e "${CYAN}[i]${NC} $1"; }

### 1. TEMEL PAKETLER (openjdk-21 zaten kurulu, tekrar kurulmaz)
log "Temel paketler kontrol ediliyor..."
pkg update -y && pkg upgrade -y
pkg install -y git wget curl unzip zip nano vim python python-pip \
    aapt aapt2 apksigner \
    termux-api termux-tools ncurses-utils jq golang

# apktool topluluk script ile kur (resmi depoda yok)
if ! command -v apktool &>/dev/null; then
    log "apktool kuruluyor (topluluk script)..."
    curl -s https://raw.githubusercontent.com/rendiix/termux-apktool/main/install.sh | bash
else
    info "apktool zaten kurulu: $(apktool --version 2>/dev/null || echo 'kontrol edilemedi')"
fi

# Termux:API kontrol
if ! command -v termux-clipboard-set >/dev/null 2>&1; then
    warn "termux-api kuruldu ama Termux:API uygulamasi F-Droid'den yuklenmeli!"
fi

### 2. SMALI / APK ARAÇLARI
log "Smali & APK araclari kuruluyor..."
pip install --upgrade pip
pip install androguard frida-tools objection

# JADX
mkdir -p $PREFIX/opt/jadx
if [ ! -f $PREFIX/opt/jadx/bin/jadx ]; then
    cd $PREFIX/opt
    wget -q https://github.com/skylot/jadx/releases/download/v1.5.0/jadx-1.5.0.zip -O jadx.zip
    unzip -q jadx.zip -d jadx && rm jadx.zip
    chmod +x jadx/bin/*
    ln -sf $PREFIX/opt/jadx/bin/jadx $PREFIX/bin/jadx
    ln -sf $PREFIX/opt/jadx/bin/jadx-gui $PREFIX/bin/jadx-gui
fi

# APKEditor
mkdir -p ~/tools && cd ~/tools
if [ ! -f ~/tools/APKEditor.jar ]; then
    wget -q https://github.com/REAndroid/APKEditor/releases/download/V1.4.2/APKEditor-1.4.2.jar -O APKEditor.jar
fi

# dex2jar
if [ ! -d ~/tools/dex-tools-v2.4 ]; then
    cd ~/tools
    wget -q https://github.com/pxb1988/dex2jar/releases/download/v2.4/dex-tools-v2.4.zip -O dex.zip
    unzip -q dex.zip && rm dex.zip
fi

### 3. DOSYA YÖNETİMİ
log "TUI dosya yoneticisi kuruluyor..."
pip install TUIFIManager

### 4. ARAYÜZ
log "Termux arayuzu ozellestiriliyor..."
pkg install -y zsh
if [ ! -d ~/.oh-my-zsh ]; then
    sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" "" --unattended
fi
mkdir -p ~/.termux
cat > ~/.termux/colors.properties << 'COLORS'
background=#1e1e2e
foreground=#cdd6f4
cursor=#f5e0dc
color0=#45475a
color1=#f38ba8
color2=#a6e3a1
color3=#f9e2af
color4=#89b4fa
color5=#f5c2e7
color6=#94e2d5
color7=#bac2de
color8=#585b70
color9=#f38ba8
color10=#a6e3a1
color11=#f9e2af
color12=#89b4fa
color13=#f5c2e7
color14=#94e2d5
color15=#a6adc8
COLORS
cat > ~/.termux/termux.properties << 'PROPS'
extra-keys = [['ESC','/','-','HOME','UP','END','PGUP'],['TAB','CTRL','ALT','LEFT','DOWN','RIGHT','PGDN'],['COPY','PASTE','CLEAR']]
use-black-ui = true
PROPS
termux-reload-settings

### 5. GENEL BUG BOUNTY ARAÇLARI
log "Genel bug bounty araclari kuruluyor..."
mkdir -p ~/bugbounty && cd ~/bugbounty
pip install hackerone

go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest 2>/dev/null || true
go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest 2>/dev/null || true
go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest 2>/dev/null || true
go install -v github.com/ffuf/ffuf/v2@latest 2>/dev/null || true
go install -v github.com/tomnomnom/waybackurls@latest 2>/dev/null || true
go install -v github.com/tomnomnom/meg@latest 2>/dev/null || true
go install -v github.com/hakluke/hakrawler@latest 2>/dev/null || true
go install -v github.com/ProjectAnte/dnsgen@latest 2>/dev/null || true

for t in subfinder nuclei httpx ffuf waybackurls meg hakrawler dnsgen; do
    [ -f ~/go/bin/$t ] && ln -sf ~/go/bin/$t $PREFIX/bin/$t 2>/dev/null || true
done

cat > ~/bugbounty/platforms.txt << 'PLATFORMS'
=== BUG BOUNTY PLATFORMLARI ===
HackerOne       : https://hackerone.com/programs
Bugcrowd        : https://bugcrowd.com/programs
Intigriti       : https://intigriti.com/programs
YesWeHack       : https://yeswehack.com/programs
Synack          : https://synack.com
Open Bug Bounty : https://openbugbounty.org
Google VRP      : https://bughunters.google.com
Meta VRP        : https://bugbounty.meta.com
Apple Security  : https://security.apple.com
Microsoft MSRC  : https://microsoft.com/msrc/bounty
PLATFORMS

### 6. NAHAMSEC ARAÇLARI
log "NahamSec araclari kuruluyor..."

# lazyrecon - NahamSec kesif otomasyonu 
if [ ! -d ~/tools/lazyrecon ]; then
    cd ~/tools
    git clone -q https://github.com/nahamsec/lazyrecon.git 2>/dev/null || warn "lazyrecon klonlanamadi"
    [ -d ~/tools/lazyrecon ] && chmod +x ~/tools/lazyrecon/lazyrecon.sh 2>/dev/null || true
fi

# recon_profile - NahamSec bash profili 
if [ ! -d ~/tools/recon_profile ]; then
    cd ~/tools
    git clone -q https://github.com/nahamsec/recon_profile.git 2>/dev/null || warn "recon_profile klonlanamadi"
fi

# reconFTW - topluluk kesif cercevesi [citation:5]
if [ ! -d ~/tools/reconftw ]; then
    cd ~/tools
    git clone -q https://github.com/six2dez/reconftw.git 2>/dev/null || true
    info "reconFTW klonlandi (Termux'ta tam kurulum onerilmez)"
fi

# NahamSec kaynak listesi [citation:2]
if [ ! -d ~/tools/Resources-for-Beginner-Bug-Bounty-Hunters ]; then
    cd ~/tools
    git clone -q https://github.com/nahamsec/Resources-for-Beginner-Bug-Bounty-Hunters.git 2>/dev/null || true
fi

info "NahamSec: lazyrecon, recon_profile, reconFTW, kaynak listesi"

### 7. ALIASLAR
log "Kisayollar ayarlaniyor..."
cat >> ~/.bashrc << 'ALIASES'

# ===== APK Araclari =====
alias apkd='apktool d'
alias apkb='apktool b'
alias jadxx='jadx'
alias apkedit='java -jar ~/tools/APKEditor.jar'
export PATH=$PATH:$HOME/go/bin:$HOME/tools/lazyrecon

# ===== Pano (Kopyala / Yapistir) =====
alias kopyala='termux-clipboard-set'
alias yapistir='termux-clipboard-get'
alias yol-kopyala='pwd | termux-clipboard-set && echo "Yol kopyalandi: $(pwd)"'
alias panoyu-temizle='termux-clipboard-set "" && echo "Pano temizlendi"'

# ===== Ekran Temizle =====
alias temizle='clear && echo -e "\e[1;32m Ekran temizlendi\e[0m"'
alias c='temizle'

# ===== Dosya Yonetimi =====
alias tuifi='TUIFIManager'

# ===== Hizli Analiz =====
alias manifest='grep -E "exported|permission|intent-filter" AndroidManifest.xml'

# ===== NahamSec Araclari =====
alias lazyrecon='~/tools/lazyrecon/lazyrecon.sh'
alias reconftw='~/tools/reconftw/reconftw.sh'
alias nahamsec-kaynak='cat ~/tools/Resources-for-Beginner-Bug-Bounty-Hunters/README.md 2>/dev/null | head -50'
ALIASES

dosya-kopyala() { termux-clipboard-set < "$1" && echo "Dosya panoya alindi: $1"; }
echo 'dosya-kopyala() { termux-clipboard-set < "$1" && echo "Dosya panoya alindi: $1"; }' >> ~/.bashrc

grep -q "APK Araclari" ~/.zshrc 2>/dev/null || cat ~/.bashrc >> ~/.zshrc 2>/dev/null || true

### 8. DOĞRULAMA
log "Kurulum dogrulaniyor..."
echo -n "apktool: "; command -v apktool &>/dev/null && apktool --version 2>/dev/null || echo "BULUNAMADI"
echo -n "apksigner: "; command -v apksigner &>/dev/null && apksigner --version 2>/dev/null || echo "BULUNAMADI"
echo -n "jadx: "; command -v jadx &>/dev/null && jadx --version 2>/dev/null || echo "BULUNAMADI"
echo -n "java: "; java -version 2>&1 | head -1

### 9. ÖZET
log "Kurulum tamamlandi!"
echo
echo "=== APK ARAÇLARI ==="
echo "  apkd / apkb / jadxx / apkedit / tuifi"
echo "  apksigner (zipalign yerine imzalama icin)"
echo
echo "=== BUG BOUNTY ==="
echo "  subfinder, nuclei, httpx, ffuf, waybackurls, meg, hakrawler, dnsgen"
echo
echo "=== NAHAMSEC ==="
echo "  lazyrecon / reconftw / nahamsec-kaynak"
echo
echo "=== PANO / TEMIZLE ==="
echo "  kopyala / yapistir / yol-kopyala / panoyu-temizle"
echo "  temizle / c"
echo
warn "Sadece yetkili hedeflerde test yapin!"
