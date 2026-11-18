#!/bin/bash
# DNA X şekli renkli ASCII art

R='\033[1;31m'  # Kırmızı
G='\033[1;32m'  # Yeşil
Y='\033[1;33m'  # Sarı
B='\033[1;34m'  # Mavi
M='\033[1;35m'  # Mor
C='\033[1;36m'  # Camgöbeği
W='\033[1;37m'  # Beyaz
N='\033[0m'     # Reset

echo ""
echo -e "${C}  ╔══════════════════════════════════════╗${N}"
echo -e "${C}  ║      DNA X ŞEKLİ RENKLİ ASCII        ║${N}"
echo -e "${C}  ╚══════════════════════════════════════╝${N}"
echo ""
echo -e "  ${R}●${N}${Y}═${N}${G}═${N}${C}═${N}${B}═${N}${M}═${N}${R}●${N}          ${R}●${N}${Y}═${N}${G}═${N}${C}═${N}${B}═${N}${M}═${N}${R}●${N}"
echo -e "   ${Y}╲${N}                        ${M}╱${N}"
echo -e "    ${G}╲${N}                      ${B}╱${N}"
echo -e "     ${C}╲${N}      ${W}DNA${N}          ${C}╱${N}"
echo -e "      ${B}╲${N}                ${G}╱${N}"
echo -e "       ${M}╲${N}              ${Y}╱${N}"
echo -e "        ${R}╲${N}            ${R}╱${N}"
echo -e "         ${Y}╲${N}          ${M}╱${N}"
echo -e "          ${G}╲${N}        ${B}╱${N}"
echo -e "           ${C}╲${N}      ${C}╱${N}"
echo -e "            ${B}╲${N}    ${G}╱${N}"
echo -e "             ${M}╲${N}  ${Y}╱${N}"
echo -e "              ${R}╲${N}${R}╱${N}"
echo -e "              ${R}╱${N}${R}╲${N}"
echo -e "             ${Y}╱${N}  ${M}╲${N}"
echo -e "            ${G}╱${N}    ${B}╲${N}"
echo -e "           ${C}╱${N}      ${C}╲${N}"
echo -e "          ${B}╱${N}        ${G}╲${N}"
echo -e "         ${M}╱${N}          ${Y}╲${N}"
echo -e "        ${R}╱${N}            ${R}╲${N}"
echo -e "       ${Y}╱${N}              ${M}╲${N}"
echo -e "      ${G}╱${N}                ${B}╲${N}"
echo -e "     ${C}╱${N}      ${W}DNA${N}          ${C}╲${N}"
echo -e "    ${B}╱${N}                      ${G}╲${N}"
echo -e "   ${M}╱${N}                        ${Y}╲${N}"
echo -e "  ${R}●${N}${M}═${N}${B}═${N}${C}═${N}${G}═${N}${Y}═${N}${R}●${N}          ${R}●${N}${M}═${N}${B}═${N}${C}═${N}${G}═${N}${Y}═${N}${R}●${N}"
echo ""
echo -e "  ${W}Bazlar:${N} ${R}●A${N} ${Y}●T${N} ${G}●G${N} ${C}●C${N}  ${W}Çift Sarmal${N}"
echo ""
