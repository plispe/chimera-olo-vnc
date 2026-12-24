# chimera-olo-vnc

Jedna vzdálená plocha Olo v malém kontejneru s Chimera Linuxem. Cílem je připojit se VNC klientem, otevřít Terminal a po odpojení se vrátit do stejného sezení.

**Stav k 24. 12. 2026** · průzkum a plán. Kontejner, VNC spojení ani publikovaný image zatím neexistují. [Olo na Chimeře](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/chimera) už má vlastní prostředí pro headless testy.

[Technický průzkum](docs/RESEARCH.md) · [Plán a návaznosti](docs/ROADMAP.md) · [Milníky](https://github.com/plispe/chimera-olo-vnc/milestones) · [Issues](https://github.com/plispe/chimera-olo-vnc/issues)

## První rozhodnutí

Začni [#1](https://github.com/plispe/chimera-olo-vnc/issues/1) a [#2](https://github.com/plispe/chimera-olo-vnc/issues/2) v samostatném klonu Olo. Ověř, ke kterým protokolům má přístup důvěryhodný klient v soukromém sezení. Olo umí snímat obraz, ale jeho proxy tuto možnost skrývá. U vstupu zatím chybí důkaz podpory virtuální myši. Samotné spuštění VNC serveru úspěch neprokáže.

## Rozsah první verze

- Linux amd64, oficiální základ Chimera Linuxu, rootless Podman.
- Jedno sezení s jedním výstupem 1280 × 800 při 1×. Software renderuje přes Mesa bez přístupu k fyzické GPU.
- Deskbar, Tracker a Terminal. RFB na jediném portu publikovaném na hostiteli jen přes loopback.
- Soukromý D-Bus, autentizace, ukončení přes SIGTERM, test obrazu i vstupu a opětovné připojení.

První verze vynechá GDM, X11, prohlížeč uvnitř kontejneru, přenos zvuku, sdílenou schránku, trvalý profil a hardwarovou akceleraci. Po ověření VNC přibude volitelný webový přístup přes noVNC. Velikost image stanovíme podle měření.

## Práce s repozitáři

Tento repozitář bude obsahovat sestavení image, spouštění, testy a dokumentaci. Používej samostatné malé commity s číslem issue. Změny samotného desktopu patří do [plispe/olo, větev chimera-linux](https://github.com/plispe/olo/tree/chimera-linux). Při aktualizaci závislosti uveď přesný commit Olo a výsledek integračního testu. Nikdy nekopíruj do image osobní konfiguraci ani místní adresář `target/`.
