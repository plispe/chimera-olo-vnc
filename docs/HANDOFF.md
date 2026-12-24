# Předávka implementace

Poslední ověření 24. 12. 2026 na Chimera Linuxu x86_64. Cílem je co nejmenší image pro jednoho uživatele. **Žádné build závislosti v žádné vrstvě finálního image.** VNC nyní přenáší obraz z izolovaného sezení na hostiteli. Vstup funguje v izolovaném testu. Zatím chybí podpora běžného klienta, produkční kontejner a síťová autentizace.

## Co udělat jako první

1. V [#5](https://github.com/plispe/chimera-olo-vnc/issues/5) navazuj na test `scripts/with-wayvnc --interactive`. Neztrácej čas novou implementací přenosu obrazu. WayVNC přes přímý socket funguje.
2. Nezávisle můžeš připravit [#6](https://github.com/plispe/chimera-olo-vnc/issues/6) a [#7](https://github.com/plispe/chimera-olo-vnc/issues/7). Začni minimálním výběrem binárek. Nespouštěj celý workspace v release režimu.
3. Po změně aktualizuj issue, uveď revize obou repozitářů, test a zbývající omezení. Jeden commit řeší jednu věc. Před pushem zkontroluj remote. Čísla issues jsou v každém projektu jiná.

## Kde co je

- Kontejner a testy jsou v `~/Projects/chimera-olo-vnc`, větev `main`, [issues](https://github.com/plispe/chimera-olo-vnc/issues).
- Vedle leží `~/Projects/olo`, fork [plispe/olo](https://github.com/plispe/olo/tree/chimera-linux), větev `chimera-linux`. Testovaná revize je `4e76e6aa9ef80e6397ea9466ea49f6d97d65bc8b`. Před změnou čti tamní AGENTS.md a docs/HACKING.md. V existujícím klonu mohou být cizí rozpracované změny. Pro experimenty použij samostatný klon nebo worktree.
- Olo používá vlastní `target/chimera-local/build/debug/`, knihovny v `target/chimera-local/sys/usr/lib/` a data v `target/chimera-local/data/`. Tohle jsou lokální výstupy. Nekopíruj je do image.
- Každá sonda vytvoří soukromý adresář `/tmp/olo-vnc.XXXXXXXX` a vypíše skutečnou cestu. Obsahuje revizi Olo, výpisy registrů, logy a podle testu i snímky. Nezveřejňuj obsah celého adresáře. Po restartu nemusí existovat.

## Reprodukce bez přístupu k živému desktopu

Použij Bash jako běžný uživatel na Chimeře. V novém klonu ověř dostupnost nástrojů podle dokumentace Olo. Skript scripts/with-wayvnc použije dostupné WayVNC nebo přes apk add --simulate zjistí chybějící balíčky, dočasně je rozbalí a po testu uklidí. Pokud by simulace vyžadovala změnu verzí hostitelských knihoven, zastav se a ověř jejich kompatibilitu.

```bash
cd ~/Projects/olo
git status -sb
git rev-parse HEAD
bash tools/dev/chimera prepare  # první sestavení nebo změněné vstupy
bash tools/dev/chimera build
bash tools/dev/chimera test

cd ~/Projects/chimera-olo-vnc
export OLO_SRC="$HOME/Projects/olo"
scripts/with-wayvnc
scripts/with-wayvnc --rfb
scripts/with-wayvnc --interactive
scripts/with-wayvnc --input-check
```

Poslední příkaz má nyní skončit kódem 1 a hlášením `Virtual Pointer protocol not supported by compositor`. Pokud server poběží až do timeoutu, ještě to nedokazuje ovládání. Test má vlastní Unix socket s přístupem omezeným na uživatele. Nezveřejňuj jej přes TCP. Sonda používá testovací RFB bez autentizace pouze lokálně. Do runtime nepatří sonda, Python ani Pillow.

| Rozhraní | Veřejný socket | Přímý socket Olo |
| --- | --- | --- |
| wl_output / wl_shm / wl_seat | 4 / 2 / 10 | 4 / 2 / 10 |
| zwp_virtual_keyboard_manager_v1 | 1 | 1 |
| ext_output_image_capture_source_manager_v1 | chybí | 1 |
| ext_image_copy_capture_manager_v1 | chybí | 1 |
| zwlr_virtual_pointer_manager_v1 | chybí | chybí |

Ověřeno s WayVNC 0.10.2, neatvnc 1.0.1 a aml 1.0.0. Olo vytvořilo virtuální výstup 1280 × 800 při 1×. Sonda přečetla plný RFB snímek, odpojila se, otevřela DeskCalc a znovu přečetla snímek. Oba porovnala s odpovídajícím screenshotem Olo. První odpověď může být černá nebo zastaralá, proto klient omezeně opakuje čtení. Souvislé aktualizace na jednom připojení je ještě nutné otestovat.

## Vstup a izolace (#4–5)

Olo bez úprav zvládlo vstup přes OwnInput a Synthetic. Přidání virtuální myši do kompozitoru by vyžadovalo nové omezení přístupu. Proto pokračuj s adaptérem. WayVNC zůstane v režimu pouze pro čtení.

`scripts/input_probe.py` přijímá přes socketpair testovací RFB 3.8. Obraz přeposílá z WayVNC. Pro každého klienta otevře vlastní IPC spojení s Olo a pošle OwnInput. Ze zpráv KeyEvent a PointerEvent sestavuje události Synthetic. Olo při uzavření IPC uvolní držený vstup. Test vyžaduje tři spojení do stejného sezení.

1. Klient táhne myší a odpojí se bez puštění tlačítka.
2. Další klient drží Shift a odpojí se.
3. Poslední klient klikne, otočí kolečkem a odešle vnc42 a Enter. Test čte záznam SGR z Terminalu, kontroluje polohy, uvolnění i přesný text.

Sonda podporuje pouze vlastní raw klient, malou část US klávesnice a 1280 × 800 při 1×. Nikdy ji nevystavuj do sítě. Python a Pillow zůstanou v testech. Pro runtime ověř nativní adaptér s existující implementací RFB, která řeší vyjednání formátů a autentizaci. Ponech izolovaný IPC kanál pro jednoho klienta. Před odesláním vstupu ověř autentizaci. Otestuj běžný VNC klient, dlouhou nečinnost, odpojení během přenosu, různé rozměry, modifikátory a českou klávesnici. Unit test odmítá neočekávanou zprávu, ale neověřuje izolaci mezi procesy.

## Postup pro minimální image (#6–9, #22)

Doporučená struktura je `Containerfile`, `versions.env`, `packaging/runtime-apks.txt`, `packaging/files.txt`, `scripts/stage` a `tests/`. Tyto plánované soubory kromě testů dosud nejsou vytvořené.

1. Připni platformu, ověřený digest z [průzkumu](RESEARCH.md), Olo SHA a verzi backendu. Ulož vyřešené verze APK a kontrolní součty. Použij malý build kontext s povoleným seznamem. Žádné osobní .git, target, SSH klíče, autentizační soubory nebo logy.
2. **Builder** začíná z čisté Chimery. Instaluj vývojové APK, připnutý Rust nightly a Git LFS pouze zde. Přenes z tools/dev/chimera nastavení dynamického musl, libc++ a cest k archivům. Ověř potřebu každého LFS vstupu a jeho hash. Vynech kompletní pack pozadí, testovací nástroje a aplikace mimo rozsah. Ověř, zda lze minimalizovat build bez Preferences a modelů hlasu.
3. Přelož přes Cargo s --release --locked a výběrem balíčků app_server, olo-bus, olo-session, olo-wlproxy, olo-deskbar, olo-tracker a olo-terminal. Ověř názvy výsledných binárek i pomocné procesy, zejména olo-termd. Do prázdného /out skládej jen explicitně uvedené soubory v cílové struktuře. Odděl symboly v builderu a zachovej licence. Porovnej velikost i funkčnost před a po strip.
4. **Runtime** musí začít druhým nezávislým FROM se základní Chimerou. Použij apk add --no-cache pro auditované runtime balíčky. Přenes jen /out z builderu. Žádné COPY celého /usr, /lib, /root či zdrojového stromu. Smazání souboru v další vrstvě nevrátí prostor v předchozí. Viz [multi-stage builds](https://docs.docker.com/build/building/multi-stage/).
5. Vyhodnoť skutečné závislosti přes ELF DT_NEEDED, interpreter, spuštění a sledování chybějících dat. Otestuj Mesa EGL, llvmpipe, Vulkan lavapipe, XKB, potřebné fonty a jeden motiv. Změř cenu balíčku WayVNC včetně tranzitivních závislostí FFmpeg. Případnou osekanou variantu přijmi až po porovnání velikosti a testech. Knihovny nutné za běhu jako libLLVM pro softwarovou Mesu nesmaž podle názvu.
6. **Testy a kontrola vrstev** běží mimo produkční image. Exportuj jeden tag a jednu platformu do nového OCI adresáře. Kontroluj přesně ten digest, který má být vydán.

```bash
python3 -B -m unittest discover -s tests -v
podman save --format oci-dir -o "$HOME/oci-audit" localhost/chimera-olo-vnc:test
python3 scripts/check-layers.py "$HOME/oci-audit"
```

Poslední dva příkazy jsou pro budoucí image. Adresář exportu musí být mimo build kontext. Skript vyžaduje Python 3.11+ s podporou použité komprese. Projde tar položky každé vrstvy, ověří velikosti a SHA-256 blobů. Zkouška s později smazaným kompilátorem musí selhat. Kontrola názvů není kompletní audit. V #22 doplň kontrolu seznamu APK proti runtime manifestu, nepovolených souborů a tajemství. Uchovávej součet komprimovaných vrstev, velikost rozbaleného sloučeného rootfs, přírůstek proti základu a největší položky. Každý nárůst zdůvodni. Výchozí image nesmí obsahovat webový profil ani balíčky potřebné jen k sestavení.

## Potom (#10–21)

- #10–12: jeden uživatel bez roota, privátní runtime adresář 0700, vlastní sběrnice, software Mesa. Přenes jen potřebná nastavení z tools/dev/tsession. Ověř připravenost socketů a spuštěných procesů s časovým limitem. PID 1 předá signály a sklidí potomky. Přerušení startu nesmí zanechat jiné služby.
- #13–16: nejprve autentizace ze souboru, potom publikace na loopback hostitele. Ověř odmítnutí chybného hesla, žádný únik do logů, snímek, konektivitu po odpojení a stop. Udrž testovacího klienta mimo image.
- #17–18: odděl noVNC do volitelného profilu. Ověř nativní WebSocket před přidáním websockify. Žádný webový server ve výchozím image.
- #19–21: změř idle CPU, RAM a přenos dat, otestuj dva uživatele a volitelný svazek. CI musí spustit integrační test i #22. Publikaci řeš zvlášť.

[Plán se všemi návaznostmi](ROADMAP.md)
