# Faber Cloud pro Home Assistant

[English](README.md)

Neoficiální integrace digestoří Faber, které fungují s mobilní aplikací **Faber Cloud**. Ovládá ventilátor a světlo přes stejný cloud jako aplikace.

> Projekt není spojený se společnostmi Faber S.p.A. ani Franke a ty ho nijak neschválily. Názvy výrobků patří jejich vlastníkům. Rozhraní cloudu není zdokumentované a může se kdykoli změnit. Používání je na vlastní riziko.

## Instalace

Potřebuješ Home Assistant 2025.3 nebo novější a [HACS](https://hacs.xyz/docs/use/).

**1. Přidej repozitář do HACS a stáhni ho**

[![Otevřít repozitář v HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=marekhaken&repository=ha-faber-cloud&category=integration)

Potvrď přidání repozitáře a zvol **Stáhnout**.

Když tlačítko nefunguje: HACS → ⋮ → **Vlastní repozitáře** → `https://github.com/marekhaken/ha-faber-cloud`, typ **Integrace**.

**2. Restartuj Home Assistant**

**3. Přidej integraci**

[![Přidat integraci](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=faber_cloud)

Nebo: Nastavení → Zařízení a služby → **Přidat integraci** → **Faber Cloud**.

**4. Přihlas se** e-mailem a heslem z aplikace Faber Cloud.

<details>
<summary>Instalace bez HACS</summary>

Zkopíruj `custom_components/faber_cloud` do `/config/custom_components/` a restartuj Home Assistant. O nových verzích se nedozvíš.
</details>

### Aktualizace

HACS ukáže novou verzi mezi ostatními aktualizacemi Home Assistantu. Nainstaluj ji a restartuj Home Assistant. Přihlášení zůstane.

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

Ať ti tvůj model funguje, nebo ne, [napiš to](https://github.com/marekhaken/ha-faber-cloud/issues) i s názvem a diagnostikou.

## Přihlášení a soukromí

- Heslo se pošle jen přihlašovacímu serveru Faberu a neuloží se. Home Assistant si nechá přihlašovací token, který je i v jeho zálohách.
- Přihlášení se dvakrát denně obnoví. Když ho Faber přesto ukončí, Home Assistant požádá o nové; entity a automatizace zůstanou.
- Přihlášení Googlem Faber nemá. I účet s adresou na Gmailu má vlastní heslo k Faberu. Když ho neznáš, obnov si ho v aplikaci nebo na přihlašovací stránce.
- Když Faber chce další krok, zvol přihlášení **ve webovém prohlížeči** a postupuj podle formuláře. Na Macu potřebnou adresu zkopíruje `python3 tools/faber_test.py --ha` (potřebuje `aiohttp`).

## Řešení potíží

Nastavení → Zařízení a služby → Faber Cloud → ⋮ → **Stáhnout diagnostiku**. Vlastní data integrace neobsahují tokeny ani ID digestoře.

`python3 tools/faber_test.py` přečte totéž bez Home Assistantu. Digestoři neposílá žádné příkazy.

**Jde to bez cloudu?** Přes Wi-Fi digestoře ne: místní rozhraní vyzkoušené digestoře příkazy pro ventilátor ani světlo nemá.

## Licence

[MIT](LICENSE)
