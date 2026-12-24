# chimera-olo-vnc

Jedna vzdálená plocha Olo v malém kontejneru s Chimera Linuxem. Cílem je připojit se VNC klientem, otevřít Terminal a po odpojení se vrátit do stejného sezení.

**Stav k 24. 12. 2026** · WayVNC 0.10.2 přenesl obraz Olo 1280 × 800 přes privátní Unix socket. Po odpojení a otevření DeskCalc prošlo porovnání nového snímku s plochou Olo. Ovládání zatím blokuje chybějící protokol virtuální myši. Produkční image zatím neexistuje.

**[Začni tady: návod pro dalšího agenta](docs/HANDOFF.md)** · [Průzkum](docs/RESEARCH.md) · [Plán](docs/ROADMAP.md) · [Issues](https://github.com/plispe/chimera-olo-vnc/issues)

## Další úkol

V [#5](https://github.com/plispe/chimera-olo-vnc/issues/5) ověř podporu virtuálního ukazatele omezenou na důvěryhodný backend. Pro reprodukci po sestavení sousedního klonu Olo použij `scripts/with-wayvnc --rfb` a `scripts/with-wayvnc --input-check`. Druhý příkaz nyní reprodukuje chybu.

## Pravidlo pro velikost

Finální image smí obsahovat pouze runtime. Použij nezávislou poslední fázi s povoleným seznamem balíčků a souborů. Kompilátory, hlavičky, cache, zdrojové kódy, nástroje pro testy a volitelný webový klient musí zůstat mimo všechny vrstvy výchozího image. Před vydáním proveď [kontrolu #22](https://github.com/plispe/chimera-olo-vnc/issues/22).

## Rozsah první verze

- Linux amd64, oficiální základ Chimera Linuxu, rootless Podman.
- Jedno sezení s jedním výstupem 1280 × 800 při 1×. Software renderuje přes Mesa bez přístupu k fyzické GPU.
- Deskbar, Tracker a Terminal. RFB na jediném portu publikovaném na hostiteli jen přes loopback.
- Soukromý D-Bus, autentizace, ukončení přes SIGTERM, test obrazu i vstupu a opětovné připojení.

První verze vynechá GDM, X11, prohlížeč uvnitř kontejneru, přenos zvuku, sdílenou schránku, trvalý profil a hardwarovou akceleraci. Po ověření VNC přibude volitelný webový přístup přes noVNC. Velikost image stanovíme podle měření.

## Práce s repozitáři

Tento repozitář bude obsahovat sestavení image, spouštění, testy a dokumentaci. Používej samostatné malé commity s číslem issue. Změny samotného desktopu patří do [plispe/olo, větev chimera-linux](https://github.com/plispe/olo/tree/chimera-linux). Při aktualizaci závislosti uveď přesný commit Olo a výsledek integračního testu. Nikdy nekopíruj do image osobní konfiguraci ani místní adresář `target/`.
