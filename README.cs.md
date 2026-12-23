# Faber Cloud pro Home Assistant

[English](README.md)

[![Release](https://img.shields.io/github/v/release/marekhaken/ha-faber-cloud)](https://github.com/marekhaken/ha-faber-cloud/releases)
[![Downloads](https://img.shields.io/github/downloads/marekhaken/ha-faber-cloud/total)](https://github.com/marekhaken/ha-faber-cloud/releases)
[![Active installs](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.faber_cloud.total&label=active%20installs)](https://analytics.home-assistant.io/)

Neoficiální integrace digestoří Faber, které fungují s mobilní aplikací **Faber Cloud**. Ovládá ventilátor a světlo přes stejný cloud jako aplikace.

> Projekt není spojený se společnostmi Faber S.p.A. ani Franke a ty ho nijak neschválily. Názvy výrobků patří jejich vlastníkům. Rozhraní cloudu není zdokumentované a může se kdykoli změnit. Používání je na vlastní riziko.

## Instalace

Potřebuješ Home Assistant 2025.3 nebo novější.

**1. Přidej repozitář a nainstaluj ho**

[![Otevřít repozitář v Home Assistantu](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=marekhaken&repository=ha-faber-cloud&category=integration)

Další postup záleží na verzi Home Assistantu (Nastavení → O aplikaci):

- **2026.11 a novější** – Marketplace je vestavěný, HACS nepotřebuješ. Když tlačítko nefunguje: Nastavení → **Marketplace** → **Add from link** (přidat z odkazu) → `https://github.com/marekhaken/ha-faber-cloud`. Na výzvu propoj GitHub, otevři **Faber Cloud** a zvol **Install** (nainstalovat).
- **2026.10 a starší** – potřebuješ [HACS](https://hacs.xyz/docs/use/). Když tlačítko nefunguje: HACS → ⋮ → **Vlastní repozitáře** → `https://github.com/marekhaken/ha-faber-cloud`, typ **Integrace**. Otevři **Faber Cloud** a zvol **Stáhnout**.

**2. Restartuj Home Assistant**

**3. Přidej integraci**

[![Přidat integraci](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=faber_cloud)

Nebo: Nastavení → Zařízení a služby → **Přidat integraci** → **Faber Cloud**.

**4. Přihlas se** e-mailem a heslem z aplikace Faber Cloud.

<details>
<summary>Ruční instalace</summary>

Stáhni `faber_cloud.zip` z [posledního vydání](https://github.com/marekhaken/ha-faber-cloud/releases/latest), rozbal ho do `/config/custom_components/faber_cloud/` a restartuj Home Assistant. O nových verzích se nedozvíš.
</details>

### Aktualizace

Nové verze najdeš v Nastavení → **Aktualizace**. Repozitáře přidané odkazem Marketplace kontroluje jednou za 48 hodin. Po aktualizaci restartuj Home Assistant; do té doby může integrace hlásit **Not loaded** (nenačteno). Přihlášení zůstane.

## Co umí

| Entita | Funkce |
| --- | --- |
| Ventilátor | zapnutí, vypnutí, rychlost a režimy, které digestoř hlásí (intenzivní, 24h, automatika, doběh) |
| Světlo | zapnutí a vypnutí; posuvník jasu, když má světlo víc než 3 stupně |
| Jas světla | seznam stupňů (například Vypnuto, Střední, Silné), když má světlo 2 nebo 3 |
| Odstín světla | seznam od studeného po teplý, pokud ho digestoř umí; jen při rozsvíceném světle |
| Filtry | zbývající hodiny tukového a uhlíkového filtru a tlačítka pro vynulování |
| Připojení | jestli je digestoř online |

Stav se čte každých 30 sekund, změna na digestoři nebo v aplikaci se proto projeví s malým zpožděním. Integrace potřebuje internet.

## Podporované digestoře

| Digestoř | Stav |
| --- | --- |
| Faber Inka Lux Premium | vyzkoušená |
| Ostatní digestoře z aplikace Faber Cloud | měly by fungovat, nevyzkoušené |
| Digestoře a baterie z aplikace Franke | nepodporované |

Rychlosti, režimy a světla se nastavují podle toho, co digestoř sama hlásí, ne podle seznamu modelů. Kvalita vzduchu, teplota, vlhkost a zvedání digestoře zahrnuté nejsou.

**Funguje ti tvoje digestoř?** [Nahlas prosím její model](https://github.com/marekhaken/ha-faber-cloud/issues/new?template=model_report.yml), zabere to minutu a pomůže doplnit tuhle tabulku.

## Přihlášení a soukromí

- Heslo se pošle jen přihlašovacímu serveru Faberu a neuloží se. Home Assistant si nechá přihlašovací token, který je i v jeho zálohách.
- Přihlášení se dvakrát denně obnoví. Když ho Faber přesto ukončí, Home Assistant požádá o nové; entity a automatizace zůstanou.
- Integrace nesbírá žádná data o používání. Počet aktivních instalací nahoře pochází z [Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) a zahrnuje jen lidi, kteří tam údaje o používání sdílejí.
- Přihlášení Googlem Faber nemá. I účet s adresou na Gmailu má vlastní heslo k Faberu. Když ho neznáš, obnov si ho v aplikaci nebo na přihlašovací stránce.
- Když Faber chce další krok, zvol přihlášení **ve webovém prohlížeči** a postupuj podle formuláře. Na Macu potřebnou adresu zkopíruje `python3 tools/faber_test.py --ha` (potřebuje `aiohttp`).

## Řešení potíží

Nastavení → Zařízení a služby → Faber Cloud → ⋮ → **Stáhnout diagnostiku**. Vlastní data integrace neobsahují tokeny ani ID digestoře.

`python3 tools/faber_test.py` přečte totéž bez Home Assistantu. Digestoři neposílá žádné příkazy.

**Jde to bez cloudu?** Přes Wi-Fi digestoře ne: místní rozhraní vyzkoušené digestoře příkazy pro ventilátor ani světlo nemá.

## Licence

[MIT](LICENSE)
