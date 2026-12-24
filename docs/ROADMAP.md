# Plán práce

Čísla odkazují na issues v tomto repozitáři. Každé issue obsahuje podmínky dokončení. V první fázi rozhoduje živý test obrazu a vstupu. Výběr zdrojů pro #6 může probíhat souběžně. První verze je hotová po #16, webový profil je volitelný.

## [01 · Olo a VNC na hostiteli](https://github.com/plispe/chimera-olo-vnc/milestone/1)

Ověřit obraz i vstup bez kontejneru. Vybrat nejmenší funkční variantu.

| Úkol | Navazuje na |
| --- | --- |
| [#1 Zopakovat výchozí headless test Olo](https://github.com/plispe/chimera-olo-vnc/issues/1) | Samostatný |
| [#2 Porovnat Wayland protokoly na veřejném a přímém socketu](https://github.com/plispe/chimera-olo-vnc/issues/2) | #1 |
| [#3 Ověřit přenos obrazu přes WayVNC bez vstupu](https://github.com/plispe/chimera-olo-vnc/issues/3) | #2 |
| [#4 Otestovat myš a klávesnici a rozhodnout o backendu](https://github.com/plispe/chimera-olo-vnc/issues/4) | #2, #3 |
| [#5 Doplnit pouze chybějící rozhraní pro vzdálené ovládání](https://github.com/plispe/chimera-olo-vnc/issues/5) | #4 |

## [02 · Minimální obraz Chimery](https://github.com/plispe/chimera-olo-vnc/milestone/2)

Sestavit z čistých zdrojů oddělený build a runtime pro linux/amd64.

| Úkol | Navazuje na |
| --- | --- |
| [#6 Připnout základ Chimery a zdroje Olo](https://github.com/plispe/chimera-olo-vnc/issues/6) | Samostatný |
| [#7 Sestavit výběr Olo v čistém builderu](https://github.com/plispe/chimera-olo-vnc/issues/7) | #6 |
| [#8 Odvodit seznam runtime knihoven a dat](https://github.com/plispe/chimera-olo-vnc/issues/8) | #7 |
| [#9 Zabalit samostatný runtime a změřit velikost](https://github.com/plispe/chimera-olo-vnc/issues/9) | #5, #8 |
| [#22 Ověřit čistotu všech vrstev runtime image a hlídat velikost](https://github.com/plispe/chimera-olo-vnc/issues/22) | #9 |

## [03 · Izolované sezení](https://github.com/plispe/chimera-olo-vnc/milestone/3)

Rozběhnout jednu soukromou plochu bez hostitelských služeb.

| Úkol | Navazuje na |
| --- | --- |
| [#10 Připravit neprivilegovaného uživatele a dočasné adresáře](https://github.com/plispe/chimera-olo-vnc/issues/10) | #9 |
| [#11 Spustit headless Olo s Deskbarem a Trackerem](https://github.com/plispe/chimera-olo-vnc/issues/11) | #10 |
| [#12 Vyřešit pořadí startu, signály a ukončení](https://github.com/plispe/chimera-olo-vnc/issues/12) | #11 |

## [04 · Použitelné VNC](https://github.com/plispe/chimera-olo-vnc/milestone/4)

Dodat první použitelný lokální kontejner s ověřeným přístupem.

| Úkol | Navazuje na |
| --- | --- |
| [#13 Nastavit autentizaci a hranice sítě](https://github.com/plispe/chimera-olo-vnc/issues/13) | #5, #10 |
| [#14 Propojit VNC s privátním sezením a ověřit reconnect](https://github.com/plispe/chimera-olo-vnc/issues/14) | #12, #13 |
| [#15 Přidat stavovou kontrolu a opakovatelný integrační test](https://github.com/plispe/chimera-olo-vnc/issues/15) | #14, #22 |
| [#16 Popsat první lokální spuštění a omezení MVP](https://github.com/plispe/chimera-olo-vnc/issues/16) | #15 |

## [05 · Volitelný webový klient](https://github.com/plispe/chimera-olo-vnc/milestone/5)

Dodat noVNC odděleně bez zvětšení výchozího obrazu.

| Úkol | Navazuje na |
| --- | --- |
| [#17 Ověřit nativní WebSocket transport s noVNC](https://github.com/plispe/chimera-olo-vnc/issues/17) | #16 |
| [#18 Připravit volitelný webový profil](https://github.com/plispe/chimera-olo-vnc/issues/18) | #17 |

## [06 · Provoz a údržba](https://github.com/plispe/chimera-olo-vnc/milestone/6)

Změřit náklady, otestovat izolaci a připravit opakovatelné aktualizace.

| Úkol | Navazuje na |
| --- | --- |
| [#19 Změřit klidovou spotřebu a odezvu](https://github.com/plispe/chimera-olo-vnc/issues/19) | #16 |
| [#20 Ověřit volitelnou persistenci a izolaci](https://github.com/plispe/chimera-olo-vnc/issues/20) | #16 |
| [#21 Připravit CI a pravidla pro aktualizace](https://github.com/plispe/chimera-olo-vnc/issues/21) | #15, #22 |
