# Technický průzkum · 24. 12. 2026

## Co přebíráme z reference

[accetto/ubuntu-vnc-xfce-g3](https://github.com/accetto/ubuntu-vnc-xfce-g3) nabízí desktop bez monitoru, běžné VNC a připojení z prohlížeče. Využívá Ubuntu, Xfce, TigerVNC a noVNC. Zde začínáme od prázdného projektu. Xvnc poskytuje X server, zatímco Olo už obsahuje vlastní Wayland kompozitor. Potřebujeme zpřístupnit jeho konkrétní plochu, včetně dekorací a kurzoru.

## Ověřené vstupy

| Vstup | Zjištění |
| --- | --- |
| [Oficiální obrazy Chimery](https://chimera-linux.org/downloads/) | [chimeralinux/chimera](https://hub.docker.com/r/chimeralinux/chimera) má manifest pro linux/amd64. V době průzkumu měl podle [Docker Hub API](https://hub.docker.com/v2/repositories/chimeralinux/chimera/tags/latest) komprimovaný základ 8 387 396 B. Číslo nezahrnuje Olo ani Mesu. |
| Olo | [Revize 4e76e6aa9](https://github.com/plispe/olo/commit/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b) byla na hostiteli i ve forku. [Skript pro Chimeru](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/chimera) sestavuje i olo-wlproxy. Starší předpoklad o chybějící binárce nelze přenášet na tuto revizi. |
| Runtime | Na hostiteli je Podman. Místní APK index nabízí wayvnc 0.10.2-r0, neatvnc-devel 1.0.1-r0 a libvncserver-devel 0.9.15-r1. Dostupnost v čistém image ještě ověřit. Přesná jména novnc a websockify v místním indexu nevrátila shodu. |
| Headless režim | [tsession](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/tsession) používá izolované prostředí a softwarové vykreslování. [Headless backend](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/headless.rs) zpracovává požadavky na snímání. Dosavadní test na hostiteli ověřil okna a vstup, ne vzdálené RFB spojení. |

Zjištěný amd64 digest pro budoucí ověření v #6:

```text
docker.io/chimeralinux/chimera@sha256:ef2b5165b3a43474a212caf7d3d9d1505bf9f7bc835d776d5ad687e3d12e3902
```

Digest připíná základ. Verze APK v průběžně aktualizovaném repozitáři se mohou změnit. Ukládej manifest skutečně použitých verzí. Čisté sestavení musí proběhnout bez osobních přístupových údajů.

## Nejistota číslo jedna: WayVNC a Olo

[WayVNC 0.10.2](https://github.com/any1/wayvnc/blob/v0.10.2/src/main.c#L417-L436) ověřuje protokoly, které mu připojený Wayland server nabízí. Samotný název knihovny kompozitoru o kompatibilitě nerozhoduje.

| Funkce | Požadavek a důkaz | Co změřit |
| --- | --- | --- |
| Obraz | WayVNC přijímá wlr-screencopy nebo ext-image-copy-capture. [Olo capture](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/capture.rs) popisuje ext-image-copy-capture, změněné oblasti a SHM. | Ve vlastním izolovaném sezení ověřit zdroj výstupu, formáty, první snímek, změny, kurzor a klid bez periodických screenshotů. |
| Viditelnost | [Správce sezení](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/session/src/lib.rs#L1087-L1127) má veřejný socket a interní cesty. Proxy běžným aplikacím skrývá capture. | Porovnat skutečné registry. Přímý socket smí použít pouze důvěryhodný proces uvnitř dedikovaného testovacího desktopu. Ověřit i to, zda omezení vynucuje procesní izolace. |
| Klávesnice | [Olo registruje virtuální klávesnici](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/app_server/src/state.rs#L1860-L1882). | Ověřit dostupnost zwp_virtual_keyboard_manager_v1 a překlad rozložení včetně modifikátorů. |
| Myš | WayVNC se zapnutým vstupem vyžaduje zwlr_virtual_pointer_manager_v1. V registracích Olo jsem ho nenašel. Relativní ukazatel je jiný protokol. | Porovnat registry a chování s --disable-input a bez něj. Dokud klient neovládá okno, je ověřený nejvýše přenos obrazu. |

### Rozhodovací postup

1. Na hostiteli spusť soukromý test podle [#1](https://github.com/plispe/chimera-olo-vnc/issues/1). Využij prostředí uvnitř skriptu, protože jeho příkaz test se po dokončení sám uklidí. Nepřipojuj se k aktivnímu GNOME ani k běžné ploše Olo.
2. Pokud funguje standardní WayVNC, použij ho bez úprav. Pokud funguje jen obraz, zjisti, zda stačí omezit doplnění virtuálního ukazatele na dedikovaný headless režim Olo. Nevystavuj toto rozhraní všem aplikacím.
3. Pokud standardní cesta selže, porovnej náklady na úpravu Olo s adaptérem [neatvnc](https://github.com/any1/neatvnc) a privátním rozhraním Olo. [Olo IPC](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/crates/protocol/src/lib.rs#L868-L890) má Synthetic a OwnInput. Je nutné ověřit přístupová práva, životnost spojení a uvolnění vstupu po odpojení. Síťový klient nesmí posílat libovolné IPC požadavky.
4. Výsledek zaznamenej v #4 před výběrem implementace. Neudržuj dva paralelní backendy.

## Navrhovaný provoz

```text
VNC klient → 127.0.0.1:5900 na hostiteli → RFB server v kontejneru
                                           ↕ obraz a vstup
                                     soukromé Olo sezení
                                    ↙         ↓         ↘
                                Deskbar     Tracker    Terminal
```

Uvažujeme jeden kontejner na uživatele. Uvnitř vlastní UID, runtime adresář, D-Bus a správce procesů s ukončením potomků. Ověřit spuštění bez plného initu, GDM, přístupu k DRM a hostitelským službám. Ve výchozím stavu nepřipojovat hostitelský HOME, Wayland socket, zařízení ani správu kontejnerů. VNC zpřístupní i shell, proto bez autentizace službu nespouštět. Loopback na hostiteli neizoluje ostatní procesy ani kontejnery ve stejné síti. Ověřit oddělení sítě, ochranu přihlašovacích údajů a pro vzdálený přístup použít zabezpečený tunel.

Builder může obsahovat nightly Rust, hlavičky, Git LFS a sestavovací nástroje. Runtime dostane pouze vybrané programy a data. Zvlášť prověř knihovny načítané až při spuštění, Mesa EGL a Vulkan ICD, fonty a pomocné binárky Terminalu. [Aktuální skript](https://github.com/plispe/olo/blob/4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b/tools/dev/chimera) řeší i lokální instalaci a úplnou sadu tapet. Pro minimální image vyber potřebnou podmnožinu a kontroluj SHA-256 LFS objektů. Změř velikost před přidáním webového klienta.

[noVNC](https://github.com/novnc/noVNC) vyžaduje WebSocket. [WayVNC nabízí --websocket](https://github.com/any1/wayvnc/blob/v0.10.2/src/main.c#L2523), proto nejdřív ověř kompatibilitu přímo. Statické soubory noVNC stále potřebují HTTP server. [websockify](https://github.com/novnc/websockify) přidej jen při doložené potřebě. Pro webovou variantu nepublikuj zároveň nechráněný RFB port.

## Hranice průzkumu

Ověřeny byly zdroje, lokální index APK, metadata registru a stav forku. Po průzkumu jsme stáhli připnutý amd64 základ přes skopeo s ověřením digestu a zkontrolovali jeho vrstvu. Test živého VNC na hostiteli je popsán v [předávce](HANDOFF.md). Zbývá sestavení vlastního image, měření spotřeby a ověření vstupu.
